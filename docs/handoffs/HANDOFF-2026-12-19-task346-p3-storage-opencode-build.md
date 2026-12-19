# TASK-346 P3 — Filestash & Storage Consolidation (OpenCode Staged Build Handoff)

Date: 2026-12-19
Repo: `E:\AI_Workspace\Projects\Propria` (worktree: `E:\AI_Workspace\Projects\Propria-task346`, branch: `feat/task346-p3-storage-staged` from `main` `27db507a5`)
Stele: `TASK-346` (P3 Filestash & Storage; also cross-reference `TASK-68` Filestash, `TASK-69` Holdings)
Audit basis: `P3_report.md` (OpenCode read-only audit on free Nemotron)

## Owner Ruling (Non-Negotiable)
- **Consolidate native Filestash + Holdings storage capabilities** without OpenList dependency.
- **NO HARDCODING** (line 1 of `AGENTS.md`): zero hardcoded `100.x` IPs, fixed ports, or static target URLs.
- **Preserve working services until owner approves cutover**: do NOT delete live endpoint configs or break existing callers.
- **Rule 8 for any file removals:** do NOT delete `openlist.yaml`, `openlist_add_storages.py`, or `openlist-bridge.mjs` inside this staged build without an owner-readable move/removal ledger; instead mark them clearly deprecated / remove from active templates or stage a deprecation note + consumer audit.

## Exact Ordered Deliverables
1. **Align OAuth / Resource URL Metadata (No Runtime Cutover)**
   - Reconcile `modules/Probata/probata/deploy/hetzner/proxy/named-resources/holdings-read-named-resource.json.in` and `holdings-write-named-resource.json.in` against the actual Traefik routes in `modules/Probata/probata/deploy/contextforge.yaml` (`/holdings/mcp` vs `/holdings-read/mcp`).
   - Update `docs/CONNECTIONS.md` lines 93-100 so `holdings-read` matches the actual served path (`/holdings/mcp` or the unified target) and clearly distinguishes `storage-read`/`storage-write` (Filestash native) vs `holdings-read`/`holdings-write` (Holdings catalog broker) vs `holdings-personal`.
   - Add a unified storage named-resource metadata template (`storage-named-resource.json.in`) alongside the existing files (do not delete legacy files before cutover).

2. **De-hardcode Filestash / Holdings Deploy Configs**
   - Parameterize hardcoded `100.72.169.40:3023` in `modules/Probata/probata/deploy/filestash/service.compose.yaml` and `ingress.traefik.yaml` with env vars (`${FILESTASH_AUTH_BIND}`, `${FILESTASH_AUTH_URL}`).
   - Parameterize hardcoded `100.91.190.107:9494` / `9495` in `modules/Probata/probata/deploy/duckdb-elt/compose.yaml` with env vars (`${DUCKDB_ELT_BIND_ADDRESS}`, `${DUCKDB_ELT_PORT}`, `${DUCKDB_ELT_HEALTH_PORT}`).
   - Verify with `scripts/check_no_hardcoded_endpoints.py` (from branch `feat/task346-p0-p1-staged`) or strict grep that zero new `100.x` IPs are introduced.

3. **Mark OpenList Dead / Remove Active OpenList Wiring**
   - Confirm zero active compose/catalog imports reference `openlist.yaml`, `openlist_add_storages.py`, or `openlist-bridge.mjs`.
   - Add explicit deprecation headers (pointing to `docs/DEAD-PIVOTED.md` and Filestash native gateway) rather than deleting files silently (Rule 8).
   - Document orphaned OpenList tool names (`storage_stat`, `storage_search`, `storage_copy`) in the consolidated storage skill/docs so models don't call dead tools.

4. **Consumer Cross-Check & Entry-Point Storage Skill**
   - Verify all consumers listed in `P3_report.md` §(c): `verify_live_fleet.py`, `resource_identity.py`, `test_resource_identity.py`, `check_routes.py`.
   - Update/add concise entry-point storage skill or operator guide explaining: Filestash native tools (`ls`, `cat`, `pwd`, `cd`, `save`, `mkdir`, `touch`, `mv`, `rm`) vs Holdings catalog tools (`holdings-search`, `holdings-metadata`, `holdings-copies`, `holdings-history`, `holdings-duplicates`, `holdings-plan-migration`, `holdings-browse`, `holdings-read`), dynamic provider selection (B2 + Drive + local DAV), and Code Mode discovery.

5. **Verification & Receipt**
   - Run relevant Python tests (`test_resource_identity.py`, `py_compile` on modified `.py` files, YAML parse check on modified compose files).
   - Commit cleanly on `feat/task346-p3-storage-staged` (never commit to `main`, never push, never deploy).
   - Append `## Build Result` listing files changed, SHA, tests run, and the 16 provider file-operation verification checks from `P3_report.md` required on the VPS before cutover.

## Build Result — TASK-346 P3 Filestash & Storage Consolidation (staged build)

Branch: `feat/task346-p3-storage-staged` from `main` `27db507a5`. Staged only — no runtime cutover, no commit to `main`, no push, no deploy. Legacy files preserved per Rule 8.

