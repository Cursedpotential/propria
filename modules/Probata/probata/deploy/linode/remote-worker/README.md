# Linode remote worker deployment

The existing remote Codex MCP/A2A bridge and the headless OpenCode worker are restored on Linode. OpenCode runs inside the existing devbox; these native host services do not create another application container.

## Runtime mapping

| Entry | Current target |
| --- | --- |
| Native MCP | `http://100.124.0.81:8787/mcp` |
| Unified A2A | `http://100.124.0.81:8787/a2a/` |
| Codex/OpenCode A2A profiles | `/a2a/codex`, `/a2a/opencode` on the same native listener |
| Private authenticated OpenCode API | `http://100.124.0.81:4096` |
| OpenCode process | Devbox loopback `127.0.0.1:4096`, version 2.4.5 |
| Devbox | Compose project `propria-devbox`, service `devbox` |
| Task state and existing bearer files | `/opt/remote-codex-mcp/state` |
| Native Python environment | `/opt/remote-codex-mcp/venv-linode`, Python 3.12 |

The 29 exact source dependency pins are in [requirements.txt](requirements.txt), including MCP 1.30.0. The source Python 3.14 virtual environment was retained privately for recovery and was not executed on the Python 3.12 target.

The canonical bridge remains in [the existing devbox remote-worker module](../../devbox/remote-worker/README.md). The Linode deployment uses environment overrides for the bind address, Compose project selector, and advertised A2A base URL. OpenCode turns use the matching native server and CLI in the existing devbox.

## Installed files

| Canonical source | Target installation |
| --- | --- |
| Existing `bridge/{server,devbox_runtime,worker_protocol}.py` | `/opt/remote-codex-mcp/` |
| Existing `host/propria-remote-codex.service` | `/etc/systemd/system/propria-remote-codex.service` |
| [linode.conf](linode.conf) | `/etc/systemd/system/propria-remote-codex.service.d/linode.conf` |
| [propria-opencode-worker.service](propria-opencode-worker.service) | `/etc/systemd/system/propria-opencode-worker.service` |
| [opencode_supervisor.py](opencode_supervisor.py) | `/opt/remote-codex-mcp/opencode_supervisor.py` |
| Existing `host/propria-opencode-stream` | `/usr/local/libexec/propria-opencode-stream` |
| Existing `host/propria-opencode-portal.socket` and `host/propria-opencode-portal@.service` | Same filenames under `/etc/systemd/system/` |
| [opencode-socket.conf](opencode-socket.conf) | `/etc/systemd/system/propria-opencode-portal.socket.d/linode.conf` |
| [opencode-proxy.conf](opencode-proxy.conf) | `/etc/systemd/system/propria-opencode-portal@.service.d/linode.conf` |

The native account is `propria-worker`, with the Docker group needed by the existing Docker-exec bridge. The original host service restrictions are retained. The worker helper inside the devbox remains the owner of task isolation and workspace permissions.

The restored worker provider now uses `http://litellm:4000/v1` on the shared Docker network. Existing keys and models were preserved; authenticated models discovery and the live OpenCode provider configuration passed without model generation.

The OpenCode supervisor starts the restored `/home/kasm-user/.local/share/opencode-worker/serve` as `kasm-user`. Its password stays inside the devbox. The restored private socket proxy forwards bytes into that same authenticated loopback listener. No public chat route was added.

## State and validation

The source native worker was stopped with zero queued or running tasks. Its 36 task-history records and existing A2A and LiteLLM-hop bearer material were copied after that freeze. Source native Codex, OpenCode supervisor, and private OpenCode socket units are stopped and disabled; they must not become writers against the retained source state.

The target passed native MCP initialize, list of nine tools, and a health call identifying the restored devbox. A2A rejects an unauthenticated request with HTTP 401 and accepts the original bearer credential. OpenCode rejects unauthenticated `/api/info` with HTTP 401 JSON and returns HTTP 200 JSON with its original Basic credential through the private portal. No model inference was run for these migration checks.

Both restored devbox worker isolation modes passed their existing selftests. Historical workspace identity markers were preserved. Only the byte-verified default workspace was rebound to the target filesystem identity; unrelated old desktop/worktree identities were not mapped onto the canonical checkout.

See the [Holdings and workers restoration receipt](../../../../../../docs/receipts/2026-12-09-linode-holdings-workers.md) for database, registry, transfer, and validation evidence.

