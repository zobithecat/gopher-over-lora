"""Signed webhook receiver that queues GA/GH frames for an RPi radio daemon."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .gopher import fetch_item
from .protocol import build_frames
from .webhook import verify_request


SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  event_id TEXT PRIMARY KEY,
  revision TEXT NOT NULL UNIQUE,
  received_at TEXT NOT NULL,
  payload_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS radio_outbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id TEXT NOT NULL REFERENCES events(event_id) ON DELETE CASCADE,
  frame TEXT NOT NULL,
  created_at TEXT NOT NULL,
  sent_at TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  last_error TEXT,
  UNIQUE(event_id, frame)
);
CREATE INDEX IF NOT EXISTS idx_radio_outbox_pending ON radio_outbox(sent_at, id);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=10000")
        return conn

    def enqueue(self, event: dict[str, Any]) -> tuple[bool, int]:
        event_id = str(event["event_id"])
        revision = str(event["revision"])
        frames = build_frames(event)
        payload = json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        created = utc_now()
        with self.connect() as conn:
            duplicate = conn.execute(
                "SELECT event_id FROM events WHERE event_id=? OR revision=? LIMIT 1",
                (event_id, revision),
            ).fetchone()
            if duplicate:
                return True, 0
            conn.execute(
                "INSERT INTO events(event_id,revision,received_at,payload_json) VALUES(?,?,?,?)",
                (event_id, revision, created, payload),
            )
            conn.executemany(
                "INSERT INTO radio_outbox(event_id,frame,created_at) VALUES(?,?,?)",
                [(event_id, frame, created) for frame in frames],
            )
        return False, len(frames)

    def pending(self, limit: int) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT id,event_id,frame,created_at,attempts FROM radio_outbox "
                "WHERE sent_at IS NULL ORDER BY id LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def ack(self, outbox_id: int) -> bool:
        with self.connect() as conn:
            result = conn.execute(
                "UPDATE radio_outbox SET sent_at=?,attempts=attempts+1,last_error=NULL "
                "WHERE id=? AND sent_at IS NULL",
                (utc_now(), outbox_id),
            )
        return result.rowcount == 1

    def status(self) -> dict[str, int]:
        with self.connect() as conn:
            return {
                "events": conn.execute("SELECT COUNT(*) FROM events").fetchone()[0],
                "pending_frames": conn.execute(
                    "SELECT COUNT(*) FROM radio_outbox WHERE sent_at IS NULL"
                ).fetchone()[0],
            }


def validate_event(event: Any) -> dict[str, Any]:
    if not isinstance(event, dict):
        raise ValueError("event must be a JSON object")
    required = {"schema", "event_id", "event", "revision", "digest", "upstream", "headlines"}
    missing = sorted(required - set(event))
    if missing:
        raise ValueError("missing fields: " + ",".join(missing))
    if event["schema"] != "agopher.edge.v1" or event["event"] != "gopher.revision.updated":
        raise ValueError("unsupported event schema or type")
    if not re.fullmatch(r"[0-9a-f]{64}", str(event["revision"])):
        raise ValueError("revision must be a lowercase SHA-256 hex digest")
    upstream = event["upstream"]
    if not isinstance(upstream, dict) or not {"host", "port", "selector", "item_type"} <= set(upstream):
        raise ValueError("invalid upstream object")
    if not isinstance(event["headlines"], list) or len(event["headlines"]) > 32:
        raise ValueError("headlines must be a list with at most 32 entries")
    build_frames(event)
    return event


def verify_upstream(event: dict[str, Any], timeout: float) -> None:
    upstream = event["upstream"]
    payload = fetch_item(
        str(upstream["host"]),
        int(upstream["port"]),
        str(upstream["selector"]),
        timeout=timeout,
    )
    actual = hashlib.sha256(payload).hexdigest()
    if actual != event["revision"]:
        raise ValueError(f"upstream revision mismatch: expected {event['revision']}, got {actual}")


class EdgeHandler(BaseHTTPRequestHandler):
    server_version = "gopher-lora-edge/0.1"

    @property
    def app(self) -> "EdgeServer":
        return self.server  # type: ignore[return-value]

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/healthz":
            self.send_json(200, {"ok": True, **self.app.store.status()})
            return
        if parsed.path == "/v1/radio-outbox":
            if not self.authorized():
                return
            raw_limit = parse_qs(parsed.query).get("limit", ["64"])[0]
            try:
                limit = max(1, min(int(raw_limit), 256))
            except ValueError:
                self.send_json(400, {"ok": False, "error": "invalid limit"})
                return
            self.send_json(200, {"ok": True, "items": self.app.store.pending(limit)})
            return
        self.send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/v1/gopher-update":
            self.receive_update()
            return
        match = re.fullmatch(r"/v1/radio-outbox/(\d+)/ack", parsed.path)
        if match:
            if not self.authorized():
                return
            changed = self.app.store.ack(int(match.group(1)))
            self.send_json(200 if changed else 404, {"ok": changed})
            return
        self.send_json(404, {"ok": False, "error": "not found"})

    def receive_update(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"ok": False, "error": "invalid content length"})
            return
        if not 0 < length <= self.app.max_body_bytes:
            self.send_json(413, {"ok": False, "error": "invalid body size"})
            return
        body = self.rfile.read(length)
        try:
            verify_request(self.app.secret, self.headers, body, max_skew_seconds=self.app.max_skew_seconds)
            event = validate_event(json.loads(body.decode("utf-8")))
            header_event_id = self.headers.get("X-Agopher-Idempotency-Key", "")
            if header_event_id != event["event_id"]:
                raise ValueError("idempotency key does not match event_id")
            if self.app.verify_upstream_enabled:
                verify_upstream(event, self.app.upstream_timeout)
            duplicate, queued = self.app.store.enqueue(event)
        except (KeyError, TypeError, ValueError, json.JSONDecodeError, OSError) as exc:
            self.send_json(400, {"ok": False, "error": str(exc)})
            return
        self.send_json(200, {"ok": True, "duplicate": duplicate, "queued_frames": queued})

    def authorized(self) -> bool:
        supplied = self.headers.get("Authorization", "")
        expected = "Bearer " + self.app.secret.decode("utf-8")
        if not hmac.compare_digest(supplied, expected):
            self.send_json(401, {"ok": False, "error": "unauthorized"})
            return False
        return True

    def send_json(self, status: int, value: Any) -> None:
        encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"edge {self.address_string()} {fmt % args}")


class EdgeServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        address: tuple[str, int],
        store: Store,
        secret: bytes,
        *,
        verify_upstream_enabled: bool,
        upstream_timeout: float,
        max_body_bytes: int = 256 * 1024,
        max_skew_seconds: int = 300,
    ):
        super().__init__(address, EdgeHandler)
        self.store = store
        self.secret = secret
        self.verify_upstream_enabled = verify_upstream_enabled
        self.upstream_timeout = upstream_timeout
        self.max_body_bytes = max_body_bytes
        self.max_skew_seconds = max_skew_seconds


def load_secret(value: str | None, path: str | None) -> bytes:
    secret = value or ""
    if path:
        secret = Path(path).read_text(encoding="utf-8").strip()
    if len(secret.encode("utf-8")) < 32:
        raise ValueError("webhook secret must be at least 32 bytes")
    return secret.encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=os.environ.get("GOPHER_LORA_BIND", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("GOPHER_LORA_PORT", "9081")))
    parser.add_argument(
        "--db",
        default=os.environ.get("GOPHER_LORA_DB", "/var/lib/gopher-lora/edge.sqlite3"),
    )
    parser.add_argument("--secret", default=os.environ.get("GOPHER_LORA_WEBHOOK_SECRET"))
    parser.add_argument("--secret-file", default=os.environ.get("GOPHER_LORA_WEBHOOK_SECRET_FILE"))
    parser.add_argument(
        "--verify-upstream",
        action=argparse.BooleanOptionalAction,
        default=os.environ.get("GOPHER_LORA_VERIFY_UPSTREAM", "1") != "0",
    )
    parser.add_argument("--upstream-timeout", type=float, default=8.0)
    args = parser.parse_args()

    secret = load_secret(args.secret, args.secret_file)
    server = EdgeServer(
        (args.host, args.port),
        Store(Path(args.db)),
        secret,
        verify_upstream_enabled=args.verify_upstream,
        upstream_timeout=args.upstream_timeout,
    )
    print(f"gopher-lora-edge listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
