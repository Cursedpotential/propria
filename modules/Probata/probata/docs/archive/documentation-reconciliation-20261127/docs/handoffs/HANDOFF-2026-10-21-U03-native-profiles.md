# U03 native profiles and cross-format continuation

Byline: Codex, 2026-10-21. Implemented and synthetically verified after
4d94327c38588cafac275b86420acdbc24536ece. Production integration, streaming,
deployment and live acceptance remain open.

Reserved: portable_master/native.py, compose.py, new crossformat.py, focused
native-profile tests, and this handoff/receipts. Peer writers and segmentation
remain outside this ownership. Current main inspected at 5219226677b301add716a97d80ca6e69d7757a01.

Confirmed siblings: claude_ai_export.py, gemini_json/chrome/md wrappers,
vendored GeminiJsonParser and ClaudeCodeParser, ai_content.decode_native_conversations,
HTML converter siblings and G19 VersionStore. Their normalized wrappers, dropped
empty nodes, generated UUIDs, unknown-role defaults and selected-path-only text
projections cannot supply lossless inventory. Reuse their bounded parsing/display
logic without invoking the normalized pipeline. HTML is parsed with the existing
BeautifulSoup dependency; original wrappers remain retained separately.

Owner correction: official native JSON, plugin HTML/Markdown and print/PDF text
are complementary representations, not ZIP-only comparisons. Ordered context
supports alignment where native identifiers are absent; uncertainty remains
visible. Shared bytes alone never establish conversation/content equivalence.
No permanent duplicate complete rendering is required by this adapter.

## Delivered profiles and precise fidelity boundaries

The existing `portable_master.native.decode` now supports `claude-ai-json`,
`gemini-json`, `claude-code-jsonl`, `browser-role-html`, `role-markdown` and
`print-role-pages` alongside ChatGPT official JSON/share Markdown. Profiles are
explicit caller declarations, not a claim that every browser exporter is supported.

Claude/Gemini retain each array entry, empty/unknown/null values, tool/attachment
fields and every non-message metadata field. Native identities are accepted only
when the candidate fields agree. Unknown roles remain unknown. Existing donor
display projections do not decide identity or the native retained value. Claude
Code retains complete original lines, including malformed/blank lines and nested
tool records. Generated donor UUIDs do not enter source identity. JSON retains
semantic values; the original lexical JSON remains a separate retained source.

HTML uses the existing BeautifulSoup 4.15.0 dependency and explicit
`data-message-author-role` elements. The document skeleton and each role subtree
retain parsed tags/attributes/text, comments, unknown markup and scripts without
executing them. This is DOM fidelity, not quote style, entity spelling, duplicate
attribute or malformed-markup byte fidelity. Original HTML remains retained.
Unmarked DOM stays available without guessed conversation turns. A canonical
ChatGPT link may provide a scoped ID; otherwise association is explicitly inferred.

Role Markdown adapts the retained ClaudeMdParser marker patterns, partitions exact
characters and protects fenced-code role markers. The print profile accepts
already extracted JSON pages and explicit tool/representation/original-locator
provenance. It retains page metadata and exact page-local character spans.
`native_text`, `rendered_text`, `markdown_text`, `pdf_text`, `print_text` and
`ocr_text` remain distinct. The demonstration uses synthetic print text; no PDF
binary extraction or OCR engine was run. OCR is not automatically aligned.

## Cross-format stored-content consolidation

`crossformat.consolidate` extends the existing `MasterDraft`/publisher contract.
It requires the same provider/account scope. Known conflicting conversation IDs
stay separate. For ID-less rendered complements, at least two unique exact
role/text anchors in consistent order are required; each anchor is at least 24
characters. Repeated text is aligned only inside identical bounded ordered
intervals. Short repeated utterances alone, branching/conflicting masters and
insufficient anchors remain separate context exports returned to the caller.
This conservative rule can miss valid matches; it does not authenticate an
inferred conversation identity. Association observations preserve their basis.

Verified shared text is retained as exact references/ranges, plus source-specific
DOM/Markdown/page wrappers and metadata under `propria.contributions`. Unique
turns and values remain. Complete redundant HTML/Markdown/print bodies are not
stored inside the master. Native JSON still has its raw value and display text;
this increment does not remove that intra-unit duplication. Asset-byte equality
deduplicates objects only, preserving distinct names/occurrences/source refs.

Native revisions use the existing `compose` identity/conflict path. Both native
variants survive, old projected parents become ambiguous where appropriate, and
rendered contribution mappings stay intact. Original source-specific values are
resolved by `native.source_value`, not by assuming every source equals the unit's
primary `propria.native` value. Replaying an unchanged saved version creates no
objects. A later complementary source adds a generation and reuses unchanged
objects; old generations still reopen. Mutation under a known source-version ID
is rejected. Resolving formerly missing complement assets is still a separate
adapter operation, not silently handled by this replay branch.

## U04/U09 locator compatibility

Existing native mappings remain `ai-master-locator/v1`. Factored source mappings
are `ai-master-locator/v2` with exact source_version_id/native_locator,
master_id/generation/unit_id/branch_id, `native_value_pointer` set to
`/extensions/propria.contributions`, and `native_resolver` set to
`source-native-value/v1`. Select the contribution by the exact source reference,
then reconstruct its template/text slots using `native.source_value`. The array
pointer alone is not the original source value. Never replace the source's absent
native conversation ID with the inferred target's ID. U09 must preserve this
resolver contract through scan/tag -> split -> chunk; U04 source comparison must
use it for each contribution. Shared schema 0.1.0 is unchanged.

