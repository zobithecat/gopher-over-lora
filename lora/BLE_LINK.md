# BLE link — phone ↔ LoRa node  (v1.7)

> **Status: current-state spec through v1.4 (what the firmware does today, 2026-10-12).
> v1.5 — the field-test and emergency verbs (`PING`, `TX`, `GRID`, `PWR`, `EM`, `SOS`)
> — is specified ahead of firmware, for PROTOCOL.md v1.26; v1.6 — addressed
> messages with receipts (`MSG <dst> …`, `t:"msg"` receipt fields) — for v1.27.**
> The mesh protocol is [`PROTOCOL.md`](PROTOCOL.md) and **this document changes none
> of it** — not one byte on the air. It specifies the *other* hop: how a phone app
> attaches to a mesh node over Bluetooth LE, what crosses that link in each
> direction, and what the app is and is not allowed to do with it.
>
> Reference implementations: the T-Deck gateway (`t-deck-os/src/main.cpp`, `gw_*`;
> design notes in `t-deck-os/docs/BLE_GATEWAY.md`), the vehicle pager dashboard
> (`pager-lora-seeeed/pager-vehicle/ble_dash.cpp`), the two single-file web clients
> (`t-deck-os/docs/console.html`, `pager-lora-seeeed/docs/index.html`) and the
> native app that implements both profiles (`v-mesh-coordinator`).

## 0. One sentence

**The node is the BLE peripheral and the mesh endpoint; the phone is the central
and a UI.** The phone speaks with the node's identity (`src`), is filtered by the
node's policy, and never puts a frame on the air itself. "Phone-per-identity"
(sub-addressing) is a later problem and not this document's.

Two nodes expose a BLE link today, and they chose **opposite designs** for the
same reason — what the node can afford to do:

| profile | node | what crosses the link | who parses the mesh |
|---|---|---|---|
| **A · Gateway** (§2) | T-Deck `TFF` | mesh lines **verbatim** — `R\|src\|pktid\|ttl\|payload`, one per notification | **the phone** — it is a full §5 endpoint on the receive side |
| **B · Dashboard** (§3) | vehicle pager `P01` | **JSON lines** the node already interpreted — status, node table, chat, alerts | **the node** — the phone renders |

A has no UI of its own worth protecting and a lot to debug, so it passes the mesh
through untouched and lets the phone see everything. B has no screen at all, deep
sleeps on a LiPo, and keeps a 16-message history for a phone that is usually not
there; it owns the state and ships a summary. An app that supports both maps them
onto one model (§4); the model is the same because the mesh is the same.

## 1. Discovery and identification

Both profiles advertise their **128-bit service UUID in the advertising PDU** and
the device name in the scan response (a 128-bit UUID plus flags leaves no room for
a name in 31 B). An app MUST select by service UUID and MAY fall back to the name
prefix; a scan filtered on both UUIDs finds every node that has a link.

| profile | service UUID | advertised name | interval |
|---|---|---|---|
| A · Gateway | `7e4c0001-0000-4c6f-5261-54446b4f5300` (tail is ASCII "LoRa TDkOS") | `T-Deck OS` | stack default |
| B · Dashboard | `6e400001-b5a3-f393-e0a9-e50e24dcca9e` (Nordic UART Service) | `PAGER-<id>` (e.g. `PAGER-P01`, `PAGER-P10`, `PAGER-P50`) — **every** Profile B node, whatever its class | 152.5 ms driving · 546.25 ms parked (vehicle); 152.5 ms (mask nodes) |

**Names (BLE v1.3).** The advertised local name is `PAGER-<routing id>` on every
Profile B node, and that is the name a client shows and stores. The GAP Device
Name characteristic (0x2A00) is whatever the firmware's `CONFIG_BT_DEVICE_NAME`
says (`ME25LS02 CS`, `MASK`, `XIAO54`…) and **iOS prefers it over the advertised
name once it has cached it** — a client that displays `CBPeripheral.name` shows
the wrong thing after the first connection. Clients MUST prefer the advertised
local name, and SHOULD pin the stored name to `PAGER-<hello.id>` once `hello`
arrives. Firmware MAY set the GAP name to the same string (`bt_set_name`), which
removes the trap for third-party scanners too.

**Classes.** `hello.kind` is the class (§3.2); the id ranges in PROTOCOL.md §3
are the fallback for firmware without it: `P01`–`P09` ⇒ `vehicle`, any other
`P` id ⇒ a mask node (`anchor` / `air`). A client MUST NOT draw the vehicle
(parked / driving / battery) cards for a mask node, and the only thing it needs
`anchor` vs `air` for is which optional cards exist (gas on `air`).

Both request **MTU 247**; iOS grants 185, so a payload of ≤ 182 B is the practical
unit and both nodes size their notifications to `MTU − 3`.

**Profile B is not always there to be found.** A parked vehicle node deep-sleeps
(PROTOCOL.md §5 vehicle plane) and advertises for only ~15 s per 180 s timer wake.
An app that cannot find it either waits for the next window or has another node
send an **addressed `PING`** (`PING\t<seq>\t<id>\tP01`, §10), which keeps it awake
for 30 min. A BLE connection itself is also a wake signal: once attached, the node
does not sleep until the phone has been gone for a minute.

## 2. Profile A — Gateway (T-Deck)

