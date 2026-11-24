---
title: The devbox on ovh-files: what it has, when to use it
date: 2026-09-23
status: current
tags: [devbox, ovh-files, claude-code, agent-sdk, jobs, infrastructure, reference]
---

# The devbox on ovh-files

> _Byline: Claude Code · Opus 5.5 · 2026-09-23. Written on owner order 14:34 ("make a note somewhere that that box exists and when and why to use it and what it has"). Facts checked live on 2026-09-23. Re-check versions before relying on them._
> _Byline: Claude Code · Fable 5.1 · 2026-09-26. "How to reach it" rewritten for the new tailnet name `svc:devbox` and the public route `devbox.int`, both verified live 2026-09-27 04:00Z._
> _Byline: Claude Code · Opus 5.5 · 2026-10-02. "Where work lives" replaces "What persists" (the whole home has been the host volume since the 2026-09-28 deploy, and that deploy destroyed work kept outside it); the pre-redeploy guard; RDP moved to 13389; the ttyd terminal; the reserved Claude Code listener._

## What it is

A persistent Linux desktop and shell box (Kasm Ubuntu) that already has Claude Code, Python and Node. It runs on **ovh-files** as the Coolify app `devbox` (uuid `pd3xc78ahqkfswq12bpfqgy1`, project `agno-platform`).

- Container: the one named `devbox-pd3xc78ahqkfswq12bpfqgy1-<deploy stamp>`; find it with `docker ps --filter name=devbox-pd3x`. Image `probata-devbox:latest`, built by Coolify from `modules/Probata/probata/deploy/docker/devbox/Dockerfile` (compose `deploy/devbox.yaml`). Coolify auto-deploy is off on purpose: deploy explicitly, after the guard below.
- User: `kasm-user` (uid 1000).

## What it has (checked 2026-10-02, image built by Coolify deploy `4rstpgrt9hqzcsxyh3zvziw6`)

