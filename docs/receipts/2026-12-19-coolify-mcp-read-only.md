# Coolify MCP: native surface is read-only; writes go through hosted CLI / typed REST API

**Status:** governing receipt for the Coolify integration in this repo (TASK-346 P1). Supersedes any in-repo implication that the native Coolify MCP is a write surface.

## Governing rule

- **The native Coolify MCP (`coolify-write`, https://coolify.mcp.mitechconsult.com/mcp) is read-only.** It exposes the read cluster plus diagnostics only (`get_*`, `list_*`, `get_service_env`/`list_application_envs` name-only, port collision check). It does **not** expose `create/update/delete/application`, `deploy/restart/stop/start`, database/service/project lifecycle, `coolify_api` passthrough, or any env-value write.
- **Authorized writes route only through the hosted CLI (`coolify`, v1.11.0) or the typed Coolify REST API**, each under a **separate terminal permission** (a distinct management credential/context). The terminal credential is never mixed into the native MCP read credential and is never copied into `~/.claude.json`.
- **One endpoint + one ContextForge virtual server:** operations target `https://coolify.mcp.mitechconsult.com/mcp` backed by a single ContextForge virtual server; the native upstream holds the read-only credential. Redundant surfaces (retired OVH Coolify MCP, retired MemSearch containers) are stopped/absent.

## Where writes happen

| Action | Path | Permission |
|---|---|---|
| Read / inspect Coolify | native MCP `https://coolify.mcp.mitechconsult.com/mcp` | native read-only credential |
| Authorized write (app description/env, deploy, etc.) | hosted `coolify` CLI or typed REST API | separate terminal permission (management credential/context) |

## In-repo de-hardcoding (TASK-346 P1)

- `deploy/linode/coolify-mcp.yaml`: `COOLIFY_API` now reads `${COOLIFY_API_URL}`; the stale `http://100.98.98.38:8000/api/v1` (closed 2026-09-14) is removed, not defaulted.
- `deploy/host/coolify_tailnet_forward.py`: forward target reads `COOLIFY_TAILNET_FORWARD_TARGET`; the stale `TCP:100.98.98.38:8000` is removed.
- `deploy/portal/coolify_app.py`: `COOLIFY_API_URL` is required (no stale default); dead-URL docstring removed.
- `scripts/coolify_manual_deploys.py`: `COOLIFY_API_URL` is required (no stale default).

The hosted CLI covers `cli_get_application` / `cli_update_application_description` as the proven read/write pair; additional authorized write paths are added as separate CLI commands, each gated by terminal permission. Every authorized write is verified by a CLI write followed by an independent API readback (separate client/token) confirming the saved value, with the app remaining `running:healthy` before and after.

## Verification

CI: `.github/workflows/coolify-endpoint-guard.yml` runs `scripts/check_no_hardcoded_endpoints.py` on PR/push diff ranges of `deploy/` and `scripts/`; existing hardcoded tailnet endpoints are audited (warning), newly introduced ones fail the build.