### 2.1 Characteristics

| characteristic | UUID tail | properties | content |
|---|---|---|---|
| RX line | `…0002` | notify | one received mesh line, **the envelope verbatim** (`R\|src\|pktid\|ttl\|payload`), truncated at 200 B — or a note meta line (§2.3) |
| TX line | `…0003` | write, **authenticated** | chat text from the phone; the node applies framing and policy (§2.4) |
| Status | `…0004` | read **authenticated**, notify | human-readable `key=value` string, every 2 s (§2.5) |
| Note blob | `…0005` | notify | an assembled voice note, in `[seq,total]`-headed pieces (§2.3) |
| Control | `…0006` | write, authenticated | node settings; today only the clock (§2.6) |

### 2.2 Receive path: the mesh, verbatim

Every line the node's `lora_rx_dispatch` accepts — after its own CRC/grammar check
and **after its own dedup** — is pushed to the phone **unmodified**, one line per
notification. Nothing is filtered: `HB`, `!RB`, `[SOF]`, chunks, `[EOF]`, `PONG`,
every L1 type the node does or does not understand.

This makes the phone a **PROTOCOL.md §5 receive endpoint**, and the obligations
follow:

- It MUST parse the envelope with the §4 rule (split the first four `|`, 5th field
  opaque, strip trailing CR/LF/NUL, reject `ttl > 3` and a bad `src`). The node
  has already done this once; the phone repeats it because the queue (below) is
  byte-oriented and the check is two lines.
- It MUST **dedup on `(src, pktid)`** itself (§7, ring ≥ 128). The node dedups
  before pushing, so duplicates are rare on this link — but a reconnect, a replayed
  queue or a second gateway makes them possible, and the cost of the ring is nil.
- It MUST reassemble L2 **per envelope `src`** with an idle timer (§5 v1.19:
  20–30 s), strip the `!!` escape inside an open frame, decode `[NL]`, dispatch
  `!`-lines out of band without touching frame state, and deliver an expired frame
  **marked partial** rather than dropping it. The web console does not do this (it
  shows chunks as they come); a chat UI must.
- Hop arithmetic is §10's: `hops = 3 − ttl` for types that originate at ttl 3;
  `HB`, `!RB`, `!RS` are ttl=1 by design and report *direct* or *unknown*, never 2.
- **The link carries no per-frame RSSI/SNR.** The node's last values ride in the
  Status string (§2.5) at 2 s cadence; an app that shows signal per node on this
  profile is showing the gateway's last reading, and should say so.

**Queue and loss.** The node keeps a 32-slot ring in PSRAM, fed from the radio
path and drained on the main loop at ≥ 20 ms per notification. The radio path
**never blocks on the phone**: no phone connected → nothing is queued; queue full →
the line is dropped. There is no replay on reconnect. A phone that was away missed
what it missed, which is the right trade for a node whose first job is the radio.

### 2.3 Voice notes

The node assembles, repairs and parity-recovers a voice note itself (VOICE.md
§4.4) and ships **only the finished result**, so the phone never re-implements
repair. On completion two things arrive:

1. On **RX line**, one meta line — recognisable because it does not start with
   `R|`:
   ```
   N <src> <vid:04X> c<codec> <bytes>B [parity ][partial ]<caption>
   ```
   e.g. `N P10 1A2B c1 300B parity 3층 대피로 안내`. `src` is the voice address
   rendered as a routing id, `codec` is the VOICE.md mode index, `parity` means
   the XOR chunk was used, `partial` means the playable prefix is shorter than the
   announced length.
2. On **Note blob**, `total` notifications of `[seq, total] + up to 160 B` of raw
   Codec2 frames, `seq` from 0. Concatenate in `seq` order; a missing piece is a
   BLE loss, not a radio one, and the current firmware does not re-send it.

Decoding on the phone (libcodec2) is the app's job and is **v2** of the app plan
(`BLE_GATEWAY.md` §5); every client today counts and stores the bytes.

### 2.4 Transmit path: chat text only

The phone writes **one chat line** (UTF-8, no terminator) to TX line. The node:

- **refuses** a line that is empty, starts with `!` (system line — one app bug
  must not put an `!AL` on the air), starts with `R|` (an envelope — the phone is
  not a relay) or starts with `[` (frame marker — the node frames, not the phone);
- hands anything else to the **same sender the on-device chat uses**: `[<id>] `
  prefix, UTF-8-safe split into ≤ 60 B chunks with the `!!` escape budgeted at
  59 B, `[SOF]`/`[EOF]`, ttl 3, LBT, §8 pacing, §8a self-deferral.

One write therefore produces one whole L2 message. The phone SHOULD pre-cut on a
character boundary to 60 B so that what it shows as sent is what went out; the
node cuts the same way if it does not. There is no completion notification on
this profile — the write response is the acknowledgement that the node *accepted*
the line, and the message's own chunks do **not** echo back on RX line (the node
does not push its own transmissions).

### 2.5 Status

A **human-readable, space-separated `key=value` string**, re-read on connect
(§2.7) and notified every 2 s:

```
rssi=<dBm> snr=<dB> home=<router id|-> txq=<n> ok=<n> bad=<n> noise=<n> mtu=<n>
```

