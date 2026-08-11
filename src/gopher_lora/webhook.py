"""Canonical JSON and HMAC-SHA256 helpers for agopher edge webhooks."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any, Mapping


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def signature(secret: bytes, timestamp: str, body: bytes) -> str:
    mac = hmac.new(secret, timestamp.encode("ascii") + b"." + body, hashlib.sha256).hexdigest()
    return "sha256=" + mac


def signed_headers(secret: bytes, event_id: str, body: bytes, timestamp: int | None = None) -> dict[str, str]:
    ts = str(int(time.time()) if timestamp is None else int(timestamp))
    return {
        "Content-Type": "application/json; charset=utf-8",
        "X-Agopher-Event": "gopher.revision.updated",
        "X-Agopher-Idempotency-Key": event_id,
        "X-Agopher-Timestamp": ts,
        "X-Agopher-Signature": signature(secret, ts, body),
    }


def verify_request(
    secret: bytes,
    headers: Mapping[str, str],
    body: bytes,
    *,
    now: int | None = None,
    max_skew_seconds: int = 300,
) -> None:
    timestamp = headers.get("X-Agopher-Timestamp", "")
    supplied = headers.get("X-Agopher-Signature", "")
    try:
        ts = int(timestamp)
    except ValueError as exc:
        raise ValueError("invalid webhook timestamp") from exc
    current = int(time.time()) if now is None else int(now)
    if abs(current - ts) > max_skew_seconds:
        raise ValueError("webhook timestamp outside allowed skew")
    expected = signature(secret, timestamp, body)
    if not hmac.compare_digest(supplied, expected):
        raise ValueError("invalid webhook signature")

