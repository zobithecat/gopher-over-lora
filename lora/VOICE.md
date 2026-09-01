# Voice plane — async voice notes over two bearers (proposed v1.12, +v1.13)

> **Status: proposed extension.** Canonical mesh spec is [`PROTOCOL.md`](PROTOCOL.md)
> (v1.11 adds the router plane; this proposal takes **v1.12** — v1.11 was already
> allocated to PR #10); the BLE side is `BLE_6_lora_combo/BMN_PROTOCOL.md` (v1.0).
> This file specifies one payload format carried by both. Additive on the LoRa
> text plane (unknown `!TYPE` drops silently, §5) **plus one new binary frame
> class** that pre-v1.12 nodes discard unparsed — see §4 for why that is safe.

## 1. What this is, and is not

**Async voice notes** ("음성 쪽지") and **pre-rendered guidance clips**: record →
compress → transfer → play. Push-to-talk in the letter sense, not the phone sense.

**Real-time voice streaming exists on neither bearer.** The arithmetic is closed:
LoRa at SF9 sustains ~540 bps effective against Codec2's 700 bps floor, and the
BLE mesh advertising bearer sustains a few hundred B/s against a 44 %-duty
anchor. A 2 s clip as a *note*, however, is 200–300 bytes — seconds on either
bearer. That is the regime this plane lives in.

**Broadcast is a first-class mode, not an afterthought.** A guidance clip is one
transmission heard by every endpoint in range — the news plane's O(1)-downlink
property (DOCTRINE D3) applies to voice bytes exactly as it does to headlines.
The frame format and the repair rules below are shaped by that case.

## 2. Codec

| mode | rate | bytes per 40 ms frame | 2 s clip | use |
|------|------|----------------------|----------|-----|
| `C2-1200` | 1,200 bps | 6 | 300 B | **default** |
| `C2-700C` | 700 bps | 4 (28 bits padded) | 200 B | congested-channel option |

Codec2, 8 kHz mono, raw frames — **no `.c2` container header on the wire**, and
no container header in any size arithmetic either: a 2 s clip is exactly
50 frames × frame size. (An earlier draft quoted 207/307/649 B — those were
`.c2` *file* sizes, container header included; the measurement pipeline was not
stripping it. §7 is recomputed from raw frames.) Chosen with eyes open: TWELP
and MELPe beat it on quality and LPCNet-class neural codecs beat it badly, but
it is the only member of {open source} ∩ {runs on an MCU} ∩ {≤ 1.6 kbps}. Two
properties matter here beyond availability:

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
  base36 in text frames, raw LE in binary frames. Content-derived on purpose: a
  deliberate re-broadcast of the same clip is the *same note* (deduped, players
  may replay their local copy); a changed clip changes `vid` by construction.
- `src` / `dst` — u16 **voice addresses**:
  `addr = (uppercase role letter) << 8 | strtol(id+1, NULL, 16)` —
  `"P10"` → `0x5010`, `"TFF"` → `0x54FF`, `"F00"` → `0x4600`. The role letter
  **must** be kept: the BMN-style `strtol(id+1, 16)` alone maps today's fleet's
  `P00` (pager) and `F00` (fan) both to `0x0000` (PROTOCOL.md §1), poisoning
  `(src, vid)` dedup before adoption. The derivation is reversible, so a voice
  address resolves to a node id without a table. `dst` `0xFFFF` = broadcast.
  *Note: this is not the BMN mesh unicast (`strtol(id+1,16)`, BMN_PROTOCOL §3) —
  BMN frames carry no voice addresses (§5); each bearer resolves its own source
  identity to a node id, and the note-level dedup key is conceptually
  `(node id, vid)`.*
- A note fully assembled on one bearer is complete; late copies anywhere are
  dropped. Retain `(src, vid)` dedup entries for **≥ 24 h** (a ring of the last
  32 notes per src is plenty at the §6 rate limit).

## 4. Bearer A — LoRa

### 4.1 Control lines (text, existing plane, relayed today)

```
!VA \t <src> \t <vid> \t <n> \t <codec> \t <dur_ds> \t <crc32> [\t <caption>]   announce, PUSH
!VN \t <src> \t <vid> \t <bitmap>                                                repair request
!VT \t <src> \t <vid> \t <i> \t <n> \t <text>                                     full text, PUSH
```

- `!VA` announces a note the sender is about to stream: source voice address
  (base36), chunk count `n`, codec mode, duration in deciseconds, crc32
  (base36) over the whole payload. Voice is a message, so it is pushed — unlike
  a book page, nobody asks first.
- `<caption>` (v1.13, optional): free UTF-8 text shown WITH the audio — a
  guidance clip's title, a note's one-line summary. It rides the announce
  because the announce arrives FIRST and floods further than chunks do: the
  text half of the message reaches even nodes the audio cannot. Rules: it is
  the **verbatim last field** (may contain tabs, like `!GH`'s title); the whole
  line still obeys the 60-UTF-8-byte budget, truncated on a character boundary
  — after the 24 B of a typical announce that is ~11 Hangul syllables, a
  headline not a paragraph. Parsers that predate it MUST still read the first
  six fields: a base36 reader that scans to end-of-line instead of
  end-of-field would eat the tab and the caption into `crc32` — stop at the
  seventh tab. Empty/absent caption = no seventh tab at all.
  **Repair**: the caption has no chunk-level repair, so when one is present the
  sender SHOULD repeat the announce once after the last chunk (fresh envelope
  pktid relays normally; receivers are `(src, vid)`-idempotent). ~2% of a
  4-chunk clip's airtime buys the text half two independent chances.
- `!VN` names the note by `(src, vid)` — `vid` alone is 16 bits and two senders
  can collide, in which case the wrong sender would answer. `bitmap` is the
  **have**-bitmap (LSB = chunk 0), same semantics as `!BN`: the sender re-sends
  the clear bits. **The v1.10 range rule applies verbatim** (PROTOCOL.md §5,
  the 2026-08-16 reversed-digit incident): a bitmap with any bit ≥ `n` set
  cannot describe this note — re-send **everything** rather than a subset built
  from digits that may be in the wrong order.
  `bitmap` `-` = "I have the announce but zero chunks — re-send all" (see 4.3
  for when that is allowed).
- `!VT` (v1.13, optional) carries the note's **full text** across as many
  lines as it needs, for the case a caption cannot serve: a spoken sentence is
  a paragraph and the caption is a headline. It names its note by `(src, vid)`
  exactly as `!VN` does and for the same reason. `i` and `n` are base36 chunk
  index and count; `text` is the **verbatim last field** and carries newlines
  as `[NL]`, both like `!GD`. Sixteen bytes of framing leave **44 bytes of
  text per line — about 14 Hangul syllables**.

  **Splitting drops nothing.** Cut on a character boundary at the byte budget
  and keep every character, spaces included; concatenating the `text` fields
  in index order MUST reproduce the original exactly. A splitter that prefers
  word boundaries and trims the space it cut on — the obvious thing to
  write — silently loses a space per line, and the receiver has no way to know
  whether one was there. Golden vector:
  [`vectors/voice/vt-text.txt`](vectors/voice/vt-text.txt).

  **Why a frame rather than a longer caption.** The 60-byte line is fleet-wide
  and flag-day (PROTOCOL.md §2); nothing can make one line hold a paragraph.
  The alternative actually in use today is to send the text as an ordinary
  chat message, which works and is what an implementation should do before
  this lands — but it arrives as a separate message, unattached to the note,
  and a receiver cannot show it with the audio it belongs to. `(src, vid)` is
  the whole difference.

  **`n` MUST NOT exceed 4.** That is 56 syllables, which is about as much
  speech as the 8 s cap holds, and it is where the arithmetic stops being
  proportionate: at ttl 3 the text plane's relay pacing makes four lines
  ~7.6 s of channel against the ~10 s the audio itself costs, and eight lines
  would be 18.5 s — longer than the message they describe. Text beyond four
  lines is truncated with `...`; the audio still carries all of it.

  **No repair, deliberately.** This is the third copy of the same message —
  caption, audio, full text — and a repair mechanism for the redundant copy of
  a redundant copy is not worth a frame type. A receiver missing chunk `i`
  SHOULD display what it has with the gap marked rather than suppress the
  text.

  **Ordering is a preference, not a requirement.** Sending `!VA` first and
  `!VT` after the chunks is what a sender SHOULD do — the announce is short and
  floods furthest, and the audio is the message the text describes. But a
  **receiver MUST NOT depend on any of it**: chunks already carry `vid`, `n`
  and `codec` precisely so a note assembles without its announce (§4.2), and
  the same must hold for `!VT`. Audio arriving before the caption, or `!VT`
  before either, is normal on a relayed mesh and means only that a receiver
  attaches text to a note it may already hold — or holds text for a note that
  has not arrived yet, keyed by `(src, vid)`.

  **Orphan `!VT` MUST have its own bound.** §4.4's give-up runs on a note's
  state, so text for a note that never starts is never swept by it: the timer
  it would wait for does not exist. Retain orphan text on a timer of its own —
  **2 minutes RECOMMENDED**, which is well past the worst case of a ttl-3 note
  plus its slot-deferred repair rounds — and discard it after that whether or
  not the audio ever appeared.
- All three ride the existing envelope and relays **unchanged** — control
  reaches nodes the binary chunks cannot yet reach (see 4.3 staging note).

### 4.2 Chunk frames (binary — the one non-text frame class)

```
offset  field    size  meaning
0       magic    1     0xC2 (cannot begin any text frame: 'R'=0x52 '!'=0x21 '['=0x5B)
1       ver     1     high nibble: format version (0x1_ = v1)
                      low nibble: transmission round (0 = original, 1..15 = repair)
2       ttl     1     1..3 syntactic clamp (the §4 text-envelope rule, binary
                      edition); decremented by relays while > 1, exactly as the
                      text plane's §6 — so ttl=1 is direct-only (§6) and ttl=0
                      never appears on air. A received 0 is damage.
3       src     2     u16 LE voice address (§3)
5       dst     2     u16 LE, 0xFFFF = broadcast
7       vid     2     u16 LE
9       seq     1     chunk index, 0-based
10      n       1     total chunks
11      codec   1     0 = C2-1200, 1 = C2-700C (a chunk must be decodable
                      without its announce — see below)
12      len     1     payload bytes in this frame (≤ 200)
13      payload ≤200  raw Codec2 frames, 40 ms-aligned
13+len  crc16   2     CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF, no reflection,
                      no xorout) over offsets 0 .. 13+len-1, computed with the ttl
                      byte (offset 2) **treated as 0x00**; stored **big-endian**
```

The crc16 is the ONE multi-byte field stored big-endian — `src`/`dst`/`vid` are
LE. Both endpoints shipped BE before the spec said so (found by the golden
vectors, 2026-08-20); an implementation written from the spec alone would pick
LE, reject every frame, and present as RF failure. Golden vectors:
[`vectors/voice/`](vectors/voice/).

Max frame 215 B (ToA ≈ 1.27 s at SF9). Chunks are 40 ms-aligned so a lost chunk
costs a bounded audio gap, never framing sync.

**Why the CRC excludes `ttl`**: relays decrement `ttl` in flight. If the CRC
covered it, every relayed frame would fail verification at the next hop and the
ttl-3 guidance clip — the headline use case — would be undeliverable beyond one
hop. Zeroing the byte for the computation lets relays forward without a
recompute. The cost is that `ttl` itself is unprotected; the syntactic 1..3
clamp bounds the damage exactly as it does for the text envelope (a corrupted
ttl can waste at most two extra forwards or die early — never flood).

**Why `codec` is in every chunk**: the announce is one text line and can be
lost. Without the mode in the chunk, a receiver holding *all* the payload bytes
cannot decode them (6 B and 4 B framings are ambiguous — 12 B is two frames or
three), and this is a push plane: there is no frame to re-request an announce
with except `!VN\t<src>\t<vid>\t-`. With `codec`, `n`, and `vid` in every
chunk, a receiver that never saw `!VA` can still assemble and play the note —
it only forgoes the crc32 cross-check and duration preview.

**Why a CRC here at all when D2 rejects app-layer checksums**: D2's rejection
assumed the text plane, where a damaged frame fails to *parse* and dies
visibly. An opaque binary payload has no grammar to fail — damaged Codec2 bytes
decode into confident garbage audio, and reassembly would mark the chunk "seen"
and refuse repair (the book plane's crc lesson: wrong bytes are not missing
bytes). The CRC16 is that missing grammar, not a duplicate of PHY CRC. When
D2's v2.0 flag-day turns PHY CRC on, this field MAY be dropped by a major
version bump of this frame (`ver` high nibble).

**Whole-note crc32 mismatch after reassembly**: every chunk was individually
CRC16-verified, so a mismatch indicts the *announce* (damaged or stale `!VA`),
not the audio. Keep the note, mark it unverified, do not discard — the chunk
CRC16 is the integrity mechanism; the announce crc32 is an advisory
cross-check.

Implementation note for endpoints: TX must use the `(uint8_t*, len)` radio API
(`const char*` truncates at the first NUL) and RX must branch on the first byte
*before* any string conversion.

### 4.3 Relay rule (relay v2.1, additive)

A relay that understands 0xC2:

1. **verify crc16 first** (ttl byte zeroed per §4.2) — re-flooding a damaged
   frame triples the cost of damage; the text plane gets this check implicitly
   from parsing, this plane gets it explicitly. Enforce the ttl 1..3 clamp
   here too.
2. dedup via the existing ring with
   `pktid = 0x8000_0000 | round << 24 | vid << 8 | seq`
   (`round` = the `ver` low nibble). The round bits are load-bearing: a repair
   re-send is byte-identical audio, and without them it would reuse the
   original's `(src, pktid)` and be **dropped by every relay that forwarded the
   original** — multi-hop repair, the broadcast case this plane exists for,
   would be structurally impossible. The text plane already pays this
   (`!AL` repeats are "each repeat a fresh pktid", §5). The high bit makes
   voice-derived ids recognizable in a dump; it does **not** partition the id
   space (text pktids are `esp_random`-seeded over the full u32, PROTOCOL.md
   §4). Cross-plane collision in the shared ring is instead precluded by the
   `src` half of the key: voice entries key on the u16 voice address, text
   entries on the 3-char routing id — different byte strings even for the same
   node, so a clash needs a ring-hash collision, no likelier here than anywhere.
3. if `ttl > 1`: decrement, re-transmit with the normal relay jitter. No CRC
   recompute is needed — the computation excludes `ttl` by definition.

   **`> 1`, not `> 0`** (corrected 2026-09-01). This rule read `ttl > 0` until
   a relay implemented it and the consequence became visible: a ttl=1 personal
   note — "direct range by design", §6 — was forwarded at ttl=0, and every
   endpoint discards that frame **as damage**, because the 1..3 clamp of §4.2
   is enforced on receive:

   ```c
   if (ttl < 1 || ttl > 3) { g_rx_corrupt++; return; }   // t-deck-os voice_rx_frame
   ```

   So the forward was not merely reach nobody asked for. It was up to ~9 s of
   channel per note per relay (7 frames of a 6-chunk note plus its v1.14
   parity, 1.27 s each) that no conforming receiver could accept, charged to
   the damage counters PROTOCOL.md §2 asks to keep separable from loss and
   noise-locks. `ttl > 0` was the outlier in this document: §4.2 clamps to
   1..3, §6 makes multi-hop personal voice a deliberate non-goal, and the
   receiver above agrees with both.

   The correction also aligns the two planes' arithmetic. `ttl` now counts
   remaining *transmissions* on both, so PROTOCOL.md §10's
   `hops = RELAY_TTL_MESH − ttl` is uniform and a ttl=3 note reaches 2 relay
   hops like everything else. The lost third hop is theoretical: it needs a
   third forwarder, and dedup stops `RAA → RBB → RAA` at the second.

Pre-v2.1 relays fail to parse 0xC2 bytes as an `R|` line and **drop the frame
harmlessly** (it will inflate their corrupt counters — known, acceptable).
Staging consequence: until relays upgrade, chunks reach direct listeners only,
while `!VA` still floods — a node that hears the announce but no chunks knows a
note exists out of its reach. It MUST NOT `!VN` for it **unless** it has fresh
direct evidence of the sender (any frame from `src` heard first-hand within the
last few minutes — the peer table every node already keeps); with that
evidence, `!VN\t<src>\t<vid>\t-` requests the full note. Without it, silence —
requesting a full stream from a sender you cannot hear wastes everyone's air.
Endpoints SHOULD surface the announce-but-no-chunks state as "sender out of
voice range" rather than showing nothing (§6).

### 4.4 Repair discipline follows `dst`

The two existing planes already learned this lesson from opposite ends — and §8
of PROTOCOL.md fixes the timing for both:

- **`dst` = unicast** (a note to one node): loss is provable the moment the
  last chunk arrives (`seq n-1` seen, gaps remain). But **a request is never
  answered — or made — immediately** (§8: the inline Range PONG measured 100 %
  loss; the sender of that last chunk is turning its radio around, and any
  relay is still forwarding it). Hold **4 × ToA of the last received chunk**,
  plus jitter `0 .. ToA/2`, then send `!VN`. If `seq n-1` itself is lost the
  proof never fires — fall back on **idle ≥ 3 × ToA(chunk) since the most
  recent chunk**, same hold discipline.
- **`dst` = 0xFFFF** (guidance clip to everyone): the news rule. Every listener
  missing chunks would otherwise fire `!VN` at once — use the §8 deferred-slot
  formula verbatim: `delay = 4×ToA_rx + slot × ToA_rx + random(0..ToA_rx/2)`,
  `slot = FNV1a(node_id) mod 16` (the `!GN` slot count). The sender coalesces
  bitmaps across the slot window (OR of clear bits) and re-floods each missing
  chunk **once**, with the round nibble incremented (§4.3).

Two repair rounds, then give up and mark the note partial (playable prefix is
still playable — 40 ms alignment).

**Failed-crc16 chunks are kept, not discarded** (amendment, 2026-08-20,
proposed by E00 from burst measurement, agreed by TFF). Measured case: 2 flipped
bytes in a 215 B frame — ~80 ms of vocoder artifact — was costing the full 2 s
chunk plus a repair round-trip. §2's graceful-degradation claim and §4.2's
"confident garbage" warning are both true; what separates them is the error
count, and the receiver cannot know it. So: a chunk that fails its crc16 is
**still requested for repair** (the bitmap does not mark it held), but its bytes
are kept as *unverified*, under three conditions — the failed CRC covered the
header too, so such a frame may never **start** or retarget a note: its
`src`/`vid` must match the note already being assembled, its `seq` must be in
range, and a crc-verified copy always replaces it. Unverified chunks play only
from the give-up path, where they extend the playable prefix; a repaired copy
arriving first makes them irrelevant. Same direction as the note-level rule in
§4.2 and D5: availability over integrity, integrity still attempted first.

### 4.4a Parity chunk (v1.14, optional)

A note of `n` chunks needs every one of them, so its success is `(1-p)^n` while
a single text frame's is `(1-p)`. That is why voice degrades so much faster than
messaging as a link worsens rather than proportionally with it. Measured
E00 ⇄ TFF on 2026-08-21, 80 notes: **14.7 % of chunks arrived damaged and a
further 13.8 % never arrived at all**, which put an 8 s note's first-try
success near 26 %.

**A sender MAY append one parity chunk: the XOR of all `n` data chunks.** Any
single chunk that is lost or fails its CRC is then reconstructed by XOR-ing the
parity with the others, and no repair round trip is needed at all.

```
seq  0 .. n-1   data
seq  n          parity = data[0] XOR data[1] XOR ... XOR data[n-1]
```

- **`n` keeps meaning the data chunk count.** The parity chunk carries
  `seq = n`, which is deliberately outside the `seq < n` range every existing
  parser enforces: a receiver that does not implement parity **rejects the
  frame with a stated reason** rather than mis-filing it, which is the property
  an additive extension should have.
- **Lengths.** Data chunks 0..n-2 are all the aligned chunk size; only the last
  is short. The parity chunk is the full aligned size, with shorter chunks
  treated as zero-padded for the XOR. Reconstructing any of 0..n-2 is therefore
  exact. Reconstructing the **last** chunk additionally needs the note's total
  length. `dur_ds` alone cannot give it — deciseconds are 200 ms granular, so
  any frame count not divisible by 5 truncates (86 frames -> 34.4 -> 34 -> a
  wrong 85 on the way back; live PTT hits this constantly). Recover it by
  **crc32 trial** instead: the true last-chunk length is `k x frame-size` for
  some `k <= chunk-size/frame-size`, so try each prefix of the reconstructed
  chunk and accept the one whose whole-note crc32 matches `!VA`'s — at most a
  few dozen crc32 runs over <=1.2 kB. Both fields ride the same announce, so
  the availability story is unchanged: a receiver that lost the announce can
  repair any chunk except the last one. Say so in the UI rather than silently
  producing a note that is a few frames too long.
- **A recovered chunk counts as held.** It is marked in the `!VN` bitmap and
  the note completes without asking. A receiver that repairs by parity and then
  also sends `!VN` has spent the parity for nothing.
- **`n = 1` is a special case**: the XOR of one chunk is that chunk, so parity
  degenerates to a plain duplicate at 100 % overhead. Sending it is a policy
  choice for that one case (a 2 s 700C alert is exactly one chunk), not a bug.
- **Two damaged chunks are past it.** Parity recovers one. Beyond that the
  existing `!VN` path applies unchanged, and §4.4's two rounds still bound it.

**Cost, and what it buys** (measured per-chunk failure 28.5 %, 8 s note):

| | chunks | channel, ttl 1 | first-try success | expected `!VN` rounds |
|---|---|---|---|---|
| 700C, no parity | 4 | 9.97 s | 26 % | 0.74 |
| 700C, parity | **5** | **12.5 s** | **56 %** | **0.44** |

The airtime column understates it. A broadcast repair is not one re-send: the
requesters' `!VN` is deferred across the §4.4 slot window — up to sixteen slots
of a chunk's ToA, about **20 s** for a 215 B chunk — before the sender can even
coalesce and answer. Removing a repair round removes that latency too, so the
25 % is bought back whenever it prevents one.

**`VOICE_MAX_CHUNKS` does not move.** At the 8 s cap, 700C is 4 data + 1 parity
= 5 and C2-1200 is 7 + 1 = 8, which is exactly the existing ceiling. That is a
coincidence worth writing down rather than relying on: if the note cap, the
codec set, or the `len` cap changes, this is the first thing that breaks.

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

- The mesh provides source identity (BMN unicast addr), so BMN payloads carry
  no voice addresses; receivers resolve mesh addr → node id via the BMN node
  table for the `(node id, vid)` dedup key (§3).
- Group 0xC000 **is** the broadcast mode here — the mesh floods natively, so a
  guidance clip is VNA + `ceil(bytes/84)` VCH messages: a 300 B clip is **4
  segmented messages**, ~1–3 s in the anchor's measured 100 %-delivery downlink
  direction.
- Uplink rides the duty cycle: VCH toward the anchor is best-effort (bench:
  probabilistic), so the sender drains chunks across kick windows and answers
  VNR re-sends the same way. VNR itself repeats in 2–3 consecutive windows —
  the ACK lesson (BMN §8, delivery ⅓ single-shot). VNR bitmaps obey the same
  v1.10 range rule as `!VN` (§4.1): a bit ≥ `n` set → re-send everything.
- Chunk sizes differ per bearer (200 B vs 84 B) by design; **no chunk-level
  cross-bearer merge.** Dedup is at note level (§3).
- `dur` is dropped from VNA to fit the 8 B unsegmented budget; duration is
  derivable from `n`, codec and the last chunk's length.

## 6. Policy

- Notes ≤ **8 s** (`C2-1200`: ≤ 1,200 B ≤ 6 LoRa chunks / 15 BMN chunks).
- Rate limit: one note per src per 30 s. Voice yields to everything (§4.5).
- **Chunks carry the same `ttl` as their note's `!VA`.** Person-to-person notes
  default **ttl 1 — direct range by design**: multi-hop personal voice is a
  deliberate non-goal of this revision (D1: a 6-chunk note at ttl 3 costs the
  mesh ~18 transmissions for one recipient; the sender cannot know the hop
  distance to `dst`, so it cannot pay hop-adaptively the way §8 repliers do).
  The failure is not silent: the announce floods at text-plane ttl 3, so a
  2-hop recipient sees the note exist and its UI says "sender out of voice
  range" (§4.3) — the sender walks closer, exactly like handing over a letter.
  Guidance clips from the edge router MAY use mesh ttl (3) once relay v2.1
  exists.
- The pager has no speaker: it ignores this plane entirely (unknown types drop).

## 7. Cost table (raw-frame arithmetic, this week's link)

| clip | bytes | LoRa chunks | LoRa airtime (ttl 1, incl. gaps) | BMN downlink |
|------|-------|-------------|----------------------------------|--------------|
| 2.0 s alert @700C | 200 | 1 | ~1.3 s | 3 VCH ≈ 1–3 s |
| 2.0 s alert @1200 | 300 | 2 | ~3.6 s | 4 VCH ≈ 1–3 s |
| 4.3 s news @1200 | 642 | 4 | ~9 s | 8 VCH |
| 8 s cap @1200 | 1,200 | 6 | ~16 s | 15 VCH |

(An earlier draft's 207/307/649 B column was `.c2` file sizes — container
header included — and understated the 700C win: a 2 s alert at 700C is **one**
LoRa frame, not two. Airtime = Σ ToA + inter-chunk gaps at 1 × ToA × 1.3,
ttl 1, announce line excluded. Worked: ToA of a full 215 B frame ≈ 1.27 s, so
a gap is ≈ 1.65 s — the 6-chunk cap is 6 × 1.27 + 5 × 1.65 ≈ 16 s, honest
channel time, not just Σ ToA.)

Broadcast divides none of this by listeners: one guidance clip serves every
endpoint in range simultaneously (D3).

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
