# Propria — major application donors

**Current working reconciliation, 2026-11-28.** This is the short application-donor register, not a library catalog or a list of new services to install. Read the [shared specifications](specifications/00_START_HERE.md) and [full adoption contract](specifications/donors/adoption-contract.md) and [capability/source reconciliation](specifications/donors/capability-reconciliation.md). Owner-selected functionality governs; previous agents' proposed exclusions and integration boundaries are not automatically owner decisions.

## Why these donors matter

Propria must reconstruct a fragmented physical corpus, cross-platform communication history, and years of accumulated contextual knowledge, then make the resulting intelligence usable for investigation and legal work. The major donors provide mature capabilities that would otherwise have to be rebuilt from scratch. Preserve their actual useful internals, not a reduced visual imitation.

## Major application donors

The owner-confirmed core application donors (nine, with repeated Extend deduplicated) are:

| Application | Purpose in Propria | Integration direction |
|---|---|---|
| SBV | Native message and call parsing, selection, conversation reconstruction, media, search, analysis and export | Engine architecture largely settled; retain the actual existing fork. Remaining donor scope is integration of the complete relevant SBV UI/reader and its connections to the existing engine, native selection and Analysis readback. Fix demonstrated defects, not a new engine redesign. |
| RAGFlow | Basis for the Propria application, including extraction, retrieval, source visibility, review and work products | Use separate Go agents for application sections through the shared Platform API. Integrate RAGFlow with Propria's custom workflows, selected libraries and services, and existing source and workflow stores. |
| Timesketch | Investigative timelines, event models, analyzers, annotations, tags, saved views and stories | Near-whole application adoption: retain the complete investigation application and actual analyzer/workflow logic; adapt existing React/Surreal integration boundaries rather than reduce it to a timeline component. |
| INITE Brain | Context extraction, native identity matching, conflicts/corroboration, held candidate review | Keep actual existing Brain fork, native packs and review; publish exact kept typed knowledge to owning Analysis/Reference stores. Not the substantive forensic analysis engine. |
| turbopuffer-gui | Property, record and vector inspection | Reuse actual useful donor functionality through the existing retrieval and inspection interfaces. Verify production integration; do not introduce another vector store. |
| Weavit UI | Vector exploration and inspection | Reuse actual useful donor functionality with current SurrealDB vectors and source-linked inspection; no Weaviate backend. |
| Dremio | Dataset organization, tree/list exploration, breadcrumbs, details and useful virtual grouping | Owner selected actual components and logic adapted to Propria; container is full dataset in this analogy. No Dremio engine or retired Datasets screen. |
| Retab | Document extraction, structure, preview, annotation and review | Near-whole functional adoption of the available application/UI and processing workflows, not a handful of selected components. Adapt to shared Propria sources, processing and storage. |
| Extend | Document extraction, markup, preview and review | Near-whole functional adoption of the available application/UI and processing workflows; preserve its distinct capabilities even where Retab overlaps. Integrate common operations without narrowing either donor. |

## Potential application donors

**Taro** and **Synapse** are candidates, not mandatory integrations. Evaluate their actual useful investigation, contextual knowledge and graph reasoning capabilities against existing Propria functionality and ownership. Preserve existing useful implementations; do not infer a requirement to port every feature or remove existing code. Record the fit and any remaining owner decision.

The source audit separately evaluates **Label Studio** for template-driven multimodal annotation, regions/relations and reversible results. It is an evaluation reference, with no selected adoption and no change to the nine core donors. Compare its incremental value against the existing document, communication and native candidate-review tools before proposing integration.

## Integrated component applications and infrastructure

**Spacedrive** (filesystem intelligence, native provider volumes and operations) and **Filestash** (unified provider access, browse/read and file interaction) are Holdings component applications/infrastructure, not application donors. They are existing integration lanes, not part of the core donor count or donor-adoption backlog. Their Holdings owners retain implementation and runtime acceptance responsibility.

**SurrealFS** is an existing workspace library/application integration, not a core application donor; preserve its actual library, scoped file access and current storage ownership.

Container Studio is existing Propria product code ported from its earlier application, not another independent donor runtime. Its adoption and placement responsibilities are in the [Studio contract](../modules/Consignatio/ContainerStudio/docs/contracts/adoption-and-placement.md). Vestigia is the existing geodata module; its map/temporal capabilities need their own owner-directed reconciliation. Dawarich remains deferred. The selected Legal-terminal, legal-MCP, custody-guide and process donor families belong to the Advocatio/Family Court reconciliation; don't lose them, but don't mix them into the core application-donor count.

The regl-scatterplot supporting renderer, Facebook archive explorer and format-specific parser helpers, map controls, UI kits, Chonkie/Docling and other libraries, and infrastructure such as DuckLake, DuckDB, Tantivy, SurrealKV, LiteLLM, ContextForge and Temporal are supporting capabilities, not additional major application donors. The [historical inventory](archive/documentation-reconciliation-20261127/docs/planning/donor-reconciliation-20261029/DONOR-BASELINE-152.md) preserves 152 entries, including aliases, grouped families and reference leads. That is not an implementation backlog. Xplorer, Superindex, Weaviate, Neo4j, Agno and the old Unity/Delta target remain retired/superseded under current decisions.

## Governing integration requirements

