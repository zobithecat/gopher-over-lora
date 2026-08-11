"""Reference HTTP publisher for signed agopher Edge events."""

from __future__ import annotations

import json
import urllib.request
from typing import Any

from .webhook import canonical_json, signed_headers


def publish_event(url: str, secret: bytes, event: dict[str, Any], *, timeout: float = 12.0) -> dict[str, Any]:
    if len(secret) < 32:
        raise ValueError("webhook secret must be at least 32 bytes")
    event_id = str(event.get("event_id", ""))
    if not event_id:
        raise ValueError("event_id is required")
    body = canonical_json(event)
    headers = signed_headers(secret, event_id, body)
    headers["User-Agent"] = "gopher-over-lora/0.1"
    request = urllib.request.Request(url, data=body, method="POST", headers=headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read(65_537)
        if len(payload) > 65_536:
            raise ValueError("webhook response exceeds 64 KiB")
        if not payload:
            raise ValueError("webhook response is empty")
        result = json.loads(payload.decode("utf-8"))
        if not isinstance(result, dict) or not result.get("ok"):
            raise ValueError("webhook receiver did not confirm ok")
        return result

