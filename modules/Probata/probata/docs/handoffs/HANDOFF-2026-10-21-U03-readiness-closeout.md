# U03 readiness closeout

Byline: Codex, 21 October 2026. Continues parent-validated
13b03627b7a7c67b280e383d5c99b0d3780d94f4 in the same isolated worktree.
Bounded components are verified; U03 and the product are not fully accepted.
This checkpoint is ready for parent review and parking with the gates below.

## New bounded work

`native.resolve_locator(master, mapping)` is the authoritative versioned resolver.
It accepts a MasterDraft or ReopenedMaster and `ai-master-locator/v1` or `/v2`.
It verifies master/generation, unit and exact retained source reference. v1 requires
the primary native pointer/value. v2 requires `native_resolver=source-native-value/v1`,
the contributions pointer and exactly one matching contribution. Missing, duplicate,
foreign or malformed contributions fail; v2 never falls back to primary native data.
The lower-level `source_value` retains compatibility behavior; consumers with a
mapping must use `resolve_locator`. Strict pinned reopen validates all saved locators.
U04/U09 should transport the authoritative resolved Python value where practical;
the new test is the parity fixture if a TypeScript reader is necessary.

`print_bridge.from_extraction(source, result, *, tool_id, tool_revision,
original_ref, result_ref)` now bridges existing `documents.extract-text` output into
`print-role-pages`, returning `(NativeExport, exact_profile_bytes)`. Each original/
result ref requires source_version_id and locator. The function calls no extractor,
provider, storage writer or normalized-message path. It preserves exact page strings,
stats/warnings and provenance; a redundant aggregate is represented by its verified
newline-join/strip recipe. Extra aggregate-only content is reported for retained-result
review instead of dropped. Tool revision and original/result references remain explicit.
The caller retains the PDF binary and extraction result as independently versioned
objects; the test attaches the complete PDF to the master's asset closure.

Verified on ovh-files devbox: **87 tests, 10.533s, Ruff passed**, all **47** source
hashes match. Pinned environment: Python 3.12.3, jsonschema 4.26.0, Ruff 0.14.0,
BeautifulSoup 4.15.0, pypdf 6.15.0. Exact script/log/tar hashes and paths are in
`U03-CLOSEOUT-VERIFICATION-2026-10-21.json`; artifacts are retained under
`.local/u03-closeout-20261021/` and `/home/kasm-user/wb-u03-closeout-20261021` in
container `devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857` on `100.91.190.107`.
The binary test constructs a synthetic two-page PDF, calls the existing extractor
with native_only, joins its two anchored turns to native JSON, retains the extra
print-only turn, publishes and reopens with exact original PDF bytes. OCR metadata
and partial warnings were tested using supplied results; no OCR engine ran.

## D121 origin/license investigation

Earliest retained ChatMiner source is `chatminer/` in commit
`ebcdc62cd59e14d2f5dc255f0b471262f19c75be` (13 June 2026), tree
`d7715837bd6f9874fdd80fa1269036a9a5762595`. Its message explicitly says ChatMiner
vendoring. The product import at `51b422233ed8a8928096f6b97eb06a8d9fd6686f` retains
product commit `851c4568e085f2140baa7ba250a708061c81e361`. At the tested snapshot
13b03627b, `server/vendored/chatminer` is tree
`83c6d690e006a6b74dc24da4e03d844cc5a30dba`. Initial/current SHA-256 values for the
five directly used parsers are recorded in `U03-CHATMINER-PROVENANCE-2026-10-21.json`.

The initial chatminer subtree contains no LICENSE, NOTICE, COPYING, AUTHORS,
README or packaging metadata. A bounded grep found no license/copyright/upstream
URL in that subtree. The snapshot's root Apache-2.0 text ends in Copyright 2026
Agno Inc.; pyproject describes Agno's agent-platform skeleton. Those files do not
establish the separately vendored parser's rights. Public exact-name searches for
ClaudeCodeParser/forensic ChatMiner returned no attributable source. No similarly
named package was substituted. Current license and required upstream notices are
therefore **unverified**, not MIT/Apache by inference. Existing source remains
preserved; no donor source was copied/upgraded in this closeout.

Release gate: obtain the original imported archive/repository revision and its
license/notice grant, or attributable evidence that this is owner-authored code
with its applicable grant. Preserve the supplied license and every required
attribution, then record exact revision/file readback. This cannot be closed by
relabeling the inherited Agno license or inventing an upstream NOTICE.

## PDF/OCR ownership and exact next adapter request

Read current `dispatch/U07-document-tools.md`: U07 owns non-conversation document
tools/viewers and excludes AI exports. U03 owns this AI-print bridge. The shared
engine is `server/tools/extractors/extract_text.py::parse`, registered as
`documents.extract-text`: pypdf/pdfplumber native pages, optional Tesseract OCR,
`pages: list[str]`, `stats.method/ocr_used/page_count/low_confidence`. U01 invokes
extraction and the AI bridge as separate bounded operations; no orchestration is
added inside either parser. Existing source stays context even when extraction fails.

Current compatible precision is page and character offset, not bounding box.
`documents.extract-docling` currently returns one flattened Markdown page and an
inferred global OCR flag; the bridge explicitly rejects that tool as page-exact.
Shared-tool request to U07 if extending this path: retain actual document page
numbers, per-page method/OCR provenance, failure/partial status, optional region
coordinates and exact extracted strings plus tool/model/config revision and full
result ArtifactRef. Do not silently relabel flat Markdown as page 1 of a PDF or
claim OCR correctness. U03 then maps that explicit output into its existing profile;
no new PDF engine is required. Binary OCR and region-aware comparison remain open.

