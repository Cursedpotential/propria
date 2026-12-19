# Handoff: TASK-346 P0 CoreDNS + P1 Coolify + Anti-Hardcoding CI

**Branch:** `feat/task346-p0-p1-staged` (isolated worktree `E:\AI_Workspace\Projects\Propria-task346`). `Propria` / `Propria-phase2` untouched. Nothing pushed or deployed.

## DEAD / PIVOTED / RULINGS

- DEAD: none.
- PIVOTED: none.
- RULINGS applied:
  - Technitium DNS migration is deferred to TASK-347 (not present in this stack); CoreDNS stays authoritative for `int.mitechconsult.com`.
  - Native Coolify MCP is read-only; authorized writes route only through the hosted `coolify` CLI or typed Coolify REST API under a separate terminal permission (management credential), never copied into `~/.claude.json`. One endpoint + one ContextForge virtual server.
  - Stale public `http://100.98.98.38:8000/api/v1` (closed 2026-09-14) removed from all in-scope files; not replaced with a default.

## Changes staged for commit (10 files)

P0 CoreDNS:
- `modules/Probata/probata/deploy/dns/int.mitechconsult.com.zone` — service A records converted to CNAMEs at Tailscale service identities (`logto`, `coolify`, `contextforge`, `contextforge-ui`, `devbox`, `filestash`, `opencode`, `workbench`, `temporal` → `*.tilapia-skilift.ts.net.`); `ns1`/`ns2` kept as A; catch-all `* IN A 100.124.0.81` removed; Technitium-deferred note added. `Corefile`/`Dockerfile` unchanged.
- `modules/Probata/probata/deploy/dns/check_routes.py` — removed hardcoded `HETZNER`/`LINODE`/`OVH` 100.x constants; kept `EDGE` for public MCP only; route targets (tsnet identity + path + expected statuses) loaded from runtime config JSON (`ROUTE_TARGETS_CONFIG` env, default `route-targets.json`); private services resolve via OS resolver (no pinned-address assertion).
- `modules/Probata/probata/deploy/dns/route-targets.json` (new) — checked-in runtime config; 21 private service entries, all `*.tilapia-skilift.ts.net`, no 100.x IPs.

P1 Coolify:
- `deploy/linode/coolify-mcp.yaml` — `COOLIFY_API: ${COOLIFY_API_URL}` (env var, required; no stale default).
- `deploy/host/coolify_tailnet_forward.py` — forward target reads `COOLIFY_TAILNET_FORWARD_TARGET` (env, required); stale `TCP:100.98.98.38:8000` removed.
- `deploy/portal/coolify_app.py` — `COOLIFY_API_URL` required (no stale default); dead-URL docstring removed.
- `scripts/coolify_manual_deploys.py` — `COOLIFY_API_URL` required (no stale default).
- `docs/receipts/2026-12-19-coolify-mcp-read-only.md` (new) — concise primary Coolify skill/doc receipt stating the read-only ruling and write path.

Anti-hardcoding CI:
- `scripts/check_no_hardcoded_endpoints.py` (new) — scans `deploy/` + `scripts/` added lines in a git range for tailnet 100.x IPs, stale `:8000`/`:8765` endpoints, and generated Coolify `sha256:...` container IDs; values already on the base revision are audited (warning), newly introduced values fail the build. Modes: `--cached`, `--range BASE..HEAD|BASE...HEAD`, `--audit`. Mirrors `scripts/check_storage_config.py` / `.github/workflows/storage-config.yml` style.
- `.github/workflows/coolify-endpoint-guard.yml` (new) — PR/push gate running the checker on the proposed range, plus an `--audit` inventory on push.

## Verification

- `python -m py_compile` green on all five touched/new Python files.
- Targeted unit assertions on `check_no_hardcoded_endpoints.violations()` pass (IP/endpoint/container-ID detection, comment skipping, env-driven config).
- `python scripts/check_no_hardcoded_endpoints.py --cached` on the staged diff: **0 newly introduced, exit 0** (CI gate green).
- `python scripts/check_no_hardcoded_endpoints.py --audit` reports only pre-existing references across the tree, exit 0.

## UNCOMMITTED

None once this handoff is committed (all 10 paths staged). Working tree otherwise clean on `feat/task346-p0-p1-staged`.

## BLOCKED ON OWNER

Remote VPS verification (P0 report §d) cannot be performed from this isolated worktree: `git fetch origin`, `tailscale status`, `dig @<DNS_TAILNET_IP>`, `openssl s_client`, running `check_routes.py` on `linode-propria`/`ovh-files`/`ovh-app`, and the zero-central-proxy proof window (`docker stop coolify-proxy`). These require tailnet access and owner cutover approval. Rollback artifacts (`/data/coolify/proxy/backups/`, Traefik config) should be retained until sign-off.

## References

- Audit inputs: `C:\Users\matts\.gemini\antigravity\brain\9a7afd7a-c4db-4db1-8514-47a9fd5c951a\scratch\P0_report.md`, `P1_report.md`
- Style template: `scripts/check_storage_config.py`, `.github/workflows/storage-config.yml`
- Connection/Coolify endpoints: `docs/CONNECTIONS.md`, `docs/receipts/2026-12-14-hosted-coolify.md`

## Resumption plan

Commit the 10 staged paths on `feat/task346-p0-p1-staged`, then submit the remote VPS verification results (§d of the P0 audit) to the owner for cutover approval. Do NOT push or deploy.