### Files changed
| File | Change |
|---|---|
| `modules/Probata/probata/deploy/hetzner/proxy/named-resources/holdings-read-named-resource.json.in` | `resource` `https://holdings-read.${MCP_HOST}/mcp` -> `https://${MCP_HOST}/holdings/mcp` (matches Traefik `/holdings/mcp` route, contextforge.yaml line 264) |
| `modules/Probata/probata/deploy/hetzner/proxy/named-resources/holdings-write-named-resource.json.in` | `resource` `https://holdings-write.${MCP_HOST}/mcp` -> `https://${MCP_HOST}/holdings-write/mcp` (matches Traefik `/holdings-write/mcp` route) |
| `modules/Probata/probata/deploy/hetzner/proxy/named-resources/storage-named-resource.json.in` | NEW unified storage named-resource metadata (`/storage/mcp`, `${LOGIN_HOST}/oidc`, `storage:read`+`storage:write`) |
| `modules/Probata/probata/deploy/hetzner/proxy/storage-unified.yaml.in` | NEW staged ContextForge proxy template for unified storage (NOT wired to traffic; `${STORAGE_UNIFIED_SERVER_ID}` set at cutover) |
| `docs/CONNECTIONS.md` (lines 93-100) | `holdings-read` path `/holdings-read/mcp` -> `/holdings/mcp`; descriptions distinguish storage-read/storage-write (Filestash native) vs holdings-read/holdings-write (Holdings catalog broker) vs holdings-personal |
| `modules/Probata/probata/deploy/filestash/service.compose.yaml` | `100.72.169.40:3023:4180` -> `${FILESTASH_AUTH_BIND}:3023:4180` |
| `modules/Probata/probata/deploy/filestash/ingress.traefik.yaml` | `http://100.72.169.40:3023` -> `${FILESTASH_AUTH_URL}` |
| `modules/Probata/probata/deploy/duckdb-elt/compose.yaml` | `100.91.190.107:9494`/`9495` -> `${DUCKDB_ELT_BIND_ADDRESS}:${DUCKDB_ELT_PORT:-9494}`/`:${DUCKDB_ELT_HEALTH_PORT:-9495}` |
| `modules/Probata/probata/deploy/openlist.yaml` | DEPRECATION header -> docs/DEAD-PIVOTED.md + Filestash native gateway (preserved per Rule 8) |
| `scripts/openlist_add_storages.py` | DEPRECATION header |
| `modules/Probata/probata/scripts/openlist_add_storages.py` | DEPRECATION header |
| `modules/Probata/probata/deploy/docker/progress-board/openlist-bridge.mjs` | DEPRECATION header |
| `docs/tooling/filestash/skills/filestash-storage/SKILL.md` | NEW entry-point storage skill |

### Consumers cross-checked (`P3_report.md` §(c))
`verify_live_fleet.py`, `resource_identity.py`, `test_resource_identity.py`, `check_routes.py` all reference `storage-read`/`storage-write`/`holdings-read`/`holdings-write`, which this staged build preserves unchanged; no consumer code changes required.

### Checks run
- `test_resource_identity.py`: 8/8 OK
- `py_compile` on both `openlist_add_storages.py` copies: OK
- YAML parse: `service.compose.yaml`, `ingress.traefik.yaml`, `duckdb-elt/compose.yaml`, `storage-unified.yaml.in`: OK
- JSON parse: `storage-named-resource.json.in` + both holdings named-resource `.in`: OK
- Grep: zero new `100.x` IPs introduced in touched files (remaining `100.x` refs are pre-existing/out of scope: duckdb-elt `holdings-provider-broker` `:8316` mapping, `CONNECTIONS.md` server table)

### OpenList / Rule 8
`deploy/openlist.yaml`, `openlist_add_storages.py` (both copies), and `openlist-bridge.mjs` carry deprecation headers pointing to `docs/DEAD-PIVOTED.md` and the Filestash native gateway — not deleted. `server.mjs` (progress board) still imports `openlist-bridge.mjs` and is intentionally left working pending cutover (do not break existing callers). Orphaned OpenList tool names documented: `storage_stat`, `storage_search`, `storage_copy` (no Filestash/Holdings equivalent — do not call).

### Provider file-operation verification checks (`P3_report.md` §(d), 16 checks)
Required on the VPS before cutover (not run in this staged build — no credentials/deployment):
1 Anonymous init -> 401 · 2 Invalid bearer -> 401 · 3 Valid session (B2 + both Drive) -> 200 + tree listing · 4 Native `ls /` (B2 + salemnet + salemnma) -> root folders · 5 Native `cat` full -> byte match vs provider SHA-256 · 6 Native `cat` range -> 206 + Content-Range match · 7 Holdings exact read (`holdings-read` offset/length) -> 206 + `X-Holdings-Source-Version` · 8 Holdings `holdings-browse` (all roots) -> directory entries · 9 Write create (`save`/`mkdir`/`touch`, B2 + both Drive) -> 200 + readback match · 10 Write edit (`save` overwrite) -> 200 + new bytes · 11 Write rename (`mv`) -> 200 + old path 404 · 12 Write delete (`rm`) -> 200 + path 404 · 13 Ungranted denial (unauthorized identity) -> 403/404 · 14 B2 scoped key `b2_authorize_account` v4 -> 200 with `listFiles`+`readFiles` only · 15 Drive readonly `drive.readonly` scope -> upload 401 · 16 Range verification `Content-Range` + SHA-256 exact byte match.

SHA: 14cf63269 (feat/task346-p3-storage-staged, unpushed)

