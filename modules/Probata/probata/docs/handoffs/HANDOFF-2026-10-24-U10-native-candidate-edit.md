# U10 native package-candidate edit compatibility — 2026-10-24

Byline: Codex · GPT-6 · U10 chat 01a15e4c-f1f7-7dc0-af20-175022e08c22.

## Delivery state and release ownership

Implemented and committed the bounded package edit/decision repair. Four focused
top-level tests passed, 23 including subtests, against isolated PostgreSQL 18.1
with a one-connection pool. This is not authenticated UI, deployment, indexing or
owner acceptance. Parent chat 01a13a49-2627-7e40-809e-7d71d43177b6 remains the sole
integration/release writer. No push, merge, deployment or production writes occurred.

Implementation commit: `af7de04e0b9c32b872c862a49640aefe458d9861`.
Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-bulk-review-continuation-20261023`.
Branch: `codex/wb-bulk-review-continuation-20261023`.
Pre-increment HEAD: `119d8de1fdff1322c4c0703aa6bc10b587c45b0e`.
Underlying main foundation: `57965da2bd6da460b42f011add7a1bd315f9e530`.

Required integration dependency: U01
`c1d778a35db9b2e26fcc72e485fa7feaf89fd398`. The VPS compiler used exact files from
that commit through a Go overlay for `postgres/ai_content_review_store.go` and
`runtimeapi/proffer_batch.go`. They supply the caller-owned decision helper and
the existing runtime compile repair. They were not copied into or committed from
this U10 tree. Parent must integrate the dependency once, not duplicate it.
U01 worker wiring `1e3b13132` was neither modified nor part of this focused test.

## Problem and repaired behavior

Native candidate persistence intentionally removes EvidenceQuote. Previously,
`applyPackageCandidateTx` passed that quote-free candidate to the evidence verifier,
so a legitimate package edit failed. Keeping a quote in the test fixture masked
the native storage contract and still lacked a real external bundle.

The package path now verifies the saved current digest, reads the original item
anchor in the same transaction, compares every immutable source/support field,
and reuses `newNativeCandidateReadPage().hydrate` to recover verified support in
memory. This is one source-scoped anchor lookup, not a walk through replacement
history. The immutable original item UUID remains the anchor across repeat edits.
The existing bounded bundle/original reader verifies the external source.

After assertion validation, the edited candidate passes through
`aiCandidateForPersistence` before digesting or writing it. Both JSON and column
quote fields stay empty. Replacement rows preserve all original provenance and
placement columns, supersede the previous candidate and retain the original row.
Source verification uses the caller's transaction through a read adapter; it
cannot begin a nested transaction or wait for another pool connection.

The seven existing editable fields remain name, entity_type, event_type,
predicate, statement, confidence and occurred_at. No new editable source fields,
native kinds, evidence promotion, human-message normalization, schema, service,
credential or environment variable was introduced. Native staging's existing
entity/dated-event boundary remains; the repaired integration fixture is a dated
event with real prepared/original/candidates files.

## Validation tied to source bytes

Receipts: [u10-native-edit-20261024](u10-native-edit-20261024/).

| Check | Result | Receipt |
|---|---|---|
| Final compile with exact U01 overlay | Exit 0, CGO_ENABLED=0, -mod=vendor, -p=2 | compile-v5.log; commands.json |
| Focused suite | 4 top-level / 23 including subtests passed; no skips | tests-final.log |
| Independent database readback | 3 candidate versions; 4 native corrections; 1 decision; all quote fields empty | database-readback.txt |
| Source comparison | 860 Go/SQL/module inputs matched after CRLF-to-LF normalization; 0 mismatches | source-manifest.json; source-readback.json |
| Container isolation | Network none; no port bindings | isolation-final.txt |
| Local formatting | gofmt and git diff --check passed | implementation commit |

The test binary SHA256 is
`53a3de13a452b40b4e234d3ff48055b3dacb8a4425f2afc155d95997d5c7d738`.
The source inventory records actual compile-tree files and overlay replacements;
it does not assert every inventoried file was compiled. Vendor modules.txt is
hashed; all vendored dependency bytes were not independently audited. No race
test or full engine suite was run for this increment.

The focused tests cover the actual package write, a second edit anchored to the
original extraction, exact receipt replay, changed idempotency payload, stale
revision/digest, missing/tampered bundle, tampered original, changed saved
candidate, and a self-consistent changed source span. Forced correction insertion
and decision insertion failures leave the enclosing transaction unchanged.
Accept leaves graph eligibility held; explicit commit produces one context
decision; replay produces no additional decision. Same-run extraction replay
preserves superseded content; a different extraction run is refused under the
existing run-binding contract. Original, prepared and bundle bytes are compared
at the end of the passing test.

Readback shows the original assertion at confidence 0.5, its first corrected
replacement at 0.5 and the second replacement at 0.8. The first two are superseded;
the last is approved with approved_context eligibility. All three preserve empty
quote columns and JSON quote fields. The separate base metadata fixture also has
four corrections; eight total corrections therefore do not mean eight native edits.

Earlier failures are retained, not counted as passing evidence. The first build
hit shared-cache permissions; the next lacked the second U01 compile repair.
The first database run reached an obsolete fixture column; the second expected
nonexistent stats.candidate_ids. The final fixture checks the actual run-to-row
binding and source/request digest. Fresh databases retain all three attempts.

## Retained environment and reproduction

Host: ovh-files, 100.91.190.107. Devbox:
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`.
Task root: `/home/kasm-user/wb-u10-native-edit-20261024`.
The engine tree, overlay.json, exact dependency export, binaries, logs and scripts
remain there. Vendor is linked to the existing U01 devbox vendor directory.

