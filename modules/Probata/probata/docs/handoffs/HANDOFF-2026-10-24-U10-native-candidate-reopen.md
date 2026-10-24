# U10 native candidate replacement list/reopen — 2026-10-24

Byline: Codex · GPT-6 · U10 chat 01a15e4c-f1f7-7dc0-af20-175022e08c22.

## Result and exact increment

The native package edit → list/reopen store failure is repaired and verified.
Implementation: `efcdc3333405e3a00d64db3a1a0e1e469c1e6013`.
Existing list/HTTP fixture compatibility: `b748ea8f18567c499977301ef6f7f4707c2b05ee`.
This is a follow-up to the ready store repair
`af7de04e0b9c32b872c862a49640aefe458d9861`; preserve that commit and its receipts.
The parent remains sole integration/release owner. No push, merge, deployment,
real-case writes, paid calls or peer Temporal changes occurred.

Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-bulk-review-continuation-20261023`.
Branch: `codex/wb-bulk-review-continuation-20261023`.
Pre-follow-up HEAD: `4d3c484f589662298ad6200d6133f4f3dd13a9e8`.

Parent explicitly reserved ListAICandidates and nativeCandidateReadPage/helper
changes to U10. The only shared store change is the ListAICandidates doc comment
and function. U01's decision writer and worker changes were not edited.

## Confirmed defect and repair

The regression test failed against the unchanged reader immediately after a valid
edit: `native candidate external evidence does not match its saved source or content`.
The external bundle maps the original assertion digest to its quote; replacements
have different assertion digests. Receipt: tests-before-failed.log.

ListAICandidates now joins each returned replacement to its original package-item
anchor in one source-scoped SQL snapshot. Original anchors are resolved outside
the page cursor/limit, so a one-row page does not lose the supporting original.
The join keeps source and kind scope and does not borrow a second pool connection.

The reader checks the replacement's current saved digest, kind/domain and source
pins, checks immutable support against the original, then invokes the existing
bounded external verifier on the original anchor. Only the verified quote is
copied into the response. Current edited assertion fields, saved digest, row ID,
review state and decision metadata are preserved. Original and legacy unmarked
rows retain their prior read behavior. Nothing is written by hydration.

No source/bundle verifier was weakened. Quote/body persistence, schema, source
formats and admission boundaries are unchanged. The shared page cache and its
existing external-file count/byte bounds remain in force; the tests also check
that a warm cache does not bypass current-row or anchor validation.

## Validation and exact tested composition

Receipts: [u10-native-reopen-20261024](u10-native-reopen-20261024/).

| Check | Result | Receipt |
|---|---|---|
| Unchanged-reader regression | Expected failure reproduced after real edit | tests-before-failed.log |
| Final focused suite | 7 top-level / 40 including subtests passed, no skips | tests-final.log |
| Separate-process cold reopen | 1 additional test passed, no skips | cold-reopen.log |
| Exact effective Linux source inputs | 862 matched raw SHA256 values, zero mismatches | source-manifest.json; source-readback.json |
| Independent PG readback | 3 preserved versions, 4 native corrections, 1 decision; all stored quotes empty | database-readback.txt |
| Final compile | Exit 0, CGO_ENABLED=0, -mod=vendor, -p=2 | compile-final5.log; commands.json |
| Isolation | Network none; no published ports | isolation-final.txt |

Total: eight top-level tests / 41 including subtests across the two final processes.
The binary SHA256 is
`d4e9a1574297082e4d2a47fab0903fe4eb4b93e7e537b9c2c1994eae2da8a5bf`.
No race test, full engine suite or authenticated browser journey was run.

The PostgreSQL test performs edit → list with a fresh store/pool → one-row pages →
replay/stale refusal → forced rollback/readback → second edit using the listed
digest → replay/readback → acceptance/decision commit/readback. A separate binary
process then cold-opens the retained database and files with no previous cache
or connection. The event fixture verifies current statement and confidence; the
entity fixture verifies changed name/type/confidence plus current decision metadata.

Nine list refusal cases cover changed current digest, missing original, wrong
kind, cross-source anchor, changed anchor digest, a self-consistent changed source
span, missing/tampered bundle and changed original bytes. Five additional warm-cache
entity cases verify current digest/pin, anchor digest/kind and inline quote refusal.
The existing stale/missing/tampered/write rollback/decision rollback proofs also pass.
Original external bytes remain unchanged after reversible synthetic tampering.

The run-binding assertion now specifies the original candidate UUID: all three
versions legitimately share one extraction run, so an unordered join must not
assume its first row is the original. An early entity fixture used `organization`
instead of the existing registry type `org`; it was corrected without changing
the production validator. Earlier failed outputs remain retained separately.
The final test audit also included the existing list and HTTP route tests. Their
synthetic row adapters now accept the exact read CTE and supply its empty anchor
columns for original rows. Both pass; the HTTP test uses a synthetic token and
stubbed source admission, so it is not deployed/authenticated product acceptance.
The earlier HTTP fixture refusal and the preceding narrower passing run are
retained separately. Product code did not change during these fixture updates.

U01 dependency remains `c1d778a35db9b2e26fcc72e485fa7feaf89fd398`. The tested
effective store file is that exact commit's ai_content_review_store.go with only
this U10 ListAICandidates section substituted. runtimeapi/proffer_batch.go comes
unchanged from that dependency. The composition script and verifier are retained;
no full-file peer overwrite is part of the implementation commit. Parent should
integrate the U01 commit once, then this bounded follow-up.

The manifest hashes raw effective Linux inputs, including the composed overlay.
Expected bytes are LF exports of Go/SQL files; go.mod/go.sum retain their exact
copied CRLF bytes. The verifier compares those expected bytes directly with the
raw Linux SHA256 values. It does not normalize received Linux hashes. The source
inventory is not a claim every file was compiled. Vendor modules.txt is hashed;
the full vendored dependency tree was not independently audited.

## Environment, release and rollback

Host: ovh-files, 100.91.190.107. Devbox:
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`.
Task root remains `/home/kasm-user/wb-u10-native-edit-20261024`.
New evidence lives in reopen-receipts; reader-overlay.json and combined-reader
retain the exact tested composition. Prior store receipts remain intact.

