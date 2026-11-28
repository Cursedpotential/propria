I have completed the source inspection within the read-only constraints (9 focused shell calls, no SQL executed, no DB writes, no model/provider calls, no worktrees touched). Here is the reconciliation report.

---

## Propria — Canonical Package Placement / Unit-Container Catalog Reconciliation (read-only)

### Scope & method
- Repo root confirmed: `/home/kasm-user/desktop` (`git rev-parse --show-toplevel`).
- Inspected: `modules/Probata/probata/modules/engine/placement/{contracts.go,service.go,operations.go,workflow.go,admission.go}` (+ tests).
- Searched repo-wide (excluding `.git/` and `.tar`) for `unitcontainer`, `unit_containers`, and `source_placement_unit_containers.sql`.
- **WORKTREES.json does not exist** (checked root and maxdepth 3), so per the assignment I did **not** inspect `_worktrees/intake-probata-integration-20261026` or `_worktrees/pivot-h04-takeover-20261027` — no placement-change signal was present to trigger that.
- Read-only: no SQL executed, no database mutated, no branches changed, nothing committed.

### What exists (source inspection only — no runtime proof)
The `placement` package is complete for **ordinary-source member placement**:

| Capability | Exact existing function/file | Status |
|---|---|---|
| Catalog data model | `contracts.go`: `Unit`, `Member`, `Location`, `Plan`, `Operation`, `Receipt`, `MemberResult`, `PlannedMember`, `AdmissionRequest`, `Admission` | Implemented |
| Catalog interface | `contracts.go`: `Catalog` — `ReadUnit/RegisterUnit/EditUnit/CreateOperation/ReadOperation/UpdateOperation/Finalize/ReadReceipt` | Implemented (interface) |
| Provider interface | `contracts.go`: `Provider` — `Head/Open/Copy` | Implemented (interface) |
| Service config | `service.go`: `Config{Bucket, Prefix, MaxMemberBytes, MaxMembers}`; `NewService` | Implemented |
| Unit registration / edits | `service.go`: `RegisterUnit`, `EditUnit`; `admission.go` not involved | Implemented |
| Operation planning | `service.go` plan build + `service.go`/`operations.go`: `CreateOperation` with fingerprint, `memberPlan`, `checkSnapshot`, `reservationToken` | Implemented |
| **Copy** | `service.go`: `CopyMember`; workflow `CopyActivityName` (`workflow.go`) | Implemented |
| **Verify** | `service.go`: `VerifyMember` + `verify` (streaming SHA-256/size readback); workflow `VerifyActivityName` | Implemented |
| **Finalize** | `service.go`: `Finalize` + `Catalog.Finalize`/`ReadReceipt`; `checkedReceipt` independently re-compares receipt, journal, final home and member pins; workflow `FinalizeActivityName` | Implemented |
| Synchronous recovery | `service.go`: `Recover` (Resolve→CopyMember→VerifyMember→Finalize) | Implemented |
| Temporal workflow | `workflow.go`: `OrdinarySourcePlacementWorkflow`, `Register` on existing worker (no second runtime) | Implemented |
| Application-processing gate | `admission.go`: `Admit` — completed-receipt only, rechecks whole package, returns exact source locators only; discovery/inspection bypass it | Implemented |
| Scope helpers | `service.go`: `allowedHome` (provider `b2`, bucket==`config.Bucket`, key under `Prefix+"/"`, `VersionID==""`), `validBoundary` (`independent`/`atomic-package`), `validCategory` (social, sms, calls, email, screenshots, photos, video, audio, geospatial, financial, public-record, documents, exports) | Implemented |

### What does NOT exist (the unfinished unit-container catalog)
- **No `unitcontainer` contract or service Go files anywhere** in the repo (case-insensitive grep found zero matches).
- **`source_placement_unit_containers.sql` does not exist anywhere** (find returned zero results), including not under `modules/Consignatio/casebible/tools/` — that directory is empty. It is a "DO NOT APPLY" draft that is absent from the current checkout; it was not executed and is not treated as working.
- Therefore the **B2 Case Vault unit-container catalog (package placement + listing by category) is not implemented**. The existing `placement` package places individual members under a unit; it does not catalog whole original packages by category or expose a live unit listing.

### Required identifications

**Does copy/verify/finalize exist?**
Yes. `CopyMember`/`VerifyMember`/`Finalize` exist in `service.go`, are exposed as Temporal activities (`CopyActivityName`/`VerifyActivityName`/`FinalizeActivityName` in `workflow.go`) and synchronously via `Recover`; `Catalog.Finalize` + `ReadReceipt` and `checkedReceipt` readback exist. Nothing needs to be invented here — resume it.

