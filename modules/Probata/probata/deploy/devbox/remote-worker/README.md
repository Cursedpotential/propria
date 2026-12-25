# Devbox agent workers

The hosted Codex and OpenCode workers run in the Linode devbox. The Windows launcher and the shared ContextForge tool call the same server-side Codex worker. The parent session sends a bounded request and can poll or resume a task by its ID.

## Use

On an authorized workstation with the existing ContextForge credential, run:

```powershell
& "$env:USERPROFILE\.codex\devbox-agent.ps1" -Harness codex -Prompt 'Read the project manifest and report the scripts.'
& "$env:USERPROFILE\.codex\devbox-agent.ps1" -Harness opencode -Prompt 'Group the following supplied entries by component: ...'
```

For a direct SSH-backed Codex task, set `RUNTIME_HOST` and `RUNTIME_HOST_KEY` for Linode. The `devbox-nim.ps1` launcher defaults to the existing NVIDIA Ultra route and a read-only `/home/kasm-user/agent-sandbox` workspace. Use `-Model ultra-free` or `-Model lightning-free` for free OpenRouter routes through LiteLLM. The `nemotron` and `minimax` choices also use LiteLLM. Specify one scoped directory with `-WorkDir`. Use `-AllowShell` for workspace writes. Read-only mode also supports shell commands that inspect files. `-Json` streams the worker events. See [shared inference configuration](../../litellm-model-gateway/README.md).

The public client entry is `https://mcp.mitechconsult.com/agent-workers/mcp`. The OpenCode delegate serves supplied-material tasks with tools disabled. The human portal defaults to its separate interactive build agent with permission prompts. Send jobs requiring workspace reads, tests, or edits to Codex.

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

