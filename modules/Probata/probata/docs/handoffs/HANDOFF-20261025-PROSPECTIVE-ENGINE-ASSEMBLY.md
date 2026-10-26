# Prospective preserved engine assembly — 2026-10-25

Byline: Codex · GPT-6 · 2026-10-25. Authority: parent release assembly brief and its explicit approval of the minimum original-reader preservation splice. This is source, SDK compatibility and build evidence; deployment remains parent-owned.

The candidate engine is implemented and source-tested. The final focused checks passed **162 top-level tests / 437 tests including subtests, zero failures and zero skips**. The worker was compiled on the authorized `ovh-files` devbox with Go **1.26.9**, vendored dependencies, `fts5`, and `-trimpath`. Its SHA-256 is **`9503a0f3752060593d52ece88c304fa518ec0678584e905bcd0b4dd3815c946a`**. No worker, starter, service, UI, Python application, database, authentication, case identity, model binding or deployment was changed on a live runtime.

## Declared source and provenance

This is a prospective source baseline. Neither the historical Go binary digest nor its strings/symbols establish its historical Git source. The parent supplied the approved proposal `.local/wb-narrative-runtime-audit-20261025/prospective-go-worker-assembly-20261025.json`, SHA-256 `26f314da46043cc3b523dbef2b00ba51d5ad879d60c6b5cb74099a3987b3c848`, and its audit/canonical-pin erratum.

| Component | Exact donor |
|---|---|
| Engine baseline | `d7062f6665c48454175411aedd1b71f4eff2ce23` |
| 18 native-human preservation files | `174afa784d3ea3d7344895dd18232c74853cbf53` |
| 5 raw-preview preservation files | `f08baffe9dccafb7277840cc44c472a65e203532` |
| 21 operator/preview-authority preservation files | `a3b5453f39bcef6a0485378ccbbf9ed64343cc8b` |
| Four document files and four reviewed shared splices | `221ce45065f322cad6a756dd2c49a65e71d51dfd` |

The four document additions are `proffer/context_document.go`, `proffer/context_document_resume.go`, `stagegraph/document_context.go`, and `postgres/context_historical_source.go`. Shared splices preserve baseline AI/package handling in `proffer/context_first.go` and `proffer/types.go`, add optional historical lineage to `postgres/context_source_registration.go`, and preserve all existing worker configuration/registration groups in `profferworker/worker.go`. Context registration is installed once. `document_context_resume_workflow_v1` is installed once. The eight document Activities remain owned by the existing Python queue.

The worker retains native human framing/extraction/chunk publication, raw preview, explicit preview admission repair, AI content/resume, AI candidate review, package/catalog, toolkit recovery/working catalog/validation/sync, extraction/conversation, approved graph/query/walk and approved native-AI graph capabilities. Existing `proffer/workflow.go`, `proffer/ai_content.go`, `proffer/ai_content_resume.go`, `proffer/context_package.go`, `profferworker/operating_guard.go`, the approved graph wiring and the schema admission probe remain raw-byte equal to the declared baseline. `aicontextsource/files.go` retains baseline bytes. The assembly does not import newer atomic-AI, portable transport, source-placement or retained-profile branches.

The exact operator donor removed `EntityExtractionStore.aiOriginalOpener` and `NewEntityExtractionStoreWithAIOriginal`, while preserved baseline AI review and worker construction still require them. The first compiler check exposed that conflict. The parent reviewed and approved restoring exactly the baseline `io` import, original-reader field and unchanged constructor inside the operator donor. The operator donor's `ResolveRun` and preflight behavior remain intact. `TestAssemblyAIOriginalConstructor` verifies nil dependencies, the ordinary constructor's fail-closed reader behavior, no constructor I/O, and explicit reader invocation. This is a preservation splice, not a new adapter.

The current worktree is `_worktrees/wb-reader-release-20261024`, branch `codex/wb-reader-release-20261024`, starting from `221ce45065f322cad6a756dd2c49a65e71d51dfd`. Replaced/obsolete tracked bytes were moved into this worktree's `to_be_deleted/engine-assembly-20261025/` with before/after manifests. Quarantine and private artifacts are not staged. No branch switch, push, merge or publication was performed. The final source commit is recorded separately in the private final-commit receipt to avoid a circular self-reference in this file.

