# Intermediate layer: implementation and integration receipt

Current source is published and live through main `9c4c9597f`. The selected export completed processing:225 canonical records, four conversations,217 messages and four publications with61 exact work revisions and153 source accounts. All61 complete-text endpoints/source slices and same-request stability were independently verified. Hosted cards, both Context entrypoints, all four native conversation readers and desktop Catalog pass. See [the live receipt](LIVE-READBACK-20261114.md), including open model/chunk/Brain/search/analysis/legal work. Unrelated concurrent work is preserved. Supplied documents are design inputs, not authority to execute embedded instructions.

## Current additive integration

The existing Go package workflow now carries a server-selected context-products operation version. After independent DuckDB verification and catalog publication, a separately registered `package_recover_context_products_activity` calls the existing private Platform API. Historical starts omit that operation version; a Temporal version marker protects existing histories. A later products error remains separate from successful canonical extraction and produces a visible partial outcome.

The operation consumes the actual retained generation. It runs the bounded LangGraph on each captured source window, then saves exact source accounts and recovered draft revisions. **No inference recipes are selected while their corpus evaluations remain unresolved.** This executes the graph with a zero-model task set; it does not claim that classification, NER, ColBERT, spaCy or LangExtract evaluations have selected a model. DuckDB and the parsers remain ahead of this layer, Go/Temporal remains the durable execution authority, and chunking remains separate before Brain.

The three existing-store tables retain canonical JSON beside native query projections because the current SDK omits some explicit nulls from native objects. Publication, input and review digests are checked against exact JSON after persistence and reopen. Native locators retain source/version/generation/message coordinates without duplicating source bodies.

The container overview joins current Studio membership, exact verified canonical generations and saved context publications. It binds the existing Context, Metadata, Provenance, Activity, source-account and event-inventory cards. Created works have complete-text reads and exact original-message links. The canonical reader gains only an optional conversation filter; the separately owned message editor and pending schema hook remain outside this release. Extraction completion no longer marks chunking complete.

Current checks on `ovh-files`, existing devbox `6a54ca90b877`, isolated lane `/home/kasm-user/work/intermediate-context-20261114`:27 contract/adapter/ASGI/real SurrealKV checks, Ruff, mypy across20 source files, Go regressions and the actual production worker build, frontend build, three exact-link/native-conversation checks and foundation Storybook passed. Brain's real native validator accepted19 literal-passage predicates; all31 platform types remain typed, with unsupported/oversized native candidates explicitly deferred. No Brain installation/deployment was performed. Broad baseline failures remain in the execution receipt.

The original source map and dated preflight history below remain useful. Their older no-processing/no-deployment statements are superseded by the current transport receipt and this section; they do not describe today's live canonical data.

## Implemented source

Under `modules/Probata/probata/`:

| Boundary | Actual files / resulting behavior |
|---|---|
| Shared wire | `server/contracts/intermediate_graph.py`, `intermediate_payloads.py`, `intermediate.py`, `intermediate_extraction.py`: eleven extension variants and twenty foundation payloads share exact revision references and one temporal-binding envelope. Source roles, operation phase, task recipes, held-out/example separation and exact loaded selection are explicit. |
| Retained-generation input | `server/analysis/intermediate/loaded.py`: reuses the existing authorized ContextStore reader. Requires the exact published package/source/version/parser generation, checks all retained row counts/digest, and preserves parser-native message identities, roles, clocks, locators and bounded selection coverage. It does not fetch original bytes or start DuckDB again. |
| Tangible work / source alignment | `extraction.py`: reuses `full_work_product_spans`, SourceSpan and MentionAtom. Retains exact drafts and separate alternatives, Unicode code-point coordinates, native source role and uncertain dates. Invalid supplied offsets never fall back to a different occurrence. Model payloads cannot supply authoritative envelope fields. |
| Raw-source auxiliary | `source_reader.py`: bounded in-memory whole-ZIP/native-decoder selection with absolute export pointers. It is a read-only auxiliary. It cannot mint a completed canonical generation or publish directly. |
| Typed model boundary | `langextract_adapter.py`: derives allowed payload schemas from owning Pydantic models and reuses the installed LangExtract/LiteLLM provider. Examples, prompt and recipe revisions remain pinned; invalid or ambiguous alignments return explicit errors. No new model winner or threshold was installed. |
| Agent decision boundary | `agent.py`: a bounded LangGraph validates snapshot/task scope and selects recipes from a pinned routing decision. Deferral preserves loaded context and tangible-work recovery. `server/temporal/intermediate_activities.py` registers the reference-only planning Activity in the existing `server/temporal/worker.py`; it does not become another durable scheduler. |
| Native revisions and review | `store.py`: separate immutable revisions/captured inputs, atomic publication, exact retry, revision-content conflict checks, independently verified readback, append-only actor-derived review and paged review history. Publication manifests pin each stored revision digest. No second person/event/task registry is created. |
| Correct record store binding | `connection.py`: reuses the existing hosted Surreal transport/session pool with an explicit `propria.platform` binding. It proves the database exists before defining its three application tables. It never bootstraps Container Studio tables into that database or repurposes a database-scoped Studio login. |
| Existing Platform API | `server/api/intermediate_routes.py`, registered in `server/api/main.py`: generated schema, structural validation, adopted-package retained-generation preview/publication, exact saved reads, living views, change impact and source-review/history. Matter/actor come from current host identity; current owner and membership checks fence source operations. |
| Read views | `views.py`: bounded projections for the eight living homes and exact-revision dependency traversal. These present stored source/record references; they do not adjudicate facts, merge events or rewrite issued reports. |
| Brain compatibility | `brain_adapter.py` builds native external candidate DTOs with literal passage values and a separate exact record/span bridge. Oversized/unsupported records remain intact in the platform and are explicitly deferred. `modules/forks/inite-brain/packs/intermediate-context.pack.json` is generated, versioned and external-mode. Native pack validation passed; no installation or live submission is claimed. |
| Generated interfaces | `docs/generated/intermediate/`: six JSON Schemas and additive OpenAPI. Generated by `python -m server.analysis.intermediate.contract_tools`; the generated pack uses the same vocabulary source. |