Isolated container: `u10-pg-native-edit-20261024`, image
`probata-postgres:18-duckdb`, no network and no published ports.
Passing database: `backend_package_review_u10_20261024_v3`.
Prior databases without suffix and with `_v2` are retained. Synthetic external
files remain under `/u10/retained`; fixtures and binaries remain under `/u10`.
No production DB credential or case corpus was used. No files or databases were
deleted. The retained runner creates its database, so choose a new database name
before rerunning instead of overwriting the existing receipt environment.

Release target is the existing engine runtime that hosts package review; any
worker using the same store needs the same code/dependency. Its existing
AI_CONTEXT_ROOT mount must expose the exact persisted prepared/original/bundle
file references, including their absolute paths, to the verifier. The external
files must be readable and remain byte-identical. This test proves that contract
inside the isolated container, not that production mounts are correct. Existing
source_package_review.sql is unchanged; no new migration is needed.

## Remaining integration gates

Update: the bounded candidate-list/reopen code gate below is now repaired by
`efcdc3333405e3a00d64db3a1a0e1e469c1e6013`, with isolated PostgreSQL and separate-process
reopen proof in [the follow-up handoff](HANDOFF-2026-10-24-U10-native-candidate-reopen.md).
The original finding remains here as dated evidence. Authenticated application
and deployment acceptance remain open.

1. Parent/reader owner: verify and repair edited-candidate list/reopen behavior.
   Code inspection shows ListAICandidates passes each replacement directly to
   nativeCandidateReadPage.hydrate, whose quote map is keyed by the original
   extraction assertion digest. A replacement digest is absent from that bundle.
   This U10 write path resolves the original anchor; the general list path still
   does not. Treat native UI reopen as an open release gate. This is a source-based
   finding, not a newly executed authenticated browser failure.
2. Parent: integrate exact U01 dependency, verify target mounts, and run the
   authenticated native edit/reopen/accept/commit journey before enabling it as a
   complete user-facing workflow. The independent store increment is available
   now; do not claim the whole Workbench rebuild is complete.
3. Existing UI/API results are reused from
   [HANDOFF-2026-10-23-U10-bulk-editor.md](HANDOFF-2026-10-23-U10-bulk-editor.md):
   32 API tests, six command tests, build/Storybook and synthetic 390/1440 browser
   journeys. No frontend bytes changed here, so those tests were not rerun.
   The prior full-smoke result remains 299 passed, one independently reproduced
   baseline reader-fixture failure, eight skips. Do not relabel it green.
4. Graph early slice: U10's current SavedSelection contract has selection_id,
   revision, frozen membership and exclusions. Members identify source_version_ref,
   source_ref, scope=source and locator=$; marks have field revisions and stable
   command IDs. There is no implemented artifact/edge identity and revision
   adapter in this increment. U04/U09 and the graph owner must supply exact
   selected-artifact/edge locators before graph use; do not invent identifiers,
   widen selections or build competing transfer behavior.

Rollback: parent can revert only af7de04e0b9c32b872c862a49640aefe458d9861 in its
integration branch. Preserve U01's independent fixes and all source/correction/
candidate history. Reverting restores the old native-edit failure; disable the
affected edit entry point if necessary rather than deleting replacement rows or
rewriting the original bundle. No database rollback or source removal is required.

Docstore related-update preflight returned HTTP 403 from the governed endpoint
`https://ovh-files.tilapia-skilift.ts.net:8444/mcp`. No raw database bypass was
used. This handoff and receipts are local, committed delivery artifacts; successful
Docstore publication, readback or indexing is unconfirmed. Shared dispatch and
peer-owned source files were not edited.

## Verified midpoint-review approval — retry on 2026-10-24

The exact [owner approval, issue 12 comment 6386620093](https://github.com/Cursedpotential/propria/issues/12#issuecomment-6386620093)
was retrieved through the authenticated GitHub connector. The complete returned
body and source identifiers are retained in
[midpoint-owner-approval.json](u10-native-edit-20261024/midpoint-owner-approval.json).
The connector returned null creation/update timestamps; none were inferred.
This replaces the earlier chat statement that retrieval was pending.

A39/A40 conflict reconciliation belongs inside midpoint collection review.
The first usable slice binds a registered selected collection/unit to separate
source/version/passage-anchored accounts, compares divergent dates, places,
people and accounts, and saves reversible working interpretations or unresolved
alternatives with exact readback and source return. Original temporal phrases
remain preserved; plans cannot become occurred events and vague dates cannot
gain invented precision. Repeated AI retellings are one narrator's accounts,
not independent corroboration. Corrections must survive reruns, identify stale
dependent projections and preserve as-lived/hindsight isolation.

The concrete U10 dependency is a versioned collection-review contract supplying
selection membership/revision, account and source locators, account-version and
retelling relationships, interpretation/alternative identities and revisions,
and reopen/source-return bindings. Current source selections and seven-field
candidate edits do not implement that contract. This approval does not authorize
a competing writer, silent event merge, new graph store, blanket manual extraction
gate or real-case fixture writes. Parent remains the sole integration/release
owner; broad uncertainty-preserving Neo4j/Timesketch context and later focused
owner-selected Surreal inclusion retain their existing boundaries.

The governed Docstore related-update query was retried after this retrieval and
still returned HTTP 403. Approval-source verification succeeded; Docstore delivery
remains unconfirmed. This addendum changes documentation only, with no new product
implementation, tests, deployment or case-data mutation claimed.
