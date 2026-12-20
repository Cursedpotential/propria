# TASK-346 P3 Pass 2 — Filestash + `fdrive` + Seafile FUSE + Retire Dead Systems

Date: 2026-12-19
Branch: `feat/task346-p3-storage-staged` (worktree: `E:\AI_Workspace\Projects\Propria-task346`, base: `dfad39b63`)
Stele: `TASK-346` (P3 Filestash & Storage; cross-ref `TASK-68`, `TASK-69`)

## Locked Owner Rulings (2026-12-19)

1. **Canonical gateway:** **Filestash** (`propria-filestash:drive-rate-3ce9252f2`) + **Filestash Drive (`fdrive`)** (`https://github.com/mickael-kerjean/fdrive`) for local cache, real-time delta sync, conflict management, offline sync-back, Linux FUSE, Windows `cfapi`, and Docker storage driver.
2. **Primary storage:** **Google Drive *through* Filestash** — tune VFS cache, dir cache, timeouts, and `429`/`5xx` retry/backoff so Drive lag never drops callers. Refresh `salemnet`/`salemnma` Drive OAuth grants if still `invalid_grant`.
3. **Seafile FUSE mount:** mount into Filestash with `:rslave` propagation via `plg_backend_local` / `plg_backend_virtualfs` (complementing existing `gateway_seafile_s3`).
4. **Protocol selection:** Filestash native API/MCP + WebDAV (HTTPS/Tailscale) for Google Drive/cloud; SMB2/3 for Windows (`Cursed-WS`); NFSv4 only for real local Linux volumes.
5. **Custom plugins:** Filestash supports **Rust runtime plugins** (`https://www.filestash.app/2026/09/10/rust-runtime-plugin/`) — fallback for any Enterprise-gated compliance/custody capability.
6. **Dead / Retired systems (add to `docs/DEAD-PIVOTED.md`):**
   - **OpenList** — dead containers removed live on `ovh-files-ts` (`openlist-pn6t3nsdrhnxnueuwe7756g5-20261112T154603`) and `ovh-app` (`openlist-bw29n3jnopmtwosz7iqcduzm-20261116T142732`, `/srv/openlist` cleanly unmounted).
   - **Progress Board** — verified not running anywhere live (`coolify-db`, `hetzner-ts`, `ovh-app`, `ovh-files-ts`); last caller of `openlist-bridge.mjs`.
   - **Backblaze B2** — dead (`b2/salem-data`, `B2Root`, `backblaze-b2-*` patches in `Dockerfile.fts:346-351`, `casebible-b2.json`).

## Full Desired Filestash Plugin Manifest (`Dockerfile.fts`, pinned rev `8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551`)

| Category | Already Included | Add / Verify on Devbox Build | Skip / Drop |
|---|---|---|---|
| **Starter** | `starter_https`, `starter_http2` | **`starter_httpsfs` (active pick — P0 mounted Tailscale/ACME certs)**, `starter_web` | `starter_tor` |
| **Backends** | `backend_ipfs`, `backend_nfs4`, `backend_syncthing`, `backend_virtualfs` | `backend_git`, `backend_psql`, `backend_smb` (`samba`), `backend_sftp`, `backend_storj`, `backend_tmp`, `backend_url`, `backend_webdav`, `backend_dav`, `backend_gdrive`, `backend_local` | `backblaze-b2-*` patches (DEAD) |
| **Applications / Viewers** | `application_office`, `opener_htmlframe`, `widget_pgp`, `application_docxjs` | `application_adobe`, `application_creative`, `application_dev`, `application_engineering`, `application_gis`, `application_photography`, `application_science`, `application_xslt`, `application_docx` (eigenpal editor) | — |
| **Search** | `search_stateless`, `search_sqlitefts` | **`search_es` (PRIORITY — live shared Elasticsearch, env-driven)**, `search_semantic` | — |
| **Config** | default `config.json` | **`config_env` (primary — NO HARDCODING)**, `config_s3`, `config_log` (verify secret redaction) | — |
| **Media / Thumbnailers** | `image_transcode`, `video_thumbnail`, `image_golang`, `image_bimg`, `image_light` | `video_transcoder` (HLS; check ffmpeg libs), `image_ascii`, `image_c` | — |
| **Gateways / Handlers / Widgets** | `gateway_mcp` (`plg_handler_mcp`), `gateway_sftp`, `gateway_s3`, `gateway_seafile_s3`, `middleware_versioning`, `widget_chat`, `widget_description`, `widget_favourite`, `widget_recent` | `gateway_nfs`, `handler_site`, `handler_console`, `tracer_zipkin`, `widget_banner`, `widget_metadata`, `widget_lock`, `middleware_transfer`, `application_shares`, `application_signature`, `middleware_watermark`, `widget_outlook` | — |
| **Security / Audit / Compliance** | — | **Recommended:** `audit_log`, `audit_compliance`, `compliance_bagit`, `compliance_encryption`, `middleware_bin` *(check OSS vs Enterprise; Rust plugin fallback)*. **Optional:** `middleware_antivirus` (`clamav`), `middleware_session`, `middleware_iddle_session`, `security_notification`. | `security_block`, `compliance_nfz42020`, `compliance_fips`, `middleware_quota`, `security_scanner`, `security_steganography` |

## Staged Pass 2 Scope (Local Repo, Zero Pushes, Zero Deploys)
1. Record **Progress Board** and **Backblaze B2** in `docs/DEAD-PIVOTED.md` (alongside OpenList).
2. Add deprecation header to `modules/Probata/probata/deploy/docker/progress-board/server.mjs` and `modules/Probata/probata/deploy/vault-v1-mount.yaml` (no silent deletion — Rule 8).
3. Replace `/srv/openlist` folder name with `${STORAGE_ROOT:-/srv/storage}` across active compose, systemd units, `config/shared-variables.json`, and 3 `casebible` ELT scripts (`B2_ROOT` default).
4. Update `modules/Probata/probata/deploy/filestash/Dockerfile.fts` manifest note + drop `backblaze-b2-*` patches (actual zip checksums/upstream plugin dir verification happens on the VPS devbox build).
5. Update `docs/tooling/filestash/skills/filestash-storage/SKILL.md` with Google Drive primary + `fdrive` + Seafile FUSE (`:rslave`) + protocol selection + Rust plugin note.
