# Golden wire vectors

**The canonical wire format is the tab form defined in [`../PROTOCOL.md`](../PROTOCOL.md)**
(`!GA\t…`, `!GH\t…`, base36 ids). The pipe form in the repository-root `PROTOCOL.md`
(`GA|…`, SHA-256 ids) is an **earlier, superseded design** — see
[`../06-v1.8-plan.md`](../06-v1.8-plan.md) §1.1. Two encodings for one feature is a
radio interoperability failure, and these files are how that gets closed: every
implementation (T-Deck firmware, pager, `edged.py`, `src/gopher_lora`) must agree
byte for byte on them.

## Files

| file | what it fixes |
|------|---------------|
| `valid.tsv` | frames that MUST parse, with the expected field split |
| `invalid.tsv` | frames that MUST be rejected, with the rule that rejects them |
| `voice/c2-1200-note.txt` + `-payload.bin` | VOICE.md 0xC2 wire vectors, C2-1200 (two chunks, 213 B + 117 B) |
| `voice/c2-700c-note.txt` + `-payload.bin` | VOICE.md 0xC2 wire vectors, C2-700C (one 215 B frame = 2.00 s) |

The voice vectors carry the full frame hex including the crc16 — which is
CCITT-FALSE, computed with the ttl byte zeroed, and stored **big-endian** (the
one BE field in an otherwise-LE header; VOICE.md §4.2). Both vector sets use
ttl=1, so they genuinely exercise the zeroing rule: a CRC over the bytes as-is
gives a different value. Payload `.bin` files are RAW Codec2 frames — no `.c2`
container header (7 B, magic `c0 de c2`) anywhere on the wire.

Chunk boundaries in the vectors are **whole codec frames** (§4.2, 40 ms
alignment): 198+102 at 1200 (6 B/frame), 200 at 700C (4 B/frame). The first
cut of the 1200 vector shipped as 200+100 — 33.33 frames — and was faithfully
reproduced by both implementations until E00's review caught it; golden
vectors get copied, including their mistakes.

Decoder dialect: the vectors pin the **bitstream** bytes, not the decoded PCM.
codec2 1.0.5 decodes them within 2 LSB of 1.2.0 (corr 0.9999999929, E00
measured) — acceptable for playback; anything needing byte-exactness is
already fixed by these files.

Both are TSV with a `#` comment convention. Escapes inside the fixture files:
`\t` = tab, `\n` = newline — because the fixtures themselves are tab-separated.

## Rules a conforming parser must satisfy

1. **Envelope**: split on the first four `|` only; field 5 is opaque and may contain
   `|` and tabs. Reject `ttl > 3` and any `src` that is not `[A-Z][0-9A-F]{2}`.
2. **L1 lines**: split on the first N tabs for the type's arity; **the last field may
   contain tabs** and is taken verbatim (`!GH` title, `!GD` chunk, `!AL` text).
3. **Unknown `!TYPE`**: drop silently, never render.
4. **`!!` inside an open L2 frame**: strip one `!`. A single `!` is always L1.
5. **Numbers on air are base36 uppercase** (`rev`, `seq`, `art_id`, `i`, `n`, `crc`,
   `bitmap`, `alert_id`) except the envelope `pktid`/`ttl`, which are decimal.
6. **Line length ≤ 60 UTF-8 bytes**, truncated on a character boundary — never
   mid-codepoint.