`rssi`/`snr` are the node's last received frame; `home` is its §5 router-plane
home; `txq` its outbound queue depth; `ok`/`bad`/`noise` the §9 populations since
boot (valid frames, failed CRC/grammar, detections that were never a frame); `mtu`
the negotiated ATT MTU. It is human-readable **on purpose** — it doubles as the
console header — and an app MUST tolerate unknown keys and missing ones.

### 2.6 Control

A short text command. Today exactly one is defined:

| command | effect |
|---|---|
| `T<epoch_s>` | set the node's wall clock. Accepted when `epoch_s > 1 700 000 000` **and** the node has no clock yet **or** disagrees by more than 5 s. Each acceptance writes an `rtc … src=ble` row into the SD rxlog so a Range walk logged with `millis()` can be placed in time. |

Anything else is ignored and logged. The app SHOULD send `T` once per connection,
right after the Status read: in gateway mode the node has turned Wi-Fi off (no
NTP — §2.7) and GPS may never fix indoors, so **the phone in the pocket is the
node's clock**.

### 2.7 Trust boundary

The mesh is unauthenticated (DOCTRINE D5). The BLE link is **not**, because a
T-Deck that any phone can write to is an injection gateway into the mesh.

- **Bonding with a displayed passkey, forced on every connection.** The node shows
  a fresh 6-digit code (`regenPassKeyOnConnect`), the phone types it, the result is
  a bonded, MITM-resistant, 16-byte-key link. iOS uses random addresses, so a MAC
  allow-list is meaningless — **the bond is the identity.**
- **Status is `READ_AUTHEN`**, and that is what forces the bond: an app's first
  action after discovery MUST be a read of Status. A fresh phone gets the pairing
  prompt there; a cancelled prompt leaves the read failing and the writes refused,
  which is the intended failure.
- **Writes are authenticated**, notifications are not — a received mesh line is
  public on the air anyway.
- Gateway mode **turns Wi-Fi off** when the service starts: it returns ~40 KB of
  internal RAM the GATT server needs and removes the 2.4 GHz coexistence hit on
  the one link the phone uses. Consequence for the app: no NTP on the node (§2.6).
- Everything the mesh requires of a sender — 60 B lines, framing, pacing,
  deferral, the `!` rule — is **enforced on the node**. The phone is not trusted
  to get it right and the policy exists in exactly one place.

## 3. Profile B — Dashboard (vehicle pager)

### 3.1 Characteristics (Nordic UART Service)

| characteristic | UUID | properties | content |
|---|---|---|---|
| TX (device → phone) | `6e400003-…` | notify | **JSON object, one per line, `\n`-terminated**, fragmented to `MTU − 3` (≤ 180 B) with ≥ 6 ms between fragments |
| RX (phone → device) | `6e400002-…` | write, write-without-response (`WRITE_AUTHEN` when a passkey is configured) | **text command, one per line, `\n`-terminated**; may be split across several writes |

**Framing is the newline, on both directions.** A notification is a fragment,
not a message: the phone MUST accumulate bytes and split on `\n`, and MUST decode
UTF-8 **as a stream** so a Korean syllable cut by the fragment boundary survives.
Symmetrically the node accumulates writes until `\n` (600 B command buffer; a
longer line is discarded whole), so a phone sends a long `MSG` as ≤ 100 B pieces.

**Line atomicity.** The node's 8 KB notify FIFO accepts a line only if it fits
entirely; otherwise the **whole line is dropped** — half a JSON object is never
sent. The phone should treat a parse failure as corruption, log it, and continue.

### 3.2 Device → phone messages

Every object has `t`. Numbers are JSON numbers, `null` where the node has no value.
`age` (seconds) appears on **replayed** history (§3.4) and is `0` on live events;
a client MUST use `now − age` as the event time, never the receive time.

