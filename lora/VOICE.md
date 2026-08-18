# Voice plane — async voice notes over two bearers (proposed v1.11)

> **Status: proposed extension.** Canonical mesh spec is [`PROTOCOL.md`](PROTOCOL.md)
> (v1.10); the BLE side is `BLE_6_lora_combo/BMN_PROTOCOL.md` (v1.0). This file
> specifies one payload format carried by both. Additive on the LoRa text plane
> (unknown `!TYPE` drops silently, §5) **plus one new binary frame class** that
> pre-v1.11 nodes discard unparsed — see §4 for why that is safe.

## 1. What this is, and is not

**Async voice notes** ("음성 쪽지") and **pre-rendered guidance clips**: record →
compress → transfer → play. Push-to-talk in the letter sense, not the phone sense.

**Real-time voice streaming exists on neither bearer.** The arithmetic is closed:
LoRa at SF9 sustains ~540 bps effective against Codec2's 700 bps floor, and the
BLE mesh advertising bearer sustains a few hundred B/s against a 44 %-duty
anchor. A 2 s clip as a *note*, however, is 207–307 bytes — seconds on either
bearer. That is the regime this plane lives in.

**Broadcast is a first-class mode, not an afterthought.** A guidance clip is one
transmission heard by every endpoint in range — the news plane's O(1)-downlink
property (DOCTRINE D3) applies to voice bytes exactly as it does to headlines.
The frame format and the repair rules below are shaped by that case.

## 2. Codec

| mode | rate | bytes per 40 ms frame | 2 s clip | use |
|------|------|----------------------|----------|-----|
| `C2-1200` | 1,200 bps | 6 | ~307 B | **default** |
| `C2-700C` | 700 bps | 4 | ~207 B | congested-channel option |

Codec2, 8 kHz mono, raw frames (no `.c2` container header on the wire). Chosen
with eyes open: TWELP and MELPe beat it on quality and LPCNet-class neural
codecs beat it badly, but it is the only member of {open source} ∩ {runs on an
MCU} ∩ {≤ 1.6 kbps}. Two properties matter here beyond availability:

- **No entropy coding, fixed bit allocation.** A flipped bit damages one
  parameter of one frame. On a link that runs PHY CRC off (D2) and measures ~8 %
  frame damage, graceful degradation is a feature the fancier codecs lack.
- **The bitstream does not cap playback quality.** A parametric bitstream can be
  resynthesized by any decoder. MCU endpoints run classic `c2dec`; a capable
  receiver (edge router dashboard, phone) MAY substitute a neural decoder for
  the same bytes (Kleijn et al., arXiv:1712.01120, proved this with WaveNet on
  Codec2 parameters). Upgrading receivers upgrades voices with zero wire change.

## 3. Identity

- `vid` — u16, low 16 bits of crc32 over the complete codec payload. Rendered
  base36 in text frames, raw LE in binary frames.
- `src` / `dst` — u16 node addresses, **the BMN derivation rule**
  (`strtol(id+1, 16)`: `"P10"` → 0x0010, `"TFF"` → 0x00FF). One address space
  across both bearers. `dst` 0xFFFF = broadcast.
- Note-level dedup key is `(src, vid)`. A note fully assembled on one bearer is
  complete; late copies anywhere are dropped.

## 4. Bearer A — LoRa

### 4.1 Control lines (text, existing plane, relayed today)

```
!VA \t <vid> \t <n> \t <codec> \t <dur_ds> \t <crc32>      announce, PUSH
!VN \t <vid> \t <bitmap>                                    repair request
```

- `!VA` announces a note the sender is about to stream: chunk count `n`, codec
  mode, duration in deciseconds, crc32 (base36) over the whole payload. Voice is
  a message, so it is pushed — unlike a book page, nobody asks first.
- `!VN` carries the **have**-bitmap (LSB = chunk 0), same semantics as `!BN`:
  the sender re-sends the clear bits. Sent to the note's `src`.
- Both ride the existing envelope and relays **unchanged** — control reaches
  nodes the binary chunks cannot yet reach (see 4.3 staging note).

### 4.2 Chunk frames (binary — the one non-text frame class)

```
offset  field    size  meaning
0       magic    1     0xC2 (cannot begin any text frame: 'R'=0x52 '!'=0x21 '['=0x5B)
1       ver     1     0x10 = v1
2       ttl     1     decremented by relays; 0 = do not forward
3       src     2     u16 LE
5       dst     2     u16 LE, 0xFFFF = broadcast
7       vid     2     u16 LE
9       seq     1     chunk index, 0-based
10      n       1     total chunks
11      len     1     payload bytes in this frame (≤ 200)
12      payload ≤200  raw Codec2 frames, 40 ms-aligned
12+len  crc16   2     CRC-16/CCITT over offsets 0 .. 12+len-1
```

Max frame 214 B (ToA ≈ 1.26 s at SF9). Chunks are 40 ms-aligned so a lost chunk
costs a bounded audio gap, never framing sync.

