# Holdings exact opens for same-name Drive files

## Continuity

- **DEAD** — Superindex and the former OpenList-backed Holdings path.
- **PIVOTED** — Current storage uses the existing Filestash app and provider broker. Workbench uses DuckLake and Tantivy for shared search and hands the broker an exact native identity.
- **RULINGS** — Preserve provider originals and distinct provider occurrences. Keep the owner-only search scope and existing single-writer catalog path.
- **UNCOMMITTED** — No implementation changes for this release.
- **BLOCKED ON OWNER** — None for the two-file release.

TASK-69 and Lane A used two exact versions under the existing owner-authorized
`salemnma` root. Both files have the same leaf name and distinct provider
identities. The work used the existing managed ELT and broker, catalog writer,
Tantivy projector and owner routes.

## Managed release

The running broker initially used the existing Git pin `d867461e1`. Coolify job
`ya2ad3au4nfcdsven0zmwuts` finished on that pin. I verified the mismatch,
updated the application's sole Git pin to canonical `877d7476c` and ran job
`jd9qnux3ce6hph99fp8xqkem`. Both managed containers now run that exact
revision. ELT started healthy at `2026-11-29T09:13:46.207554582Z`. The broker
started at `2026-11-29T09:13:46.53480716Z`. The applied broker source includes
`f194a9057` for exact-ID duplicate leaf resolution and `115cb952f` for full media
verification. The runtime manifests, grants and credential inputs were retained.

Lane A preregistration run `task66-managed-dupe-preflight-20261129T091513569992Z`
verified two provider IDs and their current revisions through the exact read
route. Each whole-file length and SHA-256 matched its protected provider receipt.
Path-only lookup returned HTTP 409 `ambiguous_identity`, and the expected fixture,
ungranted and anonymous denials passed.

## Registration, projection and acceptance

- Catalog writer `task66-salemnma-dupe-register-20261129T091809582725Z-154404` added
  exactly two observations in snapshot 9. All 1,034 prior observations matched
  snapshot 8. Replay inserted zero and matched both new rows.
- Projection `task66-salemnma-dupe-publish-20261129T091842250131Z-483` wrote exactly
  two bodies. The prior index identities and body hashes matched. An initial test
  helper needed a correction for the path-only check. The ensuing full test
  `task66-salemnma-dupe-publish-20261129T091932108528Z-572` made zero index changes.
- Each owner Workbench body-only hit opened its own pinned version. The full
  SHA-256 matched for each. Fixture exact lookup returned 404, ungranted search
  and read returned 403, anonymous search and read returned 401, and path-only
  lookup remained ambiguous at 409.
- Tantivy reopened with 1,036 distinct versioned documents and 32 bodies, including
  30 production bodies across salem-data, salemnet and salemnma (15, 9 and 6).
  Generation `21cefc4690a48387d63a3fa18524dbf04825ad11d311a8d0788d9a6a350df7b9`.
  All 27 text entries in the previously measured scope now pass. The projection
  stayed online and needed no additional restart.
- After the broker replacement I repeated the live Filestash body and filename
  searches and exact REST/native MCP opens on all three roots. All passed.
  Filestash remained on its separate managed image `f68540921d03`. The current
  writable owner tree and its access boundary passed the Filestash release.

No provider data changed. The sole writer slot was released. If managed broker
rollback is needed, restore the prior exact Coolify Git pin `d867461e1` and
deploy the existing app through Coolify. Snapshot 8 and the prior Tantivy
generation remain the pre-registration comparison points. Rollback was not
required for this release. Additional inventory and format extraction remain
separate work beyond these measured files.

[Provider source](https://github.com/Cursedpotential/propria/commit/f194a9057c9140fe93f47ca78f0b7566d7e56770)
[Filestash release](https://github.com/Cursedpotential/propria/blob/877d7476c737a4b96cdf45508e96976959a22ff9/docs/handoffs/HANDOFF-2026-11-28-filestash-ingress.md#managed-filestash-release-and-regression)
