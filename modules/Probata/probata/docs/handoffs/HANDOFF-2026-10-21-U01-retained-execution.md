# U01 retained execution increment

Continuation: [retained scheduling and U03 native-profile integration](HANDOFF-2026-10-21-U01-scheduling.md)
supersedes the outstanding scheduling item and the chat.message-only adapter limit
below. This file preserves the first increment's verified scope and receipts.

Reserved before implementation: `server/analysis/retained_extraction.py`,
`server/temporal/entity_event_activities.py`, its registration in
`server/temporal/worker.py`, `modules/engine/extraction/flow/conversation.go`,
`tests/test_retained_extraction.py`, and this handoff. U01 is the sole writer.

Base: origin/main 7d9727a46b3ece1f3dbee31991f3942f636eb042, verified against
GitHub on 21 October 2026. Worktree: wb-workflow-contracts-20261020;
branch: codex/wb-workflow-contracts-20261020.

Dependency carried unchanged from U03 commit
2e83c9346322a90589058872741d6a5fab0be58c: four files under
`server/analysis/portable_master/` and `tests/test_portable_master_reopen.py`.
These are bounded inspected dependencies, not a competing master format.
U03's worktree has only untracked `.local/` test output at inspection.
U04 reader commit eba4a9e77b17c07e15302e0815b9e4d0cde44810 was clean and
defines master_id/generation/unit_id/branch_id return pins.

The existing normalized-message extractor path and old AI prepare stage do not
satisfy the current retained-AI boundary. They are preserved for their existing
callers; this increment adds an explicit reference-only adapter using the U03
cold reader and existing Semantica extractor. No source bodies enter PG/history.

## Delivered increment and operating boundary

Implemented and fixture-tested: one existing model-free Semantica tool can read
selected units from U03's already retained portable master, run directly or as a
registered Python Temporal Activity, retain a complete derived result, and return
only references, attribution, mode and counters. The Go registry advertises this
specific capability without changing the existing normalized-message activities.
This is not a finished U01 workflow, production deployment, search indexing,
browser/reader integration, live Temporal acceptance or owner acceptance.

The owner's October 8 context-first rule governs. No ingestion or search caller
was changed or gated. Master integrity pins are specific to this optional
post-storage extraction operation; absence of a pin must never prevent storing
or searching context. This adapter does not invoke evidence.*, custody,
promotion, normalized AI-message storage, PostgreSQL, an embedding provider or
Chonkie. Topic splitting remains Chonkie NeuralChunker's separate Activity.
First-party human, second-party human and owner-AI parsers remain distinct.

`operating_mode` is explicit in requests, retained bundles and receipts. This
writer requires LIVE; DEV, missing and unknown policies fail before source reads,
tool execution or output persistence because Dev result isolation is unbuilt.
The synthetic tests exercise LIVE policy against isolated fixture paths, not a
live case. No case or person ID is selected or minted by this adapter. It cannot
serve as the eventual canonical case resolver or proof of Dev isolation.

Additional owned paths: `server/analysis/retained_extraction_contracts.py`,
`modules/engine/extraction/flow/retained_contract_test.go`, and the adjacent
`u01-receipts-20261021/` synthetic fixture/verification artifacts. Shared planning
files and peer worktrees were read only.

## Contract and receipt semantics

- Python `RetainedPageRequest` and Go `RetainedPageRequest` carry request_id,
  operating_mode, extractor, a source reference, and 1-200 unique unit_ids.
  `RetainedSourceRef` carries root-relative closure, master_id, generation and
  exact manifest SHA256/byte length. These pins identify a retained representation;
  they are not source admission or evidence claims.
- AI_MASTER_ROOT must explicitly name an absolute materialized-master directory;
  AI_CONTENT_ROOT must explicitly name an absolute derived-result directory.
  No production mount or bucket was chosen. Traversal and linked closure paths
  reject. This is a local materialization adapter, not an object-store transport.
- Only single-text-block chat.message units are supported, up to 2 MiB of selected
  text. Other units retain explicit unsupported outcomes. Nothing is silently
  flattened, truncated or discarded from the master. The original package remains
  the complete source; the selection's processed count is not package completeness.
- Retained results include page, support, per-unit outcomes, attribution and
  counters. Mention spans retain master/generation/unit/branch (where supplied),
  source_refs, content pointer and zero-based Python Unicode code-point offsets
  [start,end). Repeated and overlapping literal matches remain separate. Events
  retain unit support; this increment does not claim exact event phrase spans.
  Native time/order are copied only when supplied; selection order is not a clock.
- Receipts carry success, partial, unsupported or failed, plus selected, processed,
  unsupported, failed, entities and events counters. Result/receipt URI points to
  the same immutable result bundle, with its actual file SHA256 and byte length.
  Source text, entity names and arbitrary provider error messages stay outside
  Activity requests/results. These are transport tests, not inspection of a live
  Temporal history or a live PostgreSQL instance.