**Why a CRC here when D2 rejects app-layer checksums**: D2's rejection assumed
the text plane, where a damaged frame fails to *parse* and dies visibly. An
opaque binary payload has no grammar to fail — damaged Codec2 bytes decode into
confident garbage audio, and reassembly would mark the chunk "seen" and refuse
repair (the book plane's crc lesson: wrong bytes are not missing bytes). The
CRC16 is that missing grammar, not a duplicate of PHY CRC. When D2's v2.0
flag-day turns PHY CRC on, this field MAY be dropped by a major version bump of
this frame (`ver`).

Implementation note for endpoints: TX must use the `(uint8_t*, len)` radio API
(`const char*` truncates at the first NUL) and RX must branch on the first byte
*before* any string conversion.

### 4.3 Relay rule (relay v2.1, additive)

A relay that understands 0xC2:

1. **verify crc16 first** — re-flooding a damaged frame triples the cost of
   damage; the text plane gets this check implicitly from parsing, this plane
   gets it explicitly
2. dedup via the existing `(src, pktid)` ring with `pktid = vid << 8 | seq`
3. if `ttl > 0`: decrement, re-transmit with the normal relay jitter

Pre-v2.1 relays fail to parse 0xC2 bytes as an `R|` line and **drop the frame
harmlessly** (it will inflate their corrupt counters — known, acceptable).
Staging consequence: until relays upgrade, chunks reach direct listeners only,
while `!VA` still floods — a node that hears the announce but no chunks knows a
note exists out of its reach and MUST NOT `!VN` for it (it would request the
whole note from a sender it cannot hear; gate on having ≥ 1 chunk).

### 4.4 Repair discipline follows `dst`

The two existing planes already learned this lesson from opposite ends:

- **`dst` = unicast** (a note to one node): the book rule. Loss is provable the
  moment the last chunk arrives (`seq n-1` seen, gaps remain) → send `!VN` after
  ~1 ToA jitter. One reader, nobody to take turns with.
- **`dst` = 0xFFFF** (guidance clip to everyone): the news rule (PROTOCOL.md
  §8). Every listener missing chunks would otherwise fire `!VN` at once. Quiet
  gap ≥ 3 × ToA, then the node-id-hashed slot, then jitter; the sender coalesces
  bitmaps across the slot window (OR of clear bits) and re-floods each missing
  chunk **once**.

Two repair rounds, then give up and mark the note partial (playable prefix is
still playable — 40 ms alignment).

### 4.5 Yield

An active real alert (`!AL`, non-drill, not cleared) **pauses** chunk streams
exactly as it pauses `!GD`/`!BD`; the gap closes by repair. Notes are also not
*initiated* while such an alert is active — an evacuation instruction outranks
anybody's voice mail.

## 5. Bearer B — BMN (proposed BMN_PROTOCOL v1.1, minor bump)

Three vendor opcodes (CID 0x05F1), mirroring §4 with mesh-native mechanics:

| op | name | class | payload |
|----|------|-------|---------|
| `0x0E` | **VNA** announce | **unsegmented** (8 B — the reliable class) | `vid:u16le` `n:u8` `codec:u8` `crc32:u32le` |
| `0x0F` | **VCH** chunk | segmented, group 0xC000 | `vid:u16le` `seq:u8` `data ≤ 84 B` |
| `0x10` | **VNR** repair | **unsegmented**, unicast to src | `vid:u16le` `bitmap:u32le` (have-bits) |

- Group 0xC000 **is** the broadcast mode here — the mesh floods natively, so a
  guidance clip is VNA + `ceil(bytes/84)` VCH messages: a 307 B clip is **4
  segmented messages**, ~1–3 s in the anchor's measured 100 %-delivery downlink
  direction.
- Uplink rides the duty cycle: VCH toward the anchor is best-effort (bench:
  probabilistic), so the sender drains chunks across kick windows and answers
  VNR re-sends the same way. VNR itself repeats in 2–3 consecutive windows —
  the ACK lesson (BMN §8, delivery ⅓ single-shot).
- Chunk sizes differ per bearer (200 B vs 84 B) by design; **no chunk-level
  cross-bearer merge.** Dedup is at note level (§3).
- `dur` is dropped from VNA to fit the 8 B unsegmented budget; duration is
  derivable from `n`, codec and the last chunk's length.

## 6. Policy

- Notes ≤ **8 s** (`C2-1200`: ≤ 1,200 B ≤ 6 LoRa chunks / 15 BMN chunks).
- Rate limit: one note per src per 30 s. Voice yields to everything (§4.5).
- Default `ttl` 1 for person-to-person notes; guidance clips from the edge
  router MAY use mesh ttl (3) once relay v2.1 exists.
- The pager has no speaker: it ignores this plane entirely (unknown types drop).

## 7. Cost table (measured payloads, this week's link)

| clip | bytes | LoRa frames | LoRa airtime (ttl 1) | BMN downlink |
|------|-------|------------|---------------------|--------------|
| 2.0 s alert @700C | 207 | 2 | ~2.5 s | 3 VCH ≈ 1–3 s |
| 2.0 s alert @1200 | 307 | 2 | ~2.6 s | 4 VCH ≈ 1–3 s |
| 4.3 s news @1200 | 649 | 4 | ~5.1 s | 8 VCH |
| 8 s cap @1200 | 1,200 | 6 | ~7.9 s | 15 VCH |

Broadcast divides none of this by listeners: one 4-chunk guidance clip serves
every endpoint in range simultaneously (D3).

## 8. What is deliberately not here

- **Real-time streaming** — closed by arithmetic on both bearers (§1).
- **Encryption/auth** — D5: availability over authentication, revisit with the
  rest of the protocol, not per-plane.
- **Voice on the collection uplink as routine traffic** — BMN's job is CS/sensor
  uplink; notes are occasional by policy, not a channel.
- **A neural decoder on endpoints** — MCU synthesis is closed by measurement
  (`korean-sanotts-esp32s3/HARDWARE_MEASURED.md`, RTF 431). The receiver-side
  upgrade path lives where the compute is; see the pipeline brief
  (`korean-sanotts-esp32s3/PROMPT_NEURAL_C2_DECODER.md`).
