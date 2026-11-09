# B1: Container Studio database reads work again

> _Byline: Claude Code · Sonnet · 2026-11-09_

Chunk B1 of `docs/planning/unity-conversion-20261109/CHUNKS.md`. Fault found by `docs/receipts/2026-11-09-d9-review.md`: every Container Studio read under `/api/studio` returned 500 "Anonymous access not allowed" while health said "ready".

## Fix (commit `0b72f19a9`, deployed in `3a320916c`, Coolify deployment `egja7fvqkpsyfioy0f4pwyaj`)

- `propria_containerkit/async_transport.py`: the bridge keeps the sign-in credentials and the namespace/database it was given. When the server refuses a statement because the connection is anonymous or its session expired, it signs in again once, restores the scope and retries once. It uses the SurrealDB client's own `signin`/`use`; no new pooling layer. Sign-in at connect already existed in `workspace.py` and is unchanged.
- `propria_containerkit/api.py`: `/api/health` reads `cs_meta:schema`. A failed read returns 503 `database_unreadable` with the error; success returns 200 `ready`.
- `tests/test_signin_recovery.py`: refusal detection, embedded stores keep no credentials, health 200 then 503.

## Verified

| Check | Result |
|---|---|
| Container Studio suite (`surrealdb[embedded]==3.0.0b10`, `PYTHONPATH=src`) on HEAD plus this fix | 303 passed |
| Same suite in the shared checkout | 4 SMS tests fail only with the archived chat's uncommitted detector edits (below); not related |
| Live `GET https://platform-api.tilapia-skilift.ts.net/api/studio/api/health` | 200 `ready`, `connected: true`, engine `surrealdb-3.3.4` |
| Live `GET .../api/studio/api/containers?limit=2` | 200, rows returned (e.g. `ctr_01be1790d257ced40dee01cf`) |
| Forced re-sign-in, against the live `container_studio/workspace` database with the live `container_studio` login | Signed in: `cs_container` count 58. Then `invalidate` (ends only my own connection). The same query without the retry layer fails with "Anonymous access not allowed: Not enough permissions…", the production error. Through the bridge it succeeds, count 58. |

## Not proven live

- Health going unhealthy on a failed read is proven by the new test (200, then 503 `database_unreadable` when the read raises). I did not break the deployed app's own connection to show it, since that would break reads for everyone.
- I did not wait out the natural session expiry (CHUNKS.md says 30 minutes idle). The forced `invalidate` reproduces the same error and recovery. A later GET of the list after the app has idled is the cheap re-check.
- Coolify showed the app `running:unhealthy` at about 20:00Z, minutes after the deploy; Docker reported the container `Up (healthy)` shortly after. That status is the container's `/health`, not the Studio route.

## Uncommitted edits left by the archived chat (not committed, not reverted, not built on)

In `modules/Consignatio/ContainerStudio/`: `src/propria_containerkit/detectors/sms_backup.py`, `detectors/snapchat.py`, `engine.py`, `membership_api.py`, `sms_sets.py`, `workspace.py`, `tests/test_detectors.py`, `tests/test_detector_audit_fixes.py`, untracked `home.py` and `listing.py`, and the `home_writer` hunk in `api.py` (I staged only the health hunk). Probata `server/studio/` and web edits are also uncommitted there. These are what make the 4 SMS tests fail.
