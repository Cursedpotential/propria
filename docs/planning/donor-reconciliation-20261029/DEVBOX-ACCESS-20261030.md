# Devbox access reconciliation — 2026-10-30

By Codex, Studio/devbox access subagent. No credentials are included in this receipt.

## Current result

**Homepage correction is deployed and verified live.** Both served portal variants now link Devbox directly to `https://devbox.tilapia-skilift.ts.net/` and describe the persistent KasmVNC desktop with username `kasm_user`. The obsolete Surrealist tile is absent. The public variant explicitly says Tailscale is required.

The existing devbox server and credential work through both HTTPS and authenticated WebSocket. The actual automated browser session loaded KasmVNC but failed its WebSocket authentication, so **a usable browser desktop is not accepted yet**. No server-side authentication failure or expired credential was established. Do not equate these protocol checks with a successful user login.

The corrected mismatch was that Homepage advertised **Kasm Workspaces** while its link opened the single existing **KasmVNC desktop**. The Workspaces username and password are not the authentication scheme on that live route.

## Portal deployment receipt

- Existing worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/homepage-services-20261029`; branch `codex/homepage-services-20261029`.
- Change: [commit 61fa757620fd6f9160eb02d5b0bf258dbe9afd9c](https://github.com/Cursedpotential/propria/commit/61fa757620fd6f9160eb02d5b0bf258dbe9afd9c). Only `deploy/portal/tailnet/services.yaml` and `deploy/portal/public/services.yaml` under `modules/Probata/probata` changed. YAML parsed successfully; a structured before/after comparison confirmed every other tile was unchanged.
- The prior live pin was `e59c315ffe28cde3a07182d869c0e707d4f5edb0`. The existing checkout's intervening commit `23ee49904` contained only the previous Homepage handoff document, outside the image build context. No unrelated runtime changes were bundled.
- Exact previous files were copied and hash-verified in the existing backup slot: `E:/backup/Propria-rebuild-current/homepage-access-20261030/{tailnet,public}/services.yaml`; prior deployment pin is recorded alongside them in `deployment-before.json`.
- Existing Coolify application `tvnv932wjspjd6xj8uvb2r0f` was pinned to the exact new commit, read back, and deployed in place. Deployment `1hkwpey8mnicpdevo5bxhjko` reached `finished`.
- Replacement containers `homepage-tvnv932wjspjd6xj8uvb2r0f-20261030T122846` and `homepage-public-tvnv932wjspjd6xj8uvb2r0f-20261030T122846` both reported `running` and `healthy`. These replace the existing portal instances; no parallel portal application was added.
- Deployed `/app/config/services.yaml` bytes matched the committed Git blobs exactly: tailnet SHA-256 `06893f0034a9db5932a9684c5c778ff46cc858003827bb89b379076e83fa7fb1`; public SHA-256 `cccd2f98beb6ea98656d8ac45e3d65246e89497a7e43ad7710c7a648a62adcc2`.
- Actual Chrome DOM checks inside Kasm at `https://homepage.tilapia-skilift.ts.net/` and the public instance's tailnet backend `http://100.72.169.40:3012/` returned the corrected Devbox URL/description and zero Surrealist links. Both rendered at a 1600-pixel viewport with `scrollWidth: 1600`. This verifies rendered tiles and no horizontal overflow at that width; it is not a full visual audit or public Authentik sign-in acceptance.
- Final Coolify readback: portal `running:healthy`, pin `61fa757620fd6f9160eb02d5b0bf258dbe9afd9c`; Surrealist service `jxh28zhi8i1o94wcznpvhjbn` is `exited` after the parent's authorized stop. Its configuration and files were not deleted.

## Verified current endpoints and login identity