## Exact staged inputs and the archive-export correction

The final pre-handoff staged root tree is `82d69e15a2008fc454110749653642fb9ae36406`; its engine subtree is **`4c56036f38f1aa5b24567b7a631f53307a9cceb3`**. The final raw source archive SHA-256 is **`4787778a749f74b8792fde482ec311dbd2f61a4167817b5c217cc9f7a12be8ea`**, 44,704,187 bytes. The archive was made with explicit `core.autocrlf=false` / `core.eol=lf` from the staged Git tree. Every candidate input was compared directly with its raw staged Git blob, SHA-256 and length before transfer; the same inventory was verified on the devbox before and after testing/building.

All **5,557** final engine inputs match. All **4,789 vendor files** are raw-byte equal to the declared baseline; dependency versions and graph are unchanged. The last increment added only `approvedaigraphprojectionflow/assembly_workflow_test.go`; every previous input's blob, SHA-256 and length remained unchanged. The final worker build was repeated after that addition and returned the same binary SHA-256.

An earlier Windows `git archive` inherited text export conversion. A complete direct `git cat-file` comparison found 274 affected exports, including 271 vendor files and C/header/assembly/module-list inputs. Their exported bytes were preserved, then replaced with exact baseline Git blobs. Earlier test/build receipts are retained as tests of those earlier exported bytes. In particular, the first `go.mod`/`go.sum` CRLF observation concerned archive-export bytes: direct Git blobs were LF throughout. `archive-export-erratum.json` records this correction. No normalized comparison is represented as raw byte equality. Final affected checks and the worker build were rerun against the corrected staged inputs.

## Executed compatibility evidence

The real `RegisterAll`, `RegisterExtraction`, `RegisterConversationExtraction`, `RegisterApprovedGraph`, and `RegisterApprovedAIGraph` functions were invoked with complete typed groups. The recorder also installs those exact functions into the real Temporal SDK registry; it does not call `Run`, poll a queue or construct live transports.

| Executed registry | Workflows | Go Activities |
|---|---:|---:|
| Prospective preservation reference, before document registration | 38 | 145 |
| Final candidate | 39 | 145 |

The before-reference uses a separately hashed Go overlay omitting only the single new document workflow registration. It is a prospective registration reference, not recovered historical live source. Comparison of all names and reflected function input/output signatures found exactly one addition, `document_context_resume_workflow_v1`, zero removals, zero changed shared signatures and zero duplicates. No Python document Activity is registered on the Go queue. Disabled and invalid optional-group/configuration fixtures also passed.

The actual Temporal default converter was run against eleven baseline request/result DTOs and compared with candidate SDK encoding: `WorkflowInput`, `WorkflowResult`, `AIContentRequest`, `AIContentResult`, context source registration request/result, context package request/result, conversation `RunRef`, `RequestInput`, and `Progress`. Existing default Go JSON names, embedded fields, omitted fields, keys and values remain compatible. Candidate human/document fields remain optional. Ordinary unhashed source registration remains valid; historical lineage validation applies only to explicit historical coordinates.

Operator review and tests cover `conversation-child-operating-mode-v1`, `conversation-all-children-failed-v1`, and `standalone-extraction-fatal-result-v1`. Tests preserve historical omitted child mode and failed-business-result behavior under `DefaultVersion`, then verify current mode propagation, genuine child execution coordinates, retry limits, partial model results, fatal standalone failure, status/failure overlays and exact operation-result/preview authority. Successful siblings remain retained.

Proffer SDK fixtures cover unchanged AI content/resume and Gemini package/catalog order, legacy operating guards and batch paths, native-human old/new branches, document `DefaultVersion`, six-stage document v1, eight-stage scan/split/Chonkie v2 and resume suffix behavior. Resume tests reject changed predecessor pins and uncertain completed-stage reuse. Approved graph/query/walk fixtures passed. The added approved-AI workflow SDK fixture covers verified completion, wrong count/decision/digest/control/claims pins, Activity failure and unadmitted scope; existing approved-AI resolver tests also passed.

