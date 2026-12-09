# Mesh Protocol — current-state spec

**Canonical, living spec for the LoRa mesh.** Update this file whenever the wire
format, PHY, timing, or message set changes. It describes *what the firmware does
today*, not history — for the original relay-layer design rationale see
[`RELAY_PROTOCOL.md`](RELAY_PROTOCOL.md).

Source of truth in code: **`src/lora_rf.h`** (PHY) and **`src/relay.h`** (envelope +
dedup) — both copied **byte-identical** into all three repos. Change PHY/envelope
only there, then reflash every node (and re-AT the DX-LR02 if SF/CR/freq change).

**Protocol version: v1.31** — _2026-12-09 (§5 **`!TM` from the host's NTP**: an
anchor wired to an edge-router Pi takes its clock from the Pi (`time <epoch> N`,
hourly, only while the Pi is NTP-synced) instead of waiting for a phone, and a
direct clock (`G`/`N`) beacons every 300 s instead of 600 s. Receive-only `!TM`
nodes are conforming. No wire change)._

**v1.30** — _2026-11-20 (§2 **Conducted TX power check**: nominal
is not radiated. The SX1262 nodes on RadioLib were clamped near +13 dBm by a 60 mA PA
current limit, and the DX-LR03's `AT+POWE` steps are not the vendor's table. A bench
method with an attenuator and an Airspy, a tool (`tools/txpower.py`), the measured
tables, and a MUST: `setCurrentLimit(140)` after every `begin()`. No wire change)._