| Item | Current observation |
|---|---|
| Direct desktop URL | `https://devbox.tilapia-skilift.ts.net/` |
| Current Homepage Devbox tile | `https://devbox.tilapia-skilift.ts.net/` (corrected by the deployment above) |
| Both Tailscale service targets | `https+insecure://100.91.190.107:6901` |
| Direct fallback | `https://100.91.190.107:6901/` (self-signed backend certificate) |
| Authentication | HTTP Basic, realm `Websockify` |
| Username | `kasm_user` |
| Existing credential source | `C:/Users/matts/.secrets/devbox.env`, variable `VNC_PW` |
| Credential reconciliation | Local `VNC_PW` equals running container configuration; equality checked without displaying either value |
| Incorrect credential context | `kasm.env` / historical Workspaces username `msalem` does not describe the live KasmVNC route |
| Existing runtime | `devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, running since `2026-10-11T13:27:53.250430724Z` |
| Coolify owner | application `pd3xc78ahqkfswq12bpfqgy1` |

Before the correction, actual Homepage DOM readback showed the Devbox tile text: `Kasm Workspaces — Devbox (Claude Code inside), Devbox (RDP), Sandbox`. The source and deployed tile were corrected by the receipt above. The prior files remain in the exact backup paths and Git history.

## Verification performed

1. Read the active `Fix Propria platform access` Codex chat (`01a18c9c-f1a8-7cb1-baea-3846d65a7766`, host `local`) before touching access. That task is handling ContextForge/Authentik OAuth and the unified Docstore plugin. No message was sent to that chat and no shared Authentik, ACL, or OAuth configuration was changed here.
2. Read the current devbox Coolify record and Docker runtime state without redeploying it.
3. `devbox.tilapia-skilift.ts.net` and direct port 6901 returned HTTP 401 without authentication and HTTP 200 with the existing `kasm_user` credential. The response was the actual KasmVNC HTML page.
4. `kasm.tilapia-skilift.ts.net` returned the same HTTP Basic challenge and HTTP 200 KasmVNC page with that same credential.
5. Live Tailscale service configuration confirmed `svc:devbox` and `svc:kasm` both proxy the same port 6901. No route change was made.
6. Sent authenticated WebSocket upgrade requests to `/websockify` on the Tailscale hostname and direct port 6901. Both returned HTTP `101 Switching Protocols` and the binary RFB protocol greeting. This proves the proxy and backend can deliver the authenticated desktop transport.
7. Ran Chrome only inside the existing Kasm container. The browser loaded the real Homepage and confirmed its tile link. Browser authentication variants loaded KasmVNC, but its WebSocket failed with `HTTP Authentication failed; no valid credentials available`; the visible KasmVNC state was `Failed to connect to server`. The canvas was the 700×230 connection/error surface, not a desktop framebuffer. No screenshot or authenticated desktop success is claimed.
8. All temporary browser probes exited; no host, devbox, container, or service restart was issued. The temporary browser used only `/home/kasm-user/.local/state/propria/devbox-access-browser`; no user's normal browser profile was used or cleared.

## Remaining acceptance

- The Homepage tile correction and obsolete Surrealist tile retirement are complete and live. The remaining task is successful browser desktop authentication, distinct from the verified server/proxy transport.
- Confirm the owner's browser is using `kasm_user` and the existing `devbox.env` credential, rather than the former Workspaces login. Chromium browsers support KasmVNC HTTP Basic over WebSocket; the automated harness's auth failure is not proof the same credential fails in the owner's browser.
- If the owner still cannot connect with the verified identity, inspect that specific browser challenge and WebSocket request. Do not reset credentials, disable authentication, alter shared SSO, or redeploy the devbox to compensate for an unproven cause.
- Studio's Linux launch remains a separate unresolved problem documented in [STUDIO-STATUS-20261030.md](STUDIO-STATUS-20261030.md). Its installed package is preserved under the owner's latest instruction.

Official protocol references: [KasmVNC server authentication and networking](https://kasmweb.com/kasmvnc/docs/master/serverside.html), [KasmVNC browser requirements and HTTP Basic authentication](https://www.kasmweb.com/kasmvnc/docs/master/clientside.html).