- Request ID plus extractor claims the result location. The full request,
  bridge version and tool-code revision bind reuse. After a committed write, a
  lost reply can retry without tool execution. Different pins/selection/mode or
  code revision under the same operation ID reject. Tampering rejects, not reruns.
  Tool failure is a retained result; deliberately retrying that tool requires a
  new operation ID. Invalid bindings are sanitized nonretryable Activity errors;
  storage/transport exceptions remain retryable.
- Concurrent pre-commit calls can compute twice; immutable publication detects
  conflicting output rather than overwriting. No distributed exactly-once or
  power-loss durability claim is made. The inherited writer's file sync does not
  establish directory fsync or object-store retention. Retry binding also depends
  on bumping the bridge version when this adapter's semantics change.

## Concrete fixture and verification

See [request](u01-receipts-20261021/u01-fixture-final/request.json),
[receipt](u01-receipts-20261021/u01-fixture-final/receipt.json),
[retained result](u01-receipts-20261021/u01-fixture-final/result.json), and
[portable manifest](u01-receipts-20261021/u01-fixture-final/masters/conversation-1/manifest.json).
All content is synthetic. The exact VPS receipt URI is retained; `result.json`
is a byte-for-byte review copy, not a rewritten receipt or a portable live URL.
To rerun, point AI_MASTER_ROOT at the fixture's masters folder, choose a fresh
AI_CONTENT_ROOT, decode request.source into RetainedSourceRef and request into
RetainedPageRequest, then call run_retained_page or ActivityEnvironment.run.
The new receipt will name the new output path. Do not use the fixture's request ID
in another retained operation store without intentionally choosing its namespace.

| Check | Observed result and evidence |
|---|---|
| U01 direct/Activity/serialization/retry/negative tests | 13 passed, 0.817 s; [stdout](u01-receipts-20261021/retained-mode.log), including explicit Dev blocker through Activity |
| U03 cold-reader compatibility | 25 passed, 0.675 s; [stdout](u01-receipts-20261021/master.log), including fresh child process without DB/exports |
| Existing Semantica/LangExtract contracts | 17 passed, 7.85 s; [stdout](u01-receipts-20261021/legacy-final.log); recording client, no paid inference |
| Focused Python Ruff | All checks passed; [full touched-file check](u01-receipts-20261021/lint-final.log) and [final Activity/test check](u01-receipts-20261021/lint-mode.log) |
| Go flow package | `go test -p 1 ./extraction/flow` passed, 0.114 s; bounded local cache-based check after final wire change |
| U03 dependency preservation | All five Git blob hashes match donor commit exactly |
| Real extractor fixture | Two selected/processed units, two entities, zero events/failures/unsupported; receipt file hash and byte length verified |

Final Python tests ran in the existing ovh-files devbox
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, isolated directory
`/home/kasm-user/wb-u01-final-20261021`. A process check found no active U01/test
job before starting. Tests, failed setup logs and caches remain there; no files
were deleted. Dependencies were supplied through an isolated uv environment:
temporalio, sqlalchemy, jsonschema, ruff, pytest, langextract==1.7.0 and
openai==2.53.0. The two pinned provider dependencies match the existing extractor
requirements. Initial compatibility failures were missing test dependencies and
an omitted Go source file in the bounded archive; the corrected run passed.
Earlier Windows Python checks passed before the final mode addition; the final
Python acceptance above is the VPS run. No full application startup is claimed.

## Reuse and donor provenance

U03's five files are copied unchanged from 2e83c9346322a90589058872741d6a5fab0be58c;
integration should deduplicate those paths if U03 is landed first. Existing
Semantica pattern extraction and PageBuilder are reused, not reimplemented.
The vendored package declares version 0.3.0-alpha and MIT in
`server/vendored/semantica/pyproject.toml`; observed adapter attribution is
`vendored-0.3.0-alpha+1a0cd8577673864f`. No third-party library was upgraded or
recopied. Existing `ai_content._save/_read/_root/_key/_json` implement retained
result publication/readback; none of its old normalized-AI preparation or
verification/admission functions are invoked.

The Go engine registry, Python Temporal SDK Activity registration and
ActivityEnvironment are used directly. Portkey remains the existing provider
boundary; this model-free operation does not need it. D078 faker.js was considered
for synthetic generation but not installed: U03's deterministic native-reference
fixture already exercises the necessary package/branch/attachment contracts.
There is no new UI and no replacement UI framework.

## Equivalent n8n boundary (documented, not installed)

The existing sibling
`deploy/docker/n8n/workflows/proffer/wf-execute-parser-activity.json` uses Webhook,
Code validation, HTTP Request, response validation and Respond to Webhook. The
built-in nodes suffice; no custom/community node is necessary for this boundary.
Official documentation was retrieved for
[Webhook](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/),
[HTTP Request](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.httprequest/)
and [Respond to Webhook](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.respondtowebhook/).
The installed node-search connector returned Tool not found, so official docs
were used as the fallback; installed-version compatibility is not claimed.