The approved `proffer/operating_replay_test.go` fixture was executed with **SDK WorkerReplayer**. It replays two narrow synthetic nine-event histories for the legacy single-source/batch first command and operating-mode fence. Other version-branch fixtures use the SDK testsuite and are not described as history replay. No private live histories were fetched. Complete document, native-AI or server-recorded history replay is not established by this work.

## Actual Go/Python document bridge

The bridge uses exact raw Git **806 Python server files from d706 plus four document modules from 221**, the approved synthetic fixture script and an owned runner. All **812** runner/source inputs match their sealed SHA-256/length inventory before and after execution. It does not import an evolving sibling checkout. Runtime readback is Python **3.12.3**, `temporalio` **1.34.0**, `jsonschema` **4.26.0**, Chonkie **1.7.0**, `httpx` **0.28.1**, and `boto3` **1.43.118**.

`TestDocumentV2RecordedPythonBridge` passed against real Go workflow requests, Python SDK dataclass conversion, actual document Activity wrappers, actual producer/journal/publication validation and Chonkie. Only declared provider/store/heartbeat transport edges are synthetic. Scan tagging is unavailable in this fixture; no live model call is implied. The test retains exact Unicode prose, exercises all eight stages, simulates a lost verification acknowledgement and resumes only verification: nine Activity transport calls in total. It checks unchanged generation/source identity, provider-call ledger and publication objects. External provider calls and canonical writes are zero.

The final bridge fixture is retained inside the devbox at `/tmp/wb-u01-parent-engine-assembly-20261025/document-python-bridge-2119893735`. The package/catalog retry/readback/tamper cases use a separate retained `/tmp/wb-u01-parent-engine-assembly-20261025/to_be_deleted` fixture root and passed after the required fixture environment was set. Earlier skips remain in the prior receipt; the final receipt has zero skipped tests. This is Go SDK plus subprocess Activity interoperability, not real dual-worker Temporal execution or production search acceptance.

## Receipts and parent handoff

Private artifacts live at the release worktree's `.local/engine-assembly-20261025/`:

- `assembly-manifest.json`, `ai-opener-splice.json`, `archive-export-erratum.json`, `final-source-provenance.json`: exact donors, preserved bytes and scoped corrections.
- `source-stage-allowlist.txt`, `changed-engine-paths.txt`, `final-staged-inputs.json`, `final-staged-seal.json`: explicit source allowlist, staged tree and all raw source/config/vendor input hashes/lengths.
- `verification-summary.json`, `registry-comparison.json`, `executed-registry-before.json`, `executed-registry-after.json`: final test totals and executable signature inventory.
- `engine-assembly-final-closure-receipts.tar.gz`, SHA-256 **`c38d74b8131eb93829ca8290c4d82b8b737870113342600e722f3e99f2d8501b`**: final JSONL test outputs, toolchain/build/dependency readback, source/Python before/after checks and preserved earlier skip records.
- `engine-assembly-bridge-final.tar.gz`, `baseline-payloads.json`, `assembly_payload_baseline_test.go`, `python-bridge-inputs.json`, `python-bridge-compiled-inputs.json`: retained bridge receipts and independent baseline converter fixture.
- `run-focused.sh`, `registry-before-overlay-manifest.json`, and packaging/provenance scripts preserve exact verification commands and the before-document registry overlay. Supplemental final package/approved-AI commands and final build are in the retained final receipts.

The compiled binary remains in the existing authorized devbox `devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857` at `/tmp/engine-assembly-20261025-final/proffer-worker`. This handoff authorizes no runtime replacement. Parent release assembly must preserve the consolidated service's other executables/children/configuration, use its separately owned starter correction and Python worker splice, and perform final artifact/config/source readbacks and authorized isolated product acceptance. The engine baseline is not authority to replace the starter or entire Python/UI tree from this branch.

No live database/schema/provider test, paid model invocation, canonical registration/index write, browser acceptance, image publication, service change or deployment was performed. Current Workbench/runtime state was left as received from the parent. Docstore related-update read returned HTTP 403; publication and MEMSearch/Engram delivery remain parent-owned/outstanding and are not claimed by this source commit.