**How is the canonical prefix configured?**
Via `Service.Config`: `Bucket` (B2 bucket) and `Prefix`. `NewService` rejects the config unless `path.Base(config.Prefix) == "SourceCorpus"` and `safePath(config.Prefix)`. `allowedHome` confines a retained home to provider `b2`, `Bucket == config.Bucket`, `strings.HasPrefix(Key, Prefix+"/")`, `VersionID == ""`. The test fixture uses prefix `consignatio/casevault/SourceCorpus` and destinations `Prefix + "/" + category + "/" + unitSlug + "/" + nativePath`. So canonical B2 Case Vault root = `<Bucket>/<Prefix>/` with `Prefix` ending in `SourceCorpus` (e.g. `consignatio/casevault/SourceCorpus`), members keyed under `<Prefix>/<category>/<unitSlug>/...`.

**Why is the current unit listing not yet live?**
Because the unit-container catalog layer was never built: there are no `unitcontainers` contract/service files and no `source_placement_unit_containers.sql` in the checkout, and placement's `validateUnit` rejects any `PackageFormat` containing `ai-context` (native AI-context v1 is deliberately kept separate with a pending integration). Listing by category therefore has no implementation path, no SQL DDL to apply, and no runtime surface. This is source inspection only — no runtime proof was gathered (read-only constraint).

### Reconciliation table

| Capability | Exact existing function/file | Incomplete or incompatible parts | What to resume rather than replace | Smallest non-overlapping next coding assignment |
|---|---|---|---|---|
| Ordinary-source member placement (copy/verify/finalize) | `service.go` `CopyMember`/`VerifyMember`/`Finalize`; `workflow.go` activities; `operations.go` `Resolve`/`Recover`; `contracts.go` `Catalog`/`Provider` | None for member placement; `Catalog`/`Provider` adapters are interfaces (not implemented here) | Resume all of `placement` (`contracts.go`, `service.go`, `operations.go`, `workflow.go`, `admission.go`) unchanged | None — already complete for members |
| Canonical prefix / B2 Case Vault root | `service.go` `Config{Bucket, Prefix}` + `NewService` (`path.Base(Prefix)=="SourceCorpus"`), `allowedHome` | Only configured in tests as `consignatio/casevault/SourceCorpus`; no production wiring in this checkout | Resume `Config` validation and `allowedHome` scope | None for configuration; prefix is already defined |
| Unit-container catalog (place whole original package, list by category) | **Does not exist** — no `unitcontainer` Go files; `source_placement_unit_containers.sql` absent (DO NOT APPLY draft not present) | Entire catalog layer missing: no package-level placement, no category listing, no SQL DDL applied | Resume existing `placement.Service`/Catalog/Provider + `Admit`; do not add a second placement writer or new container | Add one unit-container catalog contract + service that places a complete original package under `<Bucket>/<Prefix>/<category>/<unitSlug>/...` (Prefix base `SourceCorpus`, category from `validCategory`), reuses `placement.Service`/`Admit`, surfaces listing by category without depending on extraction, keeps the original-file catalog active, retains PostgreSQL catalog/control authority for analysis (do not execute the absent SQL draft), targets derived content at hosted SurrealDB |
| Native AI-context units | `service.go` `validateUnit` rejects `PackageFormat` containing `ai-context` | Incompatible with this path by design ("separate pending integration") | Leave as-is; do not route AI-context v1 through unit-container catalog | Not in scope for this assignment |

### Source inspection vs. runtime proof
Everything above is **source inspection only**. No SQL was executed, no database/schema touched, no service run, and no readback against a live B2/SurrealdB/PostgreSQL performed, per the read-only assignment. The absent SQL draft was never treated as working. Any claim about live listing, receipt readback at runtime, or catalog adapter behavior remains unverified until a separate implementation+verification task runs against a disposable schema with purged test data.

### Bottom line
The placement engine (copy→verify→finalize, Temporal workflow registered on the existing worker, `Admit` gate, B2 `SourceCorpus` prefix scope) exists and should be **resumed, not replaced**. The blocking gap is purely the missing **unit-container catalog layer** (no Go files, no SQL draft present) — that is the smallest non-overlapping next coding assignment, built on top of the existing `placement` package with no new container, worktree, database, or second placement writer.