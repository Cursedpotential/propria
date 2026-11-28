# U01 exact contribution-v2 extraction continuation

Byline: Codex, 21 October 2026. Continues the separate-stage checkpoint
df2b8773d and the parent-reviewed retained scheduling commit 68d42cc45.
This is component source/test proof, not production transport or live acceptance.

Read the complete U03 native-profiles handoff and pinned source at
13b03627b7a7c67b280e383d5c99b0d3780d94f4. Copy its native.py, compose.py,
reopen.py and crossformat.py unchanged into this isolated integration tree.
test_portable_master_profiles.py is copied unchanged for its real producer
fixtures; the U03 profile suite was not redundantly rerun here. Dependency hashes
are in u01-contribution-v2-20261021/dependency-pins.json. No U03 file was edited.

## Behavior and compatibility

retained_extraction.open_retained_component dispatches explicitly by locator
version. V1 selects the exact primary native component. V2 requires the exact
source_version_id/native_locator contribution, pointer
/extensions/propria.contributions and resolver source-native-value/v1, then calls
U03 native.source_value to reconstruct its template/text slots. Missing or
ambiguous v2 contributions cannot fall back to the primary propria.native value.
Unsupported versions, resolvers, mismatched unit/branch/source refs and invalid
shared ranges are rejected. Native node/conversation IDs are preserved as given;
an absent native conversation ID is not replaced by the inferred combined ID.

The retained Semantica adapter now validates v1/v2 mappings for registered
ChatGPT/Claude/Gemini native profiles and single text blocks. It retains those
exact mappings with source support. Text offsets remain code-point offsets in
/content/0/text, labelled retained_content_projection; they are not invented
phrase offsets in source HTML, Markdown or PDF. Native values are resolved in
worker memory, not duplicated into Temporal receipts. Mixed/tool blocks still
need their explicit typed adapters and report unsupported coverage.

A malformed mapping yields an explicit unsupported unit rather than dropping
that source silently. Strict pinned extraction can reject broken contribution
closure, while normal U03 load_context remains an independent tolerant read.
Tests demonstrate unknown-resolver extraction refusal alongside available context.
No new ingestion/search gate is introduced.

The bridge version is now retained-page-v3. Prior v2 result files remain readable
through the existing result reader and are not overwritten. Reusing an old
operation under a changed bridge fails its binding check; request a new operation
for changed processing instead of silently rerunning it under the old receipt.
The Go receipt shape and existing extraction scheduling are unchanged.

## Verification

On the existing ovh-files devbox, /home/kasm-user/wb-u01-portable-20261021:

- 25 affected Python tests passed in 7.843 seconds: four new contribution tests,
  all 15 retained-extraction tests and all six separate-stage wrapper tests.
- The new tests use U03's actual decode -> compose -> consolidate -> publish
  pipeline with synthetic official JSON plus browser HTML. They independently
  compare the opened source value to inventory_native, preserve a null native
  conversation ID, exercise real Semantica, verify exact retry, and cover missing,
  ambiguous, negative-index, missing-shared-unit and unknown-resolver failures.
- Focused Ruff passed after one test import-order correction. The initial lint
  result is preserved. The corrected line only reorders fixture imports.
- All seven transferred source/test files were independently hash-matched to this
  worktree after readback. verification.json pins them and the raw logs.

The previous stage increment passed 47 top-level / 76 total Go flow tests and
six Python wrapper tests. Go was not rerun for this Python-only adapter change.
No live Temporal workflow, provider inference, B2/canonical database write,
source quarantine, cleanup, deployment or owner acceptance occurred.

Three stage receipt metadata files had been line-ending-normalized during the
first checkpoint's staging. This continuation retains their exact local raw bytes
under explicit -text attributes. Tested source and raw test logs were unaffected;
the prior commit remains preserved. Fixture -text attributes preserve package
hashes across Windows checkouts.

## Remaining assembly and transport

HANDOFF-2026-10-21-U01-portable-stages.md has the independently read live resolver,
mount and catalog bindings, plus the concrete parent configuration/change proposal
and VersionStore streaming limits. The shared Go/Python AI-content mount exists;
AI_MASTER_ROOT/AI_CONTEXT_MASTER_ROOT, the authorized portable derivative namespace
and compatible G12 generation registration/readback remain unresolved. The starter
lacks an AI-content mount. No guessed destination was configured.

U09 still owns propagation of contribution-v2 through its chunk/search mapper;
this increment proves U01 extraction/source-component opening, not that separate
search adapter. U04 owns its reader integration. U03's bulk streaming contract
requires bounded materialization/continuation and manifest publication semantics
on the existing VersionStore; its current limits were not raised. Parent owns
that coordination, assembled routes and the single governed release. Stopped
source-placement, catalog and Context_Files lanes remain stopped.