| Tool | Version / state |
|---|---|
| Claude Code | 2.1.287 at `/usr/bin/claude`; signed in with the owner's own subscription once he runs `/login` |
| Python | 3.12.3, with `uv`; shared venv `/opt/venv` (duckdb, httpx, pyarrow, pypdf, pypdfium2, pytz) |
| Node | 22.23.3 |
| Also present | `git`, `gh`, `opencode`, `codex` 0.160.0, `duckdb`, Docker CLI 29.8.2 (no daemon), `psql` 16.15, `rclone`, `jq`, `ttyd` 1.7.7, Synaptic, Chrome |
| Not present | Tailscale (the box is reached through the host's Tailscale Services) |
| Resources | Capped at 4 CPUs / 8 GB by `deploy/devbox.yaml`; host ovh-files has 8 cores, ~22 GB RAM |

## Where work lives

The whole home `/home/kasm-user` is the host folder `/data/probata/volumes/devbox/home`. It survives redeploys.

- **Agents work as `kasm-user`, in `~/work/<job>`** (host `/data/probata/volumes/devbox/home/work/<job>`). Use `docker exec -u kasm-user …`. A job's venv, logs and outputs go in its own folder there.
- `/root` is the host folder `/data/probata/volumes/devbox/root` (since 2026-10-02), so a `docker exec` without `-u` does not lose what it writes either.
- `/home/linuxbrew` is `/data/probata/volumes/devbox/linuxbrew`; `~/desktop` is the owner's desktop share `/mnt/desktop-share`.
- **Everything else is the container layer, and a redeploy destroys it**: `/tmp`, `/opt`, `/usr`, `/etc`, `/var`. `/tmp` is scratch only. A tool installed at runtime (`apt`, `npm -g`, `uv tool`) must also go into the Dockerfile, or it is gone after the next deploy.
- The 2026-09-28 deploy destroyed `.npm`, `.duckdb`, the old `.claude.json` and two agent work folders (`browser-journeys-*`), because they sat outside the volume of that time. `.claude.json` came back from `~/.claude/backups/` on 2026-10-02; the rest is gone.

**Every redeploy runs a guard first.** The guard is automatic since 2026-10-02 (owner, auto-guard A).
- coolify-write 1.3.0 runs it before `deploy_application`, `restart_application`, `start_application` and `stop_application` on this app.
- Nothing is sent to Coolify unless the guard reports safe. A refusal comes back as `GUARD_REFUSED` with the guard's output.
- `check_only=true` runs only the guard.

What the guard does (`modules/Probata/probata/deploy/devbox/pre_redeploy_check.py`):
- Lists the running container's writable-layer changes (`docker diff`).
- Sets aside named runtime churn: sockets, Kasm's self-extracting service binaries, bytecode caches.
- Copies everything else into `~/rescued/<UTC stamp>/<container>/files/`, with a manifest and a list of runtime-installed tools.
- Checks every copied file by sha256, and prints `SAFE TO REDEPLOY: yes` only when all of them match.
- `--dry-run` classifies without copying.

Where it runs:
- Installed copy: `/data/probata/config/predeploy-guard/` on ovh-files (`install_predeploy_guard.sh`).
- coolify-write reaches it with a dedicated SSH key. In root's `authorized_keys` that key is locked to `dispatch.sh`, which can only start this guard: `restrict`, no pty, no forwarding.
- To run it by hand: `ssh ovh-files-ts sudo python3 - < modules/Probata/probata/deploy/devbox/pre_redeploy_check.py` (login as in "How to reach it"; this exact command not yet run with the new login).

The UI's Redeploy button and the raw REST API do not run the guard. Use coolify-write.

## How to reach it

- Shell (checked 2026-11-24): `ssh ovh-files-ts` (the `~/.ssh/config` host alias on the owner's desktop: user `ubuntu`, tailnet `100.91.190.107`), then `sudo docker exec -it -u kasm-user $(sudo docker ps -q --filter name=devbox-pd3x) bash`. The older `root` login with the `ovh` key is refused.
- Claude Code in the browser (ttyd, since 2026-10-02): `http://100.91.190.107:7681`, tailnet only. It opens `claude` in `~/work` inside a tmux session that survives a closed tab. Claude Code is signed in with the owner's own subscription through Anthropic's login; the credentials stay in `~/.claude` on the host volume.
- As a Kasm Workspaces workspace (since 2026-10-02): https://kasm.tilapia-skilift.ts.net, short name `kasm.mitechconsult.com`, public `kasm.int.mitechconsult.com` behind Authentik.
  - Sign in as `msalem` (password in `~/.secrets/kasm.env`) and launch **Devbox**. It is the same image and the same home, in a session Kasm starts and stops.
  - **Sandbox** is a throwaway desktop.
  - Setup and proofs: `modules/Probata/probata/deploy/kasm/`.
- Desktop (Kasm, its own login: user `kasm_user`, password `VNC_PW`):
  - Tailnet: `https://devbox.tilapia-skilift.ts.net`, Tailscale Service `svc:devbox` on ovh-files. The short name `https://devbox.mitechconsult.com` redirects there on tailnet devices. Config: `modules/Probata/probata/deploy/tailscale/devbox-serve.hujson`.
  - Public: `https://devbox.int.mitechconsult.com`, behind Authentik first, then Kasm's login. Router `devbox-public` in `modules/Consignatio/docs/receipts/portal/propria-public-portal.yaml`.
  - Direct: `https://100.91.190.107:6901` (self-signed certificate).
- RDP on `100.91.190.107:13389` (moved off 3389 on 2026-10-02, which Kasm Workspaces needs for its own RDP gateway); Syncthing `:8384` / `:22000`. Tailnet IP only.
- Reserved, not built: the legal work desk's "consult Claude" listener will be a second service `devbox-claude` in `deploy/devbox.yaml` (same image, same home volume, tailnet only, Tailscale Service `svc:devbox-claude`). See the comment there.

## When and why to use it

- **Use it for server-side jobs that need Claude Code, the Claude Agent SDK, Python or Node, instead of building a new image.** Owner, 2026-09-23 14:33: reuse the existing boxes; nothing runs on the owner's desktop.
- **Run long jobs detached** with `docker exec -d …`, so they survive the session that started them. Logs go to a file under `~/work/<job>/`.
- **Pass secrets at run time** with `docker exec --env-file /data/probata/secrets/<job>/<file>.env`. Never store them in the devbox home.
- **Give each job its own folder and its own Python environment** (`uv venv ~/work/<job>/.venv`). Do not install into the system Python.

Current use: the Jev Tier-1 eval. Its work dir is `~/jev-eval` (host `/data/probata/volumes/devbox/home/jev-eval`), from before the `~/work` convention; its code lives in `modules/Probata/probata/scripts/jev_eval/`.

## The other boxes (not for these jobs)

| Box | Where | Has | Use |
|---|---|---|---|
| `opencode-server` | ovh-files, `https://opencode.tilapia-skilift.ts.net` | OpenCode headless server; Python 3.14.7 and Node 26 through mise; **no Claude Code** | Delegated agents on OpenCode (NIM and other models) |
| Kasm Workspaces | ovh-files, `svc:kasm` (https://kasm.tilapia-skilift.ts.net) | Devbox (this box's image and home), Devbox (RDP), Sandbox (throwaway) | Desktops in the browser. `exec-desktop`/`svc:desk` on ovh-app was retired for it on 2026-10-02 (stopped and renamed, not deleted) |
