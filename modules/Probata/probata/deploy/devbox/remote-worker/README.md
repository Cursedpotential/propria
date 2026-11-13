# Devbox agent workers

The hosted Codex and OpenCode workers run in the existing Coolify Kasm devbox on `ovh-files`. The Windows launcher and the shared ContextForge tool call the same server-side Codex worker. The parent session sends a bounded request and can poll or resume a task by its ID.

## Use

On an authorized workstation with the existing ContextForge credential, run:

```powershell
& "$env:USERPROFILE\.codex\devbox-agent.ps1" -Harness codex -Prompt 'Read the project manifest and report the scripts.'
& "$env:USERPROFILE\.codex\devbox-agent.ps1" -Harness opencode -Prompt 'Group the following supplied entries by component: ...'
```

For a direct SSH-backed Codex task, `devbox-nim.ps1` defaults to the free Nemotron Ultra route and a read-only `/home/kasm-user/agent-sandbox` workspace. Specify one scoped directory with `-WorkDir`. Use `-AllowShell` for workspace writes. Read-only mode also supports shell commands that inspect files. `-Json` streams the worker events. The optional `super` model uses the explicit free gateway alias. `gptoss`, `nemotron`, and `minimax` use the separate local NVIDIA relay.

The public client entry is `https://mcp.mitechconsult.com/agent-workers/mcp`. OpenCode serves supplied-material tasks with tools disabled. Send jobs requiring workspace reads, tests, or edits to Codex.

## Restore the managed installation

| Source | Installed destination |
| --- | --- |
| `bridge/*.py` | `/opt/remote-codex-mcp/` on ovh-files |
| `kasm/propria-*` | `/root/.local/libexec/` in Kasm's persistent root home, root-owned and mode 0700 |
| `opencode/serve` | `/home/kasm-user/.local/share/opencode-worker/serve`, owned by kasm-user and mode 0700 |
| `opencode/opencode.json` | `/home/kasm-user/.local/share/opencode-worker/config/opencode/opencode.json`, mode 0600 |
| `host/propria-kasm-opencode`, `host/propria-opencode-stream` | `/usr/local/sbin/` and `/usr/local/libexec/` respectively on ovh-files, root-owned and executable |
| `host/*.service`, `host/*.socket` | `/etc/systemd/system/` on ovh-files |
| `gateway/propria-agent-workers.yaml` | `/data/coolify/proxy/dynamic/` on ovh-app |
| `windows/*.ps1` | `$env:USERPROFILE\.codex\` on the workstation |

Use the existing host bridge virtual environment (deployed MCP Python SDK 1.30.0) and the Kasm OpenCode program (1.19.5) installed beneath `opencode-worker/program`. Preserve the existing owner-only bridge state directory, both bearer files, the LiteLLM gateway key, OpenCode server password, and existing gateway registrations. The OpenCode startup script reads those credential files at runtime. Provision the state directory as mode 0700 owned by the host service user. Load units using `systemctl daemon-reload` after an authorized install, then start `propria-remote-codex.service`, `propria-kasm-opencode.service`, and `propria-opencode-portal.socket`. The portal's public authentication and secret-injecting middleware are managed separately.

## Codex execution boundary

The trusted bridge resolves the running container by its Coolify labels and invokes the following helper as root. Tasks and prompts are data. Input is read from stdin and stdout carries Codex JSONL.

```sh
/root/.local/libexec/propria-worker read-only /home/kasm-user/agent-sandbox new
/root/.local/libexec/propria-worker workspace-write /home/kasm-user/agent-sandbox <session-uuid>
```

The helper pins the workspace directory, bind-mounts it read-only or writable, and mounts only that job's session state. It creates private mount, PID, IPC, UTS, and network namespaces, drops all capabilities, sets no-new-privileges and runs the CLI as UID 1000. The only reachable TCP endpoint forwards allowlisted Responses requests for the selected model. A supervisor outside the sandbox reads the gateway credential. Native nested Bubblewrap cannot run under this devbox's Docker seccomp policy, so the worker relies on the outer kernel isolation. The existing Kasm container requires its configured namespace/mount capabilities; the unprivileged task does not inherit those capabilities.

For a smoke test, create a temporary directory under `/home/kasm-user/agent-sandbox` and run the helper with `new --selftest` in both modes. Write mode creates `worker.ok` in that directory. For end-to-end verification, ask the read-only worker to read a unique value from a test file, then resume its UUID in write mode to copy that value to a second file. Verify the new file from the devbox and remove the test directory.
