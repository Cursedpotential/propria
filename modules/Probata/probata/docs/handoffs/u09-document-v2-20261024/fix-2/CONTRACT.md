# Final document producer concurrency correction — 2026-10-24

Byline: Codex / U09, independently reviewed by U01. Applies after initial
`fba5c51a8026a5a07387ba70331751dc208d2cca`; that checkpoint alone is provisional.
The original eight-stage, provenance, target, legacy, fixture and release
contracts remain as documented in `../CONTRACT.md`.

U01 identified an interleaving after the first concurrency fix: a second scan
observes a missing provider outcome, but the first owner completes before the
second handler checks `pending()`. A fresh observation would incorrectly permit
fallback unavailable labels and could win the immutable scan aggregate.

The journal now raises typed `ProviderOutcomeUnknown` when it observes a missing
or unknown outcome, or loses the exclusive intent. Scan propagates that original
observation unconditionally before fallback handling, even if the owner completes
in the meantime. The deterministic regression releases and waits for the first
owner to finish between the second execute failure and its handler, then proves
that confirmed labels survive and only one provider call occurred. The prior
two concurrent/unknown regressions also pass. U01 independently reviewed the
corrected implementation and confirmed both reported interleavings are resolved.

Final synthetic VPS tests: **50 passed in 16.64s**, literal `pytest.txt`.
Ruff 0.14.1 check and format pass for all six owned Python files (`ruff.txt`).
`sources.sha256` contains the final tested bytes; **6/6 matched locally**.
The previous 49-test receipt and source hashes remain preserved in the parent
directory as dated history, not the final release tuple.

U01 is binding the final actual-Go/eight-wrapper bridge receipt to this successor.
No changes to U01's dataclass/wrappers/registration or Go files. Parent remains
sole release owner. No paid provider, live workflow, real corpus, push, merge or
deployment occurred. Docstore related-query403 and governed-writeHTTPStatusError
remain unresolved; no remote readback/indexing is claimed.