Isolated PostgreSQL container: `u10-pg-native-edit-20261024`.
Passing database: `backend_package_review_u10_20261024_reader_final5`.
Earlier reader_before and reader_final through reader_final4 databases remain retained.
External synthetic originals/prepared/bundles remain under `/u10/retained`.
No files, containers or databases were deleted.

Release requires the existing engine runtime and AI_CONTEXT_ROOT mount to expose
the exact original/prepared/bundle references; no new environment variable or
migration is required. Integration must preserve U01's decision helper and this
reader function together. Existing worker wiring is outside this follow-up.

The code-level list/reopen gate in the prior
[native-edit handoff](HANDOFF-2026-10-24-U10-native-candidate-edit.md) is closed by
this receipt. Authenticated application edit/reopen and deployment acceptance are
still parent gates; passing store tests do not claim either. Prior 32 API tests
and UI receipts remain dated evidence, not new tests of this native reader.

Rollback: revert only efcdc3333405e3a00d64db3a1a0e1e469c1e6013 if needed, preserving
af7de04e0 and U01's independent work. That restores the old replacement-list
failure, so avoid exposing affected edits until the reader is restored. Preserve
all original rows, replacement rows, correction receipts and external bundles.

Midpoint collection conflict persistence remains a separate precise contract:
selected membership/revision, separate account/source/version/passage identities,
retelling relationships, reversible interpretation and unresolved alternatives,
stale projection tracking and exact reopen/source return. Seven-field candidate
edits do not implement it. The verified owner approval is retained in the prior
handoff; this reader repair creates no competing conflict store or writer.

Parent handles Docstore publication centrally. This scoped handoff and receipts
are local committed artifacts; no new publication/indexing claim is made.
