# Seafile 13.0 Pro installation settings

Use the [13.0 Pro Docker guide](https://manual.seafile.com/13.0/setup/setup_pro_by_docker/) as the source of the vendor Compose project. Download the Pro env and server fragment, then the optional fragments used by the selected feature profile. Verify actual filenames from the manual before installing. The vendor Pro endpoints are `https://manual.seafile.com/13.0/repo/docker/pro/env` and `https://manual.seafile.com/13.0/repo/docker/pro/seafile-server.yml`. Place these in the project directory and choose the template's root paths for persistent app and database state. Set `SEAFILE_SERVER_HOSTNAME` to the client-facing FQDN and `SEAFILE_SERVER_PROTOCOL=https`; use `JWT_PRIVATE_KEY` consistent with the optional services sharing it. Supply the mandatory database and initial admin variables from the env template, including `INIT_SEAFILE_ADMIN_EMAIL` and `INIT_SEAFILE_ADMIN_PASSWORD` for first start.

| Component | 13.0 configuration surfaces |
| --- | --- |
| Core | Pro env and `seafile-server.yml`; persistent `seafile.conf`, `seahub_settings.py`, `seafdav.conf`, `seafevents.conf` |
| SeaSearch | `seasearch.yml`; env `INIT_SS_ADMIN_USER`, `INIT_SS_ADMIN_PASSWORD`, `SS_DATA_PATH`; `[SEASEARCH]` in `seafevents.conf` |
| Metadata | `md-server.yml`; shared `JWT_PRIVATE_KEY`; `ENABLE_METADATA_MANAGEMENT` and `METADATA_SERVER_URL` in `seahub_settings.py` |
| Thumbnail | `thumbnail-server.yml`; preserve the `/thumbnail` proxy route; `ENABLE_VIDEO_THUMBNAIL` if required |
| ONLYOFFICE | `onlyoffice.yml`; `ONLYOFFICE_JWT_SECRET` on both sides; match `ONLYOFFICE_APIJS_URL` to the actual browser route |
| Existing proxy | Remove `caddy.yml` from `COMPOSE_FILE` only after replacing its routes; consult [proxy map](https://manual.seafile.com/13.0/setup/use_other_reverse_proxy/) for services and prefixes |
| DAV | `[WEBDAV]` and `share_name = /seafdav` in the persistent `seafdav.conf`; real HTTPS path test |
| Storage classes | `[storage]` in `seafile.conf` and an in-container JSON path; `ENABLE_STORAGE_CLASSES` in `seahub_settings.py` |

With an external proxy, the core Docker upstream typically handles the UI, its internal file route and DAV. Validate paths as used by clients. Proxy add-on routes to the exact documented application listener, accounting for prefix stripping where the upstream expects a root URL. The vendor's example listener ports are not a mandate to publish them outside the private network. Use one consistent HTTPS external address and resolve it for the Office callback path.

When staging the same template in another environment, derive a fresh configuration from the pinned release rather than carrying live credentials and IP addresses between environments.

For AI, add `seafile-ai.yml` and use [the 13.0 AI settings](../../seafile-pro-ai/references/ai.md).
