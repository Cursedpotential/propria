# U13 literal event support — 25 October 2026

Byline: Codex U13, chat 01a16f31-4f06-7573-974c-2c05556b878c.
Parent integration/release owner: 01a13a49-2627-7e40-809e-7d71d43177b6.

## Delivered source

Commit `e3584945a789491e9ea5739a9e38422daa8010cb`, same
`codex/wb-semantica-extractor-20261024` branch/worktree.
Builds on independently parent-verified atomicity commit a51e2f484168d8bb8eff4727183ad220975d439f.

Owned changes:
- server/analysis/semantica_contracts.py
- server/analysis/semantica_worker.py
- tests/test_semantica_event_support.py

The actual EventDetector extracts a trigger and +/-50-character context. Its time
patterns identify a year or certain calendar dates; they do not identify relative
phrases or ISO point expressions. Former event rejections retained only type and
trigger text. Successful events used raw time in their digest but discarded it
from output. The existing candidate provenance quote is surrounding context,
while its span identifies the trigger; this older field remains unchanged for
compatibility and must not be treated as an exact quote/span pair.

New optional `source_support` on EventCandidate and ExtractionRejection uses
EventSourceSupport:
- raw_time: exact Event.time, including null when the detector found no value.
- trigger_start / trigger_end: Unicode-codepoint offsets in the full source.
- trigger_text: exact substring at those offsets.
- source: existing CandidateProvenance containing complete source text as
  evidence_quote, span 0..len(content), original ID/table/digest/reference,
  Semantica version/config and method.

The validator rejects out-of-range or invented trigger support, missing/full-span
mismatch and non-null times absent from the source. Such a detector defect is an
ExtractionFailure and the already-fixed record atomicity discards all products
from that record. It does not suppress successful neighboring records.

Complete original text preserves relative wording even beyond the detector's
context window. raw_time=null means no detected time; it does not mean the source
contains no temporal language. No new relative-time parser, anchor inference,
timestamp, event linkage or causal interpretation was added. A literal date's
presence alone does not establish that it correctly dates the event.

Existing human input, keys, content digests, summary, legacy provenance and
point/interval fields are unchanged. Existing day/year interpretations remain
intervals; relative/unknown/unsupported ISO points remain explicit
unresolved_event_time rejections. EventCandidate supports points in its contract,
but this pattern worker does not now generate points. A40 remains incomplete.

## Proof

Same authorized ovh-files devbox:
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`.
Directory `/home/kasm-user/wb-u13-semantica-20261024/event-support`.
No model/provider/database/graph/case/service writes.

**33 tests passed**: 14 new support checks plus 19 prior atomicity/worker tests.
Real vendor methods exercise calendar-day/year intervals, unknown/relative
phrases, complete Unicode support including combining marks, and distant phrases.
Recorded Event values separately test adapter preservation of relative/unknown/
unsupported ISO point values; these are not additional donor detection coverage.
Three malformed-support cases verify atomic failure and exact neighboring success.
JSON roundtrip, replay and old payload reading also pass.

Ruff E/F checks and formatting for all three changed files pass; full lint of the
new test passes. No blanket full legacy-worker lint clearance is asserted;
the five prior diagnostics remain recorded in the atomicity handoff.

Legacy output compatibility: original synthetic fixture executed against the
previous tested worker and this worker. Removing only the new source_support
fields yields byte-identical sorted JSON, SHA-256:
`a107a0d1fc739e20bfa98849130e738db69abdefc217d5d0205a05f2c884363c`.
This checks all legacy entities/facts/events/rejections/failures and attribution,
not just candidate keys. Old payloads can be read by the new model. An old strict
decoder will not necessarily accept new fields; consumers need coordinated
version/profile support.

**839 runtime/config/fixture raw Git blobs matched** the actual tested directory;
all verified Python files are LF. This includes unchanged other extractor source.
Tree `54d2c0232e5703989d1092871ac9934deeef48ec`.
Final three-file LF Git archive SHA-256:
`9aaa257886ea96a8a0edd67091f9fb3bb2f3399de3daed18f0f355ef7f0411d7`.
Archive assembled from that tree after formatting; the tested directory already
matched those blobs. No unnecessary suite rerun after the byte match.

Current raw hashes:
- contracts: 13a4bde1fc27b4da32bd2e26cbe31b139709d907d19d0d5f51775bce1f3baf6d
- worker: a6783497d72925d2481e7849d73fc1430f9994a9adb78fa0151d7c6f4620ce14
- new tests: 5eb9fb8e364a3e157746319f9f53b0c3b44b3d017f70aa04876d4a90f555c645

Literal logs, compatibility JSON and source manifest are in
[u13-event-support-20261025](u13-event-support-20261025/).
Reproduce with the prior handoff's isolated uv dependencies and these test paths:
tests/test_semantica_event_support.py, tests/test_semantica_worker_atomicity.py,
tests/test_semantica_phase1_worker.py. Dependency versions are not fully locked.

## Exact parent/U01 integration request

This adds only the owned pure-worker output contract. No changes to pages.py,
semantica_extractor.py, retained_extraction.py, shared registry/profile/Activities
or U16 graph stores. Current consumers are not claimed to preserve new support.

U01's additive native result profile needs:
1. Optional source_support with literal raw_time, trigger codepoint start/end/text,
   full source support and exact authoritative native source/version/locator pins.
   Resolve content through retained references and preserve this source text out
   of PostgreSQL human-message normalization and out of Temporal history.
2. Separate supported interval/point values, original phrase and unresolved state;
   carry rejections/failures independently with per-record coverage/retry status.
3. Explicit output/profile/application revision. Existing retained tool revision
   hashes the worker and contracts, but vendor-only extractor_version remains the
   same; use the actual application revision to avoid reusing older output.
4. Bounded support persistence/opening that reuses immutable source references.
   The pure model presently includes full source text per event/rejection to avoid
   losing context. It is not a transport-size or efficient-storage contract.
5. Preserve old human ExternalPage behavior until the coordinated consumer exists.
   That page currently discards rejections/support and facts and escalates record
   failures to window failures. Do not merely add JSON fields that Go ignores.

Existing semantica_candidates persistence explicitly selects event attributes and
does not retain the new event source_support. It was inspected but not changed.
Native AI must not be routed through it; the old ExtractionRecord literal/hash
boundary also remains unchanged. The support addition is not native-AI authority.

## Donor and delivery status

Uses the same existing Semantica methods and Event type. No donor edit, new donor
copy, dependency/framework change or adoption claim. Exact donor file hashes and
local import history remain in the previous
[atomicity handoff](HANDOFF-2026-10-25-U13-atomicity.md).
The pyproject 0.3.0-alpha / __init__ 0.2.7 discrepancy, missing root license/notice
and unverified mapping to historical upstream 1ad00075 remain unresolved.

Implemented, committed and model-free VPS tests passed. Parent integration,
deployment, live acceptance, full U13 and A05/A06/A20/A27/A31/A32/A38/A40 completion
remain open. No push/merge/deployment, service mutation, new builder, peer edit,
cleanup or private-source processing. Existing worktree and scratch are preserved.

Docstore publication outcome is recorded beside this handoff. Local Git receipt
does not establish hosted storage, indexing or approval.