The equivalent transport would forward only the typed request to a declared
engine-owned endpoint, preserve request_id as Idempotency-Key and X-Request-ID,
then forward the compact receipt including partial/unsupported/failed counts.
It must not load source bodies, select a case, map partial to success, or call the
extractor outside the owning Temporal operation. Existing FlowResult only models
success/failed/not_applicable; its partial-result contract requires an explicit
adapter before use. No endpoint URL or installed flow is invented. n8n remains
optional peripheral integration, never ingestion authority or a prerequisite.

## Exact remaining work and peer handoff

1. **Go workflow dispatch:** the capability name, wire structs and Python worker
   registration exist. The existing RequestWorkflow still schedules its legacy
   normalized-message path. Add a distinct retained-source scheduling branch with
   explicit source selection and mode validation; do not pass this receipt to
   StageExternalPage or claim workflow execution merely from registration.
2. **Production retention:** reuse G19's VersionStore.PutRecoveredVersion/OpenVersion
   semantics and exact ArtifactRef URI/version/SHA256/bytes where applicable, but
   obtain the actual AI retention destination/materializer contract first. The
   G19 validation prefix is not an AI destination. Current local file receipts
   require the same mounted retained root and are not cross-worker object refs.
3. **U03/U04:** support pins match U03 units and U04 master_id/generation/unit_id/
   branch_id shape (reader eba4a9e77b17c07e15302e0815b9e4d0cde44810). U04 must
   connect retained result/support opening to its reader and translate Unicode
   code-point offsets if its component uses UTF-16 units. No browser integration
   or exact UI selection acceptance was performed here.
4. **U09:** read f7462a710 and receipt clarification 491252847 through its complete
   handoff. Its AiTopicSource uses an indexed turn range/conversation digest;
   that digest is not a master generation. Mapping from retained topic/source
   spans to exact master generation/branch/unit is absent. Preserve standalone
   searchability with incomplete locators; do not fabricate an extraction request
   from an indexed range or introduce a hash-before-search gate.
5. **U12-U14:** Semantica is the only advertised retained adapter. The Go default
   and LangExtract remain existing tools, without invented retained capabilities.
   Each owner can request a bounded registration patch from U01 after implementing
   a compatible adapter. Keep one tool per Activity and separate results/failures.
6. **U15/U16/U17:** ExtractionCommitWorkflow writes canonical entities/aliases/
   mentions/events/timeline_members and then BuildProjectionActivity. This result
   cannot safely feed it without a validated derived-record conversion. The old
   ai_context_graph bridge is a structural Surreal path, not the Semantica/SAT-RAG
   Neo4j mapping. semantica_wiring contains retired Graphiti/evidence-era details;
   it is not authority for new context routing. Need owners' actual projection
   adapters and attribution contracts. Three extractors do not imply three graph
   destinations. Owner-selected Surreal analysis stays separate.
7. **Live proof:** after authorized integration, test worker/materializer mounts,
   actual Temporal dispatch/replay/history and receipt reopen on server. Current
   ActivityEnvironment proof is intentionally not a live workflow. Production
   deployment, push/merge, real-case writes and paid calls were outside this task.

## Review, uncertainty and decision preflight

Author: this U01 session. Judge: same session's strict self-review plus the earlier
bounded read-only u01_review finding. The reviewer identified overlapping literal
matches being omitted; the parent reproduced it, changed matching to lookahead,
and the dedicated regression passed. No final post-mode-change external approval
is claimed. Concrete attacks tested: lost response after commit, reused operation
with changed pins, tampered output, foreign mention support, mixed unsupported
content, overlapping spans, and blocked/unknown operating mode. Tool errors are
tested for source-text leakage and independent-operation recovery.

Strongest rejection argument: this is a tested file-backed Activity adapter, not
an integrated product execution path. A shared workflow or cross-worker result
opener cannot yet rely on it. Premortem: a mount mismatch, missing source-to-master
mapping, Unicode offset mismatch, or treating a partial receipt as success could
break the composed product. Each is an explicit dependency above. Falsifiers for
the bounded claim are a failing retained regression, changed donor blob, body in
serialized receipt, or repeat-after-commit calling the tool; the checked evidence
did not show them. Verdict: PASS for this bounded increment, PARTIAL for U01;
confidence about fixture behavior 0.90-0.95, no production confidence asserted.

Preflight read the router/root/module contracts, current complete scoped shared
handoffs, reconciliation/ownership ledger, memory registry, CNF/.remember context,
memsearch and supported Docstore related updates. The active Docstore module-first
note was reconciled with the local current package. This was not a full reread of
the last week's Codex/Claude transcripts. No hosted documentation write, indexed
handoff or global historical reconciliation is claimed. No shared planning file,
peer worktree, case store, original corpus, host lifecycle or held intake lane
was changed.
