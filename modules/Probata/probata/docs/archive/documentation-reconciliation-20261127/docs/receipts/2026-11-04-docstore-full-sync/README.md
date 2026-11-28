# Docstore first full sync on CocoIndex 1.1.0 — 2026-11-04

> _Byline: Claude Code · Opus 5.5 · 2026-11-04. Owner go-ahead: "Push and run" (05:34 EST)._

## What ran

| Step | Result |
|---|---|
| Code | `c04721014` on `main`: CocoIndex 1.1.0 retention guard (`retention.py`) and dot's fail-closed policy (`retention_policy.py`, `source_presence.py`). Dependencies from `e7b450f01` (CocoIndex 1.1.0, SurrealDB SDK 3.0.0b11, DuckDB 2.0.0, fastmcp 4.1.6). |
| Deploy | Coolify `propria-docstore` (`ywo2qvc5catoa79zgdur5o2j`), deployment `w5bxbxjpwjmeb9nr4l3wgzwv`, container started 10:36:25Z. Versions read in the container: cocoindex 1.1.0, surrealdb 3.0.0-beta.11, duckdb 2.0.0, fastmcp 4.1.6. |
| Baseline | `before.ndjson`: 1,584 documents, 21,348 chunks, 21,348 `chunk_of` edges. |
| Preview 1 | `app.update(preview=True)` under the worker lock: 1,219 files unchanged, 0 adds, 0 deletes, 0 errors. |
| Run 1 | `a2b19088080d4213975a7b907e2831f0`, 40 s, `retract_paths` empty. CDC verified 1,219/1,219, 0 missing, 0 hash mismatches. |
| Diff 1 | `after-run1.ndjson` is byte-identical to `before.ndjson`: every document, body, chunk text, vector and edge unchanged. |
| Staging | dot's six reports (commits `e85a05c15d`, `640834bc`, local `main`, not pushed) copied from `main` to `/data/probata/volumes/docstore-sources/reviews/infrastructure-20261104/` (root:root 644). |
| Preview 2 | 6 file adds, 6 chunk-group adds, 0 deletes, 0 errors. |
| Run 2 | `639389292a2348ea89a44fe435cb0384`, 72 s. CDC verified 1,225/1,225, 0 missing, 0 mismatches. 6 documents enriched (remote LLM), 0 failed. |
| Diff 2 | `after-run2.ndjson`: +6 documents, +64 chunks, +64 edges; all 1,584 / 21,348 / 21,348 earlier records unchanged. |
| Health | Container `healthy`, `/health` `ok: true`. |

## The six reports

Each stored `content_hash` equals the sha256 of the committed blob, the local working copy and the staged copy.

| Canonical path (`propria/docs/reviews/infrastructure-20261104/…`) | sha256 | Chunks |
|---|---|---|
| `README.md` | `e89755936c4d93941dff7692e9cfc986ba748761ad51303458e0d4e0379ee6d7` | 5 |
| `coolify-description-review-20261104.md` | `47f7599fcc5967dedbf5043de5b1cac27a55d99b36e019bed90f1ed31a45a39f` | 4 |
| `host-services-inventory-20261104.md` | `67b11fbb0efff9a270d75149beaef9bd54946fe123232d81bf77755ad76fc419` | 11 |
| `postgres-consolidation-inventory-20261104.md` | `f8abfce56548f0d4b5fb0f7fef1533c524ffeb681ab7b32fe4a2c862f2db51ee` | 23 |
| `propria-download-pin-audit-2026-11-04.md` | `cdd3ea104c1327339cf1217e0cbefbdaa9d5952e5522c0c87e0708919a6a2bd5` | 16 |
| `storage-deployment-checklist-20261104.md` | `f9ea4788e322f2c45cb21e575b329099d6b9aa732bff27b00fa8319c65f57e18` | 5 |

Read back: `docstore-search` (domain `infra`) ranks the PostgreSQL inventory first (score 0.965); `docstore-get` returns the full checklist body.

## Snapshot files (gitignored; only in the desktop's main checkout, `E:/AI_Workspace/Projects/Propria`, at this path)

| File | sha256 |
|---|---|
| `before.ndjson` | `a36c04646885701fa0a3aa4fae287b805210310aa7b4654675c8c461e9777226` |
| `after-run1.ndjson` | `a36c04646885701fa0a3aa4fae287b805210310aa7b4654675c8c461e9777226` |
| `after-run2.ndjson` | `929cd37f43d73dede39638d53de0ddd004e687deb01c308288ed99eaa5847b35` |

`snapshot.py take` hashes in SurrealDB (bodies, texts and vectors never leave the server); `snapshot.py diff` compares two snapshots.

## Not covered

- The live probe (`tests/release/coco_retention_probe.py`) and dot's tests were run on Linux (WSL, the image's lock file), not inside the container, which has no pytest.
- No source was missing, so the hold path (`RetractionHeld`) did not fire on the live store; it is proven only by the probe.

## Regression this deploy caused, and its fix

- **Cause:** the upgrade to `mcp` 2.3.0 / `fastmcp` 4.1.6. `streamable_http_client` now yields `(read, write)` with no session-id callback, and the SDK's HTTP library is `httpx2`. The control server's native client unpacked three values, so every native Docstore call failed from the 10:36Z deploy until the fix: flags (search showed "critical decisions unavailable"), flag writes, revisions, handoffs, `verify_index`, admin calls and memory writes. Search, get and the sync runs were not affected; they don't use that client.
- **Fix:** commit `84148027e` (native_transport, governance, cli, surface, remote_memory; `httpx2>=2.16.0` declared). Before the commit, the patched code ran inside the live container against the real endpoint (102 flags read). On Linux: retention policy 30 passed, retention probe verified, control tests 332 passed and 3 skipped.
- **Deployed:** n8js5fdpsykgilgy8anbacfj, container `20261104T125307`, healthy. Live after deploy: `docstore-flags` returns flags, `docstore-search` reports `critical_context.status: active`, `docstore-verify-index` runs, `docstore-memory-recall` works.
- **The native server sends no session id** under the protocol SDK 2.3 negotiates, so session cleanup reports `no_session`. Asked for the older protocol (`2025-06-18`), the same server does send one.

## Multi-root tool paths, fixed

- **Bug (older than this deploy):** the control tools built the stored path as `docs/` + the given path, the single-root rule. Everything outside Probata is stored under its project prefix (`propria/docs/...`, `consignatio/docs/...`), so `docstore-verify-index` reported those files `missing`. Index execute/selected, the selected-update plan, revision capture and the worker API also refused or mis-sent non-`docs/` paths. dot reproduced it with three path forms.
- **Fix:** commit `b10100815`. `scripts/docstore/source_paths.py` is now the one resolver. It takes the stored path or a docs-root-relative path and returns the canonical stored path, using the same registry roots, prefixes and patterns as the worker's snapshot. All the tools above use it.
- **Verified:**
  - Linux: control tests 350 passed (including a real seven-root registry test), retention policy 30 passed, retention probe verified.
  - Deployed as 2jqewmz6mobjlhv2nxsianms, container `20261104T131540`, healthy.
  - Live `docstore-verify-index`: all six reports `hash_match` in both forms, chunk counts 5/4/11/23/16/5, no broken links. `probata/PROJECT_CANON.md` resolves to `docs/PROJECT_CANON.md` (`hash_match`, 29 chunks). A nonexistent form (`propria/reviews/...`) is still refused.