Strict pinned `reopen` now validates contribution source refs and shared text
closure in addition to ordinary records/assets. Malformed ranges, negative block
indices, missing targets and ambiguous contributions fail that integrity check.
`verify_export` independently rereads the declared source and compares exact
values, preserving JSON type distinctions. DOM/Markdown/page inventory shares
the declared parser contract, so this proves retention within that contract,
not universal parser correctness. Normal context availability still has no
source-hash/admission/completeness gate. No source was quarantined.

## Verification and retained evidence

`U03-PROFILES-VERIFICATION-2026-10-21.json` records 82 passing tests in 10.411s,
passing Ruff, Python 3.12.3, dependency metadata, all 41 exact source/test/donor
hashes and ten artifact hashes. Tests ran only on the existing ovh-files devbox:
`/home/kasm-user/wb-u03-profiles-final-20261021`, container
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, host `100.91.190.107`.
The current worktree matched every transferred source hash after readback.

Command: `uv run --no-project --with jsonschema==4.26.0 --with ruff==0.14.0
--with beautifulsoup4==4.15.0 python run_checks.py`, with the directory on
PYTHONPATH and bytecode writes disabled. Local exact logs/scripts/tar are retained
under `.local/u03-profiles-final-20261021/`; the earlier 79-test run with three
unused-import lint findings remains in `.local/u03-profiles-20261021/` and its
matching remote directory. No failed evidence was erased.

`U03-CROSSFORMAT-DEMONSTRATION-2026-10-21.json` records independent coverage for
official JSON, HTML, Markdown and print text, plus a separate fresh Python process
reopening the retained master with no original exports or database/network reads.
All four reconstructed source-inventory digests matched expectations generated
from the original synthetic inputs: 15 units, one shared asset, two occurrences.
The fixture includes unique HTML/Markdown/print turns, native tools and metadata,
two genuinely repeated replies, unchanged replay, incremental richer import,
old-generation reopening, native conflicts and rejected ambiguous/OCR/account
associations. Fresh-process script and expectation digests are retained as well.

Self-review: two concrete findings were fixed and regression-tested before the
final run: cross-format native revisions now use `compose` to retain conflicts;
strict cold reopen validates factored text references. Falsification tests cover
omitted empty native nodes, changed source versions, text-range tampering, missing
referenced units and negative content indices. This is bounded component proof,
not complete module readiness or real-source/product acceptance.

## Actual donor reuse and disposition

- D121: retained ChatGptOfficialParser/ChatGptShareParser continue to supply bounded
  projections/URL parsing; GeminiJsonParser and ClaudeCodeParser are now called
  for optional displays; ClaudeMdParser patterns drive the Markdown scanner.
  All exact imported donor files are hashed in the receipt. No upstream source
  was newly copied or upgraded. Existing vendor license provenance was not
  independently re-certified in this increment and remains a release review item.
- Internal `claude_ai_export.py` text/block selection was adapted while removing
  its empty-skipping and role-normalization assumptions from native retention.
- D119: actual BeautifulSoup use, version 4.15.0; installed package metadata in the
  server receipt reports MIT License. The existing normalized HTML wrapper drops
  script/style/head nodes, so its destructive flattening path was not invoked.
- D117 html2text and D120 lxml converters were inspected. Neither is called by
  this native DOM profile: their flattened Markdown/text cannot retain arbitrary
  native DOM metadata. This is not a claim of their adoption in this increment.
- D011 remains unadopted: inspected revision
  `0049b212c8a3241eafe6f5ab8ed2c11f71b6f600` had no discovered license; no code copied.

## Exact streaming/materialization dependency for U01

Inspected existing `modules/engine/extraction/libraryvalidation/artifacts.go`
`VersionStore`: `PutRecoveredVersion` accepts io.ReadSeeker/size/media/sha/progress;
`OpenVersion` returns io.ReadCloser. B2Artifacts currently materializes bounded
full bytes through io.ReadAll/LimitReader. The library-validation destination is
not authority for an AI storage root. Existing ai_content reads complete bounded
bodies and carries older binding/hash assumptions; do not route context through
those gates. `server/tools/repair/chunkers.py::iter_xml` is recoverable XML parsing
with cleared ephemeral nodes or explicit copies, not exact ZIP member paging.

No approved resumable archive/master interface was found in these seams. U01 must
provide/reconcile the following against its current transport work, rather than
U03 inventing another production storage stack:

1. Approved AI bucket/prefix/root and immutable exact-version ArtifactRef identity;
   source availability/authorization must not be inferred from a checksum.
2. An exact-version seekable/range reader or bounded disk-materialization lease
   for ZIP random access, with total-byte/spool policy and restart-safe ownership.
3. Per-member continuation bound to package version, entry ordinal and read policy;
   duplicate names remain distinct, unreadable members remain explicit coverage gaps.
4. Streaming member/derivative append or segmented writes returning exact versioned
   refs, preserving logical asset identity and every source occurrence.
5. Immutable manifest page/shard descriptors, operation checkpoint/retry and CAS
   publication, partial coverage readback and resumable independent verification.

Current 16 MiB member/64 MiB archive/aggregate bounds were not raised. Bulk-package
paging, production writer integration, broad provider/browser/PDF profiles,
source-contribution comparison UI, undo/split and live acceptance remain open.
U01 owns Activities/registration/dispatch and approved transport; U09 owns
segmentation/index mapping; parent owns integration/release. U03 has changed none
of those peers' files or run deployment, paid inference or real-case mutations.

## Governance

Related Docstore updates were queried again before this handoff; active
`document:n76j29ilvjllkr3dc14n` was retrieved completely and preserves the current
scan/tag -> split -> chunk, context-first and parent-coordinated release contract.
This scoped receipt supplements that handoff and does not supersede it. Hosted
handoff readback, repository commit, indexing and production acceptance are
separate receipts; do not infer any one from another.
