# Engine "work" step on one real container — findings, before any run

> _Byline: Claude Code · Opus 5.5 · 2026-11-09. Task from the orchestrator session: run the SBV-derived Go engine (`PackageProcessWorkflow` → `MemberExtractWorkflow`) on one real container and land extracted records in SurrealDB. Status: **not run.** The code contradicts the brief; this receipt is the evidence and the options._

## What the engine reads today

- `PackageProcessWorkflow` (`modules/Probata/probata/modules/engine/packageprocess/workflow.go:72`) takes `{subject, matter_id, request_key, package_id}` and gets its members from the Python Activity `package_resolve_members_activity` (`modules/Consignatio/Intake/backend/src/casebible_index/investigation/package_process.py:214`).
- That Activity reads the **Intake** catalog, not Container Studio: `context_unit_catalog` (the package payload) and `context_package_member` (member rows), in SurrealDB namespace `intake`, database `context`, on ovh-files.
- Those rows are written only by `container_accept.py` ("Mark and move a Container Studio bundle before publishing its Intake catalog rows"), i.e. the old accept step.
- It refuses a Container Studio container unless it has been moved and verified: `package_process.py:171-178` (resolve) and `:394-403` (`POST /context/packages/{id}/process`) require `home_state == "verified"` and `transfer_version`. This contradicts the 2026-11-09 12:44 ruling (AGENTS.md, Product ownership: the move is not a processing prerequisite, no hard-coded refusals).

## Live state (read-only queries, 13:55–14:07 EST)

| Store | Finding |
|---|---|
| Intake catalog (`intake/context`) | 1 container (`ctr_bfe5fb2d4db5aea2746f4e35`, phone `+12025550197`, a 555 test number), 1 package member, 1 unit-catalog row, **0** `context_record`, **0** `context_generation`. Neither candidate container is there. |
| Container Studio (`container_studio/workspace`) | `ctr_beb06b3c0421b5bc9d82a265` (export key "Katrina Kinzel"): 320 packages, 2 originals (`role = container_source`), 350 `sms_backup_xml` slices. `ctr_af53523912acd51ccbfcb8a6` ("Matt Salem"): 470 packages, 1,020 originals, 10,031 slices, 132 derived thread NDJSON. Both have `membership_revision` null: they came from the SMS-set path, not `MembershipStore.create`. |
| Container Studio HTTP (`/api/studio/api/containers`, `/api/packages`, `/api/containers/ctr_beb06…/membership`) | **500.** Platform API log: `surrealdb.errors.NotAllowedError: Anonymous access not allowed` from `propria_containerkit/async_transport.py:134` (via `api.py:724`), while `/api/health` reports connected. The same `CS_DB_*` credentials sign in fine from a fresh connection inside the container, so the pooled session loses its auth; the credentials are good. |

Katrina Kinzel's container originals (both version-pinned in B2):
- `b2://salem-data/consignatio/vault/v1/Evidence/Call data/SMS Backup & Restore Data/sms-20250218025955.xml`, 1,775,320,597 bytes.
- `b2://salem-data/consignatio/vault/v1/Takeout/salemnma/Drive/calls-20250218025955.xml`, 150,339 bytes.

Each package is one counterpart thread, a slice of a shared original: member `record_pointer = "sms_backup:thread/<number>"`, `size` and `version_id` empty on the slice (they sit on the `container_source` row).

## Why running it as-is would be wrong even after the gate is removed

- The SBV route ignores `record_pointer` (only `duckdb_context.py` and `container_accept.py` read it). Each thread package would stream the whole 1.78 GB original.
- `GenerationID` (`packageprocess/types.go:246`) is keyed on the package. 320 packages would make 320 generations, each holding every message of the backup: about 570 GB of B2 reads and the backup stored 320 times, none of it filtered to the package's thread.

## Workers (live)

- Go: `proffer-worker-d24bb9eoo47qtw9eq1xc6u64-…` on ovh-files, queue `proffer-desktop-v1`, backend `http://100.72.169.40:9071`. The brief named Coolify app `zdnnlw1vmhylqx8o6s73luhc`; the running container belongs to app `d24bb9eoo47qtw9eq1xc6u64`.
- Python Activities (resolve, register, SBV verify, enrich): `superindex-worker-f12skzwshwp85b1k4lbgm0pp-…` on ovh-files, queue `superindex`, image `8a34435d3`, up 4 days. A change to `package_process.py` ships by redeploying this worker, not only the Platform API.
- SBV extract publishes through the Intake backend into hosted SurrealDB (`superindex/sbv_context.go:131-176`), keyed by package (`unit_id`), occurrence, version and generation; `container_id` rides in the registered source's metadata.

## Options put to the orchestrator

- **A. Original as the unit of extraction.** The engine extracts each original (`container_source`) once; the generation is keyed on (original version, parser), not the package. Thread packages then select their records by thread key. Needs a resolve branch that reads Container Studio and a change to the generation key. Fastest route to real records for Katrina Kinzel: 2 extractions.
- **B. Thread filter in SBV.** Keep one generation per package and teach the SBV extract to honour `record_pointer`. Still streams the 1.78 GB file once per package.
- **C. Old path.** Run the accept/move step, then process. Moves bytes and uses the retired accept step; contradicts the 12:44 ruling.

Both A and B also need: the move gate removed (`package_process.py:171-178, 394-403`), and resolve/register reading Container Studio membership instead of `context_package_member`. That contract is agreed with `cs-create`, which owns Container Studio.

## Not done

No run, no writes, no deploys. Nothing to purge.
