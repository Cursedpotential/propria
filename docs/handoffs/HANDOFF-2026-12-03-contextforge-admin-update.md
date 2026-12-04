# ContextForge admin update continuation — 2026-12-03

Task: [TASK-294](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-294), still in progress.
Related: TASK-300 deployment; TASK-35 Logto identity and MCP authorization.
Session: ChatGPT, workspace `/workspace/scratch/1bb13aeb4d3e`.
Original request and non-secret outcome: Engram `conv_iGfmwtZKtfP8tm1Y6kBjf`.
Full evidence: [receipt](../receipts/2026-12-03-contextforge-admin-update.md).

## Completed

Created the missing DNS-only A record for `contextforge-ui.int.mitechconsult.com` → `100.72.169.40`, TTL 300. Exact Cloudflare readback and independent DNS answer passed. Existing tailnet-only route is unchanged.

Existing app `exec-contextforge` (`k272znxpa4gh6drmolut723w`) was running and healthy. Latest confirmed deployment `v0tbc1faxfgzp3xhkfywa1ka` uses commit `350e09431c85b9dea2106e25f39925aa1d0bd346`: gateway 1.1.2, official Web UI 0.3.2.

Prepared and independently reviewed four inactive files in `modules/Probata/probata/deploy/docker/contextforge-web-ui/`. They adapt the official BFF for runtime-configured generic OIDC and Logto's advertised ES384 signing algorithm. Patch application and whitespace checks passed. No tests, typecheck, image build or login acceptance ran. Active `contextforge.yaml` remains blob `64d60f569690863723b65e231640ff2d387503b5`.

## Current blocker

Owner explicitly requested CLI use and provided replacement terminal and management credentials. Do not copy credentials from chat into Git or searchable memory. The hosted CLI was actually used; only app inspection and description update are exposed. Its API wrapper has no per-call token override. Current hosted connection returns 401 after credential rotation; the replacement keys were not tested.

Existing `coolify-mcp` app (`oyzznioap03u34xz125l90oq`) uses `COOLIFY_API_TOKEN` for its stored management credential. Terminal access requires a separate supported execution connection; the installed CLI has no server exec command. The workstation is offline, browser extension unavailable, and private Coolify URL unreachable from this scratch environment. Do not use scheduled jobs or deployment hooks as a substitute.

## Resume on the existing VPS

1. Restore the existing supported management/execution connections with the owner's supplied credentials. Do not ask for credentials again or assume that enabling the instance Terminal API toggle changes token permissions.
2. Inspect current gateway providers, owner identity/admin origin, Logto applications/resources and signed claim mapping. Reuse the authoritative provider for the Logto issuer. Preserve owner ID/email, grants, MCP IDs/aliases, scopes and approvals. The gateway API user PATCH does not support changing `auth_provider`.
3. Run the upstream baseline BFF tests, patched tests, typecheck and image build using the exact commands in the build-assets README.
4. Configure runtime variables through existing Coolify shared settings. Register the exact `/auth/sso/callback` URL. Apply the staged Compose patch only after validation, then manually deploy the existing app. Disable the retired persisted gateway providers and their bootstrap environment flags through the appropriate supported operations.
5. Verify normal private URL/TLS, owner Logto login, an actual gateway-backed admin read, ungranted-user denial, refresh and sign-out. Recheck all virtual-server IDs/aliases and the remaining requested features. A local UI session is not proof of gateway authorization.
6. Verify the desktop companion and management CLI separately; current upstream artifacts/version compatibility were not sufficient to claim those delivered. Record actual acceptance and then complete TASK-294.

No new custom portal, parallel app or architecture is requested. Authentication and feature completion remain outstanding.

## Follow-up: direct CLI token override verified

The owner clarified that the main CLI entry is fixed and `coolify_tty-Feb` is terminal-only. Coolify CLI v1.11.0 supports `--context` and a per-command `--token` override. Restoring the hosted wrapper's environment is not required when invoking the actual CLI with that override. The earlier guidance overstated the wrapper limitation.

This session downloaded the official v1.11.0 Linux CLI, verified the release archive against its published checksum, and ran an application read with the owner-supplied management token using `--token`. The token was not written into CLI context storage, source, this receipt or project memory. The CLI request to `https://coolify.int.mitechconsult.com` failed with HTTP 503 and an upstream connection failure before token validity could be established. An unauthenticated reachability check to the owner's main `ionos` URL, `http://100.98.98.38:8000`, returned HTTP 502 upstream failure. These are this session's network results, not evidence that the owner's repaired context or replacement key is invalid.

The task still needs a command runner connected to the existing private network. Use the actual CLI's management context and token override there; keep the terminal-only context for terminal operations. No additional token creation or management-token permission change is requested.

Official reference: [Coolify CLI token precedence](https://coolify.io/docs/cli/how-cli-works).
