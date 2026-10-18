# Recovered extraction tools, graph design and custody boundary

Byline: Codex, 18 October 2026. The [10:55-10:56 EDT graph-routing and Hindsight correction](GRAPH-ROUTING-AND-HINDSIGHT.md) controls any earlier graph-stage or checkbox exclusion wording. This supplements the rebuild plan after the owner's 09:48–09:50 EDT corrections. Source inspection and historical conversation readback are distinguished from deployed behavior. No processing or schema mutation was performed.

## Lifecycle: initial file hash now, full custody only after analysis and approval

The governing sequence for eligible non-AI material is:

**Original file + initial file hash → context intake → normalization where appropriate → extraction/review/analysis → explicit owner approval of the selected material → separate formal custody/evidence workflow → completion receipt.**

AI conversations and their derivative assertions remain context permanently. This plan does not create a route for them to become evidence. A human message located independently using an AI clue has its own source and later eligibility; the AI clue is not its evidentiary basis.

Normalized human messages, calls and other normalized records are still context at this stage. Initial file hashing, source references, processing receipts, versioning and correction history support traceability. They do not mean the full custody workflow ran. No per-record evidence hash/chain, seal, evidence package or custody guard is invoked merely because a parser writes normalized context. A schema constraint that forces such a write is a compatibility defect to resolve at the context adapter boundary, not a reason to manufacture an evidence object.

Reuse an existing initial hash only when it identifies the same original file/version and its basis is known. If missing, the existing bounded hashing tool records it; expose pending/failed status honestly. Do not launch a whole-corpus rehash from this planning task or infer approval from a hash badge. The later formal workflow's specific steps must be read from its own current contract when that separately authorized work is reached.

### Primary conversation readbacks

| Record | What the owner's actual message establishes |
|---|---|
| Claude `158b0721-8f44-4f58-a634-91989b8127e5.jsonl:6053`, 2026-09-21 01:39:45 UTC, message `46424835-a54b-4f2d-8dce-98314f55c0cb` | Custody guard functions return for the promotion side, not intake. |
| Claude `4bc6e3dd-fa66-420d-b384-8cb3be023a95.jsonl:18199`, 2026-10-02 13:31:06 UTC, canonical Propria history | Filesystem catalog search, retained relevant sources, Weaviate context, selected Surreal analysis and later evidence are different steps; search presence is not relevance or admission. |
| Codex `rollout-2026-10-04T00-58-13-01a10546-e1ef-7ba2-bc6f-186ca6895247.jsonl:4567`, 2026-10-07 00:44:40 UTC, message `msg_01a113d1-d0c1-7583-9e12-b545cabd606d` | After selected Surreal analysis, an explicit evidence decision begins the proper hashing and packaging workflow. |
| Codex `rollout-2026-10-03T23-03-17-01a104dd-a744-7992-bfd6-fffbbeb3174a.jsonl:19730,19748,19786`, 2026-10-08 04:02–04:03 UTC | Context processing must not invoke custody or evidence promotion; AI remains context. The contemporaneous “no hashing” wording is historical and must not erase the initial file hash clarified in the current conversation. |
| Current owner message, 2026-10-18 09:48 EDT, chat `01a13a49-2627-7e40-809e-7d71d43177b6` | Explicitly includes normalized data: only initial file hash now; full custody after analysis and full owner approval. This clarification controls the final plan. |

Claude files above are under `C:/Users/matts/.claude/projects/E--AI-Workspace-Projects-Propria/`; Codex files are under the matching date directories in `C:/Users/matts/.codex/sessions/2026/10/`. Only product requirements are summarized here; private case/message bodies are omitted. Imported summaries, tool results and other-agent relays were not treated as owner approval.

## The three entity-extraction tools are already named in source

Current inspected source: `modules/Probata/probata/modules/engine/extraction/flow/conversation.go`, `Registry` at line 95; `runtimeapi/conversation_extraction_api.go` serves `GET /reference-import/extractors`; `server/tools/extractors/entity_events/__init__.py` describes the two external alternatives. Source hashes are retained in `SOURCE-READBACK.json`.

| Registered ID / displayed label | Existing behavior described by source | Required rebuild behavior |
|---|---|---|
| `go-kimi-k3` / Go + kimi-k3 (default) | Participant rules, model extraction and reconciliation feed Review proposals. The three internal steps constitute one extractor. | Preserve default selection, actual model/config provenance, supported spans and per-run results. |
| `semantica` / Semantica (patterns) | Vendored pattern extraction for names/organizations/places/dated events; no model call; separate external Activity; compare-only candidate path. | Keep independently selectable; show its coverage/limits and results alongside the model outputs. |
| `langextract` / LangExtract (kimi-k3) | Google LangExtract with source-grounded examples and a model backend; separate external Activity; compare-only path. | Keep independently selectable with actual configured model/version and independent failure/result status. |

The current code labels kimi-k3/NVIDIA NIM; that is not a fresh assertion of the deployed model or reachable provider. Discover the current runtime capabilities and Portkey/model configuration during execution. Do not silently replace the extractor or label a missing worker as available.

Owner conversation evidence independently names all three: the October 12 user-reported failed extraction at `rollout-2026-10-12T00-42-52-01a10546-e1ef-7ba2-bc6f-186ca6895247_01a12e6b-b114-79c3-b716-1bb4263179e5.jsonl:641` listed Go + kimi-k3, Semantica and LangExtract with missing operating-mode errors. This was a historical failure report, not a live test rerun here.

