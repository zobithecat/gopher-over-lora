# Gopher over LoRa

Private reference implementation for pushing agopher revision notifications to a
Tailscale-connected Raspberry Pi and translating them into compact `GA`/`GH`
frames for the existing LoRa relay envelope.

This repository deliberately stops at a durable radio outbox. Board-specific
SX1262 or DX-LR02 transmission remains in the hardware repositories because the
radio/UART boundary has not yet been fixed for the Edge Router.

## Architecture

```text
agopher News on Mac
  -> empty POST trigger over Tailscale
RPi Edge daemon
  -> fetch Gopher /news/now and compare SHA-256 revision
  -> queue GA + one GH per headline in SQLite
radio adapter
  -> wrap each frame as R|E00|pktid|3|...
  -> transmit through the existing relay mesh
TFF / P00
```

Only the RPi accesses Tailscale and the upstream Gopher server. LoRa endpoints
never contain an upstream hostname, IP stack, or Gopher TCP client.

## Upstream endpoint

```text
gopher://mac-macbook-pro-5.tail1112bc.ts.net:7070/1/news/now
```

Raw selector request:

```text
/news/now\r\n
```

The endpoint is tailnet-only. Do not enable Tailscale Funnel.

## Deployed Edge trigger

The current 02-Pi daemon accepts an unauthenticated, empty POST and then fetches
the Gopher endpoint itself:

```text
POST http://02-pizeroatoffice.tail1112bc.ts.net:8080/gopher_update
Content-Length: 0
```

Normal call:

```bash
curl -X POST --data '' \
  http://02-pizeroatoffice.tail1112bc.ts.net:8080/gopher_update
```

The daemon skips radio broadcast when the fetched SHA-256 revision is unchanged.
Manual forced rebroadcast only:

```bash
curl -X POST --data '' \
  'http://02-pizeroatoffice.tail1112bc.ts.net:8080/gopher_update?force=1'
```

Do not add `force=1` to the scheduled publisher.

## Run tests

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
```

## Run the Edge receiver

Create a 32-byte-or-longer random secret and put the same value on the Mac and
RPi. Do not commit it.

```bash
sudo install -d -m 0750 -o gopher-lora -g gopher-lora /etc/gopher-lora /var/lib/gopher-lora
openssl rand -hex 32 | sudo tee /etc/gopher-lora/webhook.secret >/dev/null
sudo chmod 600 /etc/gopher-lora/webhook.secret

GOPHER_LORA_BIND=100.x.y.z \
GOPHER_LORA_WEBHOOK_SECRET_FILE=/etc/gopher-lora/webhook.secret \
GOPHER_LORA_DB=/var/lib/gopher-lora/edge.sqlite3 \
gopher-lora-edge
```

Bind to the RPi Tailscale address, not `0.0.0.0`. The default bind is
`127.0.0.1` as a safe failure mode.

Health check:

```bash
curl http://100.x.y.z:9081/healthz
```

## Radio adapter API

The local radio daemon claims queued inner frames:

```bash
curl -H "Authorization: Bearer $GOPHER_LORA_SECRET" \
  'http://100.x.y.z:9081/v1/radio-outbox?limit=32'
```

After a frame is successfully transmitted, acknowledge its numeric id:

```bash
curl -X POST -H "Authorization: Bearer $GOPHER_LORA_SECRET" \
  http://100.x.y.z:9081/v1/radio-outbox/1/ack
```

The adapter assigns a fresh outer `pktid` and wraps the returned `frame`:

```text
R|E00|<fresh-pktid>|3|<frame>
```

Never reuse the same outer `pktid` for retransmission; relay dedup would discard
it.

## agopher sender configuration

The agopher News service uses these values:

```text
AGOPHER_EDGE_WEBHOOK_URL=http://<rpi-tailscale-ip>:9081/v1/gopher-update
AGOPHER_EDGE_WEBHOOK_SECRET_FILE=/path/to/webhook.secret
```

The sender only enqueues a webhook when `/news/now` has a new SHA-256 revision.
Delivery is retried from its SQLite outbox and uses an idempotency key.

For the deployed trigger-only daemon, use:

```text
AGOPHER_EDGE_WEBHOOK_URL=http://02-pizeroatoffice.tail1112bc.ts.net:8080/gopher_update
AGOPHER_EDGE_WEBHOOK_MODE=trigger
```

The sender keeps revision-level idempotency in its own SQLite outbox even though
the trigger request has no body. The Edge independently suppresses an unchanged
revision.

## Scope

Implemented:

- compact `GA` and `GH` encoding with a 60-byte inner-frame limit;
- UTF-8-safe title truncation and emoji removal;
- Gopher TCP client and Gophermap parser;
- empty trigger publisher for the deployed Edge daemon;
- optional HMAC-SHA256 signed webhook with timestamp and idempotency;
- upstream revision verification;
- SQLite event and radio outboxes;
- systemd deployment example.

Not yet hardware-bound:

- SX1262/DX-LR02 radio adapter;
- `GQ/GR/GD/GN/GK/GB/GW` document transfer state machine;
- endpoint UI and persistent read cache;
- true routed unicast. Current destination semantics still ride controlled flood.

See [PROTOCOL.md](PROTOCOL.md) and [SECURITY.md](SECURITY.md).
