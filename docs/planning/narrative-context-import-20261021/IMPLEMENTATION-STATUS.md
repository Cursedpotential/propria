# Narrative context backend implementation checkpoint

Byline: Codex, 21 October 2026. Authority: owner directed implementation after the planning handoff and specifically required Go orchestration, Chonkie and working embeddings. This supplements the planning snapshot; it does not certify production acceptance.

## Current state

The first backend slice is implemented on `codex/narrative-context-20261021`, based on committed canonical main `5219226677b301add716a97d80ca6e69d7757a01`. Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/narrative-context-20261021`. Python foundation commits are `004dc099e` and `3eb4f4825`. No production application was deployed, no real narrative was re-imported, and no shared search corpus was written during this implementation checkpoint.

The Go context workflow now selects explicit plain-text/Markdown narrative, document and AI-derived-document inputs. It owns six sequential, independently retryable Python Activities: retain bytes, decode full text, Chonkie chunking, NVIDIA embedding, existing document-collection publication, and independent readback. Workflow history carries references and counters, not source bodies or vectors. A Temporal version marker preserves the old unsupported-document history branch.

Optional user/AI/mixed attribution is retained. Import requires no original, event date, verification assertion or checksum. If a caller supplies a checksum, it is carried into the Activity contract and verified before retention; mismatch fails rather than silently accepting different bytes. No evidence promotion or human-message normalization is invoked.

The document adapter preserves strict UTF-8 and Unicode-codepoint offsets, verifies coverage, calls Chonkie NeuralChunker, and requires finite nonzero 2048-dimensional NVIDIA embeddings. It requests no provider truncation. Successful stage files are immutable and reused for the same request, source identity and chunker configuration. Actual attempt IDs are separate receipt metadata. Existing `DocEvents20261001` / `text_nim` is the target; no collection is created. The worker compose now supplies the previously missing document collection setting.

Workbench accepts the typed document request and relays it to Go. A new actor-bound workflow document endpoint reopens retained full text through the Go reader. File access is constrained by `os.OpenRoot`, bounded to two MiB and requires the workflow actor. Existing deployment definitions share the retained AI-context volume between the Python worker and read-only Go starter; deployment/runtime readback remains to be proven.

## Verification evidence

- Go `go test ./proffer ./runtimeapi ./stagegraph` passed on the VPS devbox, including stage ordering, incomplete embedding/readback rejection, legacy version behavior, actor binding and path/symlink escape rejection. Repeated after the checksum-forwarding and partial-publication-status corrections.
- Go `go build ./...` and focused `go vet ./proffer ./runtimeapi ./stagegraph` passed before those final two small corrections; the focused tests compiled and passed afterward.
- Workbench document and existing context API suites: 29 passed; two existing FastAPI startup deprecation warnings.
- Python document-stage, Activity and existing AI regression suites run with isolated uv dependencies and `-o addopts=`. Exact final count is recorded in the accompanying delivery receipt. Ruff and formatting checks passed for the four Python stage/test files. An initial local test invocation failed because the repository reporter plugin was unavailable; the isolated runner was then used.
- Installed-worker smoke: Chonkie 1.7.0, DistilBERT default, six chunks covering 4,032 Unicode characters exactly; NVIDIA `nvidia/nemotron-3-embed-1b`, six finite nonzero 2048-dimensional vectors in one provider call.
- Integrated Go SDK workflow test invoked all six actual Python Activity functions in the installed server environment, with real Chonkie and strict NVIDIA embedding. Passed in 32.26 seconds, one chunk written/read back through an isolated file publication adapter. This test preceded the optional-checksum correction; the final correction has focused regression coverage. This was SDK orchestration, not a production Temporal poller run or live Weaviate write.
- Read-only live schema request returned HTTP 200 for `DocEvents20261001`; required properties and named vector exist. The deployed Python worker lacked `CONTEXT_SEARCH_DOCUMENT_COLLECTION`; the source compose correction is not deployed yet.

## Review corrections and unresolved acceptance gates

Independent bounded review found the optional checksum omission and partial-publication status ambiguity; both were corrected. A failed publication can now report `publication_partial_or_unknown`, because some objects may have been written before the receipt existed. It cannot claim verified search completion.

**Terminal workflow recovery remains unresolved.** Stage retries and cross-run stage-cache tests do not implement a user-facing resume operation. After bounded retries exhaust, the current workflow returns a terminal partial result. The same idempotency key returns that result; a new key changes generation identity and may duplicate objects. Do not work around this with a new key. Implement actor-bound resume with the original stable generation identity and a separate attempt identity, then prove interruption/recovery and nonduplication against the real Temporal service. A08/A09 remain open.

Also remaining: paste/upload byte-retention endpoint and Sources UI; Intake exact-object/version selection and dispatch; source-return links from search; narrative revision behavior; existing B2 credentials/transport verification; release of worker, Go worker/starter and Workbench; production Temporal execution and live search write/readback; full browser acceptance A01-A15. Existing B2 S3 access failures are not fixed by adding this adapter, and no native-B2 fallback is claimed.

The seven failed casework imports remain pending reconciliation and retry. Preserve their existing registrations and failure receipts, resolve exact versions, then retry only the selected set after recovery and deployment checks pass. Case narrative payloads and receipts remain in the private custody-project report home; engineering Docstore is not their canonical record.

## Next implementation order

1. Implement and test terminal-partial resume using the original generation identity; prove actor isolation and unchanged publication IDs after failure midway through publication.
2. Connect paste/upload and Intake selected-object inputs to the same Go source workflow, including exact provider-version handling and source reopen/search navigation. Coordinate the active Workbench and Intake owners before editing their frontend surfaces.
3. Release through the existing managed applications and verify actual Temporal Activity registration, shared root mounts, B2 transport, configured document collection and exact search/body readback.
4. Reconcile and process the seven-document private acceptance set; record per-item retained, indexed and searchable outcomes, predecessor attempts and unrelated sentinel preservation. Complete the browser journey before declaring usable narrative import.

Planning references: [PLAN](PLAN.md), [GAPS](GAPS.md), [ACCEPTANCE](ACCEPTANCE.md), and [original scoped handoff](../../../modules/Probata/probata/docs/handoffs/HANDOFF-2026-10-21-NARRATIVE-CONTEXT-IMPORT.md). The earlier planning receipt and Docstore `document:dt4v9z3821dfvdbmftbc` remain historical planning verification, not an implementation or deployment receipt.
