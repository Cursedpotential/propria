# TASK-310 connection and runtime SDK increment

Existing T2 implementation resumed after [T1 production acceptance](2026-12-12-task309-acceptance.md). This receipt records the connection increment; it does not close the schema/seed/typegen or deployment work.

## Source changes

The existing shared helper resolves the API Analysis login, the explicit intermediate Platform Store and the dedicated S5 writer independently. It preserves root/database authentication scope in both SDK and HTTP calls. Cell reads, chat file requests and SMS repair uploads use that same resolved connection. The intermediate caller uses the existing session manager with an optional hosted login key; embedded datastore identity is unchanged. S5 reads `INFO FOR DB` through native `.first()` and retains the authenticated stored decision principal instead of writing a fixed actor.

`pyproject.toml` requests `surrealdb[pydantic]==3.0.0`; the actual production `requirements.txt` freezes SDK 3.0.0 and Pydantic separately. The SDK's published extra requires Pydantic >=2.13.5, so the frozen runtime is moved minimally from 2.13.4/core 2.46.4 to **2.13.5/core 2.46.5**. Both Linode inherited-image Dockerfiles request the Pydantic extra with those frozen requirements as constraints. No unrelated runtime packages are requested by that installation.

The local `uv.lock` is explicitly ignored by the module and is not a committed production consumer. Regeneration and `uv lock --check` passed in the existing task directory. Besides the SDK, regeneration reconciled its old Torch 2.15 entry to the already-existing pyproject 2.14.1 constraint and removed retired Weaviate entries; no new package-policy decision was made. The ignored lock is retained locally and in the existing devbox.

## Read-only real-service verification

The existing devbox installed the exact future runtime SDK/Pydantic versions into task-local `sdk-runtime`, without changing its global environment. Those code-only libraries and the exact patched source were staged privately in the existing API/worker containers for read-only credential and data verification. **Their serving processes were not changed by these probes.** No credentials were copied to scratch, no database or stack was created, and no synthetic data was written.

| Existing service/account | HTTP SQL | Native SDK `INFO` | Native SDK Pydantic `.into(..., rows=True)` |
| --- | --- | --- | --- |
| API legacy Analysis, root | Pass | Pass | One actual retained review row |
| API current Analysis, database | Pass | Pass | One actual retained review row |
| API Platform Store, root | Pass | Pass | One actual retained review row |
| Worker legacy Analysis, root | Pass | Pass | One actual retained review row |
| Worker current Analysis, database | Pass | Pass | One actual retained review row |
| Worker Platform Store, database | Pass | Pass | One actual retained review row |
| Worker dedicated S5 writer, database | Pass | Pass | One actual retained review row |

The integrated intermediate `PlatformWorkspace` read a real existing revision on both API/root and worker/database profiles through the patched existing pool. The actual S5 `_analysis_store` opened the dedicated writer and checked all required tables successfully (126 live tables at this checkpoint). Both patched Cell readers HEADed and read the **495,086-byte recovered original** through the real existing Cell bucket. All checks were reads; no owner decision or analytical publication was submitted.

Eight changed Python modules compiled on the VPS. Ruff 0.15.17, taken from the existing project lock, passed its F checks on those modules. An initial unused `Path` import was removed; an initial wrong relative lint path was corrected. Source checks supplement these live proofs; the synthetic configuration cases in the preserved Antigravity parity test were not used as live acceptance.

## Remaining acceptance

Commit this finished source increment, release the actual consuming API and worker through Coolify, then verify the installed runtime versions and normal production Workbench/Cell reads. Complete the independently reviewed forward schema rollout, original 18-definition seed and live schema/type generation before closing TASK-310. [T2 analysis and account matrix](../../../../../docs/reviews/antigravity-recovery-20261212/T2-REVIEW.md). [Operational original-byte recovery](../../../../../docs/receipts/2026-12-12-operational-storage-recovery.md).

The source increment was committed/pushed as `beeb86cf0`. Its first actual API deployment, `bulas7setk0iq22xaiip2ear`, failed at 21:26:53Z before replacing the serving container: the Dockerfile-specific context allowlist omitted the newly consumed `requirements.txt`. Both existing image context files now include that exact dependency file. This is a packaging correction; the failed build is retained as evidence and is not a runtime acceptance result.

The API replacement `jnyomtfjj5kubgqhd0kkomnw` finished at **21:30:02Z**, commit `51e3dee2e`. Readback used its actual installed serving-image code, with no staged source or library override: SDK 3.0.0, Pydantic 2.13.5/core 2.46.5; all three real account profiles, the intermediate revision and the complete recovered Cell original passed, and `/health` returned 200.

Worker deployment `cvt2tdypr36b2z16qgpvxvl9` stopped before replacement at 21:32:09Z because that inherited image does not contain `uv`. Readback confirmed its existing Python `pip` is available. Its Dockerfile now uses that installed tool with the same frozen constraints; the frozen SDK line is a plain `surrealdb==3.0.0` pin, while the image and pyproject request its Pydantic extra. No alternate package manager is installed. Worker deployment and actual serving-image readback remain pending.

Worker replacement `zrns6otce3b2uib9dbfghrzx` finished at **21:36:36Z**, commit `e9098cce4`. The actual serving-image code and installed packages passed the same four account profiles, native typed real-row reads, intermediate read, recovered Cell original and dedicated S5 schema check, with zero writes. The worker joined the existing `default` / `proffer-desktop-v1` queue; normal schema setup completed at 21:36:39Z. A first operator probe started in `/` and could not import `server`; the corrected `/app` invocation uses the shipped code without a source/library override.

At 21:39:36Z the actual browser repeated all 20 Workbench/reader steps successfully against the new API runtime: 487 requests, zero HTTP failures, JavaScript exceptions or writes. Evidence: existing devbox `task310-live-runtime/`. The later Python precision-contract patch is committed with the schema and still requires the final consuming-image deployment before that part is reported live.

## Final consuming releases

The final eight-value Python precision patch was subsequently deployed at `fc1f3488d` in API `d6qx568jydtxjxjck62c4uzy` (22:06:15Z) and worker `v5op1q9dbrjpgydb0pab5ucv` (22:11:29Z). Both actual serving images read back the expected SDK/Pydantic versions, precision literals, real dedicated S5 schema and 18 definitions. The combined browser passed 22 checks at 22:13:34Z with 583 requests and zero HTTP/JavaScript failures or writes.

The final frontend API contract refresh is pushed as `b2f6799cb` and deployed in API `m1bgboltxkk5ozo6tq9pt8dk` at 22:31:06Z. Its actual serving-image versions and precision readback pass. At 22:32:33Z, all 23 actual browser steps and three real JSON response validations passed. [Exact final acceptance](2026-12-12-task310-openapi.md). Native DB type generation remains the separate open T2 gate; connection/runtime delivery is complete.
