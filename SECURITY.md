# Security notes

- Keep the repository private while it contains deployment topology and before
  the related filing/publication decision is made.
- Never commit webhook secrets, Tailscale auth keys, SSH keys, or GitHub tokens.
- Use a random secret of at least 32 bytes. Prefer a root-readable secret file.
- Bind the receiver to the RPi Tailscale address. Do not bind publicly and do
  not enable Tailscale Funnel.
- Restrict tailnet ACLs so only the agopher Mac can reach the webhook port.
- The deployed `/gopher_update` trigger has no application authentication and no
  body. Its safety boundary is the tailnet ACL; never expose port 8080 through
  Funnel, a public reverse proxy, or an unrestricted LAN bind.
- Keep NTP active on both machines; signed requests have a five-minute replay
  window.
- The receiver verifies the upstream Gopher SHA-256 before enqueuing frames.
- Webhook event ids and revisions are unique in SQLite, making retries
  idempotent.
- Public news does not require confidentiality, but LoRa spoofing protection is
  still recommended. A later document-level truncated HMAC must use a separate
  derived key from the webhook key.
- The radio outbox API currently uses the same secret as a bearer token. Keep it
  local to the RPi radio process; split it into a separate token before exposing
  that endpoint to any additional host.