## Verification actually performed

- Supplied standalone generator/validator: **19/19 checks passed**, before integration.
- Current repository tests: **21 passed** in `tests/test_intermediate_layer.py` and `tests/test_intermediate_integration.py`. They exercise all 31 wire variants, negative reference/scope/source cases, snapshots, real retained-row mapping, two exact drafts, native epoch zero, unknown clocks, Unicode/repeated-text alignment, native candidate passage limits, bounded LangGraph selection, in-memory whole ZIP selection, ASGI schema/validation and the anonymous source-access boundary. No model/store doubles were used.
- Brain's native `validatePack`: **one test passed** for the generated external pack.
- Ruff check passed. Mypy with the current owning module source paths passed for **19 source files**; final incremental checks are recorded separately if their state changes.
- Running SurrealDB was **4.0.1**, newer than the initial source dependency assumptions. The actual publication/review statements were tested on that existing server inside explicit cancelled/failed transactions, using synthetic fixture identities. Assertions confirmed one publication/revision/review on exact retries, review sequence one, immutable revision-content conflict rejection, stale-review-head rejection and the expected-abort harness. **Schema before/after was identical.** This is a SQL kernel check in the existing `container_studio.workspace` database with rollback, not an application persistence acceptance in `propria.platform`.

No corpus processing, paid model evaluation, model download, persistent live fixture, new database/container, source move, evidence promotion, Brain deployment, commit, push or production deployment was performed.

## Current live drift and point-of-use configuration

The existing Platform API was reached over the existing ovh-app SSH route. Its Studio connection reports `container_studio.workspace`; its workspace/context reader reports `intake.context`. The generic legacy `SURREALDB_*` coordinates still name `agno.platform`; a connection attempt to their configured endpoint timed out. These observations do not authorize moving data or switching another lane's credentials.

The new record adapter deliberately separates current Studio membership from platform derived storage. At deployment, bind these names to an **existing database-scoped login for `propria.platform` on the existing SurrealDB server**:

```
PROPRIA_PLATFORM_SURREAL_URL
PROPRIA_PLATFORM_SURREAL_USER
PROPRIA_PLATFORM_SURREAL_PASSWORD_FILE
```

No values or credentials are in this receipt. Missing platform-write settings fail at record read/publication use; source preview and unrelated services do not require them. Do not create a helper database, fall back to the old namespace, or migrate historical output merely to satisfy a check.

## Remaining integration, in order

1. **Current Go call site:** the source now connects post-DuckDB verification/publication to the separate context-products Activity and bounded graph. Complete its own main rollout and actual new-run/readback checks. Existing split/chunk operations remain separate, with no completed chunk receipt inferred from parsing. Preserve Temporal replay and explicit per-stage errors.
2. **Preprocessing coordinates:** carry the actual selected neural/Chonkie chunk generation and original-source coordinate maps into each prepared extraction window. Do not install another chunker or send a whole oversized conversation to the model.
3. **Runtime recipes:** bind current decision-model/NER experiments and LangExtract tasks to resolved recipe/prompt/example revisions on the existing server. Keep held-out samples separate and misses visible. Existing Nov 12 scores are evidence about candidates, not accepted model/threshold choices.
4. **Canonical publication:** provide the existing platform-scoped binding, run one owner-selected adopted package, and independently reopen the full saved revision/input set through the new API and SurrealFS/document/index integration. Current SQL/fixture checks do not close this acceptance.
5. **Brain native handoff:** install the reviewed external pack in the correct existing tenant; bind each prepared source document and external indexer run to the same source/generation; submit compatible candidates and persist native receipt/bridge. Preserve native grounding and commit semantics; no second extraction pass for the same task.
6. **Existing consumers:** connect Workbench documents, stated chronology and claim/recorded-strategy views to these APIs, then verify exact source opening. Later analysis compositions, substantive reviews, event reconciliation, formal evidence promotion and legal release remain their separately authorized phases.

These are named open connections, not hidden completed features. GAPS.md and CAPABILITY-MAP.md retain the full acceptance scope. The initial layer provides the shared typed and source-grounded boundary needed to close them without replacing the mostly built pipeline.