| `t` | when | fields |
|---|---|---|
| `hello` | on subscribe, after `ID` | `id` (routing id) · `name` (display id) · `fw` · `proto` (PROTOCOL.md version the firmware implements) · `freq` MHz · `sf` · `dbm` · `bcn_s` parked beacon period · `warn_c` overheat threshold · `sleep_s` sleep wake period (0 = sleep disabled) · **`kind`** (BLE v1.1) — which dashboard this node wants: `vehicle` (the pager; also the meaning when the key is absent), `air` (the XIAO nRF54L15 combo node) or `anchor` (an ME25LS02 Channel Sounding anchor / mask node, BLE v1.3); (v1.7) `fan` (a fan controller, PROTOCOL §3 `F`) or `relay` (a class-`R` relay with BLE, `R11` — no fan keys in `st`, and `BCN`/`PING`/`MSG` answer `err` because a relay originates nothing). A client that knows no other value falls back to `vehicle`. (v1.5) `slot` `fwd_n` (§6 grid, `null` = not a forwarder / unset) · `pwr_max` dBm the module can do · `sos` (bool — implements the SOS profile and the CAD rendezvous; `false` on a DX-LR02 node, whose modem has no CAD and may not be able to match the SOS PHY at all — PROTOCOL §2) · (v1.6) `amsg` (bool — implements `!MSG` / `!ACK`; a phone offers the addressed send only when true) |
| `st` | on subscribe, then every **5 s** | `parked` · `sensor` (`SHT3x`/`BME280`/`BMP3xx`/`none`) · `temp` · `hum` · `hpa` · `hot` · `vbat` mV · `bpct` % · `blow` battery-low · `up` s · `awake` s until sleep (`null` driving / disabled) · `nodes` · `link` (heard anything in 3 min) · `radio` (0 OK, else `radio.begin()` error) · `rssi` last rx · `rx` `dup` `bad` `tx` `lbt` counters · `bcn_n` · `bcn_in` s to next beacon (`null` = off) · (v1.5) `profile` (`normal` \| `sos`) · `profile_left_s` (`null` on normal) · `sos` (the active alarm letter this node is calling with, or `null`) · `pwr` dBm in use · (v1.6) `pend` addressed messages still waiting for a receipt |
| `nodes` | on subscribe, and whenever the table changes | `n` — the count of `node` objects that follow. **The phone replaces its table only after it has received all `n`**, so a partial update never shows as a shrunken list |
| `node` | ×`n` after `nodes` | `id` · `name` (from HB, `""` if none) · `last` (last frame type: `HB` `PING` `PONG` `TEXT` or an L1 type) · `it` (last **status** L1 type: `RB` `RS` `CAR` `FS` `CS`, or `""`) · `info` (that L1's args, verbatim, tab-separated, ≤ 64 B) · `rssi` `snr` (last **direct** frame; `null` if only ever relayed) · `prssi` (what *they* heard *us* at, from their HB) · `hops` (`0` direct, `1`, `2`, `-1` unknown) · `age` s since last frame · `frames` |
| `msg` | a chat message, live or replayed | `dir` (`rx`/`tx`) · `text` · for `rx`: `from` `rssi` `snr` `hops` `ttl` `partial` (§5 v1.19 idle-expired) · `age`. **(v1.6) Addressed messages** (PROTOCOL §5 v1.27 `!MSG`) carry `dst` and `mid` in both directions; a `tx` row also carries `tries` (sends so far, 1–3) and `state` (`sent` → `acked` \| `undelivered`), and the node re-emits the row — same `mid`, `dir:"tx"`, no `text` — every time `tries` or `state` changes, so the phone updates one bubble. An `rx` row with `mid` is one the node has acknowledged on the air; the node shows each `(from, mid)` once, so the phone never sees the retransmissions |
| `al` | a disaster alert `!AL` | `from` `rssi` `snr` `hops` `ttl` · `args` — the `!AL` line **after** `!AL\t`, verbatim; the phone parses the 8 fields (text last, §5) · `age` |
| `txdone` | the L2 queue drained | — (one per `MSG` the node accepted) |
| `bcn` | a `!CAR` beacon went out | `line` — the beacon verbatim · `n` cumulative count |
| `pong` | the node answered an addressed `PING` | `seq` · `n` cumulative count · (v1.5) `from` the pinger · `rssi` `snr` at which the PING was heard (the pair the node put into its PONG, PROTOCOL §10 v1.26). Also means it is now awake for 30 min |
| `rng` | (v1.5) one row of the node's own `PING` test, per seq, when the PONG arrives or the deadline passes | `seq` · `dst` · `ok` (bool) · `late` (bool) · `rssi` `snr` (the PONG at us; `null` on a miss) · `prssi` `psnr` (the PING at them, from the PONG's optional pair; `null` if the responder is pre-v1.26) · `hops` `ttl` · `rtt_ms` · `n` seqs sent so far · `okn` answered |
| `probe` | (v1.5) a `!TX` probe left (`dir:"tx"`) or arrived (`dir:"rx"`) | `dir` · `run` · `seq` · `ts` · `lat` `lon` · `pwr` · for `rx`: `from` `rssi` `snr` `hops` `ttl` `age`. Replayed on subscribe like `msg` (last 32), so a phone that lost BLE for a minute gets the rows back |
| `sos` | (v1.5) a `!SOS` call arrived | `from` · `alarm` · `lat` `lon` · `batt` · `text` · `rssi` `snr` `hops` `ttl` · `age`. Replayed on subscribe like `al`; one row per copy, the phone collapses on (`from`, `alarm`) |
| `profile` | (v1.5) the node's PHY profile changed or is about to | `profile` (`normal` \| `sos`) · `in_s` seconds until the switch (0 = done) · `hold_min` · `by` (`us` — this phone's `EM`; `<id>` — an `!EM` from that node; `scan` — the CAD rendezvous, PROTOCOL §2 v1.26) |
| `err` | a rejected command | `s` |
| `cfg` | (BLE v1.2) reply to `NODEID` / (v1.3) `CSCAL` / (v1.4) `RELAY`, `TTL` / (v1.5) `GRID`, `PWR` | `node_id` · `applied` (`now` \| `reboot`) — or `cs_cal_cm` · `samples` · `peer` — or `relay` (bool) — or `ttl` (1–3) — or `slot` `fwd_n` — or `pwr` (dBm actually set) |

Unknown `t` MUST be ignored — the registry grows the same way `!TYPE` does.

