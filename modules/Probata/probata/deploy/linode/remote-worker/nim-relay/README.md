# Restored NIM relay

The existing `codex-relay` 0.6.0 runtime is restored at `/home/kasm-user/.local/share/codex-relay-venv` inside the current devbox. It serves the three existing worker choices that already target container loopback port 4446.

The source runtime is a compiled Rust binary packaged with Python metadata. Its 22,807,684-byte source environment used Python 3.12.3, matching the target. The exact existing environment was copied server-to-server; no package upgrade, new dependency, or extra container was installed.

The binary SHA-256 is:

`cb77793aa4380f2f1c1ca5caf77541d695a33430180cf68216e25499b09c145f`

The original `~/.local/bin/codex-nim-relay` launcher remains unchanged. It reads the existing NVIDIA credential from `~/.local/share/opencode/auth.json`, targets `https://integrate.api.nvidia.com/v1`, and binds **127.0.0.1:4446**. Its existing limits remain 32 sessions, 128 MiB session memory, and a 24-hour idle TTL. No selected model, key, or profile was changed.

## Supervision

Install [nim_relay_supervisor.py](nim_relay_supervisor.py) at `/opt/remote-codex-mcp/nim_relay_supervisor.py` and [propria-codex-nim-relay.service](propria-codex-nim-relay.service) in `/etc/systemd/system/`. The unit is enabled and active.

The supervisor uses the existing `devbox_runtime.devbox()` selector with Compose project `propria-devbox`. It starts the original launcher as `kasm-user` and writes a private PID marker inside the persistent home. Stop handling checks that PID's owner and command before sending SIGTERM. The host uses the already installed native worker Python environment and existing Docker group.

The relay has no host port publication or public route. The original local-client and upstream authentication behavior was retained.

## Acceptance

- Exact source and target binary hashes match; CLI reports version 0.6.0.
- The listener was verified as `127.0.0.1:4446`.
- The running process's upstream key matched the original secret-store value, compared privately.
- A non-generating `GET /v1/models` through the relay returned HTTP 200 with 33 models.
- No inference request or delegated task was launched.

Private restoration evidence is under `/data/probata/migration-20261209/nim-relay/`. See the [final dependency receipt](../../../../../../../docs/receipts/2026-12-09-linode-relay-audit.md) for the generated A2A URL correction and native file acceptance.
