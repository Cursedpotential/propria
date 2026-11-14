# Pipeline and phase ownership

Status: integration proposal grounded in existing code and current owner direction. The pipeline remains unresolved. This document preserves the owner's required ordering and names the remaining connections; it is not a claim that the full flow runs.

## Preserve existing infrastructure; connect the responsibilities

```mermaid
flowchart TD
  A[Created container and adopted packages] --> B[Existing DuckDB B2 and Unity connector: load and extract text]
  B --> B2[Existing format-specific parsers and verified loaded generation]
  B2 --> C[Exact conversations, turns and tangible work revisions]
  C --> D[Split and chunk with source-coordinate maps]
  D --> E[Ingest linked context records and search representations]
  E --> F[Bounded routing and source-grounded extraction]
  F --> G[Validate typed records and exact source spans]
  G --> H[Platform intermediate records and captured input manifests]
  G --> I[Brain compatible candidate ingress and pack vocabulary]
  I --> H
  H --> J[Context documents, claim accounts and stated chronology views]
  H --> K[Owner-directed analysis: reconcile, assess, compare]
  K --> L[Separate owner-directed evidence promotion and legal use]
  M[ColBERT or existing retrieval/reranking] --> K
  E --> M
```

The existing Go/Temporal engine retains durable execution, retries, cancellation and Activity history. DuckDB remains ahead of the agent as the B2/Unity connector and text extraction boundary. Existing format-specific parsers recover additional structures after text extraction. A LangChain/LangGraph agent layer plans/selects bounded tool operations while the same existing workers execute the operations. Use LangGraph, already pinned in the repository, for the bounded decision graph inside Activities; Temporal remains the durable workflow. This is an additive adaptation of the mostly built pipeline, not a rebuild. LangChain document loaders can adapt unsupported formats; current native decoders preserve message IDs and JSON pointers and remain reusable.

Canonical intermediate publication consumes the exact existing source/version/parser generation after its existing publication check. Source preview alone never creates that generation or reports processing complete. The ContextStore source/generation/record interfaces are the seam; parser-specific role and native-clock fields must be mapped explicitly because DuckDB's generic ContextRecord does not always populate its top-level role/time fields.

The owner selected neural chunking in the current Context-card planning conversation, as recorded in `docs/planning/context-card-20261113/PLAN.md` (12:15–12:34). Reconcile that task-specific selection with the actual installed Chonkie implementation and source-alignment tests. Neither an older generic default nor the Brain's internal chunker should silently replace the selected preprocessing step.

## Assign each model a job

| Component | Job | Input/output | Phase and timing |
|---|---|---|---|
| ELT/native loaders | Recover actual bytes/text, complete conversation structure, exact created works and attachments | Existing source versions → normalized records + work occurrences | Context, before Brain |
| Small decision models | Multi-label routing, prioritization and inexpensive pre-labels | Source-grounded segments + task recipe → typed decisions and uncertainty | Context; preserve unflagged material and coverage for missed-content auditing |
| spaCy/NER or GLiNER | Candidate names/places/organizations and linguistic features | Exact source text → spans and candidate identities | Context; identity resolution remains separate |
| LangExtract | Extract stated claims/events/recollections and recorded deliberation into typed candidates | Versioned examples/schema + prepared source text → source-aligned candidate records | Context for source extraction; separate recipe/authorization for new analysis |
| Brain domain packs | Shared versioned vocabulary, definitions, guidance and examples; graph/memory adaptation | Compatible source-grounded candidates or selected prepared text, once per extraction task | Context memory/graph, with separately scoped later analysis recipes |
| Brain candidate adapter | Stage compatible external entities/facts/relations through existing source-document/run contract | Typed preworker result → native external candidate batch + exact platform refs | Context, after span/type validation; preserve native run outcomes |
| ColBERT-style model | Find/rank potentially relevant supporting or contrary passages | Existing indexed representations + query → ranked source references | Retrieval beside the pipeline, used during context retrieval and later analysis |
| Larger reasoning model | Compare accounts, reconcile identity, test hypotheses, evaluate strategy | Whole relevant episodes + exact snapshot + contrary material | Owner-directed analysis; no automatic evidence promotion |
| Living views | Present stored records and lineage | Bounded scoped queries → the eight outputs | Populate incrementally; no model needed merely to render stored chronology |

These are operation roles, not instructions to install every named model. The existing model tests decide each job's candidate and thresholds. Use server resources and LiteLLM; no desktop model downloads or new infrastructure.

## Brain code versus pack data

Change pack data for predicate vocabulary, descriptive definitions, extraction guidance, few-shot examples and task-specific evaluation fixtures. Change Brain code when the existing schema, exact-span/provenance behavior, source/record-reference adapter, immutable revision semantics or temporal coverage cannot represent the contract. Keep typed intermediate payload validation in the platform-owned contract layer and mirror the relevant wire constraints into Brain using its existing schema conventions.

The native external candidate door avoids a second document-extraction pass. It can still invoke embeddings or entity resolution. Its normalized value grounding and 2,000-character object cap cannot substitute for exact source-span validation or retain a whole document/draft. Full work content and full intermediate records stay in the container-linked platform store/B2 view, with Brain references. Structured JSON that is not a literal source value must not be falsely presented as verbatim text to bypass that validator.

## Existing integration gaps to close first

1. Whole adopted ZIP → all decoded conversations/turns: use explicit selectors over one package; do not split package membership into conversations.
2. Current PackageProcessWorkflow → existing tangible-work atomic stage, preprocessing, ingest and Brain handoff.
3. Exact text/coordinate maps across neural chunk boundaries, roles and multiline/Unicode content.
4. Typed LangExtract adapters beyond the existing entity/event page; task recipes and evaluation records reused without new hardcoded model choices.
5. Stable container/package/source/generation pins on ELT works and Brain structured output, with independent readback.
6. Reified intermediate records, immutable revisions and captured input manifests; safe publication and retry.
7. Existing Context card previews plus downstream documents, stated chronology, claim accounts and recovered strategy views.

## Build now and later

Build the shared contracts, source/span validation, recipe/evaluation interfaces, ELT tangible-work bridge, context extraction adapter, compatible Brain ingress and read views now. These give useful document, timeline, claim and strategy material without waiting for formal evidence functionality.

Keep current model evaluation progress and examples. Do not rerun paid evaluations without the existing spending authority, install unchosen classifiers, or declare their thresholds accepted. Later analysis recipes consume the same records after the appropriate owner action. Formal evidence promotion and legal release remain separate; AI conversations and derivatives remain context.
