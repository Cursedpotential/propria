# Gap map: plug the gaps with existing tools (2026-11-30)

> _Byline: Claude Code · Sonnet subagent · 2026-11-30_

Read-only analysis. No code, installs, deployments, commits, Stele or Engram writes. Evidence comes from targeted reads (listed per row) and from a few web fetches. Anything not read or fetched is marked **UNVERIFIED**.

Owner direction (2026-11-30): "Identify our gaps. Plug them with already made tools." Fixed: SurrealDB stays for case data, agent memory and the catalog; Temporal plus the Go engine stays the runtime; Container Studio keeps its job; Cognee is rejected; nothing from `docs/DEAD-PIVOTED.md`.

## 0. Findings that change the plan

1. **The Brain is a NestJS/TypeScript service, not Python.** `modules/Probata/probata/modules/forks/inite-brain/` has `src/` (Nest modules: `conveyor`, `beliefs`, `documents`, `admin`), `package.json`, `pnpm-lock.yaml` and 16 `packs/*.pack.json`. Upstream pin `5ee96b15` (`PROPRIA-UPSTREAM.json`). The Python is only our glue: `server/temporal/package_brain_activities.py` (502 lines), `package_analysis_publish.py` (254), `package_brain_commit.py` (71), `package_analysis_mapping.py` (88), `server/review/held_batch.py` (305). So "Python LangGraph as a child step" would add a third stack beside Go and TypeScript. LangGraph.js is the in-language option; its fit is UNVERIFIED (see 3.x).
2. **Temporal already is our human-hold and durable-state engine.** The agent's own comments list the Temporal Updates `metadata_decision`, `chunk_decision`, `candidate_decision`, `commit_decision` and `restart_stage` (`modules/engine/agent/tools.go` lines 24-27). A LangGraph `interrupt()` plus checkpointer would be a second durable-pause engine. Temporal's own docs give the approval pattern (a Signal plus `workflow.AwaitWithTimeout` in Go): [Approval Pattern](https://docs.temporal.io/design-patterns/approval), retrieved 2026-11-30. That violates "one of each thing". Recommendation below: do not add LangGraph for the hold or for saving review choices.
3. **`chat-rag-surreal` looks like a leftover scaffold, not a live service.** Evidence: its own compose says "One-shot ingest JOB, not a service ... NOT boot-verified" (`modules/Consignatio/chat-rag-surreal/docker-compose.yml`); `docs/DESIGN.md` calls it a "scaffold ... parallel, immediately useful path" that "does not decide" the Brain question; git log shows two commits (074bc03a9, 860523f80); it is not mentioned in the main-tree `modules/Consignatio/AGENTS.md`, `00_START_HERE.md` or `DEAD-PIVOTED.md`; only worktree copies of `LOG.md` mention it. Whether a Coolify resource exists is **UNVERIFIED**. It is the only Python LangChain code in the repo (uses `langchain-surrealdb` `SurrealDBVectorStore`; it deliberately avoids `SurrealDBGraph` because that class uses CREATE). It is a second parallel RAG store for the same AI chats the Brain handles, so it should be decided (adopt as the retrieval layer, or retire) rather than left as a third path. Mining value: the RRF hybrid query (HNSW plus BM25 fused with `search::rrf`, then a graph hop) is the search design the owner asked for on 2026-11-09 (`URGENT-TODO.md` line 13, item 5).
4. **The langchaingo agent is small and sound but narrow.** `modules/engine/agent/` (2,843 lines with tests): `executor.go` is `agents.NewOpenAIFunctionsAgent` plus `agents.NewExecutor` with a hand-written `Tool` type (`tools.go`). It has 12 tools: `clear_run`, `start_package`, `run_container`, `container_run_progress`, `package_progress`, `pending_reviews`, `request_cancel`, `sbv_parse_member`, `tool_run_result`, `list_queue`, `queue_status`, `run_queue_now`, plus Brain reads (`brain.go`: fact, provenance, timeline, connections, search) and Studio detection runs (`studio.go`). langchaingo is pinned at `v0.1.15` in `modules/engine/go.mod` line 45. The agent is explicitly forbidden to answer reviews, create containers or commit. Keep that.
5. **Two caveats on tools I would otherwise suggest.**
   - **Dify** is a modified Apache 2.0 licence: no multi-tenant hosting without written permission, and the frontend logo must stay ([LICENSE](https://github.com/langgenius/dify/blob/main/LICENSE), retrieved 2026-11-30). Single-owner self-host is allowed. It brings its own workflow engine, database and vector store (its default vector store settings are UNVERIFIED but must not be Weaviate). It is a second workflow engine beside Temporal; proposed only where marked below.
   - **LangGraph checkpointer for SurrealDB**: the official `@surrealdb/langgraph` (JS) checkpointer is documented against a hosted Agent Memory endpoint; I found no Python SurrealDB checkpointer ([SurrealDB LangChain docs](https://surrealdb.com/docs/agent-memory/integrations/frameworks/langchain.md), search result 2026-11-30; whether Agent Memory can be self-hosted is UNVERIFIED).

## 1. Ranked gaps (by how much each unblocks TASK-21 SMS and TASK-22 Brain AI chats)

| Rank | Gap | Unblocks | Best plug | Effort |
|---|---|---|---|---|
| 1 | Brain routing to domain packs (73% to `_general`) | T22 | Fix in the Brain's own router per Codex audit; optional LLM router chain | S-M |
| 2 | SMS device-record writer and `call` table | T21 | Existing SurrealDB DDL plus the SBV parser; no new tool needed | S-M |
| 3 | Typed extraction into our seven object types | T22 | Structured JSON-schema output (compare in section 3) | M |
| 4 | Review persistence and the hold | T22 | Keep Temporal; reuse `held_batch.py`; no LangGraph | S |
| 5 | Entity and alias resolution | T21+T22 | Splink on DuckDB | M |
| 6 | Studio as agent tools | both (operations) | langchaingo tool wrappers over existing OpenAPI via ContextForge MCP | S-M |
| 7 | Temporal and contradicting statements | T22 | SurrealDB native; Graphiti only as a pattern | M |
| 8 | Publication to Analysis | T22 | `pack-mapping.json` plus existing S5 code; no new tool | S |
| 9 | Search: file tree and filters | neither (UI, TASK-72) | Existing shadcn/TanStack tree plus Holdings filters | S-M |
| 10 | Cross-dataset context | neither yet | SurrealDB graph traversal plus the existing RRF design | L |
| 11 | Intake and parsing of other formats | neither | Docling or Unstructured only for formats with no parser | M |

## 2. Gap detail

Format per gap: what is missing; tools; fit; effort; what of our code goes.

### G1. Brain routing defect (T22)
- **Missing.** 73% of candidates (4,325 of 5,954) went to `_general`. Cause reproduced on 63 chunks: the NVIDIA embedder scores chunks 0.06-0.46 against pack descriptions, the pass mark is 0.30 (`HANDOFF-2026-11-30-brain-fork-override-audit.md` evidence section). Router code lives in the fork: `src/admin/chat-router-cache.service.ts`, `src/admin/chat-router-internals/local-prepass.ts`, `src/documents/indexer-dispatch.service.ts` (found by name only, not read).
- **Plug.** First preference is Codex's audit result (revert to upstream matching). Do not duplicate it. If the audit says an embedding match is the wrong method, the existing-tool options are: (a) an LLM classifier step with a closed list of pack names and `with_structured_output` / JSON schema ([LangChain structured output docs](https://docs.langchain.com/oss/python/langchain/structured-output), UNVERIFIED page, not fetched); (b) the open-source semantic-router library (Aurelio Labs): UNVERIFIED licence and activity, not searched. Both give one label per chunk, so (a) is the lower-count option because the model gateway (LiteLLM) already exists.
- **Fit.** Self-hosted: yes. One of each: the Brain stays the only router. Source links: unaffected. Review hold: unaffected. Tri-temporal: unaffected.
- **Effort.** S (threshold or descriptions) to M (classifier).
- **Deletes.** The fork's own descriptions/threshold residue, if the audit finds overrides.

### G2. SMS normalization: no device-record writer, no `call` table (T21)
- **Missing.** Handoff UNRESOLVED: "no writer for the P1 device record, and no `call` table." `grep` for a `DEFINE TABLE ... call` in Probata `.surql`/`.sql` returned nothing (read-only, targeted). The owner-approval items (P1 values, DDL) block code, not tooling.
- **Plug.** No external tool fits better than what we have. The format is SMS Backup & Restore XML parsed by SBV (the ruled single full parser: `sbv_parse_member` tool). `call` records come from the same XML (`<calls>` element, UNVERIFIED against the actual file). Surrealkit typegen (official SurrealDB tool, per memory note `surrealdb-official-resources.md`) could generate typed clients from the DDL once approved, so the writer is not hand-typed: UNVERIFIED fit.
- **Fit.** Matches all rules. Time: call timestamps feed tri-temporal fields.
- **Effort.** S-M after owner approval.
- **Deletes.** Nothing; this is new code that closes a gap.

### G3. Typed extraction (T22): see section 3 for the comparison

### G4. Review hold and saving review choices (T22)
- **Missing.** Nothing structural: `held_batch.py` already reads held rows and decisions, and Temporal Updates carry Matt's decisions. The open items are the Brain admin key and S5 publish wiring.
- **Plug candidates and verdict.**
  - LangGraph `interrupt()` and checkpointer: pauses a graph, needs a checkpointer and `thread_id`, resumes with `Command(resume=...)` ([LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), fetched 2026-11-30; page undated). It solves a problem Temporal Signals/Updates already solve. Community port `langgraphgo` exists for Go (third party, UNVERIFIED maturity) and `langgraph-temporal` runs interrupts on Temporal (third party). **Not recommended: second pause engine, second state store.**
  - Dify human input: Dify is a workflow engine; no reason to hold reviews there.
- **Go option.** Temporal Go signals (already used).
- **Fit.** Review hold: yes today. Source-word link: `held_batch.py` `_source()` joins the layout span.
- **Effort.** S.
- **Deletes.** Nothing.

### G5. Publication to Analysis (T22)
- **Missing.** S5 uses native commit and `pack-mapping.json` (47 predicates). Blocked on the admin key and the worker-image test that still expects the literal `salem-data`.
- **Plug.** None needed. Not a tooling gap.
- **Effort.** S. **Deletes.** Nothing.

### G6. Entity and alias resolution (T21+T22)
- **Missing.** Handoff: "loading aliases into `registry.entity_alias`" is awaiting approval; the owner ruled "Unknown numbers stay numbers" and one reference table of his and her numbers. No matcher exists for names and handles across datasets (UNVERIFIED by sweep; I did not search the codebase for fuzzy matching).
- **Plug.** **Splink** (probabilistic record linkage, Fellegi-Sunter, runs on DuckDB; latest listed 5.0.0, release date not confirmed) ([PyPI splink](https://pypi.org/project/splink/), search result 2026-11-30; licence UNVERIFIED, believed MIT). DuckDB is already ACTIVE in `DEAD-PIVOTED.md`.
- **Fit.** Self-hosted yes, one of each yes (DuckDB, no new store). Needs careful use: it proposes matches with scores, so every merge must wait for owner review (no auto-merge). Links back to source: keep the matched `registry.entity_alias` row ids.
- **Effort.** M (Python child step; Go engine already runs Python steps as child processes by owner ruling "Go wraps Python").
- **Deletes.** Any hand-written name matching if it exists (not found; UNVERIFIED).

### G7. Temporal records, changed and contradicting statements
- **Missing.** Handoff and AGENTS.md name "behaviour records ... with contradictions and changed stories" as a goal. The Brain has `src/beliefs/` and `src/diff/` (names only; not read), so upstream may already carry belief supersession: check this before adding anything.
- **Plug.** SurrealDB tri-temporal records (stays). Pattern to borrow: Graphiti's bi-temporal edges (valid_at / invalid_at) from Zep. Graphiti itself needs a graph database backend (Neo4j is dead; FalkorDB/Kuzu UNVERIFIED). **Do not install Graphiti**; copy the field pattern only. Cognee already rejected (`research-brain-graph-swap-20261130.md`).
- **Fit.** Pattern fits tri-temporal; code does not.
- **Effort.** M (a contradiction detector over typed assertions: an LLM comparison chain over assertions about the same subject; one langchaingo `chains.LLMChain` plus structured output).
- **Deletes.** Nothing.

### G8. Search: file tree and filters
- **Missing.** Owner rejected the Search screen: "remove the good/bad toggle and add a file tree and real filters" (orchestrator handoff, BLOCKED item 9; UI redesign TASK-72). Search module on the Unity index exists; Analysis and Evidence scopes answer 501 (`modules/Consignatio/docs/URGENT-TODO.md` line 13); hybrid full-text plus semantic over packages and chunks "is not built" (same line).
- **Plug.** UI: an existing headless tree component in the TanStack stack the Workbench already uses ([TanStack Table docs](https://tanstack.com/table), not fetched; pick a tree/virtualized component in the design pass, UNVERIFIED). Back end: the RRF design in `chat-rag-surreal/docs/DESIGN.md` (HNSW plus BM25 via `search::rrf`) on the existing BM25 indexes (`chunk`, `turn`, `created_work`).
- **Effort.** S-M (UI); S (RRF query).
- **Deletes.** Good/bad toggle; the 501 stubs once wired.

### G9. Cross-dataset context
- **Missing.** No cross-dataset layer; research brief picks Foundry and basic-memory only as options (`research-brain-graph-swap-20261130.md`; rejected for Brain). No evidence of a built feature.
- **Plug.** SurrealDB graph traversal over entity edges and `RELATE` (stays); `chat-rag-surreal` hop pattern (shared entities, adjacent turns). Depends on G6 (entity resolution) first.
- **Effort.** L. Not on the T21/T22 critical path.

### G10. Other format intake and parsing
- **Missing.** Container Studio detects formats but several formats have no message-level parser: `chat-rag-surreal` `loaders.py` says Gemini, Perplexity, markdown transcripts and Custom GPT "raise `unsupported chat format`".
- **Plug.** Only for formats with no parser: Docling or Unstructured for documents (both UNVERIFIED here; not searched). Chat exports are JSON; parse with the existing `server/tools/parsers/ai_chat/` atomic tools, not a document library.
- **Effort.** M per format. **Deletes.** Nothing.

## 3. Typed extraction: Dify vs LangGraph vs LangChain `with_structured_output`

Target: seven objects (assertion, event candidate, observation, recollection, thought, question, evidence lead), each with a source-span link and time fields. The Brain already extracts to its own predicate model and our `pack-mapping.json` maps 47 predicates onto Analysis records, so the gap is a closed typed schema plus verified spans, not an extractor from scratch.

| | Emits our objects directly? | Source span and time fields | Self-host fit | Moving parts |
|---|---|---|---|---|
| **Dify LLM node structured output** | Yes via JSON Schema (visual editor, raw schema, AI generation). If the model lacks native structured output ("Model not supported"), Dify only puts the schema in the prompt and the node fails on a mismatch ([Dify LLM node docs](https://docs.dify.ai/en/use-dify/nodes/llm), fetched 2026-11-30). | Any schema field works, including a `quote` string and ISO times. Offsets cannot be trusted from a model. | Self-hostable. Modified Apache with a multi-tenant ban and a logo clause (single-owner is fine). | Most. Adds a second workflow engine, its own database and web UI, and a way for Temporal to call it. |
| **LangGraph structured-output nodes** | Same as LangChain: a node calls the model with a schema. LangGraph adds `response_schema` in agents (page cites `langgraph>=1.2.12`, [interrupts page](https://docs.langchain.com/oss/python/langgraph/interrupts)); other details UNVERIFIED. | Same as LangChain. | OSS, self-host. Python and JS only; Go port is third party. | Adds a graph runtime and state store you do not need for single-step extraction. |
| **LangChain `with_structured_output`** | Yes: pass a Pydantic/zod/JSON-Schema type; uses the provider's native JSON mode or tool calling ([structured output docs](https://docs.langchain.com/oss/python/langchain/structured-output), UNVERIFIED not fetched). JS version `withStructuredOutput` exists for the TS Brain (UNVERIFIED). | Same. | OSS; Python or JS. | Fewest of the three if run inside the existing Brain (TS) or the existing Python child step. |

Ranking (fewest moving parts first):
1. **Keep extraction where it already runs** (the Brain, TypeScript) and add one closed JSON Schema for the seven objects with a required `source_quote` and time fields. Use LangChain.js `withStructuredOutput` there if the Brain's extractor needs help (UNVERIFIED that the Brain has no schema step: not read). In Go, langchaingo `llms.WithJSONMode` exists (UNVERIFIED, not found in search); the repo already has `engine/extraction/model` with ENTITY_MODEL settings.
2. LangGraph: no, unless a multi-step loop appears.
3. Dify: no for extraction. It adds the second workflow engine for one call.

**Rule that holds for all three.** The model returns a quote; our deterministic code resolves the quote to a character span in the stored source text and rejects any object whose quote does not match. That is what keeps the link to the owner's words regardless of tool. Time fields: take message timestamps from the record; the model may only propose "event time" text, stored as a claimed time, not as the recorded time (tri-temporal rule).

## 4. Container Studio: holes and langchaingo exposure (TASK-296)

Studio keeps its job: sort, prepare, detectors, packages, containers. Hard rules unchanged: detectors only detect; packages stay whole; files are never renamed (`ContainerStudio/README.md` top block).

### 4.1 Holes (path evidence)
| # | Hole | Evidence | Plug |
|---|---|---|---|
| S1 | Engine reads Studio membership straight from Studio's database (STUB) | `Intake/backend/src/casebible_index/investigation/studio_membership.py`, `CS_DB_*` env in `deploy/superindex.compose.yml`; `URGENT-TODO.md` line 184 | Use the `container-studio.listing/v1` API; langchaingo tool or plain Go client |
| S2 | Processing stamp written straight to SurrealDB (MVP shortcut) | `server/ai_chat_pilot/stamp_processed.py`; `URGENT-TODO.md` line 132 | A Studio write route behind the Go `StampProcessed` activity |
| S3 | Agent write auth undecided | `URGENT-TODO.md` lines 124-125 (a service-account decision exists; registering in ContextForge and the Brain remains) | Register Studio's OpenAPI in ContextForge (already planned, 13:38 item) |
| S4 | Studio's catalog reader still on dead Superindex | `URGENT-TODO.md` line 76: replace with a Unity `casevault.index.files` reader; remove `CS_SUPERINDEX_*` and `/api/superindex` | No external tool; planned code change |
| S5 | Unproven at scale | README banner: "Source validation candidate"; `URGENT-TODO.md` line 175: largest accepted runs are 11 ChatGPT records | Real SMS load test on the devbox |
| S6 | "Who is Matt" owner-subject setting depends on dead identity providers | `URGENT-TODO.md` lines 38-39 (`CS_OWNER_SUBJECTS`, Keycloak and Authentik paths) | Logto subject; TASK-298 |
| S7 | Studio's ID scheme is duplicated by the agent | `agent/studio.go` mirrors `detection.py` workflow ID rules (`smsProposeWorkflowID`) | One definition: call the Studio route and read the ID it returns |

### 4.2 Operations as langchaingo tools
Studio's API is a FastAPI app (`propria_containerkit/api.py` 42 route decorators, `membership_api.py` 38, `documents_api.py` 9). The agent already wraps the detection runs as workflows (`studio.go`). Candidate read-only/detect-only tool set, mirroring the existing `Tool` type:

| Tool | Route (from README) | Class |
|---|---|---|
| `studio_scan` | `POST /api/scans` | Detect only (saves candidates) |
| `studio_list_candidates` | `GET /api/packages`, `/api/findings` | Read |
| `studio_list_containers` | `GET /api/listing/containers` | Read |
| `studio_container_view` | `GET /api/containers/{id}`, `/view`, `/volume` | Read |
| `studio_enumerate_directory` | `POST /api/membership/enumerations` | Read (lists entries) |
| `studio_sms_propose`, `studio_rescan` | already workflows in `studio.go` | Detect only |

Not exposed to the agent (owner decisions, and the agent system prompt already forbids them): create container, create package / change membership, approve, adopt, any delete or rename.

- **How.** Two ways. (a) Register Studio's OpenAPI in ContextForge as MCP (already on the to-do) and have the agent call it as an MCP client; community langchaingo MCP adapters exist but I did not verify one (UNVERIFIED). (b) Hand-write each tool in the existing `Tool` struct. (b) is safe, ~30-40 lines per tool, and keeps the allowlist in code. Recommend (b) for the read set and (a) later for the rest.
- **Effort.** S for the read set; M with auth (S3).
- **HTTP glue removed.** The mirrored workflow-ID logic in `studio.go` (S7); `studio_membership.py` and its `CS_DB_*` env/mount (S1); the `stamp_processed.py` direct write (S2). Roughly one 150-line Go file and one Python module; exact counts after a read.

## 5. Dify: where it fits, and the cost

- **Clear fits (none are on the T21/T22 critical path):** a no-code place for the owner to try prompts and see structured-output results before the schema is frozen; knowledge-base style RAG experiments.
- **Cost.** A second workflow engine (graphs, state, queue) beside Temporal; its own Postgres, Redis, vector store and web UI; modified-Apache licence limits; every call from Temporal needs another API hop. It also breaks "one of each thing" for orchestration.
- **Verdict.** Do not adopt for T21/T22. Reconsider only as a prompt-testing sandbox, off the production path.

## 6. What I did not verify
- Nothing was run, built or tested.
- Brain `src/beliefs`, `src/diff`, `src/admin/chat-router*` files were found by name only.
- langchaingo feature names (`WithJSONMode`, MCP adapters, SurrealDB vector store): the langchaingo GitHub page did not list them; search found no SurrealDB store in Go. Treat as absent until confirmed.
- Splink licence and 5.0.0 date; Docling/Unstructured; semantic-router; Graphiti backends; Dify default vector store.
- Whether `chat-rag-surreal` is deployed on Coolify.

## 7. Items I added that the owner did not say (disqualify any)
- Ranking order in section 1.
- "Do not add LangGraph for the hold" and "do not adopt Dify" verdicts.
- Tool allowlist in 4.2 (read/detect only; create/approve/delete excluded).
- Recommendation (b) hand-written Go tools first.
- Splink as the entity-resolution tool, with owner review before any merge.
- Pattern-only use of Graphiti.

## Owner rulings, 2026-11-30 03:58–03:59 EST

- Dify, LangGraph and LangChain are 'the 3 heavy industry hitters'; use them, don't dismiss them.
- Licences are not a criterion: 'Personal single person project. I don't give a fuck about a license.' Drop licence-based objections (Dify modified Apache, basic-memory AGPL, Splink).