**Profile B is not one node (BLE v1.1).** The XIAO nRF54L15 combo node
(`BLE_6_lora_combo-seeeed`: LoRa + Channel Sounding + BLE Mesh + gas sensor) speaks
the same profile under the same `PAGER-<id>` name and adds, all as new keys /
new `t` / new verbs per §5: `hello.kind = "air"`, `hello.board` `gas` `co_warn`
`cs` `mesh`; `st.gas` `gst` `gmv` `gwarm` `gratio` `gco` `galarm` `cs` `cslink`
`cspeer` `csd` `mesh` `phone_mtu` `pos` (`{lat, lon, acc, age}` or `null`, BLE v1.2),
`time` (`{epoch, src, age}` or `null`, BLE v1.3), `cscal` (cm, BLE v1.3), `relay` (bool), `fwd`
(frames forwarded since boot), `ttl` (the cap, BLE v1.4) — and `hello.relay` / `hello.ttl`
carry the same two settings; a `hello` **without** `relay` is firmware that has no relay role;
`msg.cut` (body truncated to 640 B); `t:"cs"`
(`peer` `ifft` `ps` `rtt`, one finished ranging visit); `t:"mesh"` (`dir` `from`
`text`, a BLE-mesh chat line); commands `CAL` (re-zero the gas sensor) and
`MMSG <text>` (chat over BLE mesh, ≤ 87 B); `BCN` there means "send `!AIR` now".
The vehicle keys it cannot fill are `null` / `false`, never omitted. Its README is
the field-level reference; this document only fixes the discriminator so a
multi-node client picks the right dashboard without heuristics.

### 3.3 Phone → device commands

| command | effect |
|---|---|
| `GET` | re-send everything (§3.4). **Not needed after subscribing** — the subscribe already triggers it; a `GET` there replays history twice |
| `MSG <text>` | send `<text>` as one L2 message, ≤ 480 B after UTF-8-safe truncation, newlines flattened to spaces. The node prefixes `[<name>] ` and frames/chunks/paces exactly as the T-Deck does (§2.4). Echoed back at once as `msg dir=tx age=0`; `txdone` follows when it has left the radio |
| `MSG @<dst> <text>` | (v1.6) send `<text>` as **one addressed `!MSG`** to routing id `<dst>` (PROTOCOL §5 v1.27): the node picks the `mid`, sends up to three times and acknowledges the receipt. `<text>` ≤ 40 B after UTF-8-safe truncation — longer is `err` (`"amsg > 40 B"`), **not** silently split: the phone splits into several `MSG @` with its own numbering if it wants, and shows them as one. No `[<name>] ` prefix on the air (the envelope `src` names the sender; the phone resolves the display name from its node table). Echoed as `msg dir=tx mid=… tries=1 state=sent`, then re-emitted on every change; `txdone` is **not** sent for it — the receipt is the completion. `<dst>` must match `[A-Z][0-9A-F]{2}` and differ from the node's own id, else `err`; the `@` must be followed by exactly that pattern and a space, otherwise the whole text is ordinary chat. Refused with `err` on the SOS profile (§2 v1.26 traffic list) and on nodes with `hello.amsg` false |
| `MSG @cancel <mid>` | (v1.6) stop retransmitting that message; the row goes to `state:"undelivered"` at once unless a receipt already arrived. The `@` is what keeps it out of the chat namespace: a person typing `cancel 3` into a broadcast chat must get a broadcast chat. **Reserved forms**: a `MSG` whose text begins with `@` + a routing id + space, or `@cancel` + space, is the addressed family and is never sent as L2 chat; a client that must broadcast such a text prefixes it with a second `@`, which the node strips once (`@@P21 hi` → chat `@P21 hi`) |
| `ID <name>` | set the display id (NVS-persisted, ≤ 24 B, `[ ] \|` and control chars stripped). Answered with a fresh `hello` |
| `BCN` | send a `!CAR` beacon now (§8a one-off, 60 s cap) |
| `POS <lat> <lon> [acc_m] [1]` | (BLE v1.2) hand the node the phone's fix — the node is where the phone is — for its `!POS` beacon (PROTOCOL.md §5 v1.24). 5-decimal degrees, accuracy in metres; a trailing `1` asks for one `!POS` now (distress preset). The node answers nothing; `st.pos` shows what it holds |
| `TIME <epoch_s>` | (BLE v1.3) hand the node the phone's wall clock, Unix seconds — the same thing Profile A's `T<epoch>` does. The node keeps `epoch − uptime`, reports it in `st.time` and beacons it on the mesh as `!TM` (PROTOCOL.md §5 v1.25, `src = P`). Send once after `hello` and whenever the phone's clock jumps; the node answers nothing |
| `CSCAL <true_m>` · `CSCAL clear` | (BLE v1.3) Channel Sounding distance calibration. With the two nodes at a known distance and ≥ 2 finished visits in the last 120 s to the same peer, the **measuring** node stores `median(ifft − anchor offset) − true_m` in centimetres — the anchor offset being the PROTOCOL §5 v1.32 `!CAL` entry for that peer, 0 if none — and subtracts it from every ifft / phase-slope estimate from then on, after the anchor offset (rtt untouched). A value stored before the peer's `!CAL` entry existed has that anchor's bias baked in; re-run `CSCAL` after the first table arrives. Reply `t:"cfg"` with `cs_cal_cm` `samples` `peer`; `hello.cs_cal_cm` carries the stored value; `t:"cs"` gains `raw`. A reflector answers `err` — calibrate the initiator |
| `EVAC <id>` · `EVAC off` · `TAG on\|off` | (BLE v1.3, anchors) the anchor shell's evac target and tag mode — the anchor firmware's `SYS EVAC` command, which is **not yet a registered PROTOCOL.md §5 type**; register it there before relying on it over LoRa |
| `RELAY 1` · `RELAY 0` | (BLE v1.4) turn the PROTOCOL.md §6 **relay role** on or off on this node: with it on, every new frame that passes grammar / own-echo / dedup and has `ttl > 1` is re-sent with `src` and `pktid` kept and `ttl − 1`, after LBT and with no pre-forward hold (§8), ahead of the node's own PONG / L1 / HB and not subject to §8a deferral — except inside the node's own `[SOF]`…`[EOF]` (§5 v1.19), where a forward waits and is dropped after 5 s. Persisted, applied at once; default off. Reply `t:"cfg"` `{"relay":true,"applied":"now"}`. A relaying endpoint still sends no `!RS` and still does not answer a broadcast `PING` (§10) |
| `TTL <1-3>` | (BLE v1.4) cap on the ttl of frames **this node originates** (chat, its L1 beacons, PONG): `min(requested, cap)`. `HB` stays 1, a reply ttl chosen lower stays lower, and forwards are always `received − 1`. Persisted, applied at once; default 3. Reply `t:"cfg"` `{"ttl":2,"applied":"now"}`. **3 is the ceiling** — receivers discard `ttl > 3` as damage (§4) — and a client MUST offer only 1–3. A cap below 3 makes peers compute this node's direct frames as relayed (§10 `hops = 3 − ttl`); say so in the UI |
| `NODEID <id>` | (BLE v1.2) set the routing id, persisted (`[A-Z][0-9A-F]{2}`). Answered with `t:"cfg"` saying whether it applied now or needs a reboot. The one setting a factory node must be able to take from the phone — a fleet of personal nodes cannot be a fleet of per-board firmware builds |