**v1.29** — _2026-11-03 (§1/§3 **`R11`, a DX-LR02 pure relay**:
class `R` is the role, not the Heltec — an ESP32-C3 SuperMini + DX-LR02 on a solar
panel, fan code compiled out, grid slot 2 of 3 next to `F00`'s 1. No wire change)._

**v1.28** — _2026-10-29 (§2 **PHY CRC is per frame, not a flag
day** — the explicit header carries the CRC-present bit; the DX-LR02 has `AT+CRC`
after all, and `F00`, the last DX-LR02, now transmits with CRC. §6 **an endpoint
may relay** when configured — what `P51`/`P52` already did on 2026-10-13, written
down, with the DX-LR02 relay's two missing tools named)._

**v1.27** — _2026-10-14 (§5 **addressed messages** `!MSG` / `!ACK`:
one-frame unicast with an end-to-end receipt and up to three sends, on top of the
flood — the first thing in this protocol that can say "it reached that person";
§6 **directed forwarding**: a relay that has not heard the destination lately
waits out the grid and yields to one that has. No routing, no route discovery, no
change to the envelope)._

**v1.26** — _2026-10-14 (§2 **SOS profile**: a last-resort PHY —
SF12, the module's maximum power, long preamble — entered and left on a clock by an
`!EM` announce, found by CAD scan when the announce was missed; §6/§8 **relay forward
grid**: forwarders hold assigned slots and suppress a forward they have already
overheard; §5 `!TX` field probe and `!SOS`; §10 `PONG` carries the responder's
RSSI/SNR so one addressed ping measures both directions. Written after the
2026-10-13 대진대 run: 612 m over two hops at 30 % PDR, two relays colliding on every
forward, the first hop at −107 dBm)._

**v1.25** — _2026-10-08 (§5 time plane `!TM`: a node that knows
the wall-clock time says so, so nodes without a clock can stamp what they log and
what they beacon)._

**v1.24** — _2026-10-07 (§5 position plane `!POS`: an endpoint
reports where it is, from the phone attached to it or its own GPS, so a person
carrying a node can be located by the rest of the mesh)._

**v1.23** — _2026-09-23 (§5 vehicle plane `!CAR`: a car-mounted
node's parked status beacon; §10 an addressed `PING` is also the wake signal for
a node that deep-sleeps between beacons)._

**v1.22** — _2026-09-11 (§8 reply ttl honours link margin: a
request that arrived direct below −95 dBm is answered at ttl ≥ 2, so the reply
gets the relay cover the request had)._

**v1.21** — _2026-09-11 (§8/§10 Range: only infrastructure
answers a broadcast `PING`; PONG slots are assigned, not hashed, on a 3×ToA grid;
the PING cadence MUST cover the grid; a receiver scores per responder with a
per-seq deadline)._

**v1.19** — _2026-09-08 (§5 pull addressing is per plane and
reads `caps`, home selection unchanged; §5 an open `[SOF]`…`[EOF]` frame is
exclusive to its sender **and** expires on the receiver's idle timer)._

**v1.18** — _2026-09-07 (§5 fan plane: the shipped `OTA`/`HUNT`
verbs and the `!FO`/`!FH` frames were live but undocumented; `!FO` takes the §8
reply slot)._

**v1.17** — _2026-09-01 (§1 relay observability: a relay is
unlistable by design, and `!RS` is the optional opt-out)._

**v1.16** — _2026-08-24 (§4 line terminator: receivers
strip trailing CR/LF/NUL and never depend on them — UART receivers frame
on the idle gap)._

**v1.15** — _2026-08-21 (beacon deferral §8a: streams
reserve the channel, beacons yield — fleet-flashed 2026-08-24)._

**v1.14** — _2026-08-21 (voice XOR parity chunk: a lost chunk costs no
round trip — `VOICE.md`)._

**v1.13** — _2026-08-20 (`!VA` caption + `!VT` full-text frames; crc16
CCITT-FALSE, ttl-zeroed, BE — pinned by golden vectors)._

**v1.12** — _2026-08-19 (voice plane: `!VA`/`!VN` control + 0xC2 binary
chunk class, dual bearer — `VOICE.md`)._

**v1.11** — _2026-08-19 (router plane `!RB`: multi-router cells,
RSSI-based selection and handover, addressed pulls)._

**v1.10** — _2026-08-15 (book plane `!B*`: long documents move a
page at a time, pulled by the reader)._

Design decisions above this spec live in [`DOCTRINE.md`](DOCTRINE.md) (D1–D5); the
disposition of every audit finding is in [`06-v1.8-plan.md`](06-v1.8-plan.md).

**Companion specs**, each versioned on its own: [`VOICE.md`](VOICE.md) (voice plane
payloads carried by both bearers) and [`BLE_LINK.md`](BLE_LINK.md) (how a phone app
attaches to a node over BLE — the T-Deck gateway and the vehicle-pager dashboard
profiles). Neither changes a byte of what this document puts on the air.

Versioning: **major** = incompatible on-air change (envelope or PHY flag-day —
every node must be reflashed together); **minor** = backward-compatible addition
(old nodes keep working, possibly ignoring new traffic). Each changelog entry
(§12) carries its version. Bump the version in the same commit as the change.

---

## 1. Nodes

A P2P multi-hop mesh. Every node runs the same envelope + PHY, so any node hears
any other in range; relays extend range by re-flooding.

| id  | device        | radio                    | role                     |
|-----|---------------|--------------------------|--------------------------|
| `TFF` | T-Deck        | ESP32-S3 + RadioLib SX1262 | endpoint (UI, GPS, Range)|
| `P00` | pager         | ESP32-C3 + **DX-LR02** UART modem | endpoint (BLE keyboard)  |
| `RAA` | Heltec WSV3 #1| ESP32-S3 + RadioLib SX1262 | pure relay               |
| `RBB` | Heltec WSV3 #2| ESP32-S3 + RadioLib SX1262 | pure relay               |
| `R11` | solar relay   | ESP32-C3 SuperMini + DX-LR02 (transparent UART) | pure relay (§6, grid slot 2 of 3, `!RS`; lora-fan-control `NODE_UNIT=1`) |
| `P10` | RPi + ME25LS02 anchor | ME25LS02 (own firmware, USB serial) | **edge router** — gopher news + `!SYS` fleet commands (`edged.py`) |
| `F00` | fan controller | ESP32-C3 SuperMini + DX-LR02 (transparent UART) | endpoint (12V 4-pin PWM fan, `!FAN`/`!FS`/`!FO`/`!FH`) **+ relay** (§6, grid slot 1 of 3, `!RS`) |

Further ME25LS02 **CS anchors** share the PHY and broadcast `!CS` distance
reports; they are not enumerated here.

Per-hardware MACs live in `heltec-relay/node_id_map.csv` (gitignored). The DX-LR02
is a **transparent** modem (LoRa PHY over UART, AT-configured) and the ME25LS02
runs its own firmware, driven over USB serial by `edged.py`; the T-Deck and the two
Heltecs drive the SX1262 directly via RadioLib. They interoperate because the PHY
matches.

**Relays originate nothing.** `RAA`/`RBB`/`R11` only re-flood other nodes' packets
(`src`/`pktid` preserved) and never transmit under their own id — with exactly two
exceptions, both opt-in observability: the `!RS` status beacon (v1.17) and a `PONG`
to a Range `PING` (v1.21, §10). A node that builds a neighbour table from ordinary
traffic never sees them — the T-Deck's Discovery app therefore lists endpoints only.
This is a rule about the **relay class** (`R`, §3). An *endpoint* that also relays
(§6, v1.28 — `F00`, and mask nodes with `RELAY` on) still originates under its own
id as the endpoint it is, so it stays listable; what it forwards is exactly as
unattributable as anything a pure relay forwards.

**Which means no monitoring tool can list a relay either, and an empty relay row
is not a fault.** This has cost time twice now, so it belongs in the spec rather
than in whoever remembers it: the edge router's dashboard builds its node table
from received origin ids, a relay never puts one on air, and the resulting blank
reads as "the relay is down" when it means "the relay is working exactly as
specified". A relay is not a node you can address; it is a property of the
channel between two nodes that can.

What an observer *can* establish, and what it cannot:

| question | answerable today? | how |
|----------|-------------------|-----|
| is *some* relay alive? | **yes** | a received frame with `ttl < RELAY_TTL_MESH` was forwarded by one (§10) |
| how many hops did this frame take? | **yes**, on the text plane | `hops = RELAY_TTL_MESH − ttl`, with §10's caveat: only meaningful for types originated at `RELAY_TTL_MESH`, so a `ttl=1` type (`HB`, `!RB`) must report *unknown*, never 2 |
| *which* relay forwarded it? | **no** | the envelope carries the origin's `src`, never the forwarder's — that is what makes end-to-end dedup work across any number of hops (§4) |
| is a *specific* relay alive? | **no** | nothing on air is attributable to a relay. Needs `!RS` (§5) |

The hop inference works on the voice plane too, and **as of v1.17 the
arithmetic is the same on both**. VOICE.md §4.3 used to forward while `ttl > 0`
where §6 forwards while `ttl > 1`, which made `ttl` mean *remaining forwards* on
one plane and *remaining transmissions* on the other — the same `ttl=3` was two
relay hops here and three there, and §10's formula was off by one for every
relayed voice chunk.

It was corrected rather than documented, because the divergence was not only an
observability problem: a ttl=1 personal note, which §6 calls direct-range by
design, was forwarded at ttl=0 and then discarded **as damage** by every
endpoint enforcing §4.2's 1..3 clamp on receive. See VOICE.md §4.3 for the
measurement. `ttl` now counts remaining transmissions on both planes.

---

## 2. PHY parameters  (`src/lora_rf.h` — single source of truth)

| param       | value                | notes |
|-------------|----------------------|-------|
| frequency   | **922.0 MHz**        | DX-LR02 `AT+CHANNEL 90`; KR920 band |
| spreading   | **SF9**              | tuned from SF12 (2026-06-30, ~7× less airtime) |
| bandwidth   | **125 kHz**          | |
| coding rate | **4/6**              | RadioLib denom `6` (`RF_CR_DENOM`); DX-LR02/ToA index `2` (`RF_CR_INDEX`) |
| sync word   | **0x12**             | LoRa "private" (RadioLib maps → 0x1424 on SX126x) |
| preamble    | **8 symbols**        | |
| CRC         | **ON** (transmit)    | per frame, **not a flag day** (below). DX-LR02: `AT+CRC1` + restart. Not yet on every node — see §9 |
| TX power    | **+22 dBm**          | max; a node may lower it. **Measured, not nominal** — RadioLib SX1262 nodes MUST raise the PA current limit or they stop near +13 dBm (§2 Conducted TX power check) |
| TCXO        | board-specific       | T-Deck 1.6 V; Heltec its own — **not** in lora_rf.h, passed per board |

DX-LR02 `LEVEL = 12 − SF` (`L0=SF12 … L5=SF7`), so **SF9 = LEVEL 3**. The pager
auto-sets it via `AT+LEVEL` on boot (NVS-guarded). ToA ≈ **200 ms** for a ~20 B
packet at SF9 (preamble-dominated).

### Changing a PHY parameter (flag day procedure)

**One row is not like the others.** In explicit-header mode — which this fleet
uses — the LoRa header carries the payload's coding rate, and the header itself
is always coded at 4/8. A receiver therefore reads the CR out of each frame and
decodes accordingly, so **coding rate is not a flag day**: one node may raise it
alone, mixed traffic works, and the row is in the table to keep the fleet's
airtime arithmetic aligned rather than because a mismatch causes deafness.

**Neither is CRC, for the same reason** (v1.28). The explicit header also carries
the **CRC-present** bit, so a receiver checks a payload CRC when the frame says it
has one and skips the check when it says it has none — whatever the receiver's own
setting, which only governs what it *transmits*. Enabling CRC is therefore one node
at a time: each node that switches protects its own frames from then on, and nobody
goes deaf. The T-Deck and pagers switched on 2026-09-14 (t-deck-os `c025ab7`);
measured with the configurations crossed in both directions: the XIAO mask node
`P50` transmits without CRC and the ME25LS02 `P10` with it (§9), and each has decoded
the other's frames since 2026-10-06 (`P50`'s `!AIR`/`!TM`/`!POS` in the edge router's
log; `P10`'s `PONG` logged at the XIAO `P51` on 2026-10-14). The 2026-10-28 `F00`
(DX-LR02, `AT+CRC1`) ↔ `P10` test was meant as the crossed case but is not one —
`P10` turned out to have been transmitting with CRC all along — so it shows the
DX-LR02 exchanging CRC frames, not the cross. Treating CRC as a flag day (≤ v1.27) is
what made the whole fleet wait on the DX-LR02.

Every other row *is* fleet-wide and simultaneous, and the rest of this section
is about those.

A node whose
PHY disagrees does not degrade — it goes silent, and it does so *without any
diagnostic on either side*: no corrupt frames, no failed CRCs, nothing in a log
except an absence. That is the most expensive failure this protocol has,
because the symptom is indistinguishable from a dead radio, a bad antenna, a
crashed task, or a node someone forgot to power on.

So a PHY change is never made to find out whether it helps. It is measured
first, and the measurement has to survive the confounds:

1. **State the prediction before the run, in terms that can fail.** A coding
   rate change, for instance, moves two things in opposite directions: more
   parity corrects more errors, and the longer frame is exposed for longer. Say
   which you expect to win and by how much, or the result cannot disappoint
   you.
2. **Interleave, do not compare across sessions.** Interference on this band is
   not stationary — two E00↔TFF bursts of the same 215 B frame measured 13.3 %
   and 0.0 % damage six hours apart, and the difference was 6–10 dB of RSSI,
   not anything either side changed. Run A-B-A-B in one sitting.
3. **Separate the populations first.** Damage (a frame arrived and failed its
   check), loss (nothing arrived), and noise-locks (something arrived that was
   never a frame — LoRa's explicit header has only a 4-bit check, so roughly one
   false detection in sixteen gets past it, and since its CRC-present bit is as
   random as the rest, about half of those are delivered as a random payload with
   no CRC to fail, on a CRC-enabled fleet too). Summing them measures the band,
   not the change.
4. **Agree a revert time before starting**, and revert on the clock rather than
   on judgement. Both ends switching back independently is the same flag day
   again, in the direction where nobody is watching.

Sensitivity is not among the things a coding rate buys. CR corrects errors
inside a frame that was already demodulated; the RSSI at which a link works is
set by the noise floor and the spreading factor alone. At BW 125 kHz the floor
is about −117 dBm, so SF9's −12.5 dB demodulation limit puts sensitivity near
−129.5 dBm, and a link at −110 dBm already has ~19 dB of margin. Damage
measured at −56 dBm — 73 dB above that limit — is not noise-limited and no
coding rate will fix it.

### Regulatory profiles (v1.8)

The table above is the **experiment** profile. Deployment uses the **legal** one.

| profile | use | channel | EIRP (incl. antenna gain) | LBT |
|---------|-----|---------|---------------------------|-----|
| **legal** — default for anything deployed | field trials, outdoors, unattended | 922.1 MHz (standard KR920 plan; confirm the DX-LR02 channel map first) | **≤ 14 dBm** | **every TX**, non-persistent CAD |
| experiment | short indoor bench work | 922.0 MHz | current `RF_TX_DBM` | every TX, CAD recommended |

`+22 dBm` exceeds the KR920 end-device limit, and CAD currently guards relay
forwards only — originating TX calls `transmit()` directly. Both are corrected by
the legal profile. **Regulation outranks doctrine**: no outdoor, high-power or
continuous operation on the experiment profile.

### Conducted TX power check  (v1.30)

**The power a node is set to is not the power it radiates until someone has measured
it.** Two measurements on 2026-11-20 found both radio families wrong:

- **Every RadioLib SX1262 node was clamped near +13 dBm.** `SX126x::begin()` (RadioLib
  6.6 and 7.7) sets the PA over-current limit to **60 mA**, and no firmware raised it.
  At 60 mA the PA cannot deliver more than about +13 dBm, so `RF_TX_DBM = 22` — and
  every setting from 14 up — came out at the same level. Every range figure, link margin
  and "+22 dBm" in this document taken with a T-Deck, Heltec or Wio-SX1262 before this
  date was really ≈ +13 dBm, and so was the SOS profile's "module maximum".
- **The DX-LR03's `AT+POWE` steps are not the vendor table.** The PA is saturated from
  step 7, so 9 → 18 is +1.3 dB, not +3.9 dB; steps 0–3 go *down*, and 3 is the lowest;
  step 16 is 2.5 dB below its neighbours.

So: every node class is measured once, and again after any change to its radio
init, module, PA, antenna port or supply.

**Rig.** Antenna port → SMA attenuator **≥ 40 dB** (50 dB used, rated for the node's
full power) → Airspy Mini. With 50 dB a +28 dBm module puts −22 dBm into the SDR.
**Never key a node with nothing on its antenna port**, and fit the attenuator before
power-up. The SDR gain is **manual and fixed** for a whole comparison (LNA 0, mixer 0,
VGA 12 here); AGC would erase the differences being measured.

**What is measured.** One frame of ≥ 0.75 s at 922.0 MHz (a 100–118 B payload at SF9).
The burst is found on a 1 ms power envelope, 20 ms are trimmed off each end (PA ramp),
and the result is the power within **±100 kHz** of the strongest 125 kHz window with
the noise floor subtracted — so a spur or the SDR's DC spike does not count. Mean of
**3 captures**. The unit is **dBFS**: relative. Two settings of one radio compare
directly; an absolute dBm needs a reference.

**Relative → absolute.** Measure a reference radio through the same chain at the same
gains, at settings where it is linear. An SX1262 with the limit at 140 mA follows its
own setting 1:1 from 0 to 17 dBm (measured), so `offset = setting − dBFS` there, and
`dBm = dBFS + offset` for anything else through that chain. The reference's board loss
from chip to connector (typically 1–2 dB) cannot be separated with this rig, so
absolute figures are **upper bounds** by that amount.

**Tool: `lora/tools/txpower.py`** (needs `airspy_rx`, numpy, pyserial):

| mode | for | drives the node by |
|------|-----|--------------------|
| `sx --dbm 22,17,14,10,5 [--ilim 140]` | an SX1262 node | the bench hooks below |
| `dx --steps 0-18 [--bridge]` | a DX-LR0x UART modem | `AT+POWE<n>` and a 118 B packet; `--bridge` goes through a node firmware's raw bridge (console `a`, `0x1D` to leave). Restores the step it found |
| `listen` | anything else | nothing — key the node by hand |

`--ref <offset>` prints dBm beside dBFS. Each line reports the spread of the captures,
the burst length, the frequency offset, the floor and the sample peak (**`CLIPPING`**
above 0.7: lower the VGA and redo the whole series).

**Bench hooks (serial, SX1262 firmware).** A firmware that wants `sx` mode exposes
three console commands. They act until reboot and are never stored:

| command | does | answers |
|---------|------|---------|
| `p<dBm>` | `standby()` then `setOutputPower(dBm)` (standby: the SX1262 ignores PA settings outside it) | `[cal] … -> <RadioLib status>` |
| `i<mA>` | `standby()` then `setCurrentLimit(mA)` | `[cal] … -> <status>` |
| `k` | queue one frame with a 100 B payload at the current settings | `[cal] test frame queued …` |

**Procedure.**

1. Attenuator on, then power. Note the board, module, antenna port and supply
   (USB, LiPo, boost) — a saturated PA's output follows its supply.
2. Pick the SDR gain once: the top setting must not clip, the bottom must stand
   ≥ 15 dB above the floor.
3. Sweep every setting the node will use, 3 captures each. A spread above 0.3 dB
   means something moved (a second frame in the window, the PA warming up — the
   first burst after a long idle reads up to 0.4 dB high): re-run that setting.
4. Measure the reference through the same chain and gains; derive `--ref`.
5. Write the table into this section with the date.

**Pass for an SX1262 node:** setting 22 reads **≈ 8 dB above setting 14** (±1 dB).
A difference near 0 is the current-limit clamp.

**Rules, all MUST:**

- **A RadioLib SX126x node calls `setCurrentLimit(140)` after every `begin()`** —
  boot, re-init, profile switch, return from deep sleep — because each `begin()`
  puts it back to 60 mA. 140 mA is the SX1262's own reset default (register
  `0x08E7` = `0x38`) and what the +22 dBm PA configuration needs. A node on another
  driver reads `0x08E7` once after its TX config and records the value.
- **The legal profile's setting is chosen from the measured table**, not from the
  nominal one: EIRP = measured conducted dBm + antenna gain ≤ 14 dBm.
- **A range or link-margin figure records the measured output it was taken at.**

**Measured — 2026-11-20** (50 dB + Airspy Mini, LNA 0 / mixer 0 / VGA 12, 922.0 MHz;
dBm on the scale of the T-Deck's own setting, offset +51.3 dB, i.e. upper bounds):

| T-Deck SX1262 setting | 60 mA (before) | 140 mA |
|---|---|---|
| 5 dBm | 5.0 | 4.9 |
| 10 dBm | 10.1 | 10.2 |
| 12 dBm | 12.1 | — |
| 14 dBm | 12.8 | 13.7 |
| 17 dBm | 12.8 | 16.8 |
| 20 dBm | — | 20.2 |
| 22 dBm | 13.1 | 21.7 |

| DX-LR03-900T30D `AT+POWE` | dBm | vendor | | `AT+POWE` | dBm | vendor |
|---|---|---|---|---|---|---|
| 0 | 14.5 | — | | 10 | 27.2 | 24.29 |
| 1 | 13.9 | — | | 11 | 27.4 | 24.82 |
| 2 | 12.8 | — | | 12 | 27.6 | 25.16 |
| **3** | **11.7** (lowest) | — | | 13 | 27.7 | 25.37 |
| 4 | 20.0 | — | | 14 | 27.8 | 25.59 |
| 5 | 21.3 | — | | 15 | 27.9 | 25.81 |
| 6 | 23.4 | — | | **16** | **25.4** (anomaly) | 25.76 |
| 7 | 26.2 | — | | 17 | 28.2 | 26.07 |
| 8 | 26.6 | — | | **18** | **28.3** (max) | 26.82 |
| 9 | 27.0 | 22.95 | | | | |

One DX-LR03 unit, firmware V2.3.3, USB 5 V. Steps differ by ≤ 0.1 dB between
captures. The legal profile on a DX-LR03 is **step 3** (≤ 11.7 dBm conducted,
so ≤ 13.7 dBm EIRP with a 2 dBi antenna); avoid step 16.

| DX-LR02 `AT+POWE` | dBm | | `AT+POWE` | dBm | | `AT+POWE` | dBm |
|---|---|---|---|---|---|---|---|
| 0 | −2.1 | | 8 | 5.8 | | 16 | 13.6 |
| 1 | −2.2 | | 9 | 6.9 | | 17 | 14.9 |
| 2 | −2.7 | | 10 | 7.8 | | 18 | 16.4 |
| **3** | **−3.4** (lowest) | | 11 | 8.6 | | 19 | 17.7 |
| 4 | 2.0 | | 12 | 9.5 | | 20 | 18.9 |
| 5 | 2.7 | | 13 | 10.5 | | 21 | 20.1 |
| 6 | 3.7 | | **14** | **11.4** | | **22** | **21.2–21.6** (max) |
| 7 | 4.9 | | 15 | 12.3 | | | |

One DX-LR02 unit (on the `R12` board), firmware V2.3.1, USB 5 V; 2 captures per step,
spread ≤ 0.05 dB. Steps 0–3 were below the floor at VGA 12 and were taken with LNA 10
and joined at step 8 (+26.6 dB; step 4 agrees within 0.1 dB). The argument is not dBm:
from step 4 it runs about 1–2.5 dB below its number (≈ 0.9 dB/step up to 15,
1.2–1.5 dB/step above), and steps 0–3 repeat the DX-LR03's fold (3 lowest), so the
two modules most likely share the same firmware table. 22 read 21.6 on the first frame
after idle and 21.2 at the end of the sweep. The legal profile on a DX-LR02 is
**step 14** (≤ 11.4 dBm conducted, ≤ 13.4 dBm EIRP with 2 dBi) — not 14, which with
a 2 dBi antenna is 15.6 dBm EIRP. A DX-LR02 node at `AT+POWE22` (`F00`, `R11`) is
≈ +21 dBm conducted, the legal profile's limit plus ~9 dB. Not yet measured: the
Heltec, the Wio-SX1262, and any node on battery.

### SOS profile — last resort  (v1.26)

A third profile, for the minutes in which the mesh exists to get one sentence out
of a collapsed building and nothing else matters. It trades everything the other
two profiles value — airtime, throughput, chat, the regulatory limit — for reach.

| param | SOS value | why |
|-------|-----------|-----|
| frequency | 922.0 MHz — **same channel** as the normal profile | the rendezvous below needs one channel |
| spreading | **SF12** | +7.5 dB over SF9: demodulation limit −20 dB, sensitivity ≈ −137 dBm |
| bandwidth | 125 kHz | the DX-LR02 has nothing narrower; keep one axis fixed |
| coding rate | **4/8** | maximum parity; airtime is not the constraint here |
| preamble | **64 symbols** (≈ 2.1 s) | longer than the scan period below, so a scanning receiver cannot miss it |
| CRC | ON | one frame carries one life; §9's "repair later" does not apply |
| TX power | **the module's maximum** — +22 dBm on the SX1262, whatever the DX-LR02 allows | see below |
| traffic | **L1 only**: `!SOS`, `!EM`, `!POS`, `!AL`, `HB` (ttl 1, every 300 s). No L2 chat, no `PING`, no beacons of any other kind | a 56 B frame is ≈ 5 s on air; the channel holds a few of them a minute |
| relaying | §6 forward grid, ttl 3, max power | |

**Power is the module's maximum, unconditionally.** The regulatory table above says
"regulation outranks doctrine" and that stays true for every other profile. The SOS
profile is the one deliberate exception, written down here and in DOCTRINE D6: a
person transmitting it is in danger of their life, the extra 8 dB over the 14 dBm
limit is the difference between 400 m and 1 km through the walls that put them
there, and Korean law recognises the act (긴급피난 — necessity, a justification that
negates unlawfulness). The profile is bounded in time by the procedure below, so the
exception cannot become a way of running the fleet hot.

**Entry and exit are a clock, not a judgement.** A PHY change is a flag day (above):
a node that did not switch is deaf and silent, and nobody can tell. So:

1. Whoever triggers it (a person on a node, the phone over BLE) floods
   `!EM\t<id>\tsos\t<switch_in_s>\t<hold_min>` on the **normal** profile, three
   copies, ttl 3, spaced one full relay round apart (§8 pacing with `R`). Every node
   that hears any copy switches to SOS `switch_in_s` seconds after *its own* receipt
   of that copy (hop delay is seconds, `switch_in_s` is 30 or more, so the fleet lands
   within one frame of each other) and stays for `hold_min` minutes **on its own
   monotonic clock** — no wall clock needed. At the end it reverts to normal,
   whatever it has or has not heard since. Hold is 5–30 min; a longer stay is a new
   `!EM` *sent on the SOS profile*, which restarts the hold on every node that hears
   it. `!EM … normal … 0` ends it early, by the same rule.
2. A node that **missed the announce** finds the fleet anyway: while on the normal
   profile an SX126x node runs a **CAD on the SOS parameters every 1.5 s** (≈ 70 ms at
   SF12, a 4.7 % listening cost, and the only moments it cannot hear a normal frame).
   SOS frames carry a 2.2 s preamble (64 + 4.25 symbols), so a scan always lands
   inside one with ≥ 0.5 s to spare — at a 2 s period the margin would be 30 ms, which
   the first bit of scheduling jitter eats. Any SOS transmission in range is detected
   by the next scan; on detection the node switches at once and holds for the default
   `hold_min` (10). **The hold is the same clock for both ways in**: it is renewed
   only by an `!EM` heard on the SOS profile, never by `!SOS` or `HB` traffic —
   otherwise a stuck or forged caller would hold the fleet for as long as its battery
   lasts, and D6's 30-minute bound would be fiction. So a node that originates `!SOS`
   **re-sends `!EM sos` on the SOS profile every `hold_min / 2`** while its alarm is
   set; the fleet stays exactly as long as a live call keeps asking it to. **The
   DX-LR02 AT modem has no CAD** — a DX-LR02 node (`F00`, §1; the `P00` of that era)
   switches only on an `!EM` it heard, and cannot match this PHY completely: its
   SF, CR and CRC **are** AT-settable (`AT+SF`/`AT+LEVEL`, `AT+CR`, `AT+CRC`, vendor
   guide §5.5; v1.27 wrongly called them modem-fixed), but its **preamble is fixed
   at 8 symbols** and there is no command for it, so it cannot transmit the 64-symbol
   SOS preamble. Such a node stays on the normal profile and is simply absent. The vehicle pagers `P01`–`P09` are SX1262 (§3) and
   scan like everyone else.
3. On the SOS profile every node keeps its `(src,pktid)` dedup and ttl exactly as in
   §6/§7; nothing in the envelope changes. A node whose battery is below 10 % MAY
   skip relaying and only originate.

**Throughput, stated so nobody expects chat.** A 56 B frame (41 B `!SOS` plus the
envelope) at SF12 / CR 4/8 / 64-symbol preamble is ≈ 5.4 s on air. With `R = 2`
relays on the §6 grid, a call reaches hop 2 about `(1 + 1.5 × 2) × 5.4 × 2 ≈ 43 s`
after it was sent, and the channel carries roughly one call a minute per originator.
That is the design: one sentence, position, battery, repeated until someone comes.

**Accepted risk (DOCTRINE D5, D6).** `!EM` is unauthenticated: a forged or mistaken
one parks the fleet on the slow profile for `hold_min`, **and every node in it
transmits at +22 dBm for that long with no emergency to justify it** — the
necessity defence covers the person in danger, not a fleet tricked into joining.
The bound is the hold itself — at most 30 min, then every node reverts on its own
clock — and the cost of being wrong is slowness plus that regulatory exposure, not
silence. A later revision MAY narrow the exposure by carrying only `!SOS`/`!EM`/`!AL`
(and their forwards) at maximum power and `HB`/`!POS` at the legal limit; nothing
in the frame set prevents it.

---

## 3. Node id / addressing

- **Routing id** = role letter (`T`/`P`/`R`) + 1-byte hex, fixed **3 chars**
  (`TFF`, `P00`, `RAA`, `RBB`). Parsed positionally. Set per device via
  `#define NODE_ID` (Heltec overrides it with a build flag). This is the `<src>`
  in the envelope and the dedup identity.
- **App / display id** = human-readable name inside HB/PING/PONG payloads
  (e.g. the pager shows `맛밤`; the T-Deck uses its `NODE_ID`). Set at runtime.
  It is **cosmetic** — routing and dedup use the 3-char routing id only.

### Id allocation and node classes  (v1.25)

The role letter says what the node *is* on the mesh; within `P` the hex byte
has grown an allocation that clients lean on, so it is written down. A node's
class decides which UI a phone draws for it (BLE_LINK.md `hello.kind`) and
which status plane it speaks (`!CAR` vs `!AIR`/`!CS`/`!POS`), never how it is
routed — routing and dedup stay positional on the 3 chars.

| ids | class | hardware | status plane | notes |
|-----|-------|----------|--------------|-------|
| `T00`–`TFF` | T-Deck endpoint | LilyGO T-Deck (ESP32-S3) | — (chat, Range, news/books; BLE Profile A gateway) | `TFF` is the one in service |
| `P00` | keyboard pager | XIAO ESP32S3 + Wio-SX1262, BLE HID | — | legacy `P00` of the DX-LR02 era keeps the id |
| **`P01`–`P09`** | **vehicle pager** | XIAO ESP32S3 + Wio-SX1262 in a car | `!CAR` | the only class with a parked/driving state; BLE `kind = vehicle` |
| **`P0A`–`P4F`** | **mask node** | nRF54L15 boards: ME25LS02 (`P10`–`P17`), XIAO nRF54L15 (`P20`–`P23`) | `!CS` (Channel Sounding), `!POS`, `!TM`, `!AIR` where a gas sensor is fitted | one person, one node; CS dual role; BLE `kind = anchor` (ME25LS02) / `air` (XIAO) — both mask nodes |
| **`P50`–`P5F`** | mask node, bench | XIAO nRF54L15 + gas sensor | as above | `P50` is the development board |
| `P10`, `P11` | *also* edge-router anchors | ME25LS02 on the RPi / in the office | | `P10` is the §1 edge router's radio **and** a mask-class node: the class is the hardware, the role on the mesh is what runs on it |
| `E00`–`EFF` | edge router | RPi + modem | `!RB`, news/books/alerts | |
| `F00`–`FFF` | fan controller | ESP32-C3 SuperMini + DX-LR02 (`F00`); XIAO ESP32S3 + Wio-SX1262 also fits the class | `!FS`, `!RS` when relaying | mains-powered and fixed, so a natural relay site (§6) |
| `R00`–`RFF` | relay | Heltec WSV3 (`RAA`/`RBB`); ESP32-C3 SuperMini + DX-LR02 (`R11`) | (`!RS`, opt-in) | originates nothing else (§1). A DX-LR02 relay has no CAD and no per-packet RSSI (§6); `R11` has BLE (Profile B, `kind = relay`) and refuses originating verbs over it |

**Rules.**

- **A class is advertised, not inferred, whenever it can be**: a BLE client
  reads `hello.kind`; a mesh observer reads the status plane the node speaks
  (`!CAR` ⇒ vehicle, `!CS`/`!AIR`/`!POS` ⇒ mask node). The id ranges are the
  fallback for firmware that predates `kind` — the native client treats a
  kind-less `P01`–`P09` as a vehicle and any other kind-less `P` node as a mask
  node — and the fallback is what makes assigning a new board the wrong range a
  visible mistake rather than a silent one.
- **`P` is not "pager" any more; it is "personal / portable".** The letter
  stayed because the envelope grammar (§4) and three codebases parse it, and
  because changing a role letter is a flag day for nothing.
- **A reflashed board keeps its id** (`NODEID` over BLE_LINK v1.2 or
  `pager cfg node-id`), so an id is a thing in the building, not a thing on an
  SD card.
- New classes take a fresh range inside `P` and a row here, in the same commit
  as their first status frame.

---

## 4. Wire envelope  (`src/relay.h`)

Every transmitted line is one LoRa packet, wrapped:

```
R|<src>|<pktid>|<ttl>|<original-line>
```

| field | meaning |
|-------|---------|
| `R\|`   | literal magic. A line **not** starting with `R\|` = corruption (see §9). |
| `<src>` | 3-char routing id of the **origin** (preserved across all hops). |
| `<pktid>` | uint32 decimal, **+1 per transmitted line** at the origin; seeded random at boot (`esp_random`) so a reboot doesn't reuse recent ids. |
| `<ttl>` | remaining transmissions (decimal). |
| `<original-line>` | the payload **verbatim** — may contain `\t` and `\|`. |

**Parse rule:** split on the **first four `|` only**; the 5th field is opaque and
copied byte-for-byte. `(src, pktid)` is the global **dedup key**. pktids within one
message are consecutive (`[SOF]`=n, chunk=n+1…, `[EOF]`=n+k).

**Validation (v1.8).** A received frame is discarded as corrupt unless

```
ttl ≤ RELAY_TTL_MESH                 # a one-character hit turns "3" into "83"
src matches [A-Z][0-9A-F]{2}         # exactly 3 chars
```

Without the ttl bound a corrupted hop count floods the mesh until dedup happens to
stop it — accidental defence, not designed defence. This is **grammar validation,
not a checksum**: per-frame integrity belongs to the PHY CRC (DOCTRINE D2), which
each node enables for its own frames (§2, v1.28). Damage *inside* a frame from a
node that has not switched yet is still undetected; document content is covered
end-to-end by `!GR` (§5) either way. The grammar check stays even on an all-CRC
fleet: a noise lock that passes the header's 4-bit check reads a random
CRC-present bit, and half the time that bit says "no CRC".

**Line terminator.** A receiver MUST strip trailing `CR`, `LF` and `NUL` from a
frame before parsing it. A sender SHOULD NOT append one — but both kinds are on
the air and neither is a defect. This mesh began on transparent UART modems,
where `\n` *is* the frame delimiter and omitting it means the line never ends;
on a packet radio the packet boundary is already the frame, so the same byte
arrives as payload instead. The DX-LR02 nodes cannot drop it and the SX1262
nodes have no use for it, so the obligation belongs to the receiver.

Unstripped, the byte lands in the frame's **last field** — the one every L1 type
takes verbatim (§5). The damage is asymmetric, and that is what makes it quiet: a
numeric field survives, because both `String::toInt()` and Python's `int()` stop
at the newline, while a string comparison or an id lookup fails. `"1240\n"`
parses as 1240, but `"GET\n" != "GET"` and an `art_id` misses. The symptom is a
frame type that half works, so the search starts in the handler rather than in
the framing.

Measured on air 2026-08-15: the T-Deck appends `\n` to every line it transmits,
which turned `[SOF]` into `[SOF]\n` and dropped every chat message from that node
as an orphan until the router began stripping. Senders that reject the byte
instead — `check_sendable`, `lora_link_send_line_ttl` — are conforming; the rule
binds receivers, not them. A sender that does append it should still count the
byte against the ≤ 60 B line budget (§5), which a chunker that appends *after*
splitting will overshoot by one.

**And a receiver must not depend on the terminator either.** The rule above has a
mirror image, and it is the more expensive half. On a **transparent UART modem**
(the DX-LR02 nodes) the radio hands the host a byte stream with no packet
boundary in it, so a receiver that splits only on `CR`/`LF` is silently relying on
the *sender* to have appended one. Against a packet-radio sender that correctly
omits it, consecutive packets **concatenate into one line**:

```
!FAN\t*\tGET                    ← wanted
!FAN\t*\tGETR|P10|4112873719|3|CS ifft=…   ← what the parser actually saw
```

The command was dropped as an unknown `cmd`, because the next frame had become
part of the last field. Measured on air 2026-08-16, E00 → F00.

A UART-attached receiver therefore frames on an **idle gap**: at 9600 baud the
bytes within one frame arrive ~1 ms apart, while consecutive packets are
separated by at least one ToA (≥ 200 ms at SF9), so ~20 ms of silence separates
them by three orders of magnitude. Terminators, when present, still end a line —
the gap is the floor, not a replacement. Packet-radio receivers get this for
free: there, one packet *is* one line.

---

## 5. Message classes & types  (the `<original-line>`)

Every payload line belongs to exactly one **class**. The class decides who
consumes it — the stack, a system handler, or the chat UI. This is a pure
**software-level** layer inside `<original-line>`: the envelope (§4), relays,
dedup and TTL mechanics are untouched (relays treat the payload as opaque).

| class | name | recognized by | consumer | in chat? | stored/read-state? |
|-------|------|---------------|----------|----------|--------------------|
| **L0** | link control | first token `HB` / `PING` / `PONG` | protocol stack | never | no |
| **L1** | system / telemetry | line starts with **`!`** | type-dispatched handler | never | no (handler may keep its own state) |
| **L2** | user text | `[SOF]` / chunk / `[EOF]` framing | chat inbox | yes | yes — only L2 gets inbox, chime, read-state and persistence |

**Why.** Before this layer, anything that wasn't HB/PING/PONG fell through to
the chat path — e.g. the CS anchors' distance reports (`CS ifft=…`) and
`SYS CSRATE` commands rendered as chat bubbles on the T-Deck and pager, and the
pager's EOF-timeout recovery could even wrap stray telemetry into a synthesized
message. Classes make that routing explicit and forward-compatible: a node that
doesn't know a new system type simply never shows it.

### L1 system lines — `!<TYPE>\t<fields…>`

```
!CS\t<id>\tifft=<m>\tps=<m>\trtt=<m>      ← CS distance report (anchor broadcast)
!SYS\tCSRATE\t<connected_s>\t<gap_s>      ← fleet command (was: bare "SYS CSRATE …")
!GA\t<rev>\t<count>\t<digest>\t<seq>       ← news announce (v1.4; +seq v1.8 — see below)
!GH\t<rev>\t<art_id>\t<title>             ← news headline (v1.4, live — see below)
!GL\t<have_rev>                           ← headline menu request (v1.6, live — see below)
!GQ\t<art_id>                             ← article body request (v1.5, live — see below)
!GR\t<art_id>\t<n>\t<crc>                 ← article reply header (v1.8, live — see below)
!GD\t<art_id>\t<i>\t<n>\t<chunk>          ← article body chunk   (v1.5, live — see below)
!GN\t<art_id>\t<bitmap>                   ← missing-chunk repair (v1.8, live — see below)
!AL\t<alert_id>\t<mtype>\t<sev>\t<area>\t<exp>\t<ref>\t<keyid>\t<text>
                                          ← disaster alert (v1.8, live — see below)
!FAN\t<target>\t<cmd>[\t<arg>]            ← fan control command (v1.7, live — see below)
!FS\t<id>\t<duty>\t<rpm>                  ← fan status report   (v1.7, live — see below)
!FO\t<id>\tUP\t<ip> | !FO\t<id>\tDOWN     ← fan OTA window state (v1.18, live — see below)
!FH\t<id>\tSTART|ABORT|DONE\t<detail>     ← fan PWM-pin hunt report (v1.18, live)
!RS\t<id>\t<up_s>\t<heard>\t<fwd>\t<drop>  ← relay status (v1.17, OPTIONAL — see below)
!CAR\t<id>\t<st>\t<t_c>\t<rh>\t<hpa>\t<vbat_mv>\t<up_s>\t<nbr>
                                          ← vehicle status beacon (v1.23, live — see below)
!POS\t<id>\t<lat>\t<lon>\t<acc_m>\t<src>\t<age_s>\t<floor>
                                          ← position report (v1.24 — see below)
!TM\t<id>\t<epoch_s>\t<src>\t<age_s>\t<tz>  ← time report (v1.25 — see below)
!TX\t<run>\t<seq>\t<ts>\t<lat>\t<lon>\t<pwr>  ← field-test probe (v1.26 — see below)
!EM\t<id>\t<profile>\t<switch_in_s>\t<hold_min>
                                          ← PHY profile switch announce (v1.26 — §2 SOS)
!SOS\t<id>\t<alarm>\t<lat>\t<lon>\t<batt>\t<text>
                                          ← distress call, SOS profile (v1.26 — see below)
!MSG\t<dst>\t<mid>\t<text>                ← addressed message, one frame (v1.27 — see below)
!ACK\t<dst>\t<mid>                         ← its receipt, from the destination (v1.27)
!SR\t…                                    ← reserved: situation report uplink
                                            (small nodes → edge router, slotted; v1.9)
!BL\t<have_rev>                            ← book catalog request  (v1.10, live — see below)
!BC\t<rev>\t<count>\t<digest>\t<seq>        ← book catalog announce (v1.10, live)
!BT\t<rev>\t<book_id>\t<pages>\t<cid>\t<title>
                                          ← one book                (v1.10, live)
!BQ\t<book_id>\t<page>                     ← page request          (v1.10, live)
!BR\t<book_id>\t<page>\t<n>\t<crc>         ← page reply header     (v1.10, live)
!BD\t<book_id>\t<page>\t<i>\t<chunk>       ← page chunk            (v1.10, live)
!BN\t<book_id>\t<page>\t<bitmap>           ← page repair           (v1.10, live)
```

### News headline service — `!GA` / `!GH`  (v1.4, live)

The edge router (`P10`, the RPi-attached anchor) fetches a gopher news menu
whenever the gopher server pings its webhook and broadcasts the headlines.
This is the rehearsal for disaster evacuation-info dissemination — same data
shape. Frames go out ttl=3 (relayed), one unframed packet each, ~1.5 s apart,
each line ≤ 60 UTF-8 bytes.

| frame | fields | encoding |
|-------|--------|----------|
| `!GA\t<rev>\t<count>\t<digest>` | revision announce, sent first | `rev` = crc32 of the raw menu, **base36 uppercase** (≤7 chars); `count` = headline count, base36; `digest` = crc32 of the joined selectors, base36 |
| `!GH\t<rev>\t<art_id>\t<title>` | one per headline, in menu order | `art_id` = crc32 of the gopher **selector**, base36 (stable across revisions of the same article); `title` = UTF-8, truncated UTF-8-safe to fit the 60 B line. **Last field — may contain further tabs; split only the first 3.** |

**Endpoint behavior (what a v1.4 device implements):**
- Keep a **news inbox** keyed by `art_id` — a separate UI surface, never the
  chat. On `!GH`: store/replace `{rev, art_id, title}`.
- On `!GA` or `!GH` with a **new** `rev`: the new revision wins — drop stored
  headlines belonging to older revs (the broadcast always re-sends the full
  set for a revision).
- `!GA`'s `count` tells the endpoint whether its set for that rev is complete
  (missed frames happen; an incomplete set self-heals on the next broadcast
  of that or a newer rev, or immediately via `!GL` below).
- The inbox is **ephemeral** (RAM); persistence and full-article fetch
  (`!GQ`/`!GD` streams) come with a later version.
- A duplicate `!GH` (same rev + art_id, e.g. direct + relayed copy that beat
  the envelope dedup window) is an idempotent overwrite.

Reference sender: `BLE_6_lora_combo/edge-router/edged.py` (`gopher_frames`) —
the de-facto wire truth for these two frames.

#### Revision ordering — `seq`  (v1.8)

`rev` is a crc32: it identifies a menu but **carries no order**, so "a different
rev wins" cannot tell new from old. A single `!GH` from a superseded revision,
arriving late by a relay path after the dedup ring has forgotten it, used to wipe
the current inbox. `!GA` therefore carries a 4th field:

- `seq` — base36 **monotonic counter**, issued by the router and **persisted across
  its reboots**. Receivers replace their revision **only when `seq` is greater**;
  equal is idempotent, smaller is ignored.
- **`!GH` alone can no longer switch revisions.** A headline for an unknown rev is
  parked in a small hold buffer (≥ 8 entries recommended) and applied when that
  revision's `!GA` arrives. Headlines for a superseded rev are dropped.
- Backward compatible: a v1.7 receiver reads `rev`/`count` and ignores the extra
  field — minor bump. (The field is deliberately **not** added to `!GH`, whose
  `title` is the last field and may contain tabs; anything appended there would
  surface as garbage in old receivers' headline text.)

- **v1.11 — `seq` is scoped to the announcing `src`.** With two routers on one
  floor each running its own persisted counter, a single global greater-seq rule
  silently discards a *genuinely new* rev announced by whichever router happens
  to hold the lower counter (split-brain: which router answers first decides
  whether the fleet sees the update). Receivers therefore track `(rev, seq)`
  **per envelope `src`** and apply the greater-seq rule within one router's
  announcements only. A device with a home router (§5 Router plane) follows its
  home's announcements; on handover it adopts the new home's tracked state and
  pulls `!GL`/`!BL` if the revs differ.

### Headline menu request — `!GL`  (v1.6, live)

The news feed is otherwise **push-only**: headlines go out when the gopher
server pings the router's webhook, so a node that just booted (or just joined
the mesh) sits on an empty inbox until the next push. `!GL` lets it **pull**.

| frame | fields | encoding |
|-------|--------|----------|
| `!GL\t<have_rev>` | menu request, endpoint → router | `have_rev` = the `rev` the endpoint holds a **complete** set for, or **`-`** = "I have nothing / an incomplete set — send everything". ttl=3. |

**Router behavior (to implement):**
- `have_rev` = `-` **or** ≠ the router's current rev → **re-broadcast the whole
  menu** (`!GA` + every `!GH`), same encoding and ~1.5 s pacing as the webhook path.
- `have_rev` **==** current rev → send **`!GA` only** (confirms "you are current"
  and carries `count`); do not re-send the headlines.
- **Coalesce.** The reply is a broadcast, so one answer serves every listener:
  ignore further `!GL` for ~30 s after answering. Several nodes waking together
  must not each trigger a full menu storm.

**Endpoint behavior:**
- Send on explicit user action (a Refresh control) and **once** when the news UI
  opens on an empty inbox. Never on a timer.
- Rate-limit locally (T-Deck: one `!GL` per 8 s) — a full menu costs the mesh
  `(count+1)` relayed lines of airtime.
- Send `-` unless the local set is complete (`count` known and all headlines held).

### Article fetch — `!GQ` / `!GD`  (v1.5, live)

Selecting a headline in the news inbox pulls the **full article body** from the
edge router on demand. The request floods to the router; the body streams back as
chunks. One fetch serves every endpoint viewing that article (broadcast).

| frame | fields | encoding |
|-------|--------|----------|
| `!GQ\t<art_id>` | body request, endpoint → router | `art_id` = the base36 id from the `!GH` headline the user selected. ttl=3 (reaches the multi-hop router). No nonce — the router coalesces repeats and the envelope dedup drops on-air duplicates. |
| `!GD\t<art_id>\t<i>\t<n>\t<chunk>` | one body chunk, router → all | `art_id` echoes the request; `i` = chunk index (base36), `n` = total chunks (base36); `chunk` = UTF-8 body piece. **Last field — may contain tabs; split only the first 4.** Whole line ≤ 60 B. ttl=3. **Body newlines are encoded `\n` → `[NL]`** (the L2 chat convention) — decode after reassembly, since unframed lines cannot carry literal newlines. Chunks split on UTF-8 boundaries: index-ordered join restores the body byte-exactly. The router caps a body at ~1600 B and appends `[NL][이하 생략]` when truncated. |

**Endpoint behavior (v1.5):**
- Only the endpoint currently **viewing** that `art_id` consumes `!GD`; others
  ignore it (art_id mismatch). The body is **ephemeral** (RAM), dropped on leaving.
- Reassemble by index `i` (out-of-order tolerant); render progressively, showing
  `i/n` and a `…` placeholder for gaps.
- **No per-chunk ACK.** A missed chunk self-heals on **re-request** (send `!GQ`
  again — the T-Deck's "Re-req" button).

**Edge-router side (to implement):** answer `!GQ\t<art_id>` by mapping `art_id`
(= crc32-base36 of a gopher selector) back to its selector, fetching that gopher
document, chunking the body ≤ 60 B UTF-8-safe, and broadcasting `!GD` frames
`i = 0…n-1` at ttl=3, ~1.5 s apart (same pacing as `gopher_frames`).

**Note.** The reply is **broadcast** (the mesh has no unicast yet), so a fetch
costs the whole mesh its airtime. Fetches are on-demand and rare, so this is
acceptable for now; a later version can unicast the body (AAODV) once
point-to-point routing lands. `!GD` is the concrete form of the reserved
"Gopher article stream".

### Article repair — `!GR` / `!GN`  (v1.8, live)

`!GQ` used to be answered by `!GD` chunks alone: a receiver could not tell a
finished document from a truncated one, and a single missing chunk cost a **full
re-request** — the loss → re-request → more loss feedback loop.

| frame | fields | encoding |
|-------|--------|----------|
| `!GR\t<art_id>\t<n>\t<crc>` | reply header, sent **before** the `!GD` chunks | `n` = total chunks (base36); `crc` = crc32 of the reassembled body (base36). ttl mirrors the `!GD` stream. |
| `!GN\t<art_id>\t<bitmap>` | repair request, endpoint → router | `bitmap` = base36 of the received-chunk bit set (LSB = chunk 0). The router re-sends **only** the clear bits. ttl=3. |

- The `crc` is an **end-to-end document check**, not a per-frame one: verify after
  reassembly. A mismatch means the bytes are wrong rather than missing, so restart
  with `!GQ` instead of `!GN`.
- Send `!GN` after the stream has been idle for ≥ 3 × ToA of the last `!GD`, with a
  guard of ≥ 8 s and the slot rule of §8. Re-request the whole article only when
  `!GN` twice fails to close the gap.

### Disaster alert — `!AL`  (v1.8, live)

The channel this protocol exists for. `!AL` is **unsolicited, repeated, and
preempts document streams**.

```
!AL\t<alert_id>\t<mtype>\t<sev>\t<area>\t<exp>\t<ref>\t<keyid>\t<text>
```

| field | meaning |
|-------|---------|
| `alert_id` | base36, issued by the router (same counter discipline as `!GA` `seq`). **v1.11:** prefixed with the router's 2-char namespace `ns` (§5 Router plane), e.g. `K71A` — globally unique across routers; still an **opaque string** on the wire, `ref` matches the full id |
| `mtype` | `A` = alarm · `U` = update · `C` = cancel · **`T` = drill (v1.9)** |
| `sev` | 0–9. Drives UI強도 and queue priority |
| `area` | floor/zone code; `0` = whole building |
| `exp` | expiry in **minutes from transmission**; receivers clear the alert automatically when it passes |
| `ref` | the `alert_id` this updates or cancels, `-` if none |
| `keyid` | **reserved** (DOCTRINE D5). Always `-` today; becomes the signing-key selector when the badge layer lands, so adding signatures later costs no wire change |
| `text` | one-line instruction. **Last field** (may contain tabs), UTF-8, whatever the 60 B line leaves — roughly 10 Korean characters |

- **An alert is a one-line siren.** Detail (evacuation maps, procedures) belongs to
  the news plane (`!GH`/`!GD`); `!AL` says what to do *now*. "3층화재 서쪽계단 대피"
  fits the budget.
- **Repeat 3×** at ttl=3, each repeat a fresh `pktid` with the slot jitter of §8.
  This is what the ≥ 99 % delivery target is measured against.
- **Preemption**: `!AL` takes the head of every send queue. An in-flight `!GD`
  stream **pauses**, resumes after the repeats finish, and the receiver closes the
  resulting gap with `!GN` — no restart.
- `mtype=C` cancels only its `ref`. Cancels are **unauthenticated today** (D5); the
  risk is recorded in §13, and the badge layer will add "an unsigned cancel may
  never clear a signed alert".

#### Drill vs real — `mtype=T`  (v1.9)

An exercise must be distinguishable from the real thing, and **a field is the
only place that can carry that**. Before v1.9 the router marked drills by
prefixing the instruction with a `[훈련]` string, which the receiver had to
sniff: that breaks on spacing, on any other language, and it spends 8 of the
60 bytes the line has on a marker instead of the instruction.

- Receivers **must render `T` as visibly distinct** from `A`, and must **not**
  fire real-alert escalation for it (sirens, external notification, anything
  that leaves the device).
- **An unknown `mtype` is treated as `A`.** Failing loud is right for a
  life-safety channel — missing a real alarm is worse than over-showing one.
  The direct consequence is that a receiver which does not yet know `T`
  displays a drill as real, so **a sender must keep a human-readable drill
  marker in the text until the whole fleet is known to consume `T`** (the
  reference router does this behind `alert_drill_marker`, and drops it — and
  regains those bytes — once the fleet is upgraded).
- A `C` whose `ref` is a `T` clears that drill. **A drill sequence must never
  clear a real alert**: if `ref` names an `A`, receivers apply the same
  monotonicity rule as the badge layer and keep the real alert standing.
- Backward compatible in the wire sense — the field already exists and only
  gains a value, so v1.8 receivers parse the frame fine. Minor bump.

### Book plane — `!B*`  (v1.10, live)

The news path streams a whole document per request. That is right for a
1600 B article — 34 chunks, ~55 s of channel at ttl 3 — and impossible for a
novel. A 400 KB book is ~9,000 chunks: four hours of continuous transmission,
during which nothing else, **including an alert**, gets a clear channel.

So the book family keeps the news family's shape and changes the one thing a
long document needs: **the unit of transfer is a page, not a document.**

| frame | fields | encoding |
|-------|--------|----------|
| `!BL\t<have_rev>` | catalog request, endpoint → router | `-` = "I have nothing". Same coalescing rule as `!GL`. ttl=3 |
| `!BC\t<rev>\t<count>\t<digest>\t<seq>` | catalog announce | as `!GA`; `seq` monotonic and persisted, receivers replace only on a **greater** seq |
| `!BT\t<rev>\t<book_id>\t<pages>\t<cid>\t<title>` | one book, in catalog order | `title` is the **last field and may contain tabs — split the first 5 only** |
| `!BQ\t<book_id>\t<page>` | page request, endpoint → router | `page` base36, 0-based. ttl=3 |
| `!BR\t<book_id>\t<page>\t<n>\t<crc>` | page reply header, before the chunks | `n` = chunks **in this page**; `crc` = crc32 of the page body, base36 |
| `!BD\t<book_id>\t<page>\t<i>\t<chunk>` | one chunk | `i` is **within the page**. `chunk` is the **last field — split the first 4 only**. Newlines encoded `[NL]` as in `!GD` |
| `!BN\t<book_id>\t<page>\t<bitmap>` | repair request | bit set of chunks the receiver **has**, LSB = chunk 0 of that page. Router re-sends only the clear bits |

**Identity is upstream-derived.**

- `book_id` = **4 base36 chars**, `crc32(upstream selector) mod 36^4`. Same
  construction as `art_id`, and for the same reason: two routers pointed at
  one upstream shelf advertise **byte-identical frames**, so no authority is
  bound to the broadcaster (see the broadcaster-agnostic note below). It is
  derived from the selector rather than the text so that **editing a book does
  not change its id** — a reader keeps its place through a typo fix.
- `cid` = **4 base36 chars**, `crc32(body) mod 36^4`: the content revision. It
  rides in `!BT` **only** — once per book in the catalog, never on the
  thousands of `!BD` frames a novel costs. A reader whose cached pages were
  fetched under a different `cid` discards them and keeps its page position.

**Rules.**

- **Pull only.** The router never sends `!BR`/`!BD` unsolicited. A book is not
  news: nobody needs a novel they did not ask for.
- **One page in flight**, and repeats of the same `(book_id, page)` are
  coalesced while it is on the air — a reader tapping "next" three times costs
  one transmission.
- **Reply ttl is hop-adaptive** (§8), same as `!GQ`.
- **Alerts preempt** a page stream exactly as they preempt `!GD`; the reader
  closes the resulting gap with `!BN`, no restart.
- **Page size is a policy, not a constant.** The reference router uses 20
  chunks (~880 B, about 280 Korean characters; a T-Deck screen holds ~180, so
  a page is a screen and a half). `!BR` carries the real `n` and the last page
  of a book is short — **a reader must never assume a page size.**
- **Changing it is a catalog event.** Repaging moves every chunk boundary, so
  the router must re-broadcast `!BC`/`!BT` afterwards: readers hold `pages`
  from `!BT`, and a stale count stops them one page short of the end.
- A `crc` mismatch means the bytes are wrong rather than missing: restart with
  `!BQ`, not `!BN`. Same rule as `!GR`.

**Airtime.** One 10-chunk page is 11 frames: ~5 s of channel at ttl 1, ~16 s at
ttl 3. **Downlink cost here is not O(1) in receivers**, unlike news — that
property holds only when everyone wants the same bytes. Ten readers on ten
different pages cost ten transmissions; readers on the *same* page share one.
This is the first place in the protocol where downlink scales with the
audience, and it is the number to watch as the fleet grows (D3).

**A repair bitmap is range-checked before it is trusted.** A bitmap for an
`n`-chunk stream cannot have a bit set at or above `n`. A sender that finds one
must not serve the subset it decodes — it re-sends the whole stream, because
"I cannot tell what you are missing" means exactly that.

This is cheap and it is not hypothetical. An endpoint built its base36 digits
least-significant first, so a `have` mask of `0x173D6` went out as `6G12` and
was decoded as `0x496A6`; the router re-sent a set of chunks with **no overlap
at all** with the ones actually missing, the reader asked again, and both ends'
logs looked correct throughout. It read as radio loss for two days. The range
check names it on the first repair. (2026-08-16)

**Endpoint behavior (v1.10).**
- Send `!BL` on an explicit Refresh and **once** when the shelf UI opens on an
  empty catalog. Never on a timer. Rate-limit locally.
- Keep reading position **local**. Syncing it would spend uplink — the scarce
  direction (D3) — on something only that device cares about.
- No prefetch, no whole-book download, no background paging.

### Router plane — `!RB` + addressed pulls  (v1.11, live)

Two edge routers on one floor, **both serving**. Without this plane that
configuration has three pathologies: every pull is answered twice (colliding
streams, repair storms), the two persisted `seq` counters split-brain revision
ordering (fixed above — per-`src` scoping), and two alert counters can issue the
same `alert_id` for different alerts, making a later `C` cancel ambiguous — in
the channel this protocol exists for, "the wrong alert got cancelled" is
disqualifying. The fix is deliberately **not** cellular: no JOIN/LEAVE, no
router-side per-device state, no router-to-router link. Selection lives entirely
in the device; the routers just say who they are.

What makes handover nearly free is already in v1.10: pulls are stateless and
every document identity is upstream-derived (`rev`, `art_id`, `book_id`, `cid`,
byte-identical chunkers), so two routers on one shelf emit **interchangeable
frames**. Switching routers is a client-side readdress — a page started from
router A repairs its holes from router B with an ordinary `!BN`.

#### Beacon — `!RB`

```
!RB\t<caps>\t<ns>\t<news_rev>\t<book_rev>\t<lat>\t<lon>\t<floor>\t<room>
```

| field | meaning |
|-------|---------|
| *(router id)* | **the envelope `src`** — no field needed: beacons are **always ttl=1**, so `src` is the router you are hearing. ttl=1 is load-bearing: the RSSI of a relayed frame is the *relay's* RSSI, so a beacon that crossed a hop would poison selection. "Hearable beacon" ≡ "directly usable router". |
| `caps` | services this router answers: subset of `N` (news) `B` (books) `A` (alerts), e.g. `NBA`; `-` = relay/rx-only |
| `ns` | the router's 2-char base36 **alert namespace** (below) |
| `news_rev` / `book_rev` | current revisions, `-` = none. Doubles as a **change hint**: a device that sees its home's rev move may pull `!GL`/`!BL` at once instead of waiting for a push |
| `lat` `lon` | WGS-84 decimal degrees, `-` = no fix |
| `floor` | short token (`3`, `B1`), `-` indoors-unknown |
| `room` | **last field**, freeform (`301`, `서편홀`), `-` — with floor, the indoor-position seed for shelter navigation |

Interval **60 s ± 10 s jitter**. A full line is ~49 B ≈ 0.4 s ToA per minute
per router — under 1 % duty.

#### Addressed pulls

Every pull gains an **optional trailing `<router>` field** — the envelope-`src`
id of the chosen router, or `*`:

```
!GL\t<have_rev>[\t<router>]        !BL\t<have_rev>[\t<router>]
!GQ\t<art_id>[\t<router>]          !BQ\t<book_id>\t<page>[\t<router>]
!GN\t<art_id>\t<bitmap>[\t<router>]  !BN\t<book_id>\t<page>\t<bitmap>[\t<router>]
```

- Absent = `*` — a v1.10 device keeps working unchanged.
- A router serves a pull **iff** the field is its own id, `*`, or absent.
- None of these frames had a tab-tolerant last field, so appending is safe (the
  same test that keeps `seq` out of `!GH`).
- Migration: a v1.10 *router* ignores the extra field and answers everything —
  that is just today's duplicate-reply behavior, tolerable until both routers
  are upgraded in the same maintenance window.
- **`*` pulls in a multi-router cell** use the §8 deferred slots with
  `slot = FNV1a(router id) mod 4`, and a router **cancels its queued reply**
  when, before its slot fires, it hears another router's reply header
  (`!GA`/`!GR`/`!BC`/`!BR`) for the same object. Addressed pulls skip the slot
  (reply hold only) — the device already picked its server.

#### Alert namespace — `ns`

`alert_id = <ns><counter36>` (e.g. `K71A`), where
`ns = FNV1a(stable host identity) mod 36²` rendered as 2 base36 chars. The
recommended identity is the **tailscale hostname** — unique in the tailnet by
construction, survives reinstalls, and a human can trace `K7` back to a machine.
`!AL` is unchanged on the wire: ids were always opaque, `ref` matches the full
string, and a cancel issued from a *different* router than the origin carries
the origin's namespace inside the id it references.

Collision odds for two routers are ≈ 0.08 %, and the failure is observable:
every router broadcasts its `ns` in `!RB`, and one that hears **its own `ns`
under a foreign `src`** bumps a local salt, re-derives, and logs loudly. The
pair heals without configuration.

#### Device selection policy  (normative — three device codebases must agree)

- Keep a per-router **EWMA of `!RB` RSSI, α = 0.3**. Passive RX only — never
  scan actively.
- **Home** = highest EWMA. Switch only when a candidate exceeds the home by
  **6 dB on 3 consecutive candidate beacons** — hysteresis against ping-pong on
  the floor boundary.
- **Home lost** = 3 beacon intervals with no `!RB` **or** 2 consecutive
  unanswered pulls → reselect immediately among routers heard within the last
  3 intervals.
- **Handover** = readdress subsequent pulls to the new home; adopt its
  `(rev, seq)` state; pull `!GL`/`!BL` if revs differ; repair in-flight page
  holes with `!BN` to the new home.
- Alerts are **never** filtered by home — every alert from every router is
  displayed and relayed regardless of association.

**Pull addressing is per plane, and `caps` is what decides it (v1.19).** Home
selection above stays RSSI-only: home is an *association*, and the plane it
matters most for is alerts, which this protocol exists for. But a pull addressed
to a router that does not serve that plane is simply lost, so the address is
chosen per plane:

- `!GL` / `!GQ` / `!GN` go to the highest-EWMA router whose `caps` contains `N`;
  `!BL` / `!BQ` / `!BN` to the highest-EWMA router whose `caps` contains `B`.
  When home qualifies — the ordinary case — this is exactly today's behaviour.
- If **no** heard router advertises that letter, fall back to `*`. A device must
  not go mute because every router in earshot is misconfigured; `*` is the v1.10
  behaviour and it is the safety net.
- **`rev` corroborates `caps`; it does not replace it.** A beacon advertising `N`
  with `news_rev = -` is *self-contradictory*, and such a router is **demoted**
  within that plane — never excluded. A genuinely capable router that has not
  fetched anything yet, or has just booted, would otherwise be excluded forever
  and never get the chance to serve.
- **Demotion is an ordering, not a penalty (MUST).** Sort candidates by
  *corroborated first*, then by EWMA within each group; do **not** subtract dB.
  Any fixed penalty is either too small to matter or large enough to be wrong,
  and the real spread settles it: `P10` at −23 dBm against E01's −44 is 21 dB,
  so a penalty small enough to be safe elsewhere changes nothing here. Ordering
  has no such tuning parameter.
- **If every candidate is demoted, address the strongest of them** — do not fall
  back to `*`. All-contradictory is the ordinary cold-start state, not an error:
  the `B` plane was in exactly that state on 2026-09-08, with both routers
  advertising `B` and neither carrying a `book_rev` yet. `*` is reserved for the
  case where nobody claims the letter at all; when everyone claims it and nobody
  can prove it, the claim is still the best information available, and a
  broadcast pull would only add a second answerer.
- **`A` is not an addressable plane.** Alerts are pushed, never pulled: there is
  no `!AL` request frame to carry a `<router>` field, and the bullet above already
  says every alert from every router is displayed and relayed regardless of
  association. `A` in `caps` therefore states what a router *originates*, and no
  device selection reads it. Only `N` and `B` steer addressing.

A router **SHOULD persist what it advertises** across a restart. `caps` is a claim
about what this node holds, so a cache that does not survive a reboot turns an
honest router into a silent one: E01 blanked `news_rev` on restart 2026-09-08 and,
with `P10` holding nothing either, the mesh briefly had no node advertising `N` at
all. Re-broadcasting to recover spends airtime re-sending a revision no device had
lost.

Do not implement this as a penalty on home selection. Demoting a router's home
score because it lacks news moves the device off the strongest node for **alerts
too**, which trades a news outage for a worse failure.

This rule is a device-side defence, not a licence for dishonest beacons. `caps`
is normative — see the field table above: it is *"services this router answers"*.
A router advertising a service it does not serve is non-conformant, and observed
2026-09-08: `P10` beaconing a hardcoded `NBA` while holding no news and no books,
which won every T-Deck's home slot on signal and then had nothing to answer their
`!GL` with. It was *able* to serve — its handler fetches on demand when it holds
nothing — but a beacon is a claim about state, and `caps` derived from a string
literal cannot be one. `P10` now derives `caps` per beacon and warms both stores
at boot so the first beacon is already true.

### Relay status — `!RS`  (v1.17, OPTIONAL)

A relay that emits this stops being invisible. That is the whole feature, and it
is the reason the frame is optional rather than required: §1's "relays originate
nothing" is not an oversight to be corrected, it is what keeps a neighbour table
honest. A relay is not reachable, not addressable, and not a hop you can route
to on purpose — listing it beside `TFF` and `P00` invites exactly the mistake of
trying to send something to it.

But an operator still has to know whether the relay in the stairwell has power,
and today the only way to find out is to walk to it. `!RS` buys that, priced
honestly.

```
!RS\t<id>\t<up_s>\t<heard>\t<fwd>\t<drop>
```

| field | meaning |
|-------|---------|
| `id` | the relay's 3-char routing id (`RAA`/`RBB`/`R11`, or a relaying endpoint's own, `F00`) — the *only* frame in which a relay's own id appears |
| `up_s` | seconds since boot. A counter that resets is a relay that rebooted, which is the failure worth seeing |
| `heard` | envelopes parsed since boot |
| `fwd` | frames re-transmitted since boot |
| `drop` | own echoes + dedup hits + grammar/CRC rejects, summed. The interesting number is `heard − drop − fwd ≈ 0`; a gap means frames are being lost between decision and air (queue full) |

**Rules, all MUST:**

- **`ttl = RELAY_TTL_LOCAL` (1).** Never relayed. A relay's status is only
  interesting to whoever can hear it directly, and a re-flooded status frame
  would be attributed to the wrong relay by any observer doing hop arithmetic.
- **L1, never `HB`.** The class is what keeps §1 intact: endpoints file `HB`
  into the neighbour table and file unknown `!` types in the bin (v1.3
  forward-compat), so a relay that beacons `!RS` is visible to a router that
  opted in and invisible to every endpoint — which is the exact split we want.
  Sending `HB` instead would undo §1 fleet-wide with one line of firmware.
- **Beacon-class under §8a.** It is a periodic unsolicited frame, so it defers
  to stream announces and yields at most one of its own periods.
- **Off by default; period ≥ 120 s when on.** Two relays at 60 s would spend
  more airtime announcing that they relay than some hours spend relaying.

**What it does not do.** It does not make a relay addressable, does not put it
in a neighbour table, and does not let hop arithmetic name a forwarder — a
relayed frame still carries the origin's `src` (§4), and it must, or dedup stops
working past one hop. `!RS` answers "is RAA alive", never "did RAA forward
this".

### Vehicle plane — `!CAR`  (v1.23, live)

A car-mounted node (`P01`, XIAO ESP32S3 + Wio-SX1262, LiPo, SHT35) that has no
screen of its own. While the car is driven it is an ordinary endpoint on vehicle
power. Parked, it runs on its own cell and its job is to report, from a car park
that is usually outside anyone's direct range, that it is alive, how hot the cabin
is and how much battery it has left. That is what the beacon carries and why it
is relayed.

```
!CAR\t<id>\t<st>\t<t_c>\t<rh>\t<hpa>\t<vbat_mv>\t<up_s>\t<nbr>
```

| field | meaning |
|-------|---------|
| `id` | the vehicle node's 3-char routing id, same as the envelope `src` (the `!FS`/`!RS` convention) |
| `st` | status token. **First char** `P` = parked (own battery) / `D` = driving (vehicle power). Following chars are flags: `H` = cabin overheat (≥ 60 °C by default — LiPo hazard), `L` = parked and battery low (≤ 15 % by default). A receiver MUST ignore flag characters it does not know |
| `t_c` | cabin temperature °C, one decimal (`-12.3`); `-` = no sensor |
| `rh` | relative humidity %, one decimal; `-` = no sensor or a pressure-only part |
| `hpa` | pressure hPa, integer; `-` = none |
| `vbat_mv` | battery mV; `-` = no divider wired. Percent is **not** carried — a receiver derives it from a 1-cell LiPo OCV curve (4200 = 100 %, 3840 = 50 %, 3690 = 10 %, 3270 = 0 %). With `st` = `D` the reading is the charge voltage and reads high |
| `up_s` | seconds since boot; a counter that resets is a node that rebooted |
| `nbr` | nodes the car currently hears, direct or relayed (its discovery table) |

Worst case ≈ 46 B, inside the ≤ 60 B line budget. New fields go on the **end** only;
a receiver reads the first nine and ignores the rest.

**Rules, all MUST:**

- **L1, beacon-class under §8a.** A periodic unsolicited frame: it defers to
  stream announces (`!GR`/`!BR`/`!VA`) and yields at most one of its own periods.
- **ttl = `RELAY_TTL_MESH` (3).** Unlike `!RB`/`!RS`, this beacon exists to cross
  the gap from the car park to the building, so it is relayed and §10's hop
  arithmetic is valid for it. A ~65 B frame with envelope is ≈ 0.45 s at SF9; at
  the cadences below that is under 1 % of the channel even through two relays.
- **Cadence.** Awake and parked: 300 s + 0–10 s jitter. Asleep (below): one
  beacon per timer wake, 180 s by default. Driving: off. Never below 60 s — the
  same reasoning as `!RS`'s ≥ 120 s.
- **One extra beacon on a transition** — `D→P` (15 s after parking), `P→D` (5 s
  after leaving), and when `H` or `L` is first raised. The §8a cap for these
  one-offs is 60 s.
- **`HB` is unchanged.** The vehicle is an endpoint and keeps its ttl=1 `HB` every
  60 s while awake; neighbour tables come from `HB`, remote status from `!CAR`.
- **Legal profile (§2).** It is an outdoor, unattended node: EIRP ≤ 14 dBm and
  LBT before every transmission.

**Sleep and wake.** Parked, the node stays fully awake for 30 min (so a phone can
attach over BLE and chat), then deep-sleeps. Asleep it still listens: the SX1262
runs RX duty-cycling and raises DIO1 on any received frame, which wakes the ESP32;
the node resumes the radio without resetting it and reads the frame that woke it
out of the chip's RX buffer. Every wake costs a few hundred ms of boot, so what
happens next depends on the frame:

| what woke it | behaviour |
|--------------|-----------|
| timer (180 s) | measure, send `!CAR`, advertise BLE for ~15 s, sleep |
| any frame not addressed to it (`HB`, `!RB`, someone else's chat) | process it, stay ~25 s for the rest of a frame, sleep |
| **addressed `PING`** (`PING\t<seq>\t<id>\t<dst>` with `<dst>` = its id, §10), an L2 message, or a BLE connection | answer as usual **and stay awake 30 min** |

So the addressed `PING` doubles as the wake signal: a T-Deck or a router that
wants the car reachable (for chat, or to attach the dashboard) pings it once and
gets a `PONG` back plus half an hour of a normally responsive node. No new frame
type is needed for this and none is added.

**Receivers.** Never in chat. Update the node table's status column; show `H`
prominently — a LiPo in a parked car in summer is a real fire risk, and the flag is
the only warning anyone gets. The frame is unauthenticated (DOCTRINE D5) and is
read-only telemetry: it triggers no action anywhere.

### Position plane — `!POS`  (v1.24)

Every other plane tells the mesh what a node *measures*; none tells it where the
node *is*. `!RB` carries a router's coordinates, but a router is furniture. The
nodes that move are the ones people carry — a mask-mounted personal node, a
vehicle node — and in the situation this protocol exists for, "where is P21"
is the question that matters most and had no frame.

```
!POS\t<id>\t<lat>\t<lon>\t<acc_m>\t<src>\t<age_s>\t<floor>
```

| field | meaning |
|-------|---------|
| `id` | the reporting node's 3-char routing id, same as the envelope `src` (the `!CAR`/`!FS` convention) |
| `lat` `lon` | WGS-84 decimal degrees, **5 decimals** (~1 m); `-` = no fix — a receiver MUST accept it, but a sender has no reason to emit it (no fix → no frame, cadence rule below) |
| `acc_m` | horizontal accuracy in metres, integer; `-` = unknown |
| `src` | where the fix came from: `P` = the phone attached over BLE (BLE_LINK.md Profile B `POS` verb), `G` = the node's own GNSS, `M` = entered by hand, `-` = none |
| `age_s` | seconds since the fix was taken at the time of transmission. A node that keeps beaconing a stale fix says so here instead of pretending |
| `floor` | floor token as in `!RB` (`3`, `B1`), `-` unknown — a token with **no tabs**, unlike a `title`/`text` last field, which is what lets later versions append fields after it. A seed for indoor navigation, where `lat`/`lon` alone are useless |

Worst case ≈ 44 B. New fields go on the **end** only; a receiver reads the first
eight and ignores the rest.

**Rules, all MUST:**

- **L1, beacon-class under §8a.** Periodic and unsolicited: it yields to stream
  announces and never defers more than one of its own periods.
- **ttl = `RELAY_TTL_MESH` (3).** The point is to be found from across the
  building, so it is relayed and §10's hop arithmetic is valid for it.
- **Cadence is movement-driven.** Stationary: 300 s + 0–10 s jitter. After the
  fix has moved ≥ 25 m from the last one sent: within 60 s, but never under
  30 s between two `!POS` from one node. A node with no fix sends nothing.
- **One on demand.** A sender MAY emit one extra `!POS` on a user action (a
  distress preset, "share my location"), capped at 60 s under §8a as `!CAR`'s
  one-offs are. There is no request frame: positions are pushed, never pulled.
- **A relayed `!POS` is still the origin's position.** The envelope keeps the
  origin's `src` (§4), so hops do not move the dot; they only widen the error
  bar a receiver may want to show.

**Budget, stated honestly.** A full `!POS` with envelope is ≈ 63 B ≈ 0.43 s at
SF9; at ttl 3 every 300 s that is **0.4 % of the channel per stationary node** —
20 personal nodes ≈ 8 %, 100 ≈ 42 %. This plane is sized for **tens** of
self-reporting nodes, not the D3 mask fleet: hundreds of carried nodes need an
infrastructure-derived position (the proposed floor-master summary, PR #23) or a
longer still period, and a sender that hears more than ~30 distinct `!POS`
origins SHOULD double its stationary period. Movement bursts are bounded by the
30 s floor.

**Receivers.** Never in chat. Update the node's position in the discovery table
and on any map, replacing an inferred position (such as "where I was when I
first heard it") with the reported one. Show `age_s` + time since receipt as
the position's age. The frame is unauthenticated (DOCTRINE D5) and, like `!CAR`,
read-only telemetry: nothing acts on it automatically.

**Privacy.** This frame puts a person's position on an open, unauthenticated
channel. It exists because in a disaster that is the point; outside one, the
node SHOULD make it a switch the person controls, and the reference phone
client does exactly that (position sharing per node, off by default).

Reference implementation: `BLE_6_lora_combo-seeeed` (the nRF54L15 node takes the
fix from the phone over BLE and beacons it); consumer: `v-mesh-coordinator`.

### Time plane — `!TM`  (v1.25)

Most nodes on this mesh have no clock. The T-Deck gets one from NTP or from the
phone over BLE; the pagers and anchors count milliseconds since boot. That is
fine until something has to be placed in time by somebody else: a `!POS` with
`age_s`, a `!CAR` that says "I rebooted", a chat line in an SD log, a CS visit in
the edge router's history. The envelope deliberately carries no timestamp (§4);
this frame is how a node that *has* the time hands it to the ones that do not.

```
!TM\t<id>\t<epoch_s>\t<src>\t<age_s>\t<tz>
```

| field | meaning |
|-------|---------|
| `id` | the reporting node's routing id, same as the envelope `src` |
| `epoch_s` | Unix time in seconds, **as the node's clock reads when it hands the frame to the radio** — after any §8a deferral, which can hold a beacon for up to one period, so a value stamped at queue time could be 600 s stale. A receiver adds nothing: at second resolution the ToA and up to two relay hops (< 2 s) are below the error a non-disciplined clock has anyway |
| `src` | where the clock came from: `G` GNSS · `N` NTP · `P` the phone over BLE (BLE_LINK.md `TIME` verb) · `R` relayed — adopted from another node's `!TM` · `-` free-running / unknown |
| `age_s` | seconds since that clock was last set from its source. A node that was synced once at boot and has drifted for a day says so |
| `tz` | the sender's local offset (a token, no tabs — later fields may follow it) as `+0900` / `-0500`, or `-` if it only knows UTC. Cosmetic — receivers keep time in UTC and use this to render the *sender's* local time |

Worst case ≈ 32 B. New fields go on the **end** only.

**Rules, all MUST:**

- **L1, beacon-class under §8a, ttl = `RELAY_TTL_MESH` (3).** It exists to reach
  the nodes that have nothing, including the ones behind a relay.
- **Only a node with a set clock sends.** `src = -` is a valid *receive* state,
  never a transmit one: a node that knows nothing says nothing.
- **Cadence by source (v1.31): 300 s + 0–10 s jitter while the clock is direct
  and disciplined (`G`, `N`), 600 s + 0–10 s for `P` and `R`**, plus one on demand
  (a phone or host just set the clock, a GNSS fix just came in), capped at 60 s
  under §8a. Never below 300 s: a second's resolution does not need more, and this
  is airtime every node spends. The faster rate is for the few nodes that *are*
  the mesh's time — a router or anchor whose host keeps NTP (below) — so a node
  that boots, or walks into range, has the time within five minutes; copies (`R`)
  and phone-set clocks (`P`) stay at 600 s.
- **Receivers adopt by quality, never by recency.** `G` > `N` > `P` > `R`; equal
  quality adopts only if the offered `age_s` is smaller than the receiver's own.
  A node that adopts re-reports as `src = R` with **`age_s` inherited**: the
  adopted frame's `age_s` plus the seconds since adoption, never reset to 0. The
  inheritance is load-bearing. With age counted from the adoption, two `R` nodes
  adopt each other in turn — each adoption is a fresh age 0 that beats the
  other's — and a clock circulates forever with its true staleness erased. With
  inherited age a copy is always older than its source, so an `R` never adopts a
  clock that descends from its own; and `R` loses to any direct source anyway.
- **Never in chat, never trusted for anything but stamping.** Unauthenticated
  (DOCTRINE D5): it sets log timestamps and `age_s` arithmetic, not expiries
  that gate behaviour. `!AL`'s `exp` stays "minutes from transmission" (§5) exactly so
  that it needs no clock.
- **Receive-only is allowed (v1.31).** Adopting does not oblige a node to
  re-report. A node that only stamps its own logs and BLE `st.time` with the
  adopted clock (`src = R`, age inherited) and never sends `!TM` is conforming —
  every `!TM` already travels at ttl 3, so a copy adds airtime, not reach.

**Host clock (v1.31).** A node wired to a host that keeps NTP — the edge router's
Pi behind an anchor — MUST take its clock from that host and not wait for a phone.
Before v1.31 the anchor's clock came only from a phone's `TIME` verb, lived in RAM,
and was gone at every reboot: the router that is on all day, next to a machine that
knows the time, sent no `!TM` until somebody walked up with a phone.

- **Node:** a serial command `time <epoch_s> [G|N|P]` (on the Zephyr shell:
  `pager time …`) sets the clock with that source, default `N`, age 0, and triggers
  the on-demand beacon. Values outside 2024-01-01 … 2100-01-01 are refused. Without
  arguments it prints `epoch src age`, or `-` when unset.
- **Sources rank the same way locally as on air.** A phone's `TIME` (`P`) does not
  replace an `N` clock whose age is below 7200 s (two host periods); a host set
  (`N`) always replaces a `P`.
- **Host:** sends `time <epoch_s> N` once the serial link is up, again whenever it
  sees the node boot (the clock is RAM), and every **3600 s**. It sends **only while
  its own clock is synchronised** (`timedatectl` *System clock synchronized: yes*, or
  chrony in sync) — a host that does not know the time says nothing, exactly like a
  node. `age_s` is therefore ≤ 3600 for a healthy host and grows without bound
  if the host loses NTP, which receivers see.

Reference: the T-Deck already accepts `T<epoch>` from the phone and writes an
`rtc` row to its log; this frame is that row for the whole mesh.
`BLE_6_lora_combo-seeeed` and `BLE_6_lora_combo` take the clock from the phone
(`TIME` verb) and beacon it; `v-mesh-coordinator` sets it on connect and shows
each node's clock and age. Host clock (v1.31): `BLE_6_lora_combo` (`pager time`)
and its `edge-router/edged.py` (the push) — pending. Receive-only (v1.31):
`lora-fan-control` (`F00`, `R11`, `R12`, `L01`/`L02`) adopts, prints it in `?`,
stamps `[CHAT]` log lines and fills BLE `st.time`.

### Field-test probe — `!TX`  (v1.26)

A numbered packet for measuring the mesh itself: a phone drives its node to send
`count` of them at a fixed interval, every other phone files what its node heard,
and the CSVs merge on `(run, seq)` into PDR, per-hop loss, latency and distance.

| field | meaning |
|-------|---------|
| `run` | run id, `[A-Za-z0-9]{1,8}`, shared by every phone in the test |
| `seq` | 1, 2, 3 … within the run |
| `ts` | sender's Unix seconds, `-` if it has no clock (every plane marks "unknown" with `-`, never an empty field — two adjacent tabs are the one thing a trimming parser mangles) |
| `lat`, `lon` | sender's fix, 5 decimals, `-` = none |
| `pwr` | TX dBm the sender believes it used, `-` = unknown |

ttl 3, ≈ 45 B. A receiver that keeps a packet log records RSSI, SNR, raw ttl and its
own position beside each one; a receiver that does not simply drops it, like any
unknown L1 type. **It MUST go out as one frame.** The 2026-10-13 run sent it as the
body of an L2 chat — `[SOF]` · `[P50] !TX…` · `[EOF]` — because no node had an L1
send verb on its BLE link, and the three-frame structure was the largest single
cause of loss (a probe survives only if all three frames do, and every relay hop
triples the airtime again). BLE_LINK v1.5 adds a typed `TX` verb for this — the
node composes the line; the phone never emits a raw one.

### Emergency plane — `!SOS`  (v1.26, SOS profile)

```
!SOS\t<id>\t<alarm>\t<lat>\t<lon>\t<batt>\t<text>
```

| field | meaning |
|-------|---------|
| `id` | the person's node (§3) |
| `alarm` | one letter per distress event on this node, `A`, `B` …; every retransmission of the same event carries the same letter, so a receiver shows one alarm, not one per copy |
| `lat`, `lon` | 5 decimals, `-` if unknown — a node without a fix still calls |
| `batt` | percent, `-` if unmeasured, so the receiver knows how long the caller can keep calling |
| `text` | ≤ 20 B UTF-8, **last field**, may contain tabs. "TRAPPED 2F", "3 INJURED" — not a conversation |

ttl 3, always. The originator **repeats the call every 60 s** while the alarm is set,
each copy with a new `pktid`, offset into the minute by `FNV1a(id) mod 8 × ToA` so two
callers in range of each other do not line up — and **re-sends `!EM sos` every
`hold_min / 2`** (§2) so the fleet it is calling into does not revert under it. Relays forward it on the §6 grid at
maximum power. There is no acknowledgement: the receiver that matters is a person
with a phone, and the `alarm` letter plus the repetition is what lets that person
know the caller is still there. On the normal profile the line is parsed and shown
like any L1 type but is not expected — a node that originates `!SOS` first sends
`!EM` (§2) and moves the fleet.

### Addressed messages — `!MSG` / `!ACK`  (v1.27)

Everything above this line is broadcast: a frame goes to whoever hears it, and the
sender never learns who did. That is right for alerts, news and beacons (DOCTRINE
D3 — a downlink costs the same whether ten or a thousand listen) and wrong for the
two things a person in a building actually types: *a message to one other person*
and *are you there*. `!MSG` is the unicast primitive — **addressed, acknowledged,
one frame** — and it rides the existing flood: no routing table, no route
discovery, no new envelope field. The receipt is what makes retransmission
meaningful, and retransmission is the largest delivery lever this fleet has
(`04-collision-avoidance.md` §2: 78 % per round becomes 99 % in three).

```
!MSG\t<dst>\t<mid>\t<text>       sender → dst, ttl 3
!ACK\t<dst>\t<mid>               dst → sender (dst here = the ORIGINAL sender), ttl per §8
```

| field | meaning |
|-------|---------|
| `dst` | routing id (§3) of the one node this is for. No wildcard — broadcast is L2's job |
| `mid` | message id, **unique per sender**: base36 of a per-node counter, 1–4 chars, persisted so a reboot does not reuse a live id. Every retransmission of one message carries the **same `mid`** and a **new envelope `pktid`** |
| `text` | ≤ **40 B** UTF-8, last field, may contain tabs; newlines `[NL]` as in L2. The line stays ≤ 60 B (§5's line budget; ≈ 73 B with the envelope, ≈ 0.48 s at SF9) — **one frame, always**. Longer text is several `!MSG` with their own `mid`s (the app splits and shows them as one), or an L2 chat without a receipt |

**Sender.** Sends, then waits one round trip:

```
rtt_max = 2 × (2 + 4.5 × (2R − 1)) × ToA_msg + 4 × ToA_msg       (there and back over two hops on the
                                                                 2R-slot directed grid of §6, plus the ACK hold;
                                                                 R = 2 at 0.48 s ≈ 17 s)
```

No `!ACK` by then → resend with the same `mid`, after a backoff of
`FNV1a(src) mod 8 × ToA + random(0 … ToA)`. **Three sends in all**, then the message
is *undelivered* and the sender says so (the phone shows it; the node's `msg`
event carries it). A late `!ACK` after the third timeout still marks it delivered —
the receipt is never wrong, only the deadline is.

**Destination.** On every `!MSG` whose `dst` is its own id, **every time, including
duplicates**: hold `4 × ToA_rx` (§8 — never answer inline) and send `!ACK`. It keeps a
ring of the last 32 `(src, mid)` it has shown, so a retransmission is acknowledged
again but displayed once — envelope dedup (§7) cannot do this, because each
retransmission is a new `pktid` on purpose. The `!ACK`'s ttl follows §8 v1.22:
`hops + 1`, raised to ≥ 2 when the `!MSG` arrived below −95 dBm or SNR < 5, so the
receipt gets the relay cover the message had.

**Everyone else.** A node that is not `dst` parses nothing and shows nothing. Relays
forward both lines as ordinary frames, with the §6 directed-forwarding rule below.
A relay that is itself `dst` acknowledges *and* does not forward (there is nobody
further to reach).

**What it is not.** It is not a transport: no sequence numbers across messages, no
ordering, no fragmentation. It is not a route: the third send floods exactly like the
first. And it is not for the SOS profile, whose receiver is a person and whose
"receipt" is the caller still hearing the fleet (§2) — the §2 traffic list does not
change. A link measured at 30 % per round (612 m, 2026-10-13) reaches 66 % after three
sends; the receipt tells the sender that honestly instead of pretending. Margin first
(§10 link check), receipts second.

### Fan control — `!FAN` / `!FS`  (v1.7, live)

12V 4-pin PWM fan controllers (`lora-fan-control` repo, XIAO ESP32S3 +
Wio-SX1262, role letter **`F`**) are driven by broadcast L1 commands and answer
with a status broadcast. Any node can command; commands reach through relays
(ttl=3).

| frame | fields | encoding |
|-------|--------|----------|
| `!FAN\t<target>\t<cmd>[\t<arg>]` | control command, any node → fans | `target` = 3-char routing id (`F00`) or `*` = every fan. `cmd` = `SET` (arg = duty 0–100, persisted to NVS and restored on boot), `GET` (no arg), `OTA` or `HUNT` (no arg — below). ttl=3. |
| `!FS\t<id>\t<duty>\t<rpm>` | status report, fan → all | `id` = the fan's routing id; `duty` = current %, `rpm` = tach-measured. Sent in reply to `SET`/`GET`/`OTA`. ttl=3. |
| `!FO\t<id>\tUP\t<ip>` · `!FO\t<id>\tDOWN` | OTA window state, fan → all | Confirms the `OTA` verb. `ip` = the fan's SoftAP address (typically `192.168.4.1`). `DOWN` when the window expires (there is no disarm verb on air; a successful upload reboots the node, which also closes it). ttl=3. |
| `!FH\t<id>\tSTART\t<rpm>` · `!FH\t<id>\tABORT\t<why>` · `!FH\t<id>\tDONE\t<detail>` | PWM-pin hunt report, fan → all | Progress of the `HUNT` verb, so the result is readable without a serial cable. ttl=3. |

**`OTA` — arm the firmware-update window.** The fan brings up a
password-protected WiFi SoftAP for a bounded window (15 min in the current
implementation), clamps its own PWM output to 0 % first so the AP's transmit
peak cannot brown out the node, and answers `!FO … UP <ip>`. An uploader then
pushes firmware over that AP (ArduinoOTA/espota). `DOWN` is sent when the window
expires. Re-sending `OTA` while armed extends the window and
re-sends the confirmation, so a sender simply retries until it sees `!FO … UP`.
Without this verb an OTA cannot be armed without physical access, which defeats
the purpose for a node on a ceiling or in a rack.

**`HUNT` — find which GPIO the fan's PWM input is wired to**, by driving each
candidate pin low and watching for an RPM drop. Runs for minutes and reports via
`!FH`. A commissioning aid, not a runtime command.

**Fan-controller behavior:**
- The `!FS` reply is **scheduled ~4× ToA after the command, plus a random
  0–4×ToA jitter** — the same no-immediate-reply rule as the Range PONG (§8:
  DX-LR02 RX→TX turnaround + collision with the relay's own forward), with
  jitter so multiple fans answering a `*` GET don't collide with each other.
- **`!FO` follows the same deferral.** This is not optional politeness: an
  implementation that emitted `!FO … UP` immediately from inside its receive
  path lost the frame **six times in a row** on a relayed link (2026-09-07),
  while `!FS` — deferred, same node, same command — arrived every time. The
  window really was armed; only the confirmation was eaten. Any frame a node
  originates while still handling a receive MUST take the §8 slot.
- A non-matching `target` is ignored silently; unknown `cmd` drops.
- **`OTA` is unauthenticated, like every other L1 frame** (§13: writes to
  actuators are not gated today). The AP carries a password and the window
  self-expires, but when a badge layer arrives this verb is the first candidate
  to gate — it is the one that opens a firmware path.
- Optional local failsafe: no `!FAN` heard for a configured period → revert
  to a configured duty (off by default; a pure local policy, not on-air).
- Fans also send HB (ttl=1). Since v1.21 a fan **does not answer a broadcast
  `PING`** — only infrastructure does (§10) — but it MUST answer a `PING`
  addressed to it (`PING\t<seq>\t<id>\t<fan-id>`), so placement can still be
  verified one fan at a time from the T-Deck Range app.

**Broadcaster-agnostic by construction.** Receivers key on `rev`/`art_id`,
never on the envelope `src` — no authority is bound to the edge router's
identity. If the edge router is destroyed, a high-power transmitter outside a
collapsed building broadcasts the *same frames* and every surviving device
consumes them unmodified. The disaster extension therefore needs only three
additions, not a new protocol: an arbitration rule when multiple broadcasters
coexist (rev conflicts), **trust labeling** on `!AL`/evacuation content, and an
unsolicited repeat cadence — the downlink may reach devices whose uplink
(`!GL`/`!GQ`) cannot climb back out.

**Trust model: authentication is a badge, never a gate.** A disaster is
exactly when key infrastructure dies with the edge router, so receivers MUST
consume and display unauthenticated broadcasts (a dropped real evacuation
order kills more surely than a spoofed one) — and there is deliberately no
"disaster mode" switch, since whoever can flip such a switch owns a downgrade
attack. Instead, one policy at all times: signed frames (future: Ed25519
detached signature — public-key, not PSK/HMAC, so the verify key can be
printed on the device and shared with any agency) show "✓ authenticated",
unsigned show "⚠ unauthenticated"; peacetime discipline comes from the label,
not from dropping. One hard rule only: **an unsigned frame can never cancel
or relax a signed directive** (monotonicity — the lure-them-out spoof is the
one thing blocked structurally). **Payload encryption stays out on purpose**:
confidentiality is the enemy of a life-safety broadcast — a borrowed, keyless
device must still be able to read the evacuation map.

**Design intent.** This channel assumes a **disaster scenario**: an edge router
broadcasting to many receivers (evacuation info — the Gopher news service is
the rehearsal for exactly that data shape: revisioned documents, headlines as
alert summaries), plus **tiny, rare uplinks** from small nodes (`!SR`). The
asymmetry is deliberate — downlink is structured and cacheable so late-joining
nodes catch up via revisions; uplink is contention-based and must stay small.
Alerts (`!AL`) are the one exception to request-triggered flow: pushed
unsolicited, repeated, and allowed to preempt an in-flight document stream.

- `<TYPE>` = short uppercase token; fields are tab-separated, **last field may
  contain tabs** (parse first N tabs only, same rule as the envelope).
- **Unknown `<TYPE>` → drop silently.** Never falls through to chat. This is
  the forward-compatibility contract: new system traffic can be added without
  touching nodes that don't care about it.
- Default **ttl = 3** (relayed); a type may choose 1 (e.g. high-rate telemetry
  that only matters in direct range — mind the airtime, every relayed L1 line
  costs the mesh ~3× its ToA).
- L1 lines may arrive **in the middle of an open L2 frame**; they must be
  dispatched out-of-band and must **not** touch the SOF/EOF frame state or the
  pager's EOF-timeout timer.

### L2 escape rule

A user chunk that would begin with a literal `!` is sent as `!!…`; the receiver
strips one `!` from a chunk starting with `!!` **inside an open frame**. (A
single-`!` line is always L1, even mid-frame.)

**Budget the escape at chunk time (v1.8).** The extra `!` must be reserved *while*
splitting, i.e. a chunk that will be escaped is cut at **59 B**. Applying the escape
after a 60 B split produces a 61 B line and breaks the ≤ 60 B invariant.

**Class checks must not run ahead of frame accumulation (v1.8).** L0 (`PING`/`PONG`)
and the bare-system grandfather patterns (`CS ifft=`, `SYS `) are matched **after**
the open-frame check, otherwise a user chunk that happens to start with one of those
prefixes is silently eaten mid-message. Deleting the grandfather list (migration
step 3 below) removes half the hazard outright.

**A frame is not reentrant (v1.19, MUST).** Between its own `[SOF]` and `[EOF]` a
node transmits **nothing else** — no `CS`, no `HB`, no `!RB`, no `PING`, no reply
to a pull. The rule above is what makes this the sender's problem and only the
sender's: inside an open frame a bare line *is* user text by definition, so no
receiver can tell a stray telemetry line from a chunk the user typed. There is no
receiver-side repair, and adding one would re-open the v1.8 hazard it closed.

Observed 2026-09-07 on `P10`, whose periodic telemetry fired mid-message:

```
[SOF]  ·  CS ifft=0.80m ps=0.80m rtt=12.08m  ·  고고  ·  [EOF]
        └─ classified as a chunk, exactly as specified

delivered to the user as:  "CS ifft=0.80m ps=0.80m rtt=12.08m고고"
```

Note the asymmetry this leaves: a `!`-prefixed line is L1 even mid-frame, so `!RB`
would have survived intact — it is the *bare* grandfather and L0 lines that are
swallowed. Do not rely on that. The MUST covers every class, because which lines
are bare is a migration detail and the sender is not entitled to depend on it.

Implementation: this is §8a deferral pointed at oneself, and it belongs at the same
check — the beacon-queue pump — with one added condition, `my_l2_frame_open`. A node
that already defers to other nodes' announced streams has the machinery.

**Reassembly is keyed on the envelope `src` (v1.19, MUST).** One open frame *per
sender*, not one open frame. A single file-scope buffer splices whatever arrives
while any frame is open, so a bare line from **B** lands inside **A**'s message —
and no amount of sender discipline closes that, because A and B are different
nodes and neither is misbehaving. Interleaved senders are the normal state of a
shared channel, not an edge case.

The envelope already carries what this needs. A receiver that consumes `src` for
dedup and then discards it (`P10`'s `rx_dispatch` did) has the key in hand and
throws it away one line before it is needed.

The timeout below does not cover this: it rescues a frame nobody closed, not a
frame somebody else's line got into.

**And receivers MUST time-limit an open frame (v1.19).** Sender discipline is
necessary and not sufficient: **losing the `[EOF]` pollutes a message exactly as
interleaving does**, and a lost frame marker needs no misbehaviour at all. A
receiver that waits forever hands its chat window to the next thing that sender
says, telemetry included.

So an open frame expires on an idle timer — RECOMMENDED **20–30 s**, and L1 lines
deliberately do not reset it, since a frame is defined by its own chunks. The
partial text SHOULD be **delivered marked** rather than dropped: the bytes did
arrive, and on a link with this loss rate a message that is visibly cut off beats
one that silently never appeared. Both receiver codebases now do this (E01 at 30 s,
the T-Deck at 20 s); the exact value is local policy, having one is not.

This closes a real hole rather than a theoretical one: the T-Deck's TX queue took
~16 s to drain against an 8 s per-frame wait, so a `[SOF]` could go out and its
`[EOF]` be dropped with nothing anomalous on the air. Senders SHOULD guarantee the
`[EOF]` even when chunks are discarded, but the receiver's timer is what makes the
guarantee unnecessary to trust.

### Types

| class | type | format | ttl |
|-------|------|--------|-----|
| L2 | **text** (multi-packet) | `[SOF]` · `<chunk>`… · `[EOF]` | 3 |
| L0 | **heartbeat** | `HB` \| `HB\t<id>` \| `HB\t<id>\trssi=<v>` | **1** |
| L0 | **range ping** | `PING\t<seq>\t<id>[\t<dst>]` | 3 |
| L0 | **range pong** | `PONG\t<seq>\t<id>[\t<rssi>\t<snr>]` (optional pair since v1.26) | 3 |
| L1 | **system** | `!<TYPE>\t…` (registry above) | 3 (per-type) |

**Text.** Body is chunked into **≤ 60 B UTF-8-safe** pieces (`LORA_MAX_LINE_BYTES`);
literal newlines are encoded `\n` → `[NL]`. The T-Deck prefixes the body with
`[<id>] `. Receiver accumulates chunks between `[SOF]`/`[EOF]`; the pager also
**synthesizes an EOF** if a frame goes idle (EOF-timeout recovery) — L1 lines do
not reset that idle timer.

**Heartbeat.** Every **60 s** (`LORA_HB_TX_MS`). ttl=1 → **never relayed** (the
neighbor table reflects direct range only). Carries the last cached RSSI (no
blocking AT query — that used to drop the BLE keyboard).

**Range ping/pong.** See §8.

### Implementation status — what each node does *today*

Read **TX** and **RX** separately: a frame is only live end to end when a sender and
a receiver both implement it.

| node | classes | `!GA`/`!GH` | `!GL` | `!GQ`→`!GR`/`!GD`/`!GN` | `!AL` | `!B*` |
|------|---------|-------------|-------|--------------------------|-------|-------|
| `TFF` T-Deck | L0/L1/L2 | **RX** — News list, chime, TTS read-out | **TX** — Refresh + once on an empty inbox | **TX** request · **RX** stream (v1.8: repair) | **RX** — hijack + chime + speech | **RX** — ebook app (catalog, paged reader, `!BN` repair) |
| `P00` pager | L0/L1/L2 | **RX** — announce/headline callbacks | — | — | planned | — |
| `P10` edge router | sender side | **TX** — broadcasts the menu | **RX** (v1.8 WP2) | **TX** — serves the stream | **TX** — issues alerts | **TX** — `rpi3-lora-edge-router` serves the shelf |
| `RAA`/`RBB`/`R11` relays | payload opaque — forwarded by `ttl`, never parsed | | | | | |
| `F00` fan controller | L0/L1 (no L2 chat) — and **forwards** (§6 grid + directed, v1.28) | drops | drops | drops | consumes `!FAN` (`SET`/`GET`/`OTA`/`HUNT`), emits `!FS`/`!FO`/`!FH`, `!RS` every 300 s | drops |

Pager support lives in `pager-lora-qwerty/lora.cpp`. Anything marked WP2 is specified
here and awaiting the router; endpoints keep transmitting meanwhile because unknown
types drop silently, as intended.

### Migration

RX first, TX second — same play as the relay-layer rollout:
1. All endpoints learn the `!` dispatch + `!!` escape (RX-ready). During the
   transition they also **grandfather** the known bare system patterns
   (`CS ifft=`, `SYS `) into L1 so today's CS-anchor firmware stops polluting
   the chat immediately.
2. System senders (the ME25LS02 CS anchors' `lora_link`, the edge router)
   switch their TX to `!CS` / `!SYS`.
3. Once no bare system lines remain on air, delete the grandfather list.

---

## 6. TTL & relaying

| ttl (`relay.h`) | value | relayed? |
|-----------------|-------|----------|
| `RELAY_TTL_LOCAL` | 1 | no |
| `RELAY_TTL_MESH`  | 3 | yes — **up to 2 relay hops** |

A relay (class `R`) forwards `ttl−1`, and **only when `ttl > 1`**, preserving
`src`+`pktid`. An endpoint does not relay **unless configured to** (v1.28): a
mains-powered, fixed endpoint is a natural forwarder, and mask nodes already relay
with BLE_LINK `RELAY` on (`P51`/`P52`, the 2026-10-13 measurement below). A relaying
endpoint runs the same loop, grid and directed rules as a pure relay, takes a grid
slot like one, and MAY emit `!RS`; it keeps originating its own traffic. `TFF`,
`P00` and `P10` do not relay; `F00` does (slot 1 of 3 in the current deployment,
`R11` holds slot 2, and the pre-grid `RBB` is effectively slot 0). Relay loop for each received line:

```
if !startsWith("R|"):        drop            # corruption (§9)
parse → src,pktid,ttl,orig
if src == NODE_ID:           drop            # our own echo
if seen(src,pktid):          drop            # dedup → kills loops
if ttl > 1:                  forward(ttl-1)  # after LBT (§8)
```

### Forward grid and overhear suppression  (v1.26)

Two relays that hear the same frame forward it at the same instant: both finish
LBT on a quiet channel, both key up, and CAD — one symbol wide — never sees a
transmission that starts when its own does. Measured 2026-10-13 (대진대, `P51` and
`P52` both relaying, 350–415 m from the sender): three receivers logged the *same*
five of twenty probes, every relayed copy arriving within one ToA of the other
relay's, PDR 25–30 % at 612 m while the first hop itself was marginal. Hashing cannot
fix it (§8, "assigned, not hashed") and a blocking hold was tried and reverted (§8).
So, as for PONG, the forward is **scheduled into an assigned slot and the radio stays
in receive until then**:

```
fwd_at  = t_rx_end + 1.5 × ToA_rx × r          r = 0 … R−1, assigned, unique
                                                 R = number of forwarders in the deployment
at fwd_at:  LBT (CAD); busy → backoff ≤ ToA_rx/2, re-listen, give up at the next slot
```

- **`r` is a deployment constant** carried in the relay's configuration (BLE_LINK
  v1.5 `GRID <r> <R>`, the shell), like a PONG slot. Two forwarders in one slot are the 2026-10-13
  result again; a deployment MUST assign them before the walk, and the passive panel
  (`!RS` ids, §10) is how a phone checks the count it hears against `R`.
- **Overhear suppression.** While waiting for its slot a relay keeps receiving. If a
  copy of the same `(src, pktid)` with a **lower ttl** arrives — another relay's
  forward — **and it arrives at ≥ −90 dBm**, the pending forward is cancelled: a
  forwarder that close to us covers what we cover, and the second copy would only
  burn its slot. A weak overheard copy (a distant relay) does not cancel, because its
  coverage and ours differ, which is the whole reason there are two relays. Dedup
  (§7) still drops the overheard copy itself; suppression is the one extra bit of
  state — "a forward is pending for this key".
- **The sender's pacing must cover the grid.** With `R` forwarders a frame is on
  the air `1 + 1.5 × R` times before the hop-1 channel is clear for the next one, so
  §8's stream gap becomes `gap ≥ ToA × (1 + 1.5 × R) × 1.3` for a ttl-2 stream; a
  ttl-3 stream whose hop-2 forwards must also land clear paces for the two-hop
  bound below, `ToA × (2 + 4.5 × (R − 1)) × 1.3`. A sender that paces for one
  relay while two are deployed is what the three-frame probe looked like on
  2026-10-13: the second relay's forward landing on the sender's next chunk.
- **Hop 2 is slotted too, after the hop-1 grid.** A frame that arrives already
  forwarded (ttl 2) cannot be scheduled from its own `t_rx_end` in slot `r` alone: a
  slot-0 relay that missed the original and hears slot 1's forward would key up
  while slot 2 is still transmitting the original — the 2026-10-13 collision again,
  one hop later. So it first waits out the hop-1 slots that may still be pending:

  ```
  fwd_at  = t_rx_end + 1.5 × ToA_rx × (R − 1 + r)      ttl_arrived < RELAY_TTL_MESH
  ```

  which over-waits when the copy came from a late slot and is safe when it came
  from slot 0. Worst-case time for a frame to cross two hops is then
  `(2 + 4.5 × (R − 1)) × ToA`. That number is what the deployment's `R` buys and
  costs; keep `R ≤ 4`.
- A relay that is **not** in the grid (older firmware, `r` unset) forwards as before
  — slot 0, immediately after LBT. Mixed fleets degrade to today's behaviour, not
  below it.
- **A DX-LR02 forwarder lacks two of the tools above** (v1.28, `F00`). The AT modem
  has **no CAD**, so it cannot listen before its slot: the slot assignment is its
  only collision avoidance, which makes a unique `r` mandatory for it rather than
  advisable. And it reports **no per-packet RSSI** on the transparent UART, so the
  ≥ −90 dBm overhear test cannot be evaluated: such a relay **never cancels on an
  overheard lower-ttl copy** — cancelling on a weak, distant copy would shrink
  coverage, which is the failure the RSSI gate exists to prevent, while not
  cancelling costs only the slot. The v1.27 directed wait needs no RSSI (any copy
  cancels) and applies unchanged. Its timing reference is the end of the UART idle
  gap (§4, ~20 ms after the radio's RX end), negligible against a 1.5 × ToA slot.

### Directed forwarding for addressed frames  (v1.27)

A flood carries an `!MSG` to every corner of the mesh although only one node wants
it. The full answer is a routing table; the cheap answer, which is all this fleet
needs at 2–4 relays, is one bit of knowledge every relay already has — **its
neighbour table** (§5, `HB` at ttl 1 is direct range by construction):

```
on a forwardable !MSG or !ACK with destination d:
  if d heard DIRECTLY within the last 10 min:   forward in own slot r        (as v1.26)
  else:                                         forward in slot r + R  — after the
                                                whole grid, in its own unique slot
                                                again — and cancel if any copy is
                                                overheard first (no RSSI gate: any
                                                copy means someone nearer to d is
                                                carrying it)
```

So every relay that can actually reach `d` goes in the first `R` slots and every
relay that cannot goes in the next `R`, each still in a slot nobody else holds —
`r + 1` would put a relay that has not heard `d` into the slot of the one that has,
which is the 2026-10-13 collision with a new name. The waiting relay usually hears
that it need not bother. Nothing is dropped on knowledge alone: a relay that has
never heard `d` still forwards if nobody else does, which is the flood this rides
on. The addressed grid is therefore `2R` slots wide; `!MSG` is one frame with a
round-trip wait, so the only thing that budgets it is `rtt_max` above, not stream
pacing. `!ACK` is directed by the same rule toward the original sender.
`HB` ttl 1 and the neighbour table are the only state; a relay without the table
(older firmware) forwards in its own slot as v1.26 and loses nothing but the
saving.

---

## 7. Dedup

Ring buffer of the last `(src,pktid)` keys (`RELAY_SEEN_N`), keyed by FNV-1a hash.
Every node — relays **and** endpoints — dedups. This alone kills loops (a hop
preserves `src`+`pktid`, so a node drops its own echo and the direct-plus-relayed
duplicate copies of one packet). TTL is still needed to keep HB local and bound
flooding.

**Sizing (v1.8).** The historical 48 was justified by SF12 traffic and is now too
small: one article is up to 34 keys and a menu rebroadcast is `count+1` more, so a
single fetch-plus-refresh wraps the ring. Past the wrap a late relayed copy reads as
new — the relay forwards the same packet twice, chat chunks duplicate inside a
message, and a superseded `!GH` can resurface. Required minimum:

| node | `RELAY_SEEN_N` |
|------|----------------|
| relays and routers (forwarders) | **≥ 256** |
| leaf endpoints | ≥ 128 |

1 KB of RAM on an ESP32-S3; the linear scan is irrelevant next to a ≥ 200 ms packet.

---

## 8. Timing — half-duplex is the hard part

A node can't RX while it TXs; a relay can't RX while forwarding. So senders must
pace, and the pager must schedule its reply.

**Multi-packet sender pacing** (so a relay can forward each chunk before the next):
- **Pager:** inter-packet delay = **3× ToA** (`lora_packet_delay`, floor 450 ms).
  The DX-LR02 transmits *during* the delay, so the effective on-air gap = delay − ToA ≈ 2× ToA.
- **T-Deck:** inter-packet delay = **2× ToA + 50 ms** (`getTimeOnAir()/500 + 50`).
  RadioLib `transmit()` is blocking (delays *after* TX), so 2× ToA suffices.

**Range PONG is SCHEDULED, not immediate** (pager). On receiving a `PING`, the
pager schedules the reply for `millis() + ~4× ToA` and fires it **non-blocking**
from `lora_tick`'s idle point (never a blocking `delay()` — that stalls BLE). Two
reasons an immediate reply failed (both → **100 % Range loss with any relay up**):
1. emitted inline in the RX-drain it was swallowed by the DX-LR02's **RX→TX
   turnaround** (OLED showed the PONG but nothing hit the air);
2. it **collided** with the relay forwarding that same PING at the destination,
   and the relay (busy forwarding, half-duplex) never heard the PONG to bridge it.
Waiting ~4× ToA lets the relay(s) finish forwarding → the direct PONG lands on a
clear channel and the now-idle relay can also relay it (hops=1).

**Stream pacing must be airtime-honest (v1.8).** The interval between packets of a
multi-packet stream is

```
gap ≥ 3 × ToA(actual frame, envelope included) × 1.3
```

The old "≈1.5 s" for `!GD` was computed from the 60 B payload and ignored the ~19 B
envelope: a real 79 B frame is 525 ms, so ttl=3 costs 1 576 ms — **more than the gap
itself**, i.e. the stream asked for 105 % of the channel. The ×1.3 headroom is not
slack: it is the reservation that lets `!AL` and L0 traffic through a running stream.

**Reply ttl is hop-adaptive (v1.8).** A router answering `!GQ`/`!GL` derives the
requester's distance from the ttl the request arrived with:

```
hops      = RELAY_TTL_MESH − ttl_arrived
reply_ttl = hops + 1
```

A directly reachable requester is served at ttl=1 — one third of the airtime — while
a 2-hop requester still gets ttl=3. Flat ttl=1 would be cheaper still but breaks the
service: the request travels 3 hops and the reply would never come back.

**…but "arrived direct" is not "reachable direct" (v1.22).** The rule above reads
the request's ttl and nothing else. A request that crawled in on the direct path
at −110 dBm still arrives with `ttl_arrived = 3`, so the router answers at ttl=1 —
and a ttl=1 reply is the one frame in this protocol **no relay may carry**. The
requester's own transmit had relay cover (its relayed copy reached the router at
−88 dBm, ttl=2); the reply is denied it. Measured across one floor (2026-09-11,
E01 → T-Deck): every pull arrived direct at −110 … −114 dBm and was answered at
ttl=1; one 20-chunk page needed seven `!BQ`/`!BN` rounds, and each `!GL` menu
came back 2 of 4 headlines. In the same minutes the Range `PONG` (ttl=3) from the
same router reached the same device via a relay 5 times out of 10. When the
direct copy of a request died and only the relayed copy arrived, the router
answered at ttl=2 and every one of those replies was received.

So the reply ttl MUST also honour link margin:

```
reply_ttl = hops + 1
if rssi_rx < −95 dBm or snr_rx < 5 dB:  reply_ttl = max(reply_ttl, 2)
```

A reply at ttl=2 costs one forward per relay in range and buys the relay cover
the requester already had. A router that also keeps the relayed duplicate of a
request (§7) MAY use "heard this request twice" as the same signal — the duplicate
is proof a relay covers that requester — but the RSSI rule needs no extra state.

**A request is never answered immediately** — the requester is still turning
its radio around, and §8's Range PONG measurement (100 % loss when inline)
applies to every request/reply pair, not only to PONG. Hold for **4 x ToA of
the packet just received** before the first frame of the answer.

Worth stating explicitly because it used to be free. A router driving its radio
through a serial modem at 20 ms/byte had more than a second of accidental delay
in the write path; a router driving an SX1262 over SPI has none, and answering
a `!BL` 0.43 s after it landed produced a reader that asked three times and
displayed nothing — the `!BC` that defines the revision arrived during the
turnaround, so every `!BT` after it was parked in a hold buffer and never
applied. (2026-08-16)

**Deferred replies use deterministic slots (v1.8).** Every reply that many nodes may
send at once (`!FS` to a `*` GET, `!GN`, later `!SR`) uses

```
delay = hold + slot × ToA_rx + jitter
  hold   = 4 × ToA_rx                    # ToA of the RECEIVED packet
  slot   = FNV1a(node_id) mod N          # N: !FS = 8, !GN = 16, !SR = 64
  jitter = random(0 … ToA_rx / 2)
```

Pure random jitter collapses as soon as three nodes share a window; hashing the node
id gives each node its own slot, so a fleet-wide query does not turn into a pile-up.
**"4 × ToA" always means the ToA of the packet just received**, never of the reply.

**Range PONG grid (v1.21).** PONG is the one deferred reply whose responders are
few, fixed and known in advance, so it does not use the hash: infrastructure nodes
carry an **assigned** slot number in their configuration and

```
pong_at = 4 × ToA_rx + 3 × ToA_rx × slot        # slot = 0 … S−1, assigned, unique
```

Three findings from the 2026-09-10/11 bench runs fix the three numbers:

- **3 × ToA spacing, not 2.** With 2 × ToA a slot is exactly one PONG (ToA) plus
  one relay forward of the previous slot's PONG (ToA): zero guard. P11 answered
  2/33 PINGs that F00 also answered and 7/14 that F00 did not — the relay's
  forward of F00's PONG was landing on P11's slot. At 3 × ToA the same pair went
  to 44 both / 11 / 6 and the damaged frame at +2.0 s disappeared (28/47 → 3/68).
- **Assigned, not hashed.** `FNV1a mod 8` puts two of five nodes in one slot with
  p = 0.79. P10 and P11 shared a slot for two days and were heard 1–5 % of the
  time each at −12 … −19 dBm; the collision was invisible to both senders and
  only a third receiver's per-seq table showed it.
- **The PING cadence MUST cover the grid.** The last slot answers at
  `(4 + 3 × (S−1) + 2) × ToA_rx` after the PING left (the +2 is the PING's own
  air time and the PONG's). With S = 8 and a 30 B PING that is 6.9 s; at a 5 s
  cadence PING N+1 left before slot 6 answered PING N (at 6.1 s), and a responder holding one
  pending PONG dropped the older one: P10 answered 13 % at 5 s and 86 % at 10 s
  with no firmware change in between. **A sender MUST NOT ping faster than the
  grid it is asking into**, and a responder MAY hold only one pending PONG.

The grid is short because the responder set is (§10): four infrastructure nodes at
30 B are `(4 + 9 + 2) × 0.255 s = 3.8 s`, which a 5 s cadence covers.

`S` is a deployment constant and the **sender** must know it too — the cadence floor
is computed on the pinging device, so `S` is configured there alongside the slot
assignments on the responders. The passive panel (§10) is the sanity check: a sender
that hears more distinct `!RB`/`!RS` ids than its `S` has a stale config and SHOULD
widen its cadence to the count it actually hears.

**Relay LBT (listen-before-talk).** `scanChannel()` (CAD) before every forward;
transmit only on `RADIOLIB_CHANNEL_FREE`; short backoff + re-listen. **Do NOT** add a
*blocking* pre-forward hold on the relay — a hold that parks the task makes the
relay deaf during a burst and drops the sender's next chunk (tried, reverted).
**A scheduled slot is not a hold (v1.26):** the relay stays in receive until its
§6 grid slot, forwards from the idle point exactly as a Range PONG is fired, and
keeps hearing — and dedup-dropping, or overhear-suppressing on — everything that
arrives meanwhile. The two rules are the same rule: never block the receiver.

---

### 8a. Beacon deferral — streams reserve, beacons yield (v1.15, live)

Measured on 2026-08-21, E00 ⇄ TFF: periodic telemetry (`CS`) went out every
~10.4 s while an 8 s voice note occupies ~10 s of channel — so on average
**1.6 beacons landed inside every long note**, and the beacon source arrived
12–16 dB hotter than the note's chunks, winning every capture. Two of the four
damaged frames in that day's burst carried its signature. This is structural,
not bad luck.

The fix is one rule, because the protocol already carries everything it needs:
every long stream **announces itself before transmitting** — `!VA` (n, codec,
dur), `!GR` (n), `!BR` (n) — and those announces flood further than the streams
they precede.

**The rule.** A node that hears a stream announce SHOULD defer **beacon-class**
transmissions — `HB`, `CS`, `!RB`, and any other periodic unsolicited frame —
for the stream's estimated airtime:

```
reserve_s ≈ n × ToA(full frame) × (1 + 1.3 × ttl)      initial estimate
```

and while the stream is audibly in progress, each received frame of it
**renews** the reservation by `3 × ToA(that frame)`. Renewal, not just the
precomputed window, is what makes this robust: a stream paused by an alert
(§4.5-style yield) holds its reservation only while it is actually resuming.

**Bounds, all MUST:**

- **A beacon defers at most one of its own periods.** If deferral would push a
  beacon past a full period, send it anyway. This is not politeness — it is the
  **denial-of-service boundary**: announces are unauthenticated (DOCTRINE D5),
  so without this cap a forged stream of `!VA` lines silences every beacon on
  the mesh indefinitely. With it, the worst an attacker buys is halved beacon
  cadence.
- **`!AL` never defers and is never deferred to.** An evacuation instruction
  outranks anybody's stream, in both directions.
- **Replies and repairs never defer.** They are part of a stream's own
  protocol and §8 already times them.

Nodes that do not implement this behave exactly as today — the rule is purely
additive, needs no new frame, no negotiation, and no shared state.

**Priority, stated once:** the only ordering this protocol needs is
*alerts preempt everything; long streams reserve; beacons yield*. Importance
decides only who never defers (`!AL`). Everything else is decided by **length**,
which is the actual physics: a 4-chunk note fails as `(1-p)⁴` while a beacon
fails as `(1-p)`, so the long transmission is always the one worth protecting,
and short traffic (chat, single frames) neither needs nor gets a reservation.

#### Alternatives considered (and where they belong)

Same-channel orthogonality in CSS has exactly three axes, and two of them are
**logical channels** with the same cost structure as a frequency split:

| axis | isolation | catch |
|---|---|---|
| **time** (this rule) | total, while respected | needs nothing — **chosen** |
| SF split (beacons at SF10) | −16…−25 dB quasi-orthogonal | invisible to a single-demod receiver; CAD only sees its own SF |
| IQ inversion | ~20 dB | same, and not exposed on DX-LR02 AT modules |
| frequency split | ~60 dB+ | same, plus a new row in the flag-day table |
| sync word | **none** — post-demod filter only | energy still collides; not an orthogonality axis |
| same-SF SIC (Choir etc.) | — | SDR-class receivers; research |

A single SX126x demodulates one (frequency, SF, IQ) tuple at a time, so every
axis except time requires either a rendezvous schedule (the clock-sync problem
TDMA has) or dedicated receive hardware. **Time is the only orthogonality a
single-demodulator fleet gets for free.**

If beacon traffic ever grows until deferral means chronic starvation, the
growth path is an **asymmetric logical-channel split**: beacon sources transmit
on a second logical channel and never listen there (no rendezvous needed), and
the router grows a second receive radio. Between the two variants, the SF split
is the better fit for this fleet — the DX-LR02 already changes SF via
`AT+LEVEL` at boot, the frequency row of the §2 flag-day table does not move,
and with measured levels (interferer −40 dBm, victim −53 dBm) an accidental
overlap still leaves ~3 dB of margin at inter-SF isolation where same-SF
capture kills the frame outright. Single-radio frequency hopping is rejected in
either case: the retune is sub-millisecond but the rendezvous is a clock-sync
problem, and it makes the one parameter whose mismatch is silent — §2 —
dynamic.

## 9. Corruption handling (CRC per node)

**State as of v1.28.** PHY CRC is enabled one node at a time (§2) and the fleet is
partway through. Transmitting **with** CRC: `TFF` and the pagers (2026-09-14), `F00`
(2026-10-28, `AT+CRC1`), `R11` (2026-11-03, `AT+CRC1`), and — unintentionally, since their first Zephyr build
(2026-08) — the ME25LS02 anchors `P10`–`P17` (BLE_6_lora_combo): Zephyr's
`lora_modem_config` enables CRC unless `packet_crc_disable` is set, that firmware
never sets it, and its `RF_CRC_ON false` only feeds the airtime formula, which
therefore under-counts each of its frames by the 2 CRC bytes. Still **without**: the
XIAO mask nodes `P50`–`P5F` (BLE_6_lora_combo-seeeed, which does set
`packet_crc_disable = !RF_CRC_ON`) and `RAA`/`RBB` (heltec-relay). Their sources give
one reason — *"off until the DX-LR02 retires"* — and that reason is gone: the
DX-LR02 can set CRC, both DX-LR02 nodes (`F00`, `R11`) have, and CRC was never a flag
day anyway (the anchors have been the unplanned proof for two months). Each can
switch with a reflash of that node alone.

**Swapping a DX-LR02 module.** The module keeps LEVEL and CRC in its own flash, and
a replacement arrives at factory values — LEVEL 0 (**SF12**) and CRC off — so it is
silently deaf to the SF9 mesh. A host that records "already configured" for itself
must re-apply on a swap (`F00`: serial `k`, which re-runs the AT session and checks
`AT+CRC` back). Measured 2026-10-29: the second `F00` module reported nothing heard
until re-configured.

The rest of this section describes frames from nodes that have not switched.

Without CRC a collided/garbled packet is **not** rejected by the PHY. All
real traffic is `R|`-wrapped, therefore any received line that is **not** a valid
`R|` frame is **dropped** in `*_rx_dispatch` (else a mangled relayed copy pollutes
the `[SOF]..[EOF]` frame), and since v1.8 the ttl/src grammar check of §4 rejects a
further class of damage. The T-Deck also runs a short RX drain loop for SF9 bursts.

**What this does *not* catch.** The `R|` magic is two bytes and LoRa damage is
typically a symbol burst in the middle of a packet, so **a frame with an intact head
and a corrupted middle passes as valid**. A damaged `pktid` changes dedup identity;
damaged L2 chunk text is appended to a chat message unnoticed. Frame-level integrity
is deliberately left to the PHY CRC (DOCTRINE D2) rather than re-implemented in the
application layer. The ≤ v1.27 plan put it in a v2.0 flag day with the DX-LR02's
retirement; there is no flag day (§2), so what remains of D2's deadline is
practical — **every transmitter switched before mask leaves ship in volume**, since
reflashing hundreds of deployed nodes is the cost, not deafness. Until a node has
switched, `!GR`'s document crc32 (§5) is the integrity guarantee that actually
matters for its content.

---

## 10. Range test & hop counting

The Range app sends a `PING` (10 s default, 5 s, or 2 s walk — the 2 s mode is
**addressed `PING` only**, since even a four-responder broadcast grid is 3.8 s and
§8 forbids pinging faster than the grid) and scores what comes back. It measures **reachability of the infrastructure from where the device is**,
which fixes who answers and how the numbers are kept.

**Who answers (v1.21).** A broadcast `PING` (no `<dst>`) is answered **only by
nodes that emit `!RB` or `!RS`** — routers and relays. Fans, pagers and other
devices stay silent. A `PING` with a fourth field `<dst>` is answered **only** by
that node, whatever its role. This is what keeps the reply grid (§8) short and the
airtime per PING bounded by the deployment, not by the number of people carrying
a device: every extra responder is one more PONG plus one forward per relay.

**An addressed `PING` is also a wake-up (v1.23).** A node that deep-sleeps between
its beacons (the vehicle plane, §5) treats a `PING` carrying its id as the signal
to stay awake — 30 min of ordinary reachability after the `PONG`. Senders that
want to talk to such a node ping it first; a broadcast `PING` does not wake it,
by the rule above.

**Scoring is per responder, per seq (v1.21).** The old "loss = PINGs with no PONG
by the next PING" produced one number for a mesh that now has four things
answering, and the next-PING rule read a PONG parked behind a chat frame (§5
v1.19, ≤ one frame) as loss. A receiver keeps, for every responder id it hears,
its own count, hop mix and RSSI, and every seq carries its own deadline:

```
deadline = (1 + 4 + 3 × (S−1) + 1) × ToA_ping + one parked frame + slack
```

A PONG after the deadline is counted `late`, never discarded, and never undoes the
miss — the number has to stay honest about the cadence it was taken at. A miss is
classified from the receiver's own log: **self-inflicted** if its own TX overlapped
the reply window, **channel-busy** if it heard someone else's frame there, **silent**
otherwise.

- **Dedup per (src, seq):** envelope dedup already collapses relayed copies, so what
  reaches the app is one PONG per responder per seq — the unit the stats want.
- **Hops** = `RELAY_TTL_MESH − ttl` of the received PONG → `0 = direct`, `1`, `2`.
  This assumes the origin sent at `RELAY_TTL_MESH`. A ttl=1-by-design line (HB,
  `!RB`, `!RS`) received at ttl=1 is direct; a receiver that logs hops MUST log the
  raw ttl beside it, because the hop count is an interpretation and the list of
  ttl=1 types goes stale (router replies to addressed pulls are ttl=1 too).
- **Passive panel.** Router `!RB` beacons carry RSSI every 60 s and relay `!RS`
  beacons carry heard/fwd/drop: link quality and forwarder health with no PING at
  all. A Range display SHOULD show these whether or not TX is on.
- **Log rows** (T-Deck SD rxlog): the PING is its ordinary `tx` row (with ToA),
  `pong <len> <rssi> <snr> <src> h<hops> t<ttl> seq <n> [late] <lat>,<lon>`,
  `miss 0 0 0.0 seq <n>`; `gps` rows every 5 s while Range is open, `rtc` rows on
  every clock sync so a file logged with millis only can still be placed in time.

**Why the second field of `PONG` is the responder.** `PONG\t<seq>\t<id>` names
the node that answered, not the node that asked — a receiver filtering PONGs by
"is this my test?" on that field throws every reply away (it did, for one whole
run). The seq is the only handle; a PONG for a seq the receiver never sent is
another node's test.

**PONG carries the responder's receive margin (v1.26).** `PONG\t<seq>\t<id>\t<rssi>\t<snr>`
— the RSSI and SNR at which the responder heard the `PING`. The pinger already
measures the PONG; with the two optional fields one addressed ping yields **both
directions** of the link, which is what a crew placing a relay needs to know and
what no amount of one-way RSSI tells them (2026-10-13: a 41 m link read −94 dBm on
one side and the other side was never measured, so a bad antenna was found a day
late from the CSVs). Receivers split the first **four** tabs; the fields are
optional and a two-field PONG stays valid. RX first, TX second, as always.

**Link check (v1.26).** Before a walk, two nodes at their intended spots exchange
addressed `PING`s (10 s cadence, 10 each, alternating) and both phones read the
per-seq table: success count, RSSI/SNR each way, hops. **A hop that does not show
≥ 10 dB of margin both ways — about −100 dBm / SNR ≥ 0 at SF9 — is not a hop**; move
the relay before measuring anything else. This is the procedure the 2026-10-13 run
skipped, and its first hop was at −107 dBm.
---

## 11. Where to change things

| change | edit | then |
|--------|------|------|
| PHY (freq/SF/BW/CR/…) | `src/lora_rf.h` (all 3 repos, byte-identical) | reflash all; re-AT DX-LR02 if SF/CR/freq |
| envelope / TTL / dedup | `src/relay.h` (all 3 repos) | reflash all |
| message formats / timing | endpoint TX/RX (`t-deck-os/src/main.cpp`, `pager-lora-qwerty/lora.cpp`) | reflash the endpoints |
| relay behavior | `heltec-relay/src/main.cpp` | reflash relays |
| TX power / radio init (PA current limit, power setting) | each node's radio init | reflash, then re-measure (§2 Conducted TX power check) |
| news / system frames the router sends or answers (`!GA`/`!GH`/`!GD`, `!GQ`/`!GL`) | `BLE_6_lora_combo/edge-router/edged.py` | restart the daemon — no flashing |

Repos: **t-deck-os** (GitHub), **pager-lora-qwerty** (local), **heltec-relay**
(local), **BLE_6_lora_combo/edge-router** (local, Python on the Pi). Identify boards
by MAC (`esptool read-mac`) before flashing — port names are not stable.

---

## 13. Current limits & accepted risks

Written down here rather than left in the historical document, because limits that
only live in a superseded file stop being read.

**Undetected today**
- Frame-internal corruption (§9) — in frames from nodes that still transmit without
  PHY CRC (the XIAO mask nodes `P50`–`P5F` and `RAA`/`RBB` as of v1.28).
- Chat (L2) chunk reordering when direct and relayed paths are both alive; `!GD`
  solved this with explicit `i`/`n`, the chat path has not adopted it yet. Since
  v1.27 the acknowledged path is `!MSG` (one frame, no chunks); L2 chat stays the
  unacknowledged, multi-frame, everybody-sees-it path.

**Accepted deliberately** (DOCTRINE D5 — availability outranks authentication)
- **Alerts, cancels and news are unauthenticated.** Anyone matching the PHY can
  forge `!AL`, `!GA`, or a cancel; replay is possible. Accepted because in a real
  incident the site is under physical control by responders, and the dominant
  failure mode is RF reach, not forgery. `!AL` reserves `keyid` so signatures can be
  retrofitted without a wire change.
- **Actuator writes (`!FAN`, `!SYS`) are ungated.** They are marked gate-eligible;
  enforcement is scheduled with the badge layer (v2.x). This is a peacetime product
  safety question, not a disaster one.
- **Scale bound**: naive flood + dedup/TTL, with v1.26's slotted forwards and
  RSSI-gated overhear suppression (§6) and no routing. Sized for one
  building with a handful of forwarders; the downlink cost is independent of how
  many leaves listen, and the uplink is what must stay slotted (DOCTRINE D3).

---

## 12. Changelog

- **v1.31 · 2026-12-09** — **§5 Time plane: host clock and a 300 s cadence.**
  `P10` (anchor, Pi edge router beside it) sent no `!TM` after a reboot until a phone
  connected — its clock came only from the BLE `TIME` verb and lived in RAM — while
  the Pi next to it had NTP all along. Now: a node takes `time <epoch_s> [G|N|P]`
  over serial (`pager time` on Zephyr), the host pushes `N` on link-up, on every
  node boot and hourly, only while it is itself synchronised; a phone's `P` does
  not overwrite an `N` younger than 7200 s. A direct clock (`G`/`N`) beacons every
  300 s + jitter (was 600 s for all); `P`/`R` stay 600 s. Adopting without
  re-reporting is declared conforming; `lora-fan-control` does exactly that.
  No wire change: minor.
- **v1.30 · 2026-11-20** — **§2 Conducted TX power check.** Measured on the bench
  (node → 50 dB → Airspy Mini): the T-Deck put out ≈ +13 dBm at settings 14, 17 and
  22 alike, because RadioLib's `begin()` leaves the SX1262 PA current limit at 60 mA;
  at 140 mA the setting is what comes out (21.7 dBm at 22). Every RadioLib SX1262
  node shares the call, so every pre-v1.30 range figure and the SOS profile's "module
  maximum" on those nodes were ≈ +13 dBm. The DX-LR03's `AT+POWE` steps are not the
  vendor's table (saturated from step 7, lowest at step 3, step 16 low); the
  DX-LR02's argument is not dBm (22 → ≈ 21.4, 14 → 11.4, steps 0–3 below 0 dBm, same
  fold as the LR03), so its legal step is 14. Adds the
  rig, the method, `tools/txpower.py`, the serial bench hooks `p`/`i`/`k`, the
  measured tables, and three MUSTs: `setCurrentLimit(140)` after every `begin()`, the
  legal setting taken from the measured table, and range figures that state the
  measured output. Fixes: t-deck-os #2, pager-lora-seeeed #1, heltec-relay
  (local branch). No wire change: minor.
- **v1.29 · 2026-11-03** — **§1/§3 `R11`, a DX-LR02 pure relay.** The old second
  `F00`-class board (`F01`) is now a solar-powered class-`R` relay: the same
  lora-fan-control firmware built with `NODE_UNIT=1`, fan, buzzer, OTA, chat and
  `!FS` compiled out, `!RS` every 300 s and a `PONG` to a broadcast `PING` its only
  frames under its own id (§1's two exceptions). The §3 `R` row no longer names
  only the Heltec. Grid: `R = 3`, `F00` slot 1, `R11` slot 2, `RBB` (pre-grid)
  effectively 0. `R11` transmits with CRC (§9). Like `F00` it is a **DX-LR02
  forwarder** (v1.28: no CAD, no overhear cancel), so its slot is its only
  collision avoidance. Roster only, no wire change: minor.
- **v1.28 · 2026-10-29** — **§2 PHY CRC is per frame, not a flag day; §6 an
  endpoint may relay.** The spec had CRC **off** fleet-wide, pinned to the DX-LR02
  and scheduled for a v2.0 flag day at its retirement (§9, DOCTRINE D2). Two of
  those premises were wrong. *CRC is not a flag day*: the explicit header carries
  the CRC-present bit, so receivers check per frame whatever their own setting —
  the code knew this from 2026-09-14 (t-deck-os `c025ab7`, T-Deck and pagers
  switched), the spec never caught up. *The DX-LR02 is not modem-fixed*: the vendor
  guide (§5.5) has `AT+CRC`, `AT+CR` and `AT+SF`; only the preamble (8) and the
  absence of CAD are fixed. Crossed configurations work in both directions: the
  XIAO `P50` (CRC off) and the ME25LS02 `P10` (CRC on — see below) have exchanged
  frames daily since 2026-10-06; `F00` (DX-LR02, `AT+CRC1`, verified by `AT+CRC`
  read-back) and `P10` exchange frames since 2026-10-28. So `F00`, the last DX-LR02,
  now transmits with CRC. Found while writing this: the ME25LS02 anchors `P10`–`P17`
  have transmitted with CRC since 2026-08 by Zephyr's default (their `RF_CRC_ON
  false` only fed the airtime formula). The stated blocker for the XIAO mask nodes and
  `RAA`/`RBB` (*"off until the DX-LR02 retires"*) is gone; each switches with its own
  reflash.
  §9 records who has and has not, and that a **swapped DX-LR02 module arrives at
  SF12 / CRC off** and is silently deaf until re-configured (seen 2026-10-29).
  **§6** stops saying endpoints never relay — mask nodes already did with BLE_LINK
  `RELAY` (`P51`/`P52`, 2026-10-13). A configured endpoint relays under the same
  loop, grid and directed rules, takes a slot, may emit `!RS`, and stays listable
  because it originates as an endpoint (§1 now scopes "relays originate nothing"
  to class `R`). `F00` relays in slot 1 of 2. A **DX-LR02 forwarder** has no CAD
  (so its slot is its only collision avoidance) and no per-packet RSSI (so it never
  cancels on an overheard lower-ttl copy; the directed wait, which needs no RSSI,
  is unchanged). Additive and backward compatible: minor.
- **v1.27 · 2026-10-14** — **§5 addressed messages `!MSG` / `!ACK`**: one-frame
  unicast (`dst`, per-sender `mid`, ≤ 40 B text) with an end-to-end receipt; the
  destination acknowledges every copy after the §8 hold with a ttl that honours link
  margin (v1.22) and shows each `(src, mid)` once; the sender retransmits with the
  same `mid` and a new `pktid` up to three sends, then reports *undelivered*.
  **§6 directed forwarding**: a relay forwards an addressed frame in its own slot if
  it has heard the destination directly in the last 10 min, else in slot `r + R` —
  after the whole grid, still a unique slot — and only if no other copy was
  overheard. No envelope change, no routing, no route
  discovery — DOCTRINE D3/D4 stand: broadcast stays unacknowledged, routing (if
  ever) belongs to the fixed inter-floor backhaul. Why now: the 2026-10-13 run
  showed the fleet cannot tell "it reached that person" from "it was transmitted",
  and `04-collision-avoidance.md` had already found ACK + 3 sends to be the largest
  delivery lever (24×). Why not routing: a 2–4-relay mesh of walking people changes
  shape faster than any route lives, and what failed in the field was link margin
  and relay collisions (v1.26), not flood cost.
- **v1.26 · 2026-10-14** — **§2 SOS profile**: SF12 / CR 4/8 / 64-symbol preamble /
  CRC on / **module maximum power** (the one stated exception to "regulation
  outranks doctrine", DOCTRINE D6), L1-only traffic, entered by a three-copy `!EM`
  announce and left on each node's own clock after `hold_min`; nodes that missed
  the announce find it by a 2 s CAD scan on the SOS parameters (SX126x only — the
  DX-LR02 pagers switch on `!EM` alone). **§6 forward grid**: a relay forwards in an
  assigned slot `1.5 × ToA_rx × r` while staying in receive, cancels the forward if
  it overhears another relay's copy at ≥ −90 dBm, and the sender's gap grows to
  `(1 + 1.5 × R) × ToA × 1.3`; §8's hold ban is restated as a ban on *blocking*. **§5
  `!TX`** field probe (one frame, never an L2 body), **`!SOS`** distress call
  (repeated every 60 s, `alarm` letter per event, ≤ 20 B text). **§10** `PONG` may
  carry the responder's RSSI/SNR; a link-check procedure before every walk.
  Triggered by the 2026-10-13 대진대 run: 116 m direct 95 %, 612 m over two relays
  30 %, both relays forwarding on the same instant, the first hop at −107 dBm.
- **v1.25 · 2026-10-08** — **§3 id allocation and node classes**: `P01`–`P09`
  vehicle pagers, `P0A`–`P4F` and `P50`–`P5F` mask nodes (every nRF54L15
  board), the letter `P` read as "personal", classes advertised by
  `hello.kind` / the status plane and only inferred from the id as a fallback.
  Written down because the phone client had to guess which card to draw and
  guessed wrong for `P10`/`P11` on firmware without `kind`. Also **Time plane `!TM`** (§5). A node with a set clock
  (GNSS, NTP, the phone over BLE) reports Unix time, its source, the age of the
  sync and its local offset at ttl 3 every 600 s; receivers adopt by source
  quality (`G` > `N` > `P` > `R`), re-report as `R`, and use it only to stamp
  logs and `age_s` fields — nothing that gates behaviour depends on it. Fills
  the gap the envelope leaves on purpose: no timestamp in §4, so a pager's SD
  log and the edge router's history could not be placed in time without a
  cable. Minor.
- **v1.24 · 2026-10-07** — **Position plane `!POS`** (§5). An endpoint reports
  its own position — from the phone attached to it, its GNSS, or a hand entry —
  with accuracy, fix age and a floor token, at ttl 3, 300 s when still and
  within 60 s after moving 25 m, plus one on demand. Motivated by the mask-
  mounted personal node: every plane said what a node measures and none said
  where the person carrying it is. Minor: unknown `!` types drop silently.
  Implementation: `BLE_6_lora_combo-seeeed` (sender), `v-mesh-coordinator`
  (phone fix source and map consumer).
- **v1.23 · 2026-09-23** — **Vehicle plane `!CAR`** (§5) and **addressed `PING`
  as wake signal** (§10). A car-mounted endpoint (`P01`) beacons cabin
  temperature/humidity/pressure, battery mV, uptime and neighbour count with
  `P`/`D` state and `H` (overheat) / `L` (low battery) flags, at ttl=3 so the car
  park reaches the building; 300 s awake, 180 s per sleep wake, off while driving.
  Parked it deep-sleeps with the SX1262 in RX duty cycle, wakes on DIO1 for any
  frame, and stays up 30 min on an addressed `PING`, an L2 message or a BLE
  connection — reusing v1.21's `<dst>` field rather than adding a frame. Minor:
  unknown `!` types drop silently on every other node. Implementation:
  `pager-lora-seeeed/pager-vehicle`; the edge router observes it (`state.cars`).
- **v1.22 · 2026-09-11** — **Reply ttl honours link margin** (§8). The v1.8
  hop-adaptive rule derived the reply ttl from the request's arrival ttl alone, so
  a request that barely made it on the direct path (−110 … −114 dBm, one floor
  down) was answered at ttl=1 — the one ttl no relay may forward — while the
  requester's own frame had reached the router a second time via a relay at
  −88 dBm. One 20-chunk book page took seven rounds; every headline menu arrived
  2 of 4. The Range `PONG` at ttl=3 from the same router crossed the same floor
  via a relay 5 times in 10, and the replies the router did send at ttl=2 (when
  only the relayed request copy arrived) were all received. Rule: below −95 dBm
  or 5 dB SNR on the request, reply at ttl ≥ 2. Router-side change only; devices
  need nothing. Numbered after #24 (v1.21).
- **v1.21 · 2026-09-11** — **Range: infrastructure responders, assigned 3×ToA
  grid, cadence ≥ grid, per-responder scoring** (§8, §10, §5 fan rule, L0 `PING`
  gains an optional `<dst>`). Four bench runs on 09-10/11 with a third receiver
  (T-Deck SD log) keeping a per-responder, per-seq table found, in order: P10 and
  P11 in one hashed slot (heard 1–5 % each at −12 dBm, invisible to both senders);
  a 1×ToA grid with zero guard; a 2×ToA grid that a relay's forward of the previous
  slot still trampled (P11 19 %); a 3×ToA grid that fixed it (P11 74 %, the +2.0 s
  damaged frame 28/47 → 3/68); and then P10 at 13 % on a 5 s cadence versus 86 %
  at 10 s with no firmware change, because slot 6 answers at 6.2 s. The grid is
  therefore assigned (no hash), 3×ToA, and the cadence MUST cover it; and it is
  short because only routers and relays answer a broadcast `PING` — a fan or
  pager answers only when addressed. Scoring moves from "one loss number by the
  next PING" to per responder with a per-seq deadline, so a reply parked behind a
  §5 frame is `late`, not lost, and a miss is classified from the receiver's own
  log. Records that `PONG`'s id field is the responder, which one implementation
  used as a filter and thereby discarded every reply for a run. Numbered v1.21
  because #23 holds v1.20.
- **v1.19 · 2026-09-08** — **Pull addressing per plane, and frame
  exclusivity** (§5). Two rules for two things the fleet hit that the spec
  permitted; neither changes the wire format. (1) A pull is addressed to the
  strongest router **whose `caps` carries that plane's letter**, `*` when none
  does, with a self-contradictory beacon (`caps` claiming `N` while
  `news_rev = -`) demoted inside that plane but never excluded — a capable
  router that has not fetched yet would otherwise be exiled forever. Home
  selection stays RSSI-only on purpose: demoting home for empty news moves the
  device off its strongest **alert** path, which is the plane this protocol
  exists for. Observed 2026-09-08: `P10` beaconed `NBA` while holding no news,
  won every T-Deck's home slot on signal, and answered none of their `!GL`.
  (2) Between its own `[SOF]` and `[EOF]` a node transmits **nothing else**:
  inside an open frame a bare line *is* user text by §5's own rule, so a
  receiver cannot tell stray telemetry from a typed chunk and no receiver-side
  repair is possible. `P10`'s periodic `CS` line landed inside its own frame
  and was delivered as part of the message. (3) And because a **lost `[EOF]`
  pollutes identically, with no misbehaviour at all**, receivers MUST expire an
  open frame on an idle timer (20–30 s recommended) and SHOULD deliver the
  partial text marked rather than drop it. The T-Deck's TX queue drained in
  ~16 s against an 8 s per-frame wait, so a `[SOF]` could go out and its
  `[EOF]` be discarded with nothing anomalous on the air — sender discipline
  is necessary and not sufficient. (4) Nor is it sufficient against *other*
  senders: reassembly MUST be keyed on the envelope `src`, since a single
  file-scope buffer splices B's bare line into A's open message with neither
  node misbehaving. Also stated rather than implied: `A` is not
  an addressable plane (alerts are pushed; there is no `!AL` request frame to
  carry a router field), and a router SHOULD persist what it advertises, since
  a cache that dies on reboot turns an honest router into a silent one.
- **v1.18 · 2026-09-07** — **Fan plane: document what already ships** (§5).
  `lora-fan-control` has implemented `!FAN … OTA` and `!FAN … HUNT` since the
  fan plane went live, and answers them with `!FO` and `!FH`, but the spec listed
  only `SET`/`GET` and neither reply frame. The gap had a cost: the edge router's
  `/fan` endpoint was written from the spec, so it could only build `SET`/`GET`
  and there was **no way to arm a deployed fan node's OTA without a serial
  cable** — the router had to be patched (BLE_6_lora_combo#3) once the verbs
  were found in the firmware. Registers the two verbs and the two frames, and
  states the constraint that made `OTA` look broken: **`!FO` MUST take the §8
  reply slot like `!FS`.** An implementation that broadcast it immediately from
  inside its receive path lost it six consecutive times on a relayed link while
  the deferred `!FS` from the very same command arrived every time — the window
  was armed, only the confirmation vanished, which reads as "the node ignores
  OTA". Also records that `OTA` is unauthenticated like every other actuator
  write (§13) and is the first verb a future badge layer should gate. Purely
  descriptive of shipped behavior, so this is minor.
- **v1.17 · 2026-09-01** — **Relay observability** (§1, §5). Records the
  operational consequence of §1's "relays originate nothing": no monitoring tool
  can list a relay, and a blank relay row is conformance rather than a fault —
  the edge-router dashboard's missing relay entries were read as an outage
  twice. Adds a table of what an observer can and cannot establish (some relay
  alive: yes, via `ttl < RELAY_TTL_MESH`; which relay: no, the envelope carries
  the origin's `src` by design). **Corrects VOICE.md §4.3** from `ttl > 0` to
  `ttl > 1`: the two planes were counting `ttl` differently — remaining
  *forwards* vs remaining *transmissions* — so §10's hop formula was off by one
  for every relayed voice chunk, and worse, a ttl=1 personal note was forwarded
  at ttl=0 into a fleet that discards ttl=0 as damage (§4.2's clamp is enforced
  on receive), spending ~9 s of channel per note on frames nobody could accept.
  Both planes now count transmissions; voice reach drops from a theoretical 3
  relay hops to 2, which needs a third forwarder to be observable at all.
  Registers
  **optional** `!RS` relay status — ttl=1, L1 (never `HB`,
  which would put an unaddressable node into every endpoint's neighbour table),
  beacon-class under §8a, off by default. Additive and optional, so this is
  minor.
- **v1.16 · 2026-08-24** — **Line terminator rule** (§4, PR #19). Receivers
  MUST strip trailing CR/LF/NUL before parsing and MUST NOT depend on a
  terminator to frame — transparent-UART receivers frame on the idle gap
  (≥ ~20 ms at 9600 baud vs ~1 ms intra-frame). Two measured incidents:
  `[SOF]\n` orphaning every T-Deck chat line (2026-08-15), and E00→F00
  packets concatenating into one line at the fan controller (2026-08-16).
- **v1.15 · 2026-08-21** — **Beacon deferral** (§8a, PR #18). Streams reserve
  the channel (`!VA`/`!GR`/`!BR` imply an airtime estimate, stream frames
  refresh it); autonomous beacons (`HB`, `CS`, `!RB`) yield, capped at one own
  period — the un-authed-announce DoS bound. Motivated by a 52-min capture:
  P10's CS telemetry landed inside nearly every voice note and captured over
  it at +12–16 dB. Implemented fleet-wide 2026-08-24 (E00 native; P10 daemon
  `pager hold` + firmware; P11 autonomous firmware observation).
- **v1.14 · 2026-08-21** — **Voice XOR parity chunk** (`seq = n`, PR #17,
  `VOICE.md`): any single lost chunk of a note is recovered locally — no
  repair round trip.
- **v1.13 · 2026-08-20** — **`!VA` caption + `!VT` full text** (PRs #14/#15,
  `VOICE.md`): the text half of a voice note reaches nodes the audio cannot.
  crc16 pinned CCITT-FALSE, ttl-zeroed, stored BE, with golden vectors
  (`vectors/voice/`, PR #12).
- **v1.12 · 2026-08-19** — **Voice plane** (PR #9, `VOICE.md`): async voice
  notes and guidance clips over both bearers — `!VA`/`!VN` text control plus
  the one binary frame class (magic 0xC2), Codec2 700C/1200.
- **v1.11 · 2026-08-19** — **Router plane** (§5). Two routers on one
  floor both serve: `!RB` beacon (ttl=1; caps, alert namespace, revs, position
  with floor/room for indoor navigation), an optional trailing `<router>` field
  on every pull, `seq` scoped per announcing `src` (kills the two-counter
  split-brain), `alert_id` namespaced by a hash of the router's tailscale
  hostname with beacon-driven collision self-healing, and a normative RSSI
  selection policy (EWMA α=0.3, +6 dB × 3 beacons hysteresis, 3-interval /
  2-timeout loss rule). Handover is a client-side readdress — document
  identity was already router-agnostic (v1.10), so chunks from either router
  are interchangeable. Live: E00 + P10 serve and beacon; the T-Deck sends addressed pulls (observed on air 2026-08-21).
- **v1.10 · 2026-08-15** — **Book plane `!B*`** (§5). Long documents move a
  **page** at a time, pulled by the reader, because streaming a novel the way
  `!GQ` streams an article would hold the channel for hours and leave no room
  for an alert. Seven frames mirroring the news family: `!BL`/`!BC`/`!BT`
  catalog, `!BQ`→`!BR`+`!BD` page transfer, `!BN` bitmap repair. `book_id` is
  `crc32(upstream selector)` so two routers on one shelf emit identical
  frames; a separate `cid` in `!BT` carries the content revision, letting a
  reader invalidate cached pages without losing its place when the text is
  edited. Reading position stays on the device. Records the first place where
  downlink cost scales with the audience rather than being O(1) in receivers.
  Additive — v1.9 nodes drop every `!B*` frame silently, so this is minor.
  Implemented in `rpi3-lora-edge-router` (`edge_router/books.py`), with the
  upstream contract and the endpoint-app spec in that repo's `docs/`.
- **v1.9 · 2026-08-14** — **`!AL\tmtype=T` (drill).** Exercises were marked by a
  `[훈련]` string in the instruction, which receivers had to sniff — fragile
  across spacing and languages, and 8 B of a 60 B line spent on a marker. Drill
  is now a field value alongside `A`/`U`/`C`. Receivers must render it visibly
  distinct and must not fire real-alert escalation; an unknown `mtype` is still
  treated as `A` (fail loud), so senders keep a human-readable marker until the
  fleet is known to consume `T`. A `C` referencing a `T` clears that drill and
  must never clear a real alert. Additive — v1.8 receivers parse the frame
  unchanged, so this is minor. Proposed by the T-Deck side, implemented in the
  reference router (`BLE_6_lora_combo/edge-router/edged.py`).
- **v1.8 · 2026-08-13** — **Delivery release.** `!AL` alerts go live (CAP-lite tab
  line: id, type, severity, area, expiry, reference, reserved key id, instruction;
  3× repeat; preempts document streams). `!GA` gains a monotonic base36 `seq` so a
  late frame from a superseded revision can no longer wipe the inbox — `!GH` alone
  can no longer switch revisions and parks in a hold buffer instead. `!GR`/`!GN` add
  a document crc32 and bitmap repair, ending the "one lost chunk → full re-request"
  loop. Pacing is now computed from the real frame including the envelope with 30 %
  reserved for alerts; `!GQ`/`!GL` replies use hop-adaptive ttl; deferred replies use
  id-hashed slots. Envelope gains ttl/src grammar validation, `RELAY_SEEN_N` minimum
  rises to 256 on forwarders, the L2 escape is budgeted at chunk time, and class
  checks move behind frame accumulation. Regulatory profiles (§2) split legal from
  experiment. New §13 records limits and accepted risks. All changes are additive —
  v1.7 nodes ignore the new types and the extra `!GA` field, so this is minor.
- **v1.7 · 2026-08-12** — **Fan control `!FAN`/`!FS`** (§5). New endpoint role
  `F` (12V 4-pin PWM fan controllers, XIAO ESP32S3 + Wio-SX1262,
  `lora-fan-control` repo). `!FAN\t<target|*>\tSET\t<0-100>` / `GET` command any fan over the mesh;
  the fan replies `!FS\t<id>\t<duty>\t<rpm>` after a ~4×ToA hold + random jitter
  (same deferred-reply rule as the Range PONG, jittered so `*` replies don't
  collide). Duty persists in NVS across reboots; optional local failsafe. Minor
  bump — v1.6 devices drop both types silently.
- **v1.6 · 2026-08-11** — **Headline menu request `!GL`** (§5). The news feed was
  push-only, so a node that booted after the last webhook sat on an empty inbox.
  `!GL\t<have_rev>` asks the router to re-broadcast the menu (`-` = send
  everything); a matching rev is answered with `!GA` alone. The router coalesces
  requests (~30 s) since the reply is a broadcast, and endpoints rate-limit and
  only ask on user action or an empty inbox — never on a timer. T-Deck News gains
  a Refresh button and asks once on open. Minor bump — v1.5 routers ignore `!GL`
  and the feed stays push-only.
- **v1.5 · 2026-08-11** — **Article fetch `!GQ`/`!GD`** (§5). Selecting a news
  headline sends `!GQ\t<art_id>`; the edge router streams the body back as
  `!GD\t<art_id>\t<i>\t<n>\t<chunk>` (base36 `i`/`n`, split first 4 tabs, ≤ 60 B/line,
  ttl=3, broadcast). Endpoints reassemble out-of-order, render progressively, and
  re-request on gaps (no per-chunk ACK); body is ephemeral. T-Deck News app is now a
  tappable list → article view. Minor bump — v1.4 devices drop `!GQ`/`!GD` silently.
- **v1.4 · 2026-08-11** — **News headline frames `!GA`/`!GH` specified** (§5).
  The edge router broadcasts a gopher news menu on webhook: `!GA` revision
  announce (crc32-base36 rev, count, digest) + one `!GH` per headline
  (selector-derived stable `art_id`, UTF-8-safe-truncated title, split first
  3 tabs only). Endpoints keep an ephemeral **news inbox** keyed by art_id
  (separate UI, never chat); a newer rev evicts older headlines; incomplete
  sets self-heal on the next broadcast. `!GQ`/`!GD` article streams stay
  reserved. Minor bump — v1.3 devices silently drop these frames.
- **v1.3 · 2026-08-11** — **Message class layer L0/L1/L2** (§5). System/telemetry
  lines (CS distance reports, `SYS` fleet commands, future Gopher frames) get a
  `!` prefix and a type registry; only L2 (`[SOF]`-framed text) reaches the chat
  inbox/read-state. `!!` escape for user text starting with `!`. Unknown `!`
  types drop silently (forward compat). Envelope/relay/dedup untouched — minor
  bump. Migration: RX + grandfather list first, then switch system TX to `!` forms.
- **v1.2 · 2026-07-01** — Pager schedules its Range PONG ~4× ToA after the PING
  (fixes 100 % Range loss with a relay: DX-LR02 turnaround + collision with the
  relay's PING-forward). T-Deck Range is relay-aware and shows hops (direct/1/2).
  CSV gains a `hops` column. Behavior/timing only — minor bump.
- **v1.1 · 2026-06-30** — SF12 → **SF9** (~7× less airtime). Pager 3× ToA /
  T-Deck 2× ToA packet pacing; relay LBT (CAD); drop non-`R|` lines as corruption
  (CRC off). Second relay `RBB` via build flag. PHY flag-day, but versioned
  retroactively as minor (predates the scheme; all nodes were reflashed together).
- **v1.0 · 2026-06-30** — Relay layer introduced: `R|src|pktid|ttl|line` envelope,
  48-key dedup, TTL flood (HB=1, text/PING/PONG=3). Shared `lora_rf.h` PHY params.
  Baseline of this versioning scheme. (Pre-envelope bare-line traffic = v0.x,
  historical.)
