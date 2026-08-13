# Gopher-over-LoRa v1

> ⚠️ **Superseded on air.** This pipe-delimited design (`GA|<rev8>|…`, SHA-256 ids,
> edge id `E00`) is **not what flies**. The canonical wire format is the tab form in
> **[`lora/PROTOCOL.md`](lora/PROTOCOL.md)** (`!GA\t…`, crc32-base36 ids, edge id
> `P10`) — that is what the deployed firmware and `edged.py` interoperate on, and
> [`lora/vectors/`](lora/vectors/) fixes it byte for byte.
>
> Keep this document for its transfer design (`GQ/GR/GD/GN/GK/GB/GW`: qid, CRC16 per
> chunk, CRC32 per document, selective NAK), which is richer than the live one and
> is being folded in — `!GR`/`!GN` landed in v1.8. New work goes in `lora/`.

Status: reference implementation for `GA`/`GH`; remaining transfer messages are
specified but not radio-integrated.

## Existing relay envelope

Every application frame is the opaque fifth field of the existing mesh frame:

```text
R|<src>|<pktid>|<ttl>|<application-frame>
```

- Edge Router node id: `E00`
- mesh TTL: `3`
- every retransmission receives a fresh outer `pktid`
- application frame target: at most 60 UTF-8 bytes
- PHY CRC remains off, so later document chunks require application CRC

## Deployed revision trigger

The production Edge notification is intentionally minimal:

```text
POST http://02-pizeroatoffice.tail1112bc.ts.net:8080/gopher_update
Content-Length: 0
```

The Edge fetches `/news/now`, hashes the exact Gopher payload, and compares it to
its stored revision. It queues `GA/GH` only when the revision changes. The
publisher must not use `?force=1`; that query is reserved for an operator's
manual same-revision rebroadcast.

Authentication is provided only by tailnet reachability in this deployed mode.
Use a Tailscale ACL restricting port 8080 to the agopher Mac.

## Optional signed revision webhook

Event type: `gopher.revision.updated`

```json
{
  "schema": "agopher.edge.v1",
  "event_id": "evt_<sha256>",
  "event": "gopher.revision.updated",
  "generated_at": "2026-08-11T16:00:00+09:00",
  "revision": "64 lowercase SHA-256 hex characters",
  "digest": "4 to 8 ASCII-safe characters",
  "upstream": {
    "host": "mac-macbook-pro-5.tail1112bc.ts.net",
    "port": 7070,
    "item_type": "1",
    "selector": "/news/now"
  },
  "headlines": [
    {
      "art_id": "A7C21F",
      "selector": "/news/topic/example",
      "category": "국제",
      "importance": 9,
      "ts_delta": 0,
      "title": "짧은 제목"
    }
  ]
}
```

Required headers:

```text
X-Agopher-Event: gopher.revision.updated
X-Agopher-Idempotency-Key: <event_id>
X-Agopher-Timestamp: <unix-seconds>
X-Agopher-Signature: sha256=<hex HMAC>
```

Signature input:

```text
HMAC-SHA256(secret, ascii(timestamp) || "." || canonical_json_body)
```

Canonical JSON uses sorted keys, no insignificant whitespace, UTF-8, and no
ASCII escaping. The receiver accepts at most five minutes of clock skew.

## `GA` — Gopher Advertisement

```text
GA|<rev8>|<count>|<digest>
```

Example:

```text
GA|a91f2c3d|3|7b19
```

- `rev8`: first eight hexadecimal revision characters
- `count`: number of following headlines, 0..255
- `digest`: short event digest used for quick mismatch detection
- broadcast; clients do not ACK advertisements
- radio scheduler may repeat a new advertisement two or three times with jitter

## `GH` — Gopher Headline

```text
GH|<rev8>|<art_id>|<cat>|<imp>|<ts_delta>|<title>
```

Example:

```text
GH|a91f2c3d|A7C21F|W|9|0|콜롬비아 7.4 강진
```

- `art_id`: deterministic 24-bit id, rendered as six uppercase hex characters
- category codes: `P/E/S/W/T/L/C/O`
- `imp`: 0..9
- `ts_delta`: signed minutes relative to the revision timestamp
- `title`: emoji-free UTF-8, truncated on a code-point boundary to fit 60 bytes
- literal `|`, CR, LF, repeated whitespace are removed from the title

The stable selector remains in the Edge SQLite event record. It is not repeated
on air. An Edge-local alias such as `/n/A7C21F` maps to the original selector.

## Client behavior

1. Ignore a `GA` or `GH` carrying the current revision.
2. On a new revision, create the ephemeral inbox directly from `GH` frames.
3. Do not automatically fetch all T2 documents after an advertisement.
4. If synchronization is incomplete, schedule a root GET using a deterministic
   node-id slot plus random jitter.
5. Fetch T2 only when the user opens an article.
6. Persist an article only after all chunks pass integrity checks.
7. Expire unread headers by TTL/LRU; keep read documents according to device
   storage policy.

## Reserved transfer messages

```text
GQ qid/dst/item_type/selector/etag
GR qid/dst/status/kind/codec/len/chunks/crc32/etag
GD qid/dst/seq/chunk_crc/data
GN qid/dst/missing_ranges
GK qid/dst/etag
GB qid/dst/retry_ms
GW window_id/duration_ms
```

These messages must preserve the current `(src,qid)` reassembly key, fresh outer
packet ids on retransmission, CRC16 per data chunk, CRC32 for the completed
document, selective NAK, and a single active Edge response stream. They are not
claimed as implemented by this repository version.

## Polling fallback

The webhook is a low-latency trigger, not the sole source of truth. The Edge
Router should still reconcile the Gopher endpoint periodically and after boot.
This catches lost webhooks and allows recovery while the sender is unavailable.
