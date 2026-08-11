"""Compact GA/GH application frames carried inside the existing relay envelope."""

from __future__ import annotations

import hashlib
import re
from typing import Any


MAX_INNER_BYTES = 60

CATEGORY_CODES = {
    "정치": "P",
    "경제": "E",
    "사회": "S",
    "국제": "W",
    "IT/과학": "T",
    "생활": "L",
    "문화": "C",
    "기타": "O",
}

EMOJI_RE = re.compile(
    "["
    "\U0001F000-\U0001FAFF"
    "\u2300-\u23FF"
    "\u2600-\u27BF"
    "\u2B00-\u2BFF"
    "\u200D\u20E3\uFE0E\uFE0F"
    "]"
)

TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def strip_emoji(value: str) -> str:
    return EMOJI_RE.sub("", value)


def truncate_utf8(value: str, byte_limit: int) -> str:
    """Truncate without splitting a UTF-8 code point."""
    if byte_limit < 0:
        raise ValueError("byte_limit must be non-negative")
    data = value.encode("utf-8")
    if len(data) <= byte_limit:
        return value
    return data[:byte_limit].decode("utf-8", errors="ignore").rstrip()


def _token(value: Any, name: str, max_chars: int = 32) -> str:
    result = str(value)
    if not result or len(result) > max_chars or not TOKEN_RE.fullmatch(result):
        raise ValueError(f"invalid {name}")
    return result


def revision_token(revision: str) -> str:
    compact = re.sub(r"[^0-9A-Fa-f]", "", revision)[:8].lower()
    if len(compact) != 8:
        raise ValueError("revision must contain at least 8 hexadecimal characters")
    return compact


def stable_art_id(selector: str) -> str:
    """Return a deterministic 24-bit article id from its stable selector."""
    if not selector:
        raise ValueError("selector is required")
    return hashlib.sha256(selector.encode("utf-8")).hexdigest()[:6].upper()


def encode_ga(revision: str, count: int, digest: str | None = None) -> str:
    rev = revision_token(revision)
    if not 0 <= int(count) <= 255:
        raise ValueError("count must be between 0 and 255")
    dgst = _token(digest or hashlib.sha256(revision.encode()).hexdigest()[:4], "digest", 8)
    frame = f"GA|{rev}|{int(count)}|{dgst}"
    _check_size(frame)
    return frame


def encode_gh(
    revision: str,
    art_id: str,
    category: str,
    importance: int,
    ts_delta: int,
    title: str,
) -> str:
    rev = revision_token(revision)
    aid = _token(art_id, "art_id", 12).upper()
    cat = CATEGORY_CODES.get(category, category)
    cat = _token(cat, "category", 2).upper()
    if not 0 <= int(importance) <= 9:
        raise ValueError("importance must be between 0 and 9")
    if not -32768 <= int(ts_delta) <= 32767:
        raise ValueError("ts_delta is outside int16 range")
    prefix = f"GH|{rev}|{aid}|{cat}|{int(importance)}|{int(ts_delta)}|"
    budget = MAX_INNER_BYTES - len(prefix.encode("utf-8"))
    clean_title = " ".join(strip_emoji(title).replace("|", " ").split())
    clean_title = truncate_utf8(clean_title, budget)
    if not clean_title:
        raise ValueError("title does not fit in a GH frame")
    frame = prefix + clean_title
    _check_size(frame)
    return frame


def wrap_relay(src: str, pktid: int, ttl: int, inner: str) -> str:
    src = _token(src, "src", 3)
    if len(src) != 3:
        raise ValueError("src must be exactly 3 characters")
    if int(pktid) < 0 or int(ttl) < 1:
        raise ValueError("invalid pktid or ttl")
    _check_size(inner)
    return f"R|{src}|{int(pktid)}|{int(ttl)}|{inner}"


def parse_inner(frame: str) -> dict[str, Any]:
    parts = frame.split("|")
    if not parts:
        raise ValueError("empty frame")
    if parts[0] == "GA" and len(parts) == 4:
        return {"type": "GA", "revision": parts[1], "count": int(parts[2]), "digest": parts[3]}
    if parts[0] == "GH" and len(parts) == 7:
        return {
            "type": "GH",
            "revision": parts[1],
            "art_id": parts[2],
            "category": parts[3],
            "importance": int(parts[4]),
            "ts_delta": int(parts[5]),
            "title": parts[6],
        }
    raise ValueError("unsupported or malformed frame")


def build_frames(event: dict[str, Any]) -> list[str]:
    revision = str(event["revision"])
    headlines = list(event.get("headlines", []))
    digest = str(event.get("digest") or hashlib.sha256(revision.encode()).hexdigest()[:4])
    frames = [encode_ga(revision, len(headlines), digest)]
    seen: set[str] = set()
    for item in headlines:
        selector = str(item["selector"])
        art_id = str(item.get("art_id") or stable_art_id(selector))
        if art_id in seen:
            raise ValueError(f"art_id collision: {art_id}")
        seen.add(art_id)
        frames.append(
            encode_gh(
                revision,
                art_id,
                str(item.get("category", "기타")),
                int(item.get("importance", 0)),
                int(item.get("ts_delta", 0)),
                str(item["title"]),
            )
        )
    return frames


def _check_size(frame: str) -> None:
    size = len(frame.encode("utf-8"))
    if size > MAX_INNER_BYTES:
        raise ValueError(f"inner frame is {size} bytes; maximum is {MAX_INNER_BYTES}")