## Minimal scalable package contract for U01

Reuse existing `libraryvalidation.VersionStore`, not a new object store. Its
`OpenVersion(bucket,key,version)->io.ReadCloser` can stream an exact source into a
bounded seekable local lease for ZIP central-directory access. Its
`PutRecoveredVersion(...io.ReadSeeker,size,media,sha,progress)->version` can write
spooled derivative members/shards. The current B2Artifacts Read wrapper uses full
bounded io.ReadAll and the validation prefix; neither supplies AI placement authority.

Required adapter surface, with names illustrative rather than a new registry:

1. `MaterializeExact(source_ref, operation_id, max_spool_bytes)` -> seekable lease
   receipt tied to immutable bucket/key/version and observed length. Retain resumable
   lease state or explicitly rematerialize the same version after worker loss.
   No mandatory source checksum; available hashes remain optional source metadata.
2. `ReadMemberPage(lease_ref, entry_ordinal, budget)` -> retained member/segment refs,
   complete ordinal/name/metadata inventory, next checkpoint and explicit partial
   coverage. Duplicate names do not change ordinal identity. U03 supplies decoding/
   inventory interpretation; U01 supplies exact transport/checkpoint persistence.
3. `PutDerivative(stream, size, media, logical_id, operation_id)` -> exact versioned
   ArtifactRef with derivative digest/readback, using the existing VersionStore.
   Keep object identity separate from asset occurrence and segment membership.
4. `PublishGeneration(expected_head, manifest_ref, operation_id)` -> CAS receipt
   and resolved outcome after timeout. Publish only after referenced shard versions
   exist; retry reconciles prior refs rather than creating a new logical generation.

U01 supplies the approved AI bucket/prefix, authorization and lease lifecycle.
U03 must then implement paged inventory/decode/composition and resumable independent
verification against this receipt contract. Current 16/64 MiB bounds remain;
raising them is not streaming. Source/result refs alone do not establish completeness.

## Undo/split: precisely implemented versus remaining U03 work

Implemented: immutable generations, exact old-generation reopen, incremental source
union, saved source contributions, shared assets and source/version/unit mappings.
There is no mutable current-head switch, forward undo operation, source-removal
operation or split/reassignment operation. Reopening an older generation is history
access, not a completed undo. This is an owned composition gap, not merely UI work.

Remaining pure U03 operation: recompose an exact current generation from an explicit
partition of source contributions into target conversations. Inputs must bind the
expected generation and exact source/locator selections; outputs must include new
drafts, source-specific reconstructed values, reused asset refs, old-to-new locator
maps, changed/removed contribution IDs and affected-projection invalidation refs.
Do not copy a fused unit's primary native metadata into a target that excludes that
source. Preserve repeated occurrences, variants and original source provenance.
Undo creates a new forward generation/selection receipt that restores a prior
composition, retaining every intervening generation. History is never overwritten.
Tests still required: union -> split -> undo with excluded-source leakage checks,
partial/retry/stale-head behavior, asset-reference closure and annotated source maps.

U01 supplies atomic publication/idempotency/CAS. U10 retains marks and note history
at their original version and applies only explicit verified locator migration;
U09 marks dependent scan/tag/split/chunk/extraction projections stale without
automatically widening selections. U04 exposes comparison/split/history actions
and honest unresolved states. None substitutes for U03's pure operation.

## Readiness by saved brief and remaining ownership

| Requirement | Current proof | Remaining gate |
|---|---|---|
| A02 / A50 context boundary | Pure adapters avoid PG/human normalization/evidence; no original gate | U01 destination/write trace; U03 correction/split; integrated readbacks |
| A04 / A05 / A47 fidelity | Declared native/DOM/Markdown/page fixtures, tools/unknowns/assets/conflicts | U03 broader actual-export edge cases and partial asset resolution; U04 inspection; U07 shared region/OCR gaps |
| A45 / A46 union | Four-format union plus actual native PDF bridge; conservative identity/counterexamples | U04 combined contribution comparison; actual supported exporter fixtures and byte accounting |
| A48 incremental | No-change/delta/old-generation tests | U01 durable operation/CAS retries; U09 only affected processing |
| A49 / A27 continuity | Versioned source locators; strict v2 resolution | U03 recompose/split/undo; U10 marks migration; U09 stale projections; U04 controls |
| A51 / A52 portability/assets | Fresh-process four-source closure; shared bytes/occurrences | U01 production G19 read/write versions; U03 streaming adapter; cross-store rebuild |
| A53 / A54 completeness/quarantine | Bounded independent inventories and eligibility planning, omission failures | Whole scalable package/dependency coverage and source availability/accounting; no real quarantine authorized |
| A55 shared envelope | Existing schema 0.1.0 unchanged, negative/reference tests | Future actual adapter/UI acceptance; no global schema migration |

U03 remains responsible for AI preparation wiring through the approved retained
transport, scalable composition, source-level asset resolution and reversible pure
composition. Existing AIChatStore remains a projection, not master authority.
The license gate and these owned operations are explicit reasons not to declare
module completion. Parent may park this slot with the preserved branch while
transport/consumer contracts advance, then resume the same worktree. No peer files,
production state, deployment, paid calls, quarantine or held lanes were changed.

## Documentation delivery

The prior governed profile handoff is `document:geicehbioxacjmshlqdn`. The first
related-update query returned HTTP 502/upstream 503; the bounded retry succeeded.
Parent's current `document:3igcrj342a6n8a3e0n1e` was then read in full. This closeout
supplements it; the strict resolver above replaces its lower-level source_value
consumer guidance for v2. Hosted write/readback is recorded separately. Indexing
and publication are not inferred from local files or tests.
