"""Small standard-library Gopher client and Gophermap parser."""

from __future__ import annotations

import socket
from dataclasses import dataclass


@dataclass(frozen=True)
class MenuItem:
    item_type: str
    label: str
    selector: str
    host: str
    port: int


def fetch_item(
    host: str,
    port: int,
    selector: str,
    *,
    timeout: float = 8.0,
    max_bytes: int = 64 * 1024,
) -> bytes:
    request = selector.replace("\r", "").replace("\n", "").encode("utf-8") + b"\r\n"
    chunks: list[bytes] = []
    total = 0
    with socket.create_connection((host, int(port)), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(request)
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("Gopher response exceeds max_bytes")
            chunks.append(chunk)
    payload = b"".join(chunks)
    if payload.endswith(b".\r\n"):
        payload = payload[:-3]
    return payload


def parse_menu(payload: bytes | str) -> list[MenuItem]:
    text = payload.decode("utf-8") if isinstance(payload, bytes) else payload
    items: list[MenuItem] = []
    for raw_line in text.replace("\r\n", "\n").splitlines():
        if not raw_line or raw_line == ".":
            continue
        item_type, rest = raw_line[0], raw_line[1:]
        fields = rest.split("\t")
        if len(fields) < 4:
            raise ValueError(f"malformed Gophermap line: {raw_line!r}")
        label, selector, host, port_text = fields[:4]
        items.append(MenuItem(item_type, label, selector, host, int(port_text)))
    return items

