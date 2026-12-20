---
name: filestash-storage
description: Use when choosing between native Filestash storage tools and Holdings catalog tools, configuring dynamic provider selection (B2 + Drive + local DAV), or discovering storage entry points through Code Mode.
---

# Filestash & Holdings storage — entry point

## Two storage capabilities, kept distinct

This consolidation (TASK-346 P3) keeps two storage capabilities side by side until the owner approves cutover. Do not merge them or retire either set without checking the consumers in `P3_report.md` §(c) (`verify_live_fleet.py`, `resource_identity.py`, `test_resource_identity.py`, `check_routes.py`).

| Capability | Backed by | Tools | Endpoint | Auth |
|---|---|---|---|---|
| Filestash native read/write | Filestash native gateway (`holdings-filestash`) | `ls`, `cat`, `pwd`, `cd` (read) + `save`, `mkdir`, `touch`, `mv`, `rm` (write) | `storage-read` (`c83487af…`), `storage-write` (`e9797150…`) | Logto (`login.mitechconsult.com/oidc`) |
| Holdings catalog read/write | Holdings catalog broker (`holdings_http.py` → private broker) | `holdings-search`, `holdings-metadata`, `holdings-copies`, `holdings-history`, `holdings-duplicates`, `holdings-plan-migration`, `holdings-browse`, `holdings-read` | `holdings-read` (`fe850a62…`, `/holdings/mcp`), `holdings-write` (`371eceef…`, `/holdings-write/mcp`) | Private bearer (`contextforge.int.mitechconsult.com`) |

**Use native Filestash tools** for direct file operations (list/read/write/move/remove) across the configured providers. **Use Holdings catalog tools** for exact-version reads, metadata, copies, history, duplicate detection, and migration planning over the cataloged holdings roots.

## Dynamic provider selection (B2 + Drive + local DAV)

The Filestash native gateway presents one virtual filesystem over dynamically selected providers — no provider is hardcoded:

- **Backblaze B2** — `salem-data` / `holdings-evaluation-task24-…` (S3-compatible, scoped v4 key: `listFiles`+`readFiles` only)
- **Google Drive** — `matt.salem85` / `holdings-evaluation-task24-…` (`drive.readonly` scope; uploads are refused by the provider)
- **Local DAV** — `holdingslocaldesktop` (Desktop share) and `holdingslocalexchange` (Probata exchange) via the local DAV server (`provider_dav_auth.py`) and rclone Combine tree

Provider choice is driven by the active Filestash session / connection config, not by a hardcoded host, port, or URL in this change. The deploy configs now resolve their bind addresses and ports from env vars (`FILESTASH_AUTH_BIND`/`FILESTASH_AUTH_URL`, `DUCKDB_ELT_BIND_ADDRESS`/`DUCKDB_ELT_PORT`/`DUCKDB_ELT_HEALTH_PORT`) instead of hardcoded `100.x` addresses.

## Code Mode discovery

Storage entry points are registered as ContextForge virtual servers reachable through Code Mode:

- Connect to `storage-read` / `storage-write` (Logto) for native Filestash file operations.
- Connect to `holdings-read` / `holdings-write` (private bearer) for Holdings catalog operations.
- OAuth protected-resource metadata lives in `deploy/hetzner/proxy/named-resources/`:
  - `storage-read-named-resource.json`, `storage-write-named-resource.json` (native Filestash, Logto)
  - `holdings-read-named-resource.json.in`, `holdings-write-named-resource.json.in` (Holdings catalog, reconciled to the Traefik-served paths `/holdings/mcp` and `/holdings-write/mcp`)
  - `storage-named-resource.json.in` (staged unified storage, `/storage/mcp`, not wired to traffic until cutover)
  - `storage-unified.yaml.in` (staged ContextForge proxy template for the unified endpoint, alongside legacy templates)

## Deprecated / do-not-call OpenList tools

OpenList is pivoted to Filestash (2026-12-14, `docs/DEAD-PIVOTED.md`). The OpenList files (`deploy/openlist.yaml`, `scripts/openlist_add_storages.py`, `deploy/docker/progress-board/openlist-bridge.mjs`) are preserved with deprecation headers per Rule 8 — **do not delete**. `server.mjs` (progress board) still imports `openlist-bridge.mjs` and is intentionally left working pending cutover.

The following OpenList tool names are orphaned — no Filestash native or Holdings equivalent exists, so they return errors if called. Do not route calls to them:

- `storage_stat` (OpenList) — no native equivalent
- `storage_search` (OpenList indexed) — no native equivalent
- `storage_copy` (OpenList) — no native equivalent

Call `ls`/`cat`/`holdings-browse`/`holdings-search` instead, depending on the capability needed.