Use the existing host bridge virtual environment (deployed MCP Python SDK 1.30.0) and the official [OpenCode 2.4.5 Linux x64 release](https://github.com/anomalyco/opencode/releases/tag/v2.4.5) installed as `opencode-worker/releases/2.4.5/opencode`. Preserve the existing owner-only bridge state directory, both bearer files, the LiteLLM gateway key, OpenCode server password, and existing gateway registrations. The OpenCode startup script reads those credential files at runtime. Verify the release archive against the release's `SHA256SUMS` before installing it and confirm `/api/info` reports `2.4.5` with the existing server credentials on both loopback and the private desktop endpoint. Provision the state directory as mode 0700 owned by the host service user. Load units using `systemctl daemon-reload` after an authorized install, then start `propria-remote-codex.service`, `propria-kasm-opencode.service`, and `propria-opencode-portal.socket`. The portal's public authentication and secret-injecting middleware are managed separately.

## Codex execution boundary

The trusted bridge resolves the running container by its Coolify labels and invokes the following helper as root. Tasks and prompts are data. Input is read from stdin and stdout carries Codex JSONL.

```sh
/root/.local/libexec/propria-worker read-only /home/kasm-user/agent-sandbox new
/root/.local/libexec/propria-worker workspace-write /home/kasm-user/agent-sandbox <session-uuid>
```

The helper pins the workspace directory, bind-mounts it read-only or writable, and mounts only that job's session state. It creates private mount, PID, IPC, UTS, and network namespaces, drops all capabilities, sets no-new-privileges and runs the CLI as UID 1000. The only reachable TCP endpoint forwards allowlisted Responses requests for the selected model. A supervisor outside the sandbox reads the gateway credential. Native nested Bubblewrap cannot run under this devbox's Docker seccomp policy, so the worker relies on the outer kernel isolation. The existing Kasm container requires its configured namespace/mount capabilities; the unprivileged task does not inherit those capabilities.

For a smoke test, create a temporary directory under `/home/kasm-user/agent-sandbox` and run the helper with `new --selftest` in both modes. Write mode creates `worker.ok` in that directory. For end-to-end verification, ask the read-only worker to read a unique value from a test file, then resume its UUID in write mode to copy that value to a second file. Verify the new file from the devbox and remove the test directory.

## Connection addresses

| Client | Address |
| --- | --- |
| ContextForge MCP for Codex and Claude Code | `https://mcp.mitechconsult.com/agent-workers/mcp` |
| ContextForge A2A JSON-RPC | `https://mcp.mitechconsult.com/v1/a2a/devbox-worker/jsonrpc` |
| LiteLLM native A2A | `https://litellm.tilapia-skilift.ts.net/a2a/devbox-worker` |
| LiteLLM agent card | `https://litellm.tilapia-skilift.ts.net/a2a/devbox-worker/.well-known/agent-card.json` |
| Interactive OpenCode, behind portal sign-in | `https://opencode.int.mitechconsult.com` |

The MCP tools are `worker_submit`, `worker_result`, and `worker_reply` (qualified names may include the gateway prefix). Submit a brief with a scoped workspace. Poll the task ID. If the worker requests input, reply to the same task so the conversation and workspace association continue. The authenticated LiteLLM A2A endpoint carries caller identity. Ordinary LiteLLM chat completions do not forward the required identity for these worker tasks; use native A2A or the MCP entry.

The foreground Windows launcher can submit and resume tasks independently of a premium Codex or Claude session. Workspace arguments for this launcher are relative to the Kasm user's home. The following example mounts only the selected Probata project:

```powershell
& "$env:USERPROFILE\.codex\devbox-agent.ps1" -Harness codex -Workspace 'desktop/modules/Probata/probata' -Prompt 'Read deploy/devbox.yaml and report whether it exists.'
```

When rotating the OpenCode native server password, regenerate the Traefik `opencode-native-auth` header middleware on the proxy host from the current OpenCode username and server-password file. Read the credential into a local privileged process, write the generated file atomically with mode 0600, and reference the middleware after the existing Authentik forward-auth middleware. Keep the generated header outside Git and process output. Verify portal sign-in and native OpenCode access after rotation.

## Owner-private direct Dot command relay

The direct relay is not a model-backed worker and is not a tool on the shared
Agent Workers MCP server. The existing bridge registers a dedicated authenticated
REST operation, `POST /devbox/direct/exec`, for the owner-private ContextForge
tool only. It accepts a command and optional integer timeout (1–30 seconds),
returns bounded stdout and stderr, exit code, truncation and timeout indicators,
and allows one active command at a time. It does not accept a caller-specified
host, container, user, working directory, or SSH options.

Provision the dedicated relay SSH key and bearer in the existing bridge's
service-private state directory. Keep the private key and bearer mode 0600 and
outside source control. Pin the existing Linode ED25519 host key in
`dot-relay-known-hosts` with the alias `propria-dot-devbox-relay`. The
`dot-relay-ssh` public key is admitted only from the bridge's own Tailnet address
in the restricted `dot-devbox` user's root-owned authorized-keys file.
The existing `dot-devbox` SSH match uses public-key-only authentication,
disables forwarding/PTY/user rc, and forces the root-owned fixed helper through
a command-specific no-argument sudo rule. The helper resolves the existing
running `propria-devbox-linode`/ `devbox` Compose container, verifies the vault
is read-only, and executes as `kasm-user` in `/home/kasm-user/agent-sandbox`.
No host shell, direct Docker access by the restricted user, inference provider,
or new network listener is involved.

Register the REST operation in ContextForge using its existing authenticated
administrator interface. Use a private owner-owned tool and virtual server with
no team association and the existing OAuth configuration pattern. The upstream
bearer is a dedicated server-side credential, never a caller argument. Preserve
the existing 12-tool team Agent Workers server. Verify wrong/missing upstream
bearer rejection and unauthorized gateway denial before accepting the new
connector. Test the native route with a harmless command that returns uid 1000,
the expected workspace, and read-only vault status; test output cap and timeout.
The synthetic route contract tests are in `bridge/test_direct_relay.py`.