- Use real donor code, proven algorithms and mature workflows where selected; compare actual source and behavior side by side, not just names and screenshots. Retain useful features; any proposed reduction must be justified against the platform's real purpose and explicitly identified as a proposal.
- Choose whole engine/library, selected components/logic, functional recreation or reference according to the actual capability and owner decisions. Do not let previous agent overreach determine donor boundaries. Preserve exact upstream/fork provenance and applicable notices. No unnecessary approval gate.
- Reuse the unified Platform API and domain ownership: Holdings external access, Studio adopted membership, Platform index, Reference shared identities/definitions/created works, Brain native held context, Analysis reviewed knowledge, Geo current scope, PostgreSQL operational state and Temporal execution. Browser controls are ordinary UI, not Temporal Activities.
- Carry exact source and revision context forward, avoid repeated selections and duplicate state, and preserve source links, review decisions and authorization. Search type is a filter, not an artificial barrier. External and adopted knowledge stores remain distinct without forcing separate manual workflows.
- Keep the approved information-dense dark charcoal/blue-slate design. Provide contextual summaries and specialist expanded views when useful, not a mandatory card or application per donor.

## Owner-confirmed near-whole adoption

Timesketch, Retab and Extend basically come over whole (owner correction, 2026-11-28). Preserve their full application-level functionality, workflows, logic and available code as the starting scope. Integration boundaries concern data, identity, execution, authentication and shared operations; they are not permission to discard features. Compare all actual donor capabilities, explicitly reconcile overlap, and track any unavailable code, incompatibility or proposed omission. Near-whole functional adoption does not itself authorize a new commercial provider, duplicate canonical store, or reversal of the existing React/Surreal Timesketch direction.

## Owner acceptance — November 28

SBV engine direction is largely settled; complete UI integration and verify actual behavior through the existing engine. The owner accepts the recommended adoption directions for the other donors, subject to the near-whole Timesketch/Retab/Extend correction above. This settles the functional direction, not an assertion of implementation completeness, authorization for paid services, or acceptance of a particular unverified component. Taro and Synapse remain potential donors.

## Shared document authoring — Analysis and Legal

Owner correction, November 28: document editors are as much part of the Analysis stage as the legal side. Retab/Extend and existing document/office editing capabilities form a shared cross-module document workspace for human and agent authoring, annotation, revision, redlining, comparison and source-linked review. Analysis uses it throughout the development of intermediate work products, investigative notes, timelines, assessments, reports and strategy drafts; Advocatio/Family Court uses the same capabilities for legal research, drafting and purpose-specific deliverables. Do not reserve document editing for litigation preparation, create separate competing editors or copy work between modules. The existing Reference work/revision and Analysis analytical ownership remain intact; legal approval/release is a separate action.

## RAGFlow at the Studio–Intake–Probata transition

Owner correction, November 28: RAGFlow sits between Studio and Probata and lends substantial functionality to Intake. It is the comprehensive source-processing and retrieval workbench for adopted packages, from original/parsed previews and parsing configuration/results through chunk preparation, inspection, correction, indexing/readback and retrieval testing. Probata reuses these same operations and source links when inspecting analytical context. Do not limit RAGFlow to a downstream analytical chunk viewer, create a separate RAG application or introduce a new mandatory gate. Studio detection remains bounded and read-only; adopted-source processing uses the existing workflow, source-specific parsers and actual review contracts.

On December 3, Matt chose RAGFlow as the basis for the whole Propria application. Build a separate agent for each application section, including AI Chats. Use RAGFlow for extraction, retrieval and visibility into sources and results across the application. Integrate Propria's custom workflows and the libraries and services already selected. The agents share Propria's Go runtime and Platform API. The storage refactor connects relevant RAGFlow Go behavior to SurrealDB, B2-backed Cell Packages and the existing reviewed record and workflow authorities.

[RAGFlow Legal & Compliance](https://ragflow.io/solutions/legal-and-compliance) provides the basis for the full legal workflow, from reading sources through extraction, retrieval, review and work products. Other donors and design references continue to contribute their selected capabilities. See the [Chats and legal workflow plan](planning/2026-12-03-chats-graphrag-go-agent.md#legal-workflow-basis) and its [storage mapping](planning/2026-12-03-chats-graphrag-go-agent.md#go-integration-and-storage-refactor).

The December 4 [Platform API audit](reviews/2026-12-04-ragflow-platform-api-audit.md) traces the [frontend donor](../modules/Probata/probata/modules/forks/ragflow-frontend/UPSTREAM.md) and [Go backend donor](../modules/Probata/probata/modules/forks/ragflow-backend/UPSTREAM.md) from a single upstream pin. It records the browser calls, backend service dependencies, and changes required at each Propria boundary.

## Adoption depth and acceptance

Read the [major donor adoption contract](specifications/donors/adoption-contract.md) before implementation or UI review. It defines the complete relevant functional scope, code reuse depth, storage/API boundaries, overlap resolution and normal-entrypoint acceptance for each of the nine core donors. Taro and Synapse are candidates. A superficial slice does not fulfill a donor obligation.

## Verification and delivery

The [full adoption contract](specifications/donors/adoption-contract.md) and [capability/source reconciliation](specifications/donors/capability-reconciliation.md) record current source evidence and gaps. The [source audit index](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-71) and [dated three-audit disposition](receipts/2026-11-28-three-audit-reconciliation.md#donor-source-audit) distinguish complete report/ledger reading, traced source, later repairs and outstanding runtime parity. A fork, library installation, source import, Storybook component or dated deployment receipt is not end-to-end acceptance. Verify major donor capabilities through actual normal-entrypoint source/record readback, source return, error behavior, revision/scope and human review, and compare the actual upstream or fork behavior.

UI reviewers should study relevant skills, documented usability practices and comparable investigative/forensic/e-discovery applications; challenge redundant steps and preserve the real donor functionality needed for Propria's reconstruction journey. Distinguish necessary capabilities from unnecessary screens. Coordinate existing implementation lanes. This documentation does not authorize new services, schemas, deployments or source deletion.
