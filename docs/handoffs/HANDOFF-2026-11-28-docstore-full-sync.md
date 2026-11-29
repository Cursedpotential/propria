# Propria Docstore full sync handoff — 2026-11-28

## DEAD, PIVOTED, RULINGS

- Dead systems remain governed by `docs/DEAD-PIVOTED.md`. SuperIndex is retired.
- Holdings replaces SuperIndex for holdings discovery. This repair was scoped to Docstore's existing documentation index.
- The owner authorized the full Docstore sync and required preservation of the 180 retracted documents and continued exclusion from current search. Coolify deployments were triggered manually. The wider Docstore redesign and specification publication remain in Stele TASK-33/34/65.

## UNCOMMITTED, BLOCKED ON OWNER

- The application changes are on `main`. The shared checkout's unrelated staged and unstaged work was left alone.
- No owner input remains for this repair. Verification covered a complete unchanged source snapshot. An actual changed-source ingest was outside this preservation run.

## Evidence

- Historical run `ff9ddf41cc1640978ad592be7fd14877` reached the 43,200-second ingest timeout and was killed. Its retained ingest log shows repeated empty or truncated responses from the optional chunk-context provider and a remote read timeout on a serialized retry path. The log does not account for the entire elapsed time.
- The primary Probata CocoIndex walk used a broader glob than the attribution scan. The fix uses the declared source rules. The deployed native matcher and attribution scan each selected the same 1,305 paths and excluded all 180 historical paths. Optional chunk context now has a 15-second total budget, and provider errors fall back to raw chunk text. A read-only exercise of the retention gate against an actual retracted document, chunk and relation produced no delete operations.
- Fix [`aea48117c`](https://github.com/Cursedpotential/propria/commit/aea48117cfb8b97c437b3f76879bc188eb3c035e). Worker output uses the persisted result in [`1e56e428c`](https://github.com/Cursedpotential/propria/commit/1e56e428c453d69b11588e529e815ff9de1fe9d4), manually deployed as Coolify run `6bzluaxawd4jc7ynw2tv33gu`. The live image's three source blobs matched Git.
- Full-scope preserving run `e38ca5a9b45041f7a2d1ee1c68b6fb45` completed in 6 seconds. Both source digests matched. It reused the index with zero documents indexed and preserved the existing graph. Three documents still have optional enrichment pending. The status and receipt both reported verified change-detection attribution for 1,305 of 1,305 source documents, with zero missing, unexpected or hash-mismatched projections. HNSW was ready and there were zero orphan chunks. The terminal receipt is `/data/state/runs/e38ca5a9b45041f7a2d1ee1c68b6fb45-001.json`.
- All 180 document IDs and 1,645 chunk IDs from the saved pre-retraction manifest are still present and retracted. Document hashes, body presence, chunk text presence and zero active records at the excluded paths were verified before and after the run.
- Authenticated ContextForge verified health and attribution. A live search returned the [ContextForge r8 privacy rollout receipt](https://github.com/Cursedpotential/propria/blob/59f11397917dc0f6ef4745f88f023c72a91608c5/docs/receipts/contextforge/2026-11-16-r8-privacy-rollout.md) at rank one with all statuses enabled. Fetching the hit returned the Git source text exactly. Active-only search returned the Memory / Recall / Context Architecture document and omitted the tested historical ADR. Direct ID lookup returned the historical ADR and its body with status `retracted`.
- Engram handoff `conv_JG3UKFlUVqurBbl3k0XId`. For a future authorized source change, execute the normal incremental path and verify attribution and live search again. Preserve the current historical exclusions.