| `PING <dst> [n] [cadence_s]` | (v1.5) run a §10 link check: `n` addressed `PING`s (default 10) to `<dst>` at `cadence_s` (default 10, **floored by the node at the two-hop round trip over the §6 forward grid for its `fwd_n`** — an addressed PING has one responder, so the PONG grid is not the bound, the relays are; the phone may ask for less and gets `err`). One `t:"rng"` row per seq, on the PONG or at the §10 deadline. `PING stop` aborts. Only one test at a time per node |
| `TX <run> <seq> [<lat> <lon>] [<pwr>]` | (v1.5) emit one **`!TX` field probe** (PROTOCOL §5 v1.26) as a single L1 frame at ttl 3. The node fills `ts` from its own clock (`TIME`) and `pwr` from what it is actually using when the phone omits them; `lat lon` are the phone's fix or omitted. Echoed as `t:"probe" dir:"tx"`. `run` `[A-Za-z0-9]{1,8}`, `seq` ≥ 1 — anything else is `err`. The node composes the line; this is a typed verb, not a raw one (see below) |
| `GRID <r> <R>` · `GRID - <R>` | (v1.5) the §6 forward grid: `r` = this node's forward slot (0…`R`−1; `-` = not a forwarder, the default), `R` = forwarders in the deployment, which every node needs for its stream pacing and `PING` cadence floor. Persisted. Reply `t:"cfg"` `{"slot":1,"fwd_n":2}`; `hello.slot` / `hello.fwd_n`. Two relays on one slot is the 2026-10-13 collision — the phone SHOULD refuse a slot it already sees on another connected node. A node holding a slot SHOULD also emit `!RS` (PROTOCOL §5 v1.17, opt-in) even if it is an endpoint: §6's "count the `!RS` ids against `R`" check cannot see a forwarder that stays silent, and v1.4's "a relaying endpoint sends no `!RS`" is relaxed here for exactly that reason |
| `PWR <dBm>` | (v1.5) LoRa TX power for the **normal** profile, `0 … hello.pwr_max`, persisted. Reply `t:"cfg"` `{"pwr":14,"applied":"now"}`; `st.pwr`. The phone shows the 14 dBm KR920 line (§2 legal profile) and makes anything above it a deliberate choice. Ignored while on the SOS profile, which is always `pwr_max` |
| `EM sos <switch_in_s> <hold_min>` · `EM normal [<switch_in_s>]` | (v1.5) move the fleet: the node floods `!EM` three copies on its current profile (PROTOCOL §2 v1.26) and follows its own announce — switching after `switch_in_s` (≥ 30; the phone sends 30) and holding `hold_min` (5–30) on its monotonic clock. `t:"profile"` before and after. The phone MUST ask twice before `EM sos` (§4) and MUST show the time left while on it. A node with `hello.sos = false` answers `err` |
| `SOS <alarm> <text>` · `SOS off` | (v1.5) start / stop a distress call: the node repeats `!SOS\t<id>\t<alarm>\t<lat>\t<lon>\t<batt>\t<text>` every 60 s (PROTOCOL §5 v1.26) with the position it holds (`POS`) and its own battery, until `SOS off`. `text` ≤ 20 B after UTF-8-safe truncation. If the node is not on the SOS profile it first does the equivalent of `EM sos 30 10`. `st.sos` carries the letter. The phone's 🆘 preset becomes this, with the chat `구조 요청` kept for the normal profile |

The node, not the phone, decides what the text turns into on the air. There is no
command that emits an arbitrary line and there must not be one — `TX`, `SOS` and
`EM` are **typed**: the phone supplies fields, the node composes the `!TYPE` line,
and a field that does not fit the type's grammar is `err`, not a line on the air.

