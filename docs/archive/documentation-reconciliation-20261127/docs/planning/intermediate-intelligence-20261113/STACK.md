# Stack decision: intermediate intelligence

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; Chunking row corrected 2026-11-16 (S6)._ Decision record: [REEVALUATION-20261115.md](REEVALUATION-20261115.md).

## Application type

A layer inside the existing Propria platform: a durable processing pipeline (service) plus the Workbench review cards (web UI). It is not a new app, and it adds no new infrastructure **[owner 2026-10-28: no new containers or helper databases]**.

## Chosen stack

| Layer | Choice | Version (checked 2026-11-15) | Why |
|---|---|---|---|
| Orchestration | One Go engine, SBV-derived, Temporal-wrapped, as **one workflow built first in E1** **[owner 2026-11-15 14:42 "It's all supposed to be the same thing"; 15:40 "Yes, E1 first"]** | Temporal Go SDK `v1.48.0` (`modules/engine/go.mod:17`); Go 1.26.6 | Every step is a retryable Activity. It pauses for Matt (signal/update waits) at three pauses (P1 file metadata, P2 chunks, P3 held Brain candidates; for the MVP each decision is an authenticated Platform API call only Matt may send) |
| Language and memory | Go, Rust or another memory-safe language first. Python only where it streams with a checked memory bound **[owner 2026-11-15 15:44; 2026-11-14 00:11]** | — | Multi-gigabyte packages; shared devbox memory |
| Formats and schemas | One registry, kept as data, shared by detectors, templates, parsers and extractors **[owner 2026-11-15 15:44]** | to build in E1 | Swappable, editable formats and schemas; no divergent names |
| Tiers | Tier 0 rules and libraries; Tier 1 small ML models; Tier 2 fast LLM; Tier 3 heavy reasoning **[owner 2026-11-15 15:45, confirmed]** | — | Cheap steps run on everything; expensive ones only where needed |
| Parsers | The SBV fork as a Go library (`go.mod`: `replace github.com/lowcarbdev/sbv => ../forks/sbv`) plus the DuckDB ELT templates | SBV Go 1.25.7 module; DuckDB 2.0 server | Already owns the native formats with message IDs and pointers |
| Front door and loaders | **langchaingo** inside the engine **[owner 2026-11-15 14:39]** | not yet a dependency. Loaders, per the Context7 parity matrix only and unverified: CSV, HTML, Markdown, Notion, PDF and text. Added in E1 | One agent endpoint that starts workflows and calls the Brain; loaders for formats the decoders lack |
| Extraction and knowledge store | **INITE Brain** (fork), tenant `context`, namespace `brain` **[owner 2026-11-09, 2026-11-11, 2026-11-15 14:17]** | package `2.5.1`, upstream `inite-ai/inite-brain-service` rev `5ee96b1` | Holds documents, chunks, candidates, grounding, conflicts, supersession, temporal reads; packs carry the vocabulary |
| External extractors | LangExtract and GLiNER as Brain **external-mode indexers**, run as Temporal Activities on the Python worker | `langextract==1.7.0`, `pyproject.toml`; GLiNER not pinned (to choose in B8) | LangExtract gives source-aligned spans; the Brain's own extractor runs beside it for comparison **[owner 14:17]** |
| Chunking | Chonkie, neural, task-specific **[owner 2026-11-13 12:15 "stick with neural"]**, as a **step of the same E1 workflow** (a Python Activity on the Python worker, streaming, memory-bounded) **[owner 2026-11-15 15:39]** | `chonkie[semantic,code,table]==1.7.0` in `requirements.txt`; the neural stack (torch 2.14.1+cpu, transformers 4.57.6, model `mirth/chonky_distilbert_base_uncased_1`) in `deploy/docker/temporal-worker/requirements-chunking.txt` | Pinned; served by `package_chunk_plan_activity` (S6, 2026-11-16); chunks of 16,000 characters or fewer for the Brain. Matt previews the chunks **[owner 2026-11-14 11:22]** |
| Full records | Namespace `propria`, database `platform`, immutable revisions (created works, the full records in `RELATIONSHIPS.md`), each with a JSONL copy in the case vault **[owner 2026-11-14 16:23–16:25]** | SurrealDB `4.0.1` live at `100.91.190.107:8479` (A2 review) | Holds what the Brain's 2,000-character string facts cannot |
| Models | LiteLLM proxy, route per task **[owner rule: model calls go through LiteLLM]** | `http://100.72.169.40:4110/v1`; Brain route `brain-extract` | Model per task by measured misses, never by aggregate agreement |
| API | The one Platform API (FastAPI) **[owner rule]** | repo pins | Generated OpenAPI is the contract for the cards |
| UI | The Workbench nine-card workspace **[owner 2026-10-30]** | React + Vite + TanStack (existing) | Compact cards are read-only; editing happens in the expanded views |

## Rejected alternatives

| Alternative | Why rejected |
|---|---|
| Python intermediate store as the canonical home, with the Brain fed copies (option C, the earlier plan) | Inverts the owner rulings (Brain is the extraction engine); made a second vocabulary; nothing reached the Brain (REEVALUATION F1–F3) |
| Brain's own extractor only (option A) | No character offsets until Brain change 1; ai_chat eval 3 of 6; the 2026-11-11 22:22 ruling says the Brain does not re-extract raw text (it still runs beside LangExtract for comparison) |
| Editing the Brain's extractor runner to call a LangExtract sidecar (option D) | More Brain code for the same result as the external-indexer door |
| Python LangGraph planner as the front door | Matt named langchaingo (2026-11-14 11:25, 2026-11-15 14:39). Whether `agent.py` stays is undecided (GAPS Q13); the live Go products Activity still calls it |
| Neo4j, Weaviate, a separate timeline store | Retired or dead **[owner 2026-10-30/31]** |

## Integration mechanisms

- **Workbench → Platform API:** REST, with generated OpenAPI. See `SPLIT.md`.
- **Platform API and engine → Brain:** Brain REST (`/v1/ingest/document`, `/v1/documents/:id/candidates`, review, commit and read routes) plus Brain MCP for agents.
- **Engine ↔ Python worker:** Temporal Activities, passing references only, never payloads (Probata `AGENTS.md` atomicity rule).
- **Matt's approvals:** Temporal signals or updates that resume a paused workflow (phases B5, B7 and B10).

## Time-sensitive flags

- SurrealDB 4.0.1 replaced 3.3.4 on 2026-11-13. `propria/RUNTIME.md` still names port 8473 and version 3.3.4 (drift; fixed in B0).
- The Brain fork tracks an upstream rev, and pack format changes upstream can break the custom packs.
- langchaingo's loader coverage is narrow and unverified; recheck it before E1.
- Qdrant alongside SurrealDB is a possibility Matt raised **[2026-11-15 01:15, OpenCode e226]**; it is not decided (GAPS Q24).
- NIM retires models without notice. Re-probe every route before B8.
- The re-embedding (Colab, model not chosen) is pending and changes vector identity.

## Research limitations

- No general web search was run in this rebuild.
- Versions are repository pins or live reads from review A2.
- The langchaingo loader list is from the Context7 parity matrix only (`github.com/tmc/langchaingo/docs/parity_matrix.md`), unverified.
- GLiNER, SetFit and the router model are unchosen; phase B8 measures them.