### Adapter and comparison work

The inspected conversation wrapper resolves normalized generations and reads messages from PostgreSQL. External Activities accept generation/position windows. That shape is reusable for human messages, but conflicts with raw AI context if reused unchanged.

R1 must supply a retained-source input adapter to **all three** tools: stable source/package/version and native window/span locators, original text/roles as supported, extractor/config version and processing operation ID. Keep AI text out of PG message tables. Do not satisfy the old contract by inventing normalized AI generations or custody records. Existing result validation and grounding should remain, applied to the exact native source window. Reconcile any already implemented retained-source adapter before creating another.

Preserve the three output lanes and provenance. The result inspector needs per-extractor counts, supported spans, disagreements, missing results and explicit failures. One successful extractor must not hide another's failure. Shared names can be compared without overwriting each tool's original assertion or automatically declaring a consensus true. User selection of a result/correction is distinct from registry merge, graph materialization and later evidence approval.

The inspected external path uses 200-message windows, a 20,000-message bound per external run and 200 conversations per request. These are implementation bounds, not full-corpus coverage. Display capped/remaining counts and schedule bounded continuation through Go/Temporal. The UI must not advertise “extract everything” while silently stopping at those limits. Large native AI sources need equivalent source-window coverage without pretending they are normalized messages.

Acceptance: discover exactly these three registered choices (or explicitly report a runtime mismatch); run each selected tool on a controlled common source; compare results and source spans; fail one tool deliberately; resume only that work; inspect all three receipts; verify the AI adapter never writes AI bodies to human-message tables and no context path invokes custody. Do not spend on all three tools automatically merely because they exist.

## Recovered graph template and source chain

The October 12 owner message at the same Codex file, line 232, explicitly asks for device/first-/third-party fields and all edges from the earlier graph document. At line 256 the owner supplied `F:/Users/matts/Downloads/Here is the consolidated agent-design prompt, upda.md`. That file is present and was read at its context/evidence boundary; it distinguishes normalization/analysis, candidate selection, separate formal workflow and completed artifacts. It explicitly distinguishes ordinary integrity checks from evidence hashing.

A retained, structured source chain also exists in the October 11 Case Vault package v1.2.2:

- `references/source-designs/Complete Custody-Analysis Graph and Agent System Design.md`;
- `references/graph-vocabulary.md` and `assets/graph-vocabulary.json`;
- `references/graph-contract.md` with endpoint/reification/source-preservation restrictions.

The original uploaded prompt and the later complete design are separate versioned documents; this audit does not assert byte identity or that the 185,310-byte prompt is literally eight pages. Their exact observed file hashes and the retained design's declared source hash are recorded in `SOURCE-READBACK.json`. The repository already contains the complete design under `docs/planning/custody-analysis-20261007/sources/system-design.md`; preserve that owning lane.

The copied vocabulary under `references/` retains **37 graph families, 78 core record types, 462 family-local edge entries and 432 unique predicate strings**. These are catalog counts, not deployed graph counts. `GRAPH-FAMILY-COVERAGE.csv` retains each family and its original predicate list with a proposed inspection disposition. The vocabulary is explicitly source-defined, not deployable DDL. Do not infer endpoint types or invent new predicates from shorthand illustrations.

### Use it in this stage

R1/R4/R5 retain applicable Neo4j/DozerDB lane projections and their inspection before optional selected Surreal inclusion. R4/R5 must render applicable source lineage, account/device, source occurrence, attachment, identity/alias, statement/account, event, channel/message/conversation, extraction/transformation, review and dependency relationships as both list and graph. Use exact source vocabulary and registered endpoint mappings. The original source, current result, subject/object, direction, predicate, supporting/contrary accounts, uncertain attribution and extractor/revision are inspectable in plain English.

Preserve the remaining analytical, legal, communication, geospatial and handoff families. Expose stored applicable relationships without fabricating inferred relations merely to fill the template. Computing behavioral patterns, formal evidence handoffs and as-lived/hindsight walks is outside this intake/review slice. The completed-artifact family is read only if actual separate-workflow receipts exist; never create it from a context save. No first-stage blank tabs for all 37 families.

Sensitive/disputed relationships retain the existing reified assertion model and source/qualifier links. Do not simplify an attributed allegation into an accusatory person-to-person edge. Source/device locations do not by themselves place a person there. Contact labels do not by themselves resolve identity. Preserve raw times and uncertain intervals; do not require later temporal reasoning to open or edit current metadata.

The browser uses human labels while preserving the exact predicate in inspectable details. An edge absence must be explainable as not produced, no mapping, unavailable result, filtered out or no matching relationship. “Graph loaded” is not extraction validation. Compare the selected extraction manifest and expected mapped relation families with actual returned IDs and support locators, and provide a per-source missing-relation report.

## Review limits

The requested Deep Thinking subagent attempt failed with a usage-limit error before returning a review. No independent-agent sign-off is claimed. The primary agent performed the contract reconciliation above using direct source and owner-message readbacks. The requested data-intelligence plugin was not found in the available local catalog or plugin search; Data Engineering's quality framework, the design skills, Think, Temporal/n8n/Surreal skills and Context7 were used where available. The current hosted reconciliation adapter returned `Propria reconciliation adapter is unavailable`; direct JSONL history and the existing code index provided bounded fallback reads. No new codebase index was built.