### 3.4 Replay on subscribe

Enabling notifications on TX is the handshake. The node then sends, in order:
`hello` · `st` · `nodes` + `node`×n · the **chat/alert history** — up to 16
`msg`/`al` objects kept in RAM while no phone was attached, each with its real
`age` · the last `bcn` if any. History does not survive a reboot or a deep sleep
(but a wake signal keeps it for the 30 min that follow).

A client that persists its own history MUST dedup replayed `msg`/`al` against what
it already holds (same `from`, same `text`, time within clock error) and MUST NOT
re-notify the user for them — they are old news arriving late.

### 3.5 Trust boundary

Open by default (`VEH_BLE_PASSKEY 0`): anyone near a parked car can connect and
chat under its name. With a passkey configured the node requires **bonded,
MITM-protected writes** (`WRITE_ENC | WRITE_AUTHEN`, display-only I/O), while
notifications stay open — the status and the received chat are plaintext on the
air regardless. Recommended once the first connection is confirmed.

## 4. App-side rules (both profiles)

- **(v1.6) A receipt is a fact, a bubble is a guess.** The phone shows an addressed
  message as *sent* until the node reports `acked` or `undelivered`, and never infers
  delivery from `txdone`, from time passed, or from the destination's later chatter.
  *Undelivered* is shown as plainly as *delivered* — the point of the receipt is the
  honest negative — with a one-tap resend that is a new `MSG @` (new `mid`).
- **(v1.5) Emergency controls are two-step and loud.** `EM sos` and `SOS` move every
  node in range to a 5 s-per-frame profile at the module's maximum power for up to
  30 min. The app asks for a second confirmation naming the hold time, shows the
  profile and the time left on every screen while it lasts, and never sends either
  from a timer, a preset tap without confirmation, or a background task.

An app that implements both profiles maps them onto one model:

| model field | Profile A source | Profile B source |
|---|---|---|
| node table | parsed from every valid envelope (HB → name/`prssi`; status L1 → `it`/`info`) | `nodes`/`node` objects, as given |
| chat | L2 reassembly on the phone | `msg` objects |
| alerts | `!AL` lines parsed on the phone | `al.args` parsed on the phone (same parser) |
| signal | Status string, gateway-wide | per node and per message |
| node status | Status string | `hello` + `st` |

And these rules, all **MUST**, because they are where the two web clients and the
first app each got something wrong once:

- **A node's liveness is "any frame", not "HB".** `HB` is 60 s (PROTOCOL.md §5)
  and ttl 1, so a node two hops away is heard only through its relayed traffic.
  "Silent for N minutes" is computed from the last frame of any class; the
  recommended N is **5** (five missed heartbeats). Replayed `node.age` and
  `msg.age` already older than N must file as *already silent* — no "lost" and no
  "came back" notification for a row that was stale when the phone learnt of it.
- **Silence while the BLE link is down says nothing about the nodes.** Suspend
  the liveness judgement while no gateway is connected; the link-lost event has
  already been reported. Resume when a link is back.
- **A relay that is missing from the table is a relay that works** (§1). Do not
  render an empty `RAA`/`RBB` row as a fault; `ttl < 3` on anything is the proof
  one is alive.
- **Drills stay quiet.** `!AL` with `mtype = T` is rendered distinctly and must not
  fire a time-sensitive / critical notification (§5 v1.9). An unknown `mtype` is
  treated as `A`.
- **The app never originates a `!` line, an `R|` line or a frame marker**, on
  either profile. Profile A refuses them; Profile B has no command that could
  carry them. An app that wants a new capability asks for a new node-side verb.
- **Background.** The point of a native app over a browser is that it keeps the
  link when the screen is off. iOS: `bluetooth-central` background mode plus
  CoreBluetooth state restoration — a pending connect to a remembered peripheral
  survives suspension and completes when the node comes back in range, and a
  notify on a subscribed characteristic wakes the app. Android: a foreground
  service of type `connectedDevice` for as long as any node is wanted. Both: a
  remembered node is reconnected without a chooser, forever, until the user says
  otherwise — the car comes back to the car park at 2 a.m. and the dashboard is
  attached by 2:01.

## 5. Versioning and change control

This document carries its own version (**BLE v1.0**) and changes **independently of
PROTOCOL.md** — a new JSON field or a new Control verb is not a mesh change and
must not bump the mesh version. The same compatibility discipline applies within
it: add fields at the end / as new keys, never reinterpret an existing one;
unknown keys, unknown `t`, unknown Control verbs are ignored.

| change | edit | then |
|---|---|---|
| Profile A characteristics, Status keys, Control verbs, TX policy | `t-deck-os/src/main.cpp` (`gw_*`) | reflash the T-Deck; update §2 here |
| Profile B JSON objects or commands | `pager-lora-seeeed/pager-vehicle/pager-vehicle.ino` (`send_*`, `handle_command`) | reflash the pager; update §3 here |
| what an app must do with either | this document §4 | the apps (`console.html`, `index.html`, `v-mesh-coordinator`) |

### Changelog

- **BLE v1.7 · 2026-11-03** — `hello.kind` values `fan` (`F00`, sent since its
  Profile B but never listed) and `relay` (`R11`, PROTOCOL v1.29). A client that
  knows neither still falls back to `vehicle`, which draws the wrong cards but
  breaks nothing.
