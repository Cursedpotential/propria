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

The target passed native MCP initialize, list of nine tools, and a health call identifying the restored devbox. A2A rejects an unauthenticated request with HTTP 401 and accepts the original bearer credential. OpenCode rejects unauthenticated health with HTTP 401 and returns HTTP 200 with its original Basic credential through both the loopback listener and private host socket. No model inference was run for these migration checks.

Both restored devbox worker isolation modes passed their existing selftests. Historical workspace identity markers were preserved. Only the byte-verified default workspace was rebound to the target filesystem identity; unrelated old desktop/worktree identities were not mapped onto the canonical checkout.

See the [Holdings and workers restoration receipt](../../../../../../docs/receipts/2026-12-09-linode-holdings-workers.md) for database, registry, transfer, and validation evidence.

## Package installation during migration

The Python venv installation upgraded host Python packages. Ubuntu `needrestart` automatically restarted two active native migration units at 18:18:51–52 UTC; their owners were informed and retained the exact install log. Future necessary package operations while transfer/restore jobs are running must use list-only restart handling for that invocation (`NEEDRESTART_MODE=l`) and coordinate any required service restart explicitly. Do not restart `propria-*` as a group.
