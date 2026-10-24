# U09 document producer v2 — 2026-10-24

Byline: Codex / U09. Source-ready increment; no deployment or owner acceptance.
Use the corrected successor and final source pins in [fix-2/CONTRACT.md](fix-2/CONTRACT.md).
The initial `fba5c51a8` checkpoint alone is provisional and must not be released.
Parent release owner: `01a13a49-2627-7e40-809e-7d71d43177b6`.
Producer owner: `01a157d8-9bcf-7241-8b1e-e175afcdb246`.
Base: `a7fa427eab9de6e3c295de84f2706aa95ca40a82` (preserves the existing vector map).
Current scope authority: root `docs/planning/narrative-context-import-20261021/COORDINATION-20261024.md`, read in full, and parent/U01/U04 ownership clarification.

## Behavior and exact contract

Fresh requests explicitly use `pipeline_recipe=document-scan-split-chonkie/v2`.
The eight independent stages are retain, decode, scan_tag, split, chunk, embed,
publish and verify. Every v2 receipt returns `pipeline_recipe`, `generation_ref`,
`chunker_id` and original `source_workflow_id`. Request/reference bundles preserve
those pins; current `workflow_id` and run/activity identity describe attempts.
Published provenance retains the original source workflow after continuation.
Missing recipe remains `legacy-document-neural/v1`; historical generation paths,
cached bodies and completed chunks retain their original recipe. Incomplete old
work is blocked explicitly rather than relabelled into v2.

Retain supports the existing exact `upload://<64 lowercase hex>` receipt via
configured `UPLOAD_ORIGIN_URL` and `/acquisition/upload/{digest}`. This is the
existing Go acquisition handler, not a guessed local path. Bounded nonredirect
read, exact ETag and content-address validation precede retention. File/B2/R2
routes stay within their existing source contracts. Optional source hashes stay
optional for other context sources; this adds no context admission gate.

The document-specific scanner uses native paragraph/headings and bounded excerpts
(600 characters, 40 paragraphs per provider window). It never claims a full-body
model scan. Split retains a separate exact partition; local Chonkie 1.7.0 sentence
chunking preserves every Unicode codepoint with no general neural-model default.
Only the neutral sentence-span helper is shared with the AI lane; documents do
not become AI conversations or human messages. Missing labels are explicit
metadata; the retained full body stays readable independently of analysis.

Before inference, immutable generation metadata freezes scan model/endpoint.
Before embedding or publication, an immutable plan freezes prepared source,
existing Weaviate endpoint/collection, vector name, embedding model, endpoint,
batch size, recipe/chunker and original workflow. Changed targets fail before
provider/store writes. No default collection or new runtime/store is introduced.

Each scan or embedding request has an additive source-bound intent, exclusive
lease, durable shared budget slot and outcome. The exact NIM transport sends one
batch per journal operation. Completed batches survive aggregate-write failure.
Unknown, interrupted or failed provider outcomes never authorize automatic repeat
calls. Concurrent or unknown scan requests cannot write an unavailable aggregate
over another attempt's confirmed labels. Publication reconciles exact existing
objects additively, preserving IDs, full properties and unrelated objects.

## Integration ownership and release dependencies

U01 owns Go orchestration/history and `server/temporal/document_context_activities.py`
(dataclass, eight wrappers, registration). Its v2 Go contract is
`07033482a045f17efd16166e5674ca8fd13e92d7`; the matching final Python adapter commit
is a separate prerequisite. U09 did not edit that file. U01 independently ran its
actual Go SDK -> fixture CLI -> Temporal dataclass -> eight wrappers -> producer
test with the working producer: race check passed in 16.75 seconds. Its lost
verification-ack continuation invoked only verify with unchanged provider-ledger
and publication hashes. That is peer-reported synthetic evidence; U01 must bind
its final receipt to this commit's hashes.

`scripts/document_v2_fixture.py` exercises the real wrappers and producer through
reference-only stdin/stdout JSON on an explicit U01/U09 VPS fixture root. Only
provider/store/heartbeat ports are synthetic. It makes zero external calls and
is not a production adapter or a live Temporal acceptance claim.

The parent owns the consolidated worker/starter release. Confirm the existing
shared retained storage is mounted at the same absolute path on both; configure
the explicit document collection/Weaviate endpoint, upload origin where used,
existing model settings/credentials and the actual Chonkie dependency. Existing
unknown-provider Go resume gates remain intact pending independent reconciliation
proof; this producer does not request their removal. U04 owns Sources and the
typed document reader. U09 passage search is a subsequent separate increment.

Deploy the matching U01/producer tuple together. Rollback uses the previous
worker/starter images and environment snapshot; preserve all retained generations,
provider journals and index objects. Never reinterpret or erase v2 files with an
old worker, switch the case identity, or resume held private ingestion.

## Verification and limits

Authorized synthetic VPS task:
`/home/kasm-user/wb-u09-narrative-20261024` in existing devbox on `100.91.190.107`.
Python 3.13 / Chonkie 1.7.0 / Ruff 0.14.1. No Windows browser or heavy local run.
Exact source hashes are in `sources.sha256` and independently matched locally.
Literal `pytest.txt`: **49 passed in 15.94s**. Literal `ruff.txt`: check passes,
all six files already formatted. `format.txt` records the preceding format run.
Tests cover complete Unicode/source coverage, exact version/upload bindings,
legacy isolation, target/model pins, retry/unknown/concurrent provider accounting,
durable budget, aggregate recovery, stable publication provenance and sentinel
preservation. No paid provider, real-corpus projection or canonical case mutation.

Docstore discovery succeeded. Related-update retrieval returned HTTP 403 for
the hosted MCP endpoint; governed handoff write returned
`Native Docstore unavailable: HTTPStatusError`. No remote ID, readback or indexing
is claimed. This local handoff and receipts are the preserved checkpoint; no
prior handoff was superseded. No push, merge, deploy, live acceptance or owner
acceptance is claimed by this increment.
