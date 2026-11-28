# G16 — Preserve Gemini text across inline and full-line role labels

October 14, 2026. **Core resolution accepted by the owner.** This follows the corrected G15 boundary: readable AI content can become searchable before canonical normalization. Optional native turn extraction must preserve source fidelity. No implementation or operational action is authorized here.

## Verified gap

The detector recognizes both forms below (E27), but the native turn decoder recognizes labels only on their own lines (E26,E104).

~~~text
**You:** Hello
**Gemini:** Answer

**You:**
Hello
**Gemini:**
Answer
~~~

All-inline text reaches the decoder's no-native-role-markers error. Static inspection also reveals a more serious mixed-layout risk: an inline response can become part of the preceding user's body, or leading inline text can be omitted before the first full-line marker. These paths follow the inspected marker/slice logic; they were not reproduced in a deployed application.

**Severity P1 for the selected native extraction/review path.** Owner: Go sourceformat, native content/turn reader and Sources review. CS06 owns the repair with source/lifecycle dependencies in CS01/CS05. Independent faithful raw search must remain available where its reader works.

Baseline B: 059c8aa5f943f6c186658a12aad1bde5aeb6169f. Native N: 9fe9f8b31af94242dd04aff8d745e04a5b169039. The inspected detector, native decoder and Gemini detector fixture are identical across those refs. Main 833ace8f99563ce7a628c40b0584c2ba765b4ef3 lacks the inspected native decoder/workflow paths. Heads were rechecked October 14; this is not current deployed acceptance.

## Proposed resolution

**Support full-line, inline and mixed layouts through the same tested turn-boundary rules.** Reuse sourceformat.detectAIMarkdown, decode_markdown_records and existing original/span verification siblings. Share fixtures between recognition and the selected native reader instead of patching only one regular expression.

Preserve original bytes, line endings, whitespace and source version. Inline body spans start after the actual marker and any explicitly defined delimiter; they cannot start after the entire line. Full-line body and marker spans also use exact original coordinates. Do not trim text and then claim unchanged offsets.

Keep role-like text inside fenced examples as content. Test fence lengths/types, Unicode, LF/CRLF, blank bodies and missing final newline. Ambiguous or malformed labels must remain visible as unresolved interpretation; never silently attribute text to a different person or omit it.

Account for all source text, including titles, preambles and non-turn passages. Not every preserved passage needs a fabricated speaker. Store supported native roles separately from owner/model interpretation, with correction history.

The generic content reader may still index faithfully readable text when turn extraction is uncertain. Keep raw search, native-structure coverage and candidate review statuses distinct. A failed optional splitter must not become a mandatory-normalization barrier.

## Preview and resolution in Sources

Sources/Read should show the original passage beside its interpreted turns. Show uncertain or unassigned passages and extraction coverage, with technical receipts in the existing details drawer. The owner can add context, correct an interpretation and retry the affected extraction from this screen.

A correction creates attributable metadata or a new interpretation revision. It does not edit the original, move the package, invent native timestamps or retroactively replace reviewed text. Candidate quotes must open against the exact original/generation and declared coordinate units.

## Processing, compatibility and rollback

Go owns processing and recovery through bounded Temporal Activities. Retry the recorded source/version and operation; a changed parser produces a new result generation. Preserve already verified search, old results, candidate digests and decisions.

Reconcile Python producer, Go verifier, BFF and Sources preview before enabling a new structured reader. The common provenance envelope and durable G14 reference contract apply without imposing one universal message schema. Existing dataset-specific DuckDB/native routes remain bounded adapters.

Keep historical parser/format versions and Temporal replay readable. Rollback disables the new structured extraction and retains the compatible reader. Original sources, catalog membership, durable derivatives and historical receipts stay intact.

## Planned acceptance

AT16: exercise full-line, inline and both mixed-order variants. Compare every body/marker span and speaker against the unmodified original; verify no omitted leading text or merged roles. Test the actual selected detector/reader/quote-review contract, not only mocked BFF responses.

AT17: preserve fenced role-like examples, multiline text and Unicode coordinates. Unknown source clocks stay unknown. Index readable content independently from uncertain native structure.

AT82: interrupt extraction after successful search, inject stale/tampered spans and ambiguous roles, then retry. Sources must expose the unresolved passages and exact recovery operation. New generations do not inherit old approvals; historic replay and original package membership remain unchanged.

These tests are planned, not run. G16-VERIFICATION.json records source pins, static-analysis limits, current coordination snapshots and frozen-batch preservation.

## Evidence

- [Native decoder marker recognition and source slicing](https://github.com/Cursedpotential/propria/blob/059c8aa5f943f6c186658a12aad1bde5aeb6169f/modules/Probata/probata/server/analysis/ai_context.py#L353-L389) — E104.
- [Detector's full-line and inline fixtures](https://github.com/Cursedpotential/propria/blob/059c8aa5f943f6c186658a12aad1bde5aeb6169f/modules/Probata/probata/modules/engine/sourceformat/ai_gemini_test.go#L5-L20) — E27 plus inspected continuation.
- [Detector's inline body handling](https://github.com/Cursedpotential/propria/blob/059c8aa5f943f6c186658a12aad1bde5aeb6169f/modules/Probata/probata/modules/engine/sourceformat/ai.go#L71-L138) — E28.

_Byline: Codex · GPT-6 · 2026-10-14. Source-traced proposal; no repair dispatched._

## Owner acceptance — 2026-10-14

The owner explicitly approved G16: keep the original intact, keep independently supported search available, and make speaker issues fixable from Sources. Preserve exact passage mappings and visible uncertainty. Detailed adapters and live acceptance remain to verify; this does not dispatch implementation or expand the frozen development batch.