- **BLE v1.6 · 2026-10-14** — Addressed messages for PROTOCOL v1.27: `MSG @<dst> <text>`
  (≤ 40 B, one `!MSG` frame, up to three sends by the node), `MSG @cancel <mid>`;
  `t:"msg"` gains `dst` `mid` `tries` `state` (`sent` → `acked` \| `undelivered`) and
  is re-emitted on every change so the phone keeps one bubble per `mid`; received
  `!MSG` rows carry `from` `mid` and are shown once. `st.pend`, `hello.amsg`. §4: a
  receipt is a fact, a bubble is a guess — delivery is never inferred. The native
  app already draws "도달 확인 / 도달 안 됨" for the BLE-mesh receipts and reuses it.
- **BLE v1.5 · 2026-10-14** — Field-test and emergency verbs for PROTOCOL v1.26,
  all typed (no raw-line verb, per §3.3): `PING <dst> [n] [cadence_s]` with per-seq
  `t:"rng"` rows carrying both directions' RSSI/SNR (the PONG's new optional pair);
  `TX <run> <seq> …` emitting the `!TX` probe as **one** L1 frame (the 2026-10-13 run
  had to send it as a three-frame chat body); `GRID <r> <R>` for the §6 forward slot
  and forwarder count; `PWR <dBm>`; `EM sos|normal` and `SOS <alarm> <text>` with
  `t:"profile"`, `t:"sos"`, `st.profile` / `st.sos` / `st.pwr`, `hello.slot` /
  `hello.fwd_n` / `hello.pwr_max` / `hello.sos`. `t:"pong"` gains `from` `rssi` `snr`.
  §4 gains the two-step rule for emergency controls. Specified ahead of firmware.
- **BLE v1.4 · 2026-10-12** — `RELAY 1|0` and `TTL 1..3` verbs with `hello.relay` /
  `hello.ttl`, `st.relay` / `st.fwd` / `st.ttl`, `t:"cfg"` replies. A phone-attached
  endpoint can be made a §6 relay in the field and its originated ttl capped, both
  persisted on the node and applied at once. Firmware: `BLE_6_lora_combo-seeeed` main
  (P50 verified on hardware), `BLE_6_lora_combo` #7. The firmware README's "LoRa 릴레이"
  section is the reference for the forwarding rules this summarises.
- **BLE v1.3 · 2026-10-08** — Names and classes stated: `PAGER-<id>` on every
  Profile B node, advertised name over GAP name (iOS caches the latter), class
  from `hello.kind` with the PROTOCOL §3 id ranges as the kind-less fallback.
  `TIME` (phone clock → node, for `!TM` v1.25), `CSCAL`
  distance calibration with `hello.cs_cal_cm` / `t:"cs".raw` / `t:"cfg"` fields,
  `kind = "anchor"` for the ME25LS02 anchors (which gain Profile B in
  `BLE_6_lora_combo`), `EVAC` / `TAG` verbs, `st.time`. All additive.
- **BLE v1.2 · 2026-10-07** — `POS` and `NODEID` verbs, `st.pos`, `t:"cfg"`, for the
  personal-node case: the phone is the node's position source (`!POS`, PROTOCOL.md
  v1.24) and the node's routing id is set from the phone instead of at build time.
  Combo node implements both; the vehicle pager does not yet (its id is a compile
  constant) and answers `err` as the profile requires.
- **BLE v1.1 · 2026-10-07** — `hello.kind` discriminator (`vehicle` | `air`, absent =
  `vehicle`), and the XIAO nRF54L15 combo node registered as a second Profile B
  speaker with its additive keys, events and verbs listed by name. Driven by the
  native client, which otherwise had to guess the node class from which vehicle
  keys were `null`. Minor: nothing on either existing node changes.
- **BLE v1.0 · 2026-10-06** — First written down. Profile A (T-Deck gateway: verbatim
  envelope passthrough, forced passkey bond, `READ_AUTHEN` Status as the bonding
  trigger, `T<epoch>` clock, note meta + blob) and Profile B (vehicle pager NUS JSON:
  `hello`/`st`/`nodes`/`node`/`msg`/`al`/`txdone`/`bcn`/`pong`/`err`, `GET`/`MSG`/`ID`/`BCN`,
  16-entry replay with `age`) as shipped by `t-deck-os` and `pager-lora-seeeed` on
  this date. §4 records the app-side rules the first native client needed: liveness
  from any frame, stale replays never notify, no judgement while the link is down.

## 6. Not in v1.0

- **Phone-side voice decode** (Profile A note blobs → libcodec2) and **phone PTT**
  (phone mic → Codec2 → Control → node transmits 0xC2) — `BLE_GATEWAY.md` §5 v2/v3.
- **Per-phone identity.** Both profiles speak as the node. A phone that should be
  its own mesh participant needs the sub-addressing the mesh does not have yet.
- **Machine-readable Status on Profile A.** `key=value` is deliberate for now; if a
  binary record arrives it will be a new characteristic, not a change to `…0004`.
- **Profile B on the T-Deck / Profile A on the pager.** Each node has one link
  shape; an app supports both. Converging them is a question for when a third node
  grows a BLE link.
