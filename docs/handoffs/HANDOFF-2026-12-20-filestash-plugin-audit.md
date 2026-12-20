# TASK-346 P3 — Filestash Plugin Audit & Enterprise Gap Analysis (2026-12-20)

Branch: `feat/task346-p3-filestash-plugins` (base: `main` `2113ad226`)
Upstream pinned rev: `8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551`
Status: **Repo-only staged update — NO Docker build, NO container teardown, NO push.**

## 1. Built-in Defaults Already in Upstream `server/plugin/index.go` (19 requested)
`plg_backend_git`, `plg_backend_psql`, `plg_backend_samba` (SMB), `plg_backend_sftp`, `plg_backend_storj`, `plg_backend_tmp`, `plg_backend_url`, `plg_backend_webdav`, `plg_backend_dav`, `plg_backend_gdrive`, `plg_backend_local`, `plg_backend_nfs`, `plg_handler_mcp`, `plg_handler_console`, `plg_handler_site`, `plg_image_ascii`, `plg_image_c`, `plg_video_transcoder`, `plg_metadata_sqlite`.
*(Stripped from `index.go` in `Dockerfile.fts`: `plg_backend_backblaze` — Backblaze B2 is DEAD.)*

## 2. Already Compiled in `Dockerfile.fts`
`application_office`, `application_docxjs`, `authenticate_admin`, `authenticate_openid`, `authenticate_proxy`, `backend_ipfs`, `backend_nfs4`, `backend_syncthing`, `backend_virtualfs`, `handler_syncthing`, `gateway_seafile_s3`, `gateway_sftp`, `gateway_s3`, `starter_https`, `starter_http2`, `middleware_versioning`, `opener_htmlframe`, `workflow_base`, `search_sqlitefts`, `search_stateless`, `image_bimg`, `image_golang`, `image_light`, `image_transcode`, `video_thumbnail`, `override_actiondelete`, `override_download`, `widget_chat`, `widget_description`, `widget_favourite`, `widget_pgp`, `widget_recent`.

## 3. Already Installed on Live Hetzner Volume (`/mnt/HC_Volume_107813685/filestash/state/plugins/`)
`application_adobe.zip` (43 MB), `application_creative.zip` (5.4 MB), `application_dev.zip` (2.7 MB), `application_engineering.zip` (12 MB), `application_gis.zip` (298 KB), `application_musician.zip` (4.2 MB), `application_photography.zip` (4.9 MB), `application_science.zip` (1.15 GB — **do NOT bake into Docker image**), `propria_application_docx.zip` (75 KB), `propria_application_office.zip` (52 MB), `theme_gdrive.zip` (6.6 KB).

## 4. Newly Wired Go Source Plugins in `Dockerfile.fts` (Verified SHA-256)
| Plugin | SHA-256 | Notes |
|---|---|---|
| `plg_middleware_antivirus.zip` | `0d973657a889ef211e356d6e3d7e0988821db5626b74dbd40ad42e31d16e9829` | ClamAV; `LICENSE` copied |
| `plg_tracer_zipkin.zip` | `75c8941357a5ff02678af0e2f611e524deea34874d96149f54ea84dd761f848c` | Trace export; `LICENSE` copied |
| `plg_widget_banner.zip` | `22ecf490b8df4666bca6bb1acf56a7b8086cb24775435572d886e6cc70a7b903` | No `LICENSE` inside zip |

*(Separate frontend Vite/React source zip — NOT unzipped into `/src/server/plugin/`: `application_docx.zip`, sha256 `b9dbe93be947af7f40b6c5c7e8cb009359c13d089eb11a93aa36f94561b6772a`.)*

## 5. Enterprise-Only Plugins (Verified 404 on `downloads.filestash.app` & Absent from `github.com/mickael-kerjean`)
| Plugin | Actually Needed for Propria? | Practical Replacement / Approach |
|---|---|---|
| `plg_audit_compliance` (hash-chained trail) | **YES (high value)** | Lightweight custom **Rust runtime plugin** or append-only SurrealDB/PG hash-chained ledger |
| `plg_compliance_bagit` (BagIt archival) | **YES (useful for case exports)** | Small script/Rust plugin using standard BagIt spec (trivial: manifest + SHA-256 + tagmanifest) |
| `plg_compliance_encryption` (RFC 3161 timestamps) | **YES (chain of custody)** | Free RFC 3161 TSA call (`openssl ts` / Rust crate) alongside Holdings receipt |
| `plg_middleware_bin` (recycle bin) | **YES (safety)** | Small custom hook or rely on `plg_middleware_versioning` + soft-delete move to `.trash/` |
| `plg_search_es` (Elasticsearch search) | **YES (avoid duplicate indexing)** | Use our existing live **Holdings ES API** (`TASK-330`) or tiny Rust search plugin querying ES |
| `plg_config_env` | **Nice-to-have** | Env-rendered `config.json` entrypoint script already covers NO HARDCODING |
| `plg_starter_httpsfs` | **No (already covered)** | Tailscale / Traefik terminates real P0 certs cleanly in front of Filestash `:8334` |
| `plg_audit_log` | **Nice-to-have** | `plg_tracer_zipkin` + reverse-proxy access logs + Holdings audit table cover most of it |
| `plg_gateway_nfs`, `plg_starter_web`, `plg_search_semantic`, `plg_config_s3`, `plg_config_log`, `plg_widget_metadata`, `plg_widget_lock`, `plg_middleware_transfer`, `plg_application_shares`, `plg_application_signature`, `plg_middleware_watermark`, `plg_widget_outlook`, `plg_application_xslt` | **No (skip)** | Covered by existing tools or unnecessary complexity (Rule 6) |

## 6. Seafile FUSE Mount Prerequisite
When wiring Seafile FUSE into Filestash compose, use env-driven host path (`${SEAFILE_FUSE_MOUNT_PATH}`) with `:rslave` propagation so Filestash never sees a stale empty directory across Seafile restarts.
