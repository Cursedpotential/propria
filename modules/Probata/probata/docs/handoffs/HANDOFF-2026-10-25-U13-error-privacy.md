# U13 failure privacy repair — 25 October 2026

Byline: Codex U13, chat 01a16f31-4f06-7573-974c-2c05556b878c.
Parent/release owner: 01a13a49-2627-7e40-809e-7d71d43177b6.

## Source and release hold

Fix commit: `7f65ddf958e92a8cef79ecb94351f06c471e485b`.
Same branch/worktree `codex/wb-semantica-extractor-20261024`.
This repairs the privacy defect in held event-support commit
`e3584945a789491e9ea5739a9e38422daa8010cb`.
**Do not release e358494 without this repair and parent review.** The independent
atomicity gate at a51e2f484168d8bb8eff4727183ad220975d439f remains separate.
This handoff does not lift the parent release hold or complete U13.

## Validated defect and narrow repair

EventSourceSupport validation errors could include source text in
`str(error)`, including Pydantic input_value. The worker truncated that string
into ExtractionFailure.error. Existing semantica_extractor then raised it, and
the existing Activity/Go failure path could forward it into history/run state.

The worker now emits the constant
`semantica_record_extraction_failed` for every caught record exception.
It does not inspect, stringify, log or retain the exception object, message,
repr, dynamic class name or validation input. Record ID and stage="extract"
remain as existing identity/coverage metadata. Fine-grained exception prose is
intentionally no longer available in the transport error channel.

EventSourceSupport adds `hide_input_in_errors=True` as defense in depth.
This does NOT make ValidationError.errors(), exception objects or arbitrary
upstream exception strings safe to serialize. The worker's fixed-code boundary
is the operative protection.

Successful source_support stays complete and unchanged in the intended result
object. No content redaction was applied to successful result support.
Record atomicity, legacy keys/digests/provenance/temporal values remain intact.
Existing adapter code is unchanged and now raises a safe message, for example:
`semantica failed on failed-id: semantica_record_extraction_failed`.
The existing ID is intentionally retained; it is not copied from source body text.

## Reproduction and proof

Only authorized ovh-files devbox
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`.
New isolated code directory:
`/home/kasm-user/wb-u13-semantica-20261024/error-privacy`.
Python 3.12.3; Pydantic explicitly pinned to **2.13.4** for reviewer reproduction.

Before fix: **4 privacy tests failed** on the held source.
After fix: **37 focused Semantica tests passed** (4 privacy + 33 existing focused
support/atomicity/worker tests). No whole application suite or live workflow ran.

New cases:
- An actual EventSourceSupport ValidationError over an unmistakable synthetic
  source sentinel does not leak through ExtractionFailure.
- An upstream RuntimeError that explicitly includes the whole source also
  produces only the safe code.
- An exception whose __str__ raises proves exception formatting is not invoked.
- Direct validation string output hides Pydantic input fragments.
- The actual extract_page adapter raises only the safe error and has no retained
  cause/context chain. JSON/error traceback text has no sentinel/input_value.
- Captured stdout/stderr/logs contain no source sentinel in these controlled cases.
- Successful neighboring support still contains its exact complete source,
  including the same sentinel; it is not globally redacted.
- Failure replay and exact neighboring products remain deterministic.

Adapter/error serialization checks exercise the actual Python adapter boundary,
not live Temporal history or Go/database persistence. No Activity/registry/
profile/shared page edits, provider/model calls or database/service/case writes.
Synthetic sentinels intentionally appear in the saved failing baseline log;
that log contains no actual case source.

Ruff E/F checks for the five changed files, full new-test lint and five-file
format checks pass. Full legacy lint remains outside this narrow pass.

**840 runtime/config/fixture raw Git blobs match** the tested VPS directory.
All verified Python files are LF.
Source tree: `c9d8761edfcf00b0aad417584a4e769ec6c66d09`.
Five-file LF Git archive SHA-256:
`3bce9272c7b648fab2495c421679f0d7a21d09eceb2e98e2d8d6dc6b5098345b`.
The exact tested files were compared with the staged tree; no suite rerun was
needed after the byte match.

Successful legacy fixture output still matches the prior baseline byte-for-byte
after excluding only the new optional source_support fields:
`a107a0d1fc739e20bfa98849130e738db69abdefc217d5d0205a05f2c884363c`.
Only failure diagnostics intentionally change.

Literal proof:
[u13-error-privacy-20261025](u13-error-privacy-20261025/).
Reproduce with the earlier isolated uv recipe, explicitly use
`--with pydantic==2.13.4`, and run only:
test_semantica_failure_privacy.py, test_semantica_worker_atomicity.py,
test_semantica_event_support.py and test_semantica_phase1_worker.py.

## Remaining boundaries

The prior [event-support handoff](HANDOFF-2026-10-25-U13-event-support.md) retains
the native source authority/profile, support persistence, versioning, family
coverage and raw-time interpretation gates. The current page/event persistence
adapters still do not preserve new support; no downstream completion is claimed.
Donor files and upstream/license mapping are unchanged and unresolved.
No independent donor adoption, push, merge, deployment or cleanup.
Parent must review this repair before changing release status.

Docstore related-update/capture status is saved in the accompanying publication
receipt; a local commit does not prove hosted storage/indexing or approval.