## Restore the existing private OpenCode Service

The restored portal uses the existing Tailscale Service `svc:opencode` at `https://opencode.tilapia-skilift.ts.net/`, with HTTPS on port 443. Do not create a second Service, enable Funnel, or change the tailnet grants. Verify the old host no longer advertises this Service and its portal socket is inactive before restoring the mapping on Linode. The existing authenticated Linode portal socket already listens on the device's Tailscale IP; it does not need a loopback binding or an OpenCode worker restart.

On the existing Linode host, after confirming the configured portal socket is listening on the current Tailscale address:

```sh
portal_address=$(tailscale ip -4)
tailscale serve --service=svc:opencode --https=443 --yes "http://${portal_address}:4096"
tailscale serve status --json
```

The initial CLI result can indicate host approval is pending. Allow the existing policy/control plane to settle, then recheck HTTPS. If it remains pending, an administrator must approve the exact Linode host under the [existing Service](https://console.tailscale.com/admin/services), not broaden its grants or add a new Service.

2026-12-24 restoration validation: the old OVH-Files Service configuration was absent and its portal socket inactive. Linode restored the existing private Service; no socket or OpenCode worker restart occurred, and Funnel remained disabled. The initial approval-pending indication resolved without a policy or administrator change. Both Windows and Linode reached HTTPS `/api/info` and received HTTP 401 JSON without credentials. The retained Basic credential, used only in process on the server, returned HTTP 200 JSON reporting OpenCode 2.4.5 over both the native private portal and the HTTPS Service. A generic SPA route returning HTML is not authentication evidence.

## Devbox rebuild and official Codex account check

2026-12-25: the owner-triggered Coolify rebuild (`oyrenxomawbemvh0g0m0icet`, pinned devbox compose revision `6972a9f58e3aad7a04529f5b45372d07709f2483`) completed. The existing adoption image and the persistent home, root, output `/tmp`, and read-only Cell Vault mounts survived recreation. Native bridge and portal systemd units stayed active; the node's task SQLite state and both worker binaries remained present. The actual read-only `codex_health` MCP call returned HTTP 200 and resolved the new container through the existing Compose project selector.

The existing native ContextForge upstream uses the private Tailscale host `linode-propria.tilapia-skilift.ts.net` on the existing port 8787. The existing external team OAuth gateway remains authenticated; no additional public endpoint or service was created. The live upstream is reconciled; the legacy seed entry in the build-time catalog remains a documented source gap. Its static merge loader does not currently resolve shared endpoint settings, and adding another deployment hostname literal would violate the repository gate. A future catalog-rendering change must reuse the existing centralized configuration rather than introducing a fallback or a second registry.

The actual direct `codex-cli 0.175.0` under `kasm-user` reports `Logged in using ChatGPT`. The current base config still selects `nemotron-fast` through the `propria_litellm` provider, while the native remote Codex bridge continues to use the legacy isolated NIM worker. Those are not official ChatGPT model execution, despite the preserved official account login.

An optional official profile was verified without installing it or generating a model response. Codex CLI 0.175.0 supports `$CODEX_HOME/chatgpt.config.toml` with:

```toml
model_provider = "openai"
model = "gpt-6.2-sol"
```

The bundled offline model catalog lists `gpt-6.2-sol`; actual account entitlement and available usage were not tested. With this profile installed only after approval, an official native Codex command can select `--profile chatgpt --sandbox read-only --ask-for-approval on-request --cd <approved-workspace> exec --json -` (or `workspace-write` with explicit write authorization). Profile parsing, command help for new and resumed sessions, and the existing ChatGPT login status under the official provider override all passed without inference. Existing NIM worker isolation, historical task metadata, default config, and service processes were left unchanged; an official model dispatch must be an explicitly reviewed separate mode, never an automatic NIM fallback. Dot's direct shell connection is a separate execution path and does not require a model call inside Codex.

## Package installation during migration

The Python venv installation upgraded host Python packages. Ubuntu `needrestart` automatically restarted two active native migration units at 18:18:51–52 UTC; their owners were informed and retained the exact install log. Future necessary package operations while transfer/restore jobs are running must use list-only restart handling for that invocation (`NEEDRESTART_MODE=l`) and coordinate any required service restart explicitly. Do not restart `propria-*` as a group.
