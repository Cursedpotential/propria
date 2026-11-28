# D/F quarantine catalog reconciliation

Byline: Codex · GPT-6 · 2026-10-06.

## Verified result

On ovh-files, PostgreSQL `casebible.raw_duck.source_occurrences` now records the original source identity and quarantine destination for every successful move in the retained receipts:

| Source | Before recorded moves | After recorded moves | Matching audit records |
| --- | ---: | ---: | ---: |
| `local/D-Backup` | 10,811 | 10,811 | 10,811 |
| `local/F-case` | 0 | 41 | 41 |
| `local/F-Disk-Drill` | 0 | 9,165 | 9,165 |

The transaction inserted 9,206 missing F occurrences and 9,206 append-only `raw_duck.integrity_hold` records. D rows were already correct and were retained. Existing row identities, sizes, hashes, dispositions and B2 links were checked for preservation inside the transaction. All 9,206 new F records have unknown content hashes left NULL, `disposition=quarantined`, `integrity_status=moved_to_quarantine`, and `integrity_reason=all_zero_payload`.

F metadata contains the destination, historical move timestamp, receipt filename, SHA-256 and exact line number. These are historical verified move observations, not a new scan proving today's filesystem availability. No corpus bytes were scanned, moved, deleted or restored by this repair.

**Unresolved:** the old F scan counted 9,207 zero-filled files (41 case + 9,166 Disk Drill), but successful move receipts support 9,206 (41 + 9,165). No fabricated occurrence or move was added for the unexplained one-file difference.

## Root cause and execution proof

The previous `casebible/tools/quarantine_local_zero_catalog_20261002.py` only updated matching catalog rows. It did not create missing occurrences; F therefore remained absent even after its successful filesystem moves. The bounded replacement is `casebible/tools/quarantine_catalog_reconcile_20261006.py`.

Server job directory: `/data/consignatio/quarantine-catalog-20261006/`. Inputs were copied unchanged and their SHA-256 values independently matched the retained desktop receipts:

| Receipt under `docs/receipts/corruption-hunt/` | SHA-256 |
| --- | --- |
| `dbackup-quarantine-20261002.tsv` | `fd79d5d3bc1fea4cfba5357172cb22c57e1d65d82b69f74376dfdafcda0d4160` |
| `dbackup/20260913-124140-F-local-quarantine-APPLY.jsonl` | `36910a4d38fc9dddcc9b69aed2255fe6282e274b1c93d147e685ba68ac29b9ed` |
| `dbackup/20260913-124716-F-local-quarantine-APPLY.jsonl` | `0cf04516729e05b2be9d74ca14e92c74116af15e0f842a9b23b03af934758ea8` |

Temporal workflow `quarantine-catalog-20261006-run03`, run `01a11392-e605-7837-997e-a8d3963823f7`, completed all three scheduled/started/completed Activities: prepare, apply, verify. The transaction committed; independent read-only SQL also confirmed all 20,017 destinations and audit records. Server artifacts: `prepare.log`, `apply.log`, `verify.log`, stage SQL/JSON files and `temporal-receipt.json`. Python SDK 1.34.0 was installed in the job's isolated `python-deps` directory, not the host interpreter environment.

Four server-side synthetic tests passed: preparation does not require missing rows already exist; verification performs no catalog mutation; mutation preserves source identity fields; skipped, duplicate and wrong-destination receipts are handled correctly. SQL guards reject size, case, status and destination conflicts, and check audit completeness before commit. Repeat inserts are guarded by exact identity and audit existence checks.

Earlier attempts are retained as failed Temporal runs: run01 preparation was canceled after an inefficient case-insensitive join; run02 preparation rejected a misplaced postcondition before any data mutation. The join plan and stage boundary were corrected before successful run03. No partial catalog changes committed in either failed run.

This receipt proves live PostgreSQL reconciliation. It does not claim that an older dated Parquet publication was regenerated.

## Recovery status, independently checked

Read-only SQL against the existing historical `raw_duck.corrupt_recovery` table returned 10,811 D occurrences: **9,922 candidate replacements and 889 without a candidate**. The historical comparison uses filename and size; these are candidate matches, not content-validated replacements or completed restoration. The missing count is limited to that comparison's source coverage and date, not proof that all other providers lack a copy. The separate October 5 original/metadata restoration audit does not close this zero-filled replacement task.

## Hosted Intake deployment finding

Read-only Coolify checks confirmed the healthy `intake-engine` backend, UUID `dbae59tufgs5zqvb7ym9fozk`, but no separate Intake UI application. On ovh-app, `/data/dashboards/progress-board/intake-build/current.json` still points to `2026-09-19T01-25-33-000Z`, source fingerprint `c0ef74a2`. Progress-board route handling serves that bundle at `/intake/xplorer/`, exposed by the portal as `/progress/intake/xplorer/` behind Authentik.

The existing `apps/intake-engine/scripts/deploy-ui-release.sh` manually copies a remotely built UI bundle and updates the release pointer. The engine Dockerfile builds only the backend. This is an incomplete frontend delivery path, not an owner decision still needed about whether to use Coolify.

The existing progress-board Coolify deployment is the integration seam: build the current Xplorer bundle into its image, preserve the existing route, same-origin storage proxy and Authentik access, and avoid masking baked assets with the old release mount. The checked-in progress-board replacement configuration has a port-3020 cutover hold; this investigation did not take over that port or deploy a frontend. Automatic deployment remains disabled. Indexed filesystem search also requires runtime verification of `INTAKE_FILESYSTEM_API_URL`; a healthy backend alone does not prove that capability.
