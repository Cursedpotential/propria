---
title: "PROPRIA 60-Day Project Decision & Development History (Aug 31 - Oct 30, 2026)"
provenance:
  source_service: "unstated; pasted by the owner into a Claude Code session (style and references suggest ChatGPT with Engram access)"
  shared_by: owner
  shared_on: 2026-10-30
  saved_by: "Claude Code · Sonnet 5.5 · 2026-10-30"
  completeness: "Two pastes. The first ends mid-section 18 ('Approved design direction'). The second, appended below, is the owner-supplied continuation; by its own statement it is not an exhaustive audit of every transcript."
  reliability: "Self-described as a reconstruction, not a certified extraction. Assistant paraphrase of owner statements; verify against Engram and Codex transcripts before treating any line as an owner quote."
tags: [propria, history, decisions, external-transcript, chatgpt, unit-workspace, donors, pivot]
---

# PROPRIA — 60-Day Project Decision & Development History

August 31 – October 30, 2026

This is a reconstruction of Propria's development history, including what you requested, what we discussed, the decisions you made, directions that changed, complaints about implementations, corrections you issued, and work reported as completed.

The important distinction is that Propria has undergone several substantial changes in direction. Some earlier architecture decisions were valid when made but have since been replaced. Others were never reversed and must remain part of the project.

I'm organizing the record around five questions:

1. What did you want? Your requirements and intended functionality.
2. What was decided? Accepted architecture, tools, workflows, and operating rules.
3. What changed? Reversals, replacements, consolidations, and revised priorities.
4. What went wrong? Complaints, missed requirements, unnecessary work, and implementation failures.
5. What was actually accomplished? Separating verified implementation from planning, assignments, partial tests, and unfulfilled promises.

Scope and reliability: This draws on accessible project conversations, Engram records, Propria's indexed development journals, historical handoffs, and provided project documents. It is more extensive than a memory summary, but it is not a certified extraction of every message from every agent session. Dates identify documented discussions or actions, not necessarily the first time an idea was conceived.

## Part I — How the project evolved

Early Sept.

Preservation, ingestion, and governance

Context-first ingestion, original-source integrity, evidence promotion, multiple knowledge representations, and review of the existing architecture.

Mid–late Sept.

Platform consolidation and storage reconciliation

Propria as the umbrella, B2 source storage, catalog integrity, Workbench and viewer development, unified repository, Authentik and ContextForge infrastructure.

Early Oct.

Making the existing platform operational

Sources, Activity, Read, Review, legal reports, messaging, model routing, tool access, documentation repair, and narrowing the gap between implemented code and usable services.

Oct. 16–25

Coordination, deployment, and governance corrections

Multiple agents, one release owner, working reader increments, revised memory classification, MCP discovery, thinking plugins, and pressure to deliver usable case-analysis products.

Oct. 26–30

Major architectural pivot and integrated workspace

Fresh unified implementation, SurrealDB consolidation, Synapse, INITE Brain, Taro, SurrealFS, preservation of donor functionality, dashboard redesign, LiteLLM/Codex changes, and renewed authentication/access repairs.

## Part II — Chronological record of decisions and discussions

### 1. August 31 – September 9: Establishing the governing data model

The earliest well-supported discussions in this 60-day window concerned the difference between preserving information, making it usable as context, extracting knowledge from it, and treating something as evidence.

September 7 — SurrealDB questioned in an individual application. You challenged why a particular application was using SurrealDB when its purpose was unclear. In that application, you directed removal of the unnecessary SurrealDB dependency in favor of simpler SQLite storage. This was a local application decision, not a permanent ban on SurrealDB throughout Propria. You subsequently assigned SurrealDB a much larger role in the October architecture.

September 8 — Context became the default state of imported information. This was one of the most important foundational decisions.

Your requirements were:

- Everything entering Probata is preserved and treated as context, not automatically as court evidence.
- Ingestion, normalization, semantic extraction, relevance, and AI analysis do not confer evidentiary status.
- Promotion to verified evidence is a separate, explicit, owner-governed process.
- Original artifacts remain preserved independently of normalized database records.
- Each derived record must remain traceable to the original source, including its native ID, location, parser, and acquisition history.
- Discovery and analysis must remain distinguishable from verification and proof.

The conceptual classification separated Work Product, Messaging, and Source Data knowledge representations. First-party and acquired third-party communications share messaging semantics but require separate attribution and temporal treatment.

You also instructed the agents to integrate the existing source-hash catalog rather than creating redundant hashing processes. Identical content could be deduplicated without erasing separate source occurrences or their provenance.

Your September handoff explicitly warned against turning implementation alignment into another redesign. Agents were to inspect existing code, schemas, deployment state, and tests, and fix real gaps rather than replace already working functionality.&#x20;

Compare Architecture Goals.txt



September 9 — B2 was established as the intended durable lake target. The Case Bible storage design identified Backblaze B2 as the home for long-lived Parquet/Lance lake material, while the architecture still retained separate search and analytical projections. Physical migrations required verification and receipts; simply deciding that B2 was the target did not authorize deleting source copies.

Significance: By the end of this period, the project had a strong set of source-integrity and knowledge-governance requirements. Those requirements were intended to survive changes in databases, agent frameworks, and user interfaces.

### 2. September 10–18: Source reconciliation, storage integrity, and access architecture

This period exposed a major difference between what the source catalog said existed and what was physically present in object storage.

September 14 — Authentication and the service portal. You wanted services brought under a coherent access model rather than a collection of unrelated login screens.

The distinction discussed was between infrastructure applications—Coolify, ContextForge, n8n, Temporal, Infisical, and similar administrative systems—and product interfaces such as viewers, search, dashboards, and the Workbench.

The intended arrangement was Authentik integration where supported, with a unified portal for accessing the applications. You also requested live verification of accounts and services before agents declared them missing or broken.

One specific complaint concerned Coolify: it had been represented as lacking your account, but a live check confirmed the existing account was present. This became an example of why status reports needed actual verification instead of assumptions.

September 16 — Major B2 duplication problem. You questioned why a supposedly deduplicated source collection appeared to have grown enormously.

The investigation reported that the vault-reconstruction process had interpreted multiple catalog references to the same content as instructions to create additional physical copies. It reported approximately 4.42 TB of reconstructed vault copies from roughly 2.17 TB of unique material.

The core problem was confusing multiple source occurrences with multiple copies that had to be stored.

Your requirement remained to preserve source relationships, acquisition metadata, and package identity without unnecessary replication.

This was not simply a cost or disk-space issue. It affected whether the resulting vault accurately represented the original acquired packages.

September 18 — Project-location corrections. There were additional local repository and junction changes involving Consignatio and related components. Agents were instructed to preserve pending changes and references when relocating a project. A separate Family Court Workbench relocation direction was reversed, restoring the earlier `FL-MCP` location.

These were implementation and project-organization changes, not new architectural foundations.

### 3. September 19–21: Propria becomes the umbrella platform

September 19 was a major consolidation decision.

You explicitly grouped the related development efforts under Propria, rather than continuing to treat them as independent projects.

The included systems and domains were:

- Probata: evidence and knowledge analysis, processing, and Workbench functionality.
- Consignatio / Case Bible / Case Vault: source inventory, canonical organization, packages, provenance, and collection management.
- Intake / MCP Tool Platform: acquisition, processing, normalization, and routing.
- TraceIQ / Vestigia: geodata and temporal analysis.
- Legal Desktop / Workdesk / Advocatio: downstream legal research, document production, and case preparation.
- Docstore and memory services: persistent technical knowledge, handoffs, documentation, and operational continuity.

The direction was not to erase distinctions between these functions. It was to make them parts of an overarching platform with consistent ownership, contracts, and provenance.

#### September 20 — Storage/catalog reconciliation

A live reconciliation reported that `pg_duckdb` was functioning inside PostgreSQL and could query source occurrences, object versions, and recovery tasks.

The source inventory was large: the recorded reconciliation contained more than 1.5 million source occurrences and hundreds of thousands of object, package, and recovery records.

The important finding was that the catalog could support a more reliable reconciliation workflow, but some objects and versions remained unresolved.

You directed continued comparison against source metadata, original packages, and existing receipts—not treating an earlier merge or deduplication as automatically correct.

#### September 20 — Evidence promotion clarified again

You required the legal Workdesk to use the existing Consignatio catalog to discover sources and resolve their B2 locations.

You specified three meaningful states: ordinary context, pending promotion, and completed promotion. Only genuinely completed promotions should appear as promoted evidence.

The intended evidence-copy behavior was to create an immutable B2 copy during promotion while keeping the ordinary contextual source record and its provenance relationships intact.

An inspection found that the catalog did not yet have the full promotion-state records needed to implement this honestly. The agent was not authorized to invent evidence status from storage paths.

#### September 20–21 — Messaging viewer design

This is where an important part of the Workbench experience became much more specific.

You approved a primary, compact Review interface while retaining a direct SBV-style conversation viewer as an optional view.

Your choices included opening conversations at the oldest message and reading forward, placing secondary views in a More menu, and performing extraction before building the edit/correction API.

You also specified two media paths: SBV decoding before ingestion and derived-media streaming after ingestion.

The discussion included conversation lists, thread views, attachments, media galleries, search/date filtering, printing, calls, and contact/activity displays.

This established an enduring principle: the source review experience should use mature forensic conversation-viewer capabilities instead of inventing a minimal replacement that loses information.

### 4. September 23–26: Multi-agent handoffs and the monorepo decision

You increasingly relied on multiple agents working concurrently across repositories and components. The central requirement became controlling that work without losing it.

You requested semantic/domain-based assignments, comprehensive handoffs, documentation, and corrections that addressed identified gaps rather than unrelated restructuring.

A recurring problem was agents working in separate branches or worktrees while other agents were handling overlapping features, followed by uncertainty about which work had actually been merged, pushed, or deployed.

September 26 — Consolidate into one repository.

The monorepo import was reported as preserving:

# 1,585

Imported commit history

# 12,628

Files on import branch

The five imported module families were Probata, Consignatio, Legal-desktop, Vestigia's geodata processor, and TraceIQ's rebuild.

The objective was one private `Cursedpotential/propria` repository, preserving source history while moving older repositories into reference/archive roles.

You instructed the agents to merge and publish the verified import, rather than leave the work indefinitely in a local branch. Historical reports at different points described the import as completed on a branch versus merged; the later October architecture-cleanup record confirms a consolidated Propria Git root had become the governing repository model.

Another September 26 problem: A portal check found that the Homepage was reachable on the tailnet but Probata Workbench was down. The public portal's authentication routes also had a proxy-network connectivity failure. This contributed to your insistence on checking actual running services rather than relying on completed code or deployment reports.

### 5. September 27–30: Integration failures and source recovery

September 28 — ContextForge/Docstore regression. A gateway/tool renaming operation broke access to Docstore.

You corrected the agent's statement that URLs, reachability, and authentication had remained unchanged. The endpoint could still exist while its backend authentication was broken.

The recorded failure involved a gateway bearer credential being cleared during a rename, producing `401 Unauthorized` responses.

You also challenged the suggestion that simply reconnecting the MCP client would fix the problem. Reconnection could refresh names, but could not restore a missing gateway credential.

This was an important operational complaint: discoverable tools and reachable endpoints did not mean the tools actually worked.

September 30 — Source recovery and missing-original reconciliation. The recovery report identified remaining R2-only copies, historical B2 versions, zero-filled files, and files without an intact known copy.

It specifically distinguished data that was genuinely missing from data present under a different object name or historical version.

The Case Bible remained the governing source inventory/organization system, with Probata expected to process and place material into its proper canonical home rather than create a competing store.

The September record therefore ended with a more consolidated repository and better inventory mechanisms, but substantial unresolved work around source completeness, backend access, and a reliably usable Workbench.

### 6. October 1–7: The focus shifts from inventory reports to proving the data is actually safe

The first week of October continued the source-recovery work, but your direction became more forceful: stop producing another inventory that could not establish whether original material was complete.

October 2 — Full-source verification demanded. You challenged the narrow focus on zero-filled files and required comparisons against the broader source population. Checking only known corrupt files did not establish whether all the other files had reached B2.

October 4–7 — Catalog versus lake confusion. You asked why the PostgreSQL catalog, B2 object inventory, and Parquet files under `_system/lake/` appeared to overlap or disagree.

The investigation found that some published Parquet snapshots were older than the live PostgreSQL inventory.

You directed agents to explain their relationship and correct the publication workflow.

On October 6, you restated the actual assignment: prove what is preserved, identify what is missing, repair catalog classifications, and stop publishing stale or ambiguous inventory data.

This included resolving unknown classifications, verifying files by content rather than filename alone, and preserving objects that earlier automated judgments had dismissed as duplicates or junk.

October 7 — Unrecoverable-file accountability. You requested a list of genuinely unrecoverable files, recovery attempts across available sources, and an outcome for every damaged item. A corrupt occurrence was not to be counted as a lost original when another intact representation existed.

This reinforced your repeated distinction between physical files, source occurrences, and deduplicated content.

### 7. October 4–7: Workbench redesign complaint and the Sources → Activity → Read model

This was a major user-experience correction.

On October 4 you complained that agents had spent time refining the Review screen while the other pages were still inadequate.

You emphasized that the entire process was supposed to have been redesigned, not just one tab.

The recovered records show that the direction had already been discussed around September 21–22 and expanded again September 26.

The accepted workflow was:

Sources

Find, inspect, select

Activity

Process, track, retry

Read

Review, correct, analyze

Accepted primary workflow, with Case, Tools, and downstream work products supporting it.

The intended behavior was more detailed than simply creating these three navigation labels.

| Area            | Owner-directed functionality                                                                                                                  |
| --------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Sources         | Folder/collection navigation, file listings, package contents, metadata, search, previews, selection, and processing actions                  |
| Activity        | Real processing jobs, per-source progress, retry/repair, durable run identity, receipts, errors, and state preserved across refreshes         |
| Read            | Messaging and document viewers, attachments, extracted records, source references, relevant context, corrections, and investigation functions |
| Case / Workdesk | Rolling analysis, claims, chronology, working products, legal and investigative use                                                           |
| Tools           | Actual discoverable operations, not an empty or decorative tool list                                                                          |

The application was supposed to support the complete journey: find material, inspect it, establish its source identity and integrity, process it, review the results, and correct missing or incorrect context.

An October 4 review found that important search capabilities, Activity navigation, and end-to-end connections were absent or incomplete.

On October 6, some Source/Activity/Read backend improvements and search integration were reported working, but that did not prove the entire redesigned experience was finished.

### 8. October 6–7: Model defaults, temporal reasoning, and agent boundaries

Three notable corrections occurred.

Unapproved model choices. You objected to outdated global settings causing models or providers to be selected without appropriate approval, particularly Ollama/GLM-related defaults. Agents traced inherited configuration and removed stale automatic choices in a bounded cleanup.

Your broader requirement was to use known, approved, cost-conscious providers—not infer permission from a model merely being installed or available.

Temporal reasoning belongs downstream of ingestion. On October 7, a historical architecture reconciliation confirmed that event time, source availability, processing time, and later realization are different concepts.

The correction was that the as-lived versus hindsight distinction should operate at the analysis/query layer. It must not cause the ingestion system to discard or rewrite content according to what an agent thinks the user knew at the time.

The source's true date and the date the information became available were to be preserved, with uncertain or missing dates handled explicitly.

Agent analysis must not control source preservation. The agent could interpret context after ingestion, but could not become a mandatory gate deciding what material deserved to enter the system.

### 9. October 8–15: Broadening the practical investigation and processing requirements

During this period, the requirements extended beyond ordinary document processing.

The discussions covered more capable conversation review, temporal graph and relationship extraction, video analysis, document-specific processing, and the need to produce material useful for investigation rather than generic summaries.

The TwelveLabs work included searching video libraries for specific speech and concepts, resolving returned asset identifiers into real filenames, and recovering pagination/search results reliably.

You wanted a CLI/TUI capable of searches, filters, transcripts, grouped results, and machine-readable export, with eventual MCP integration.

You also discussed automated diarization, transcription, summarization, behavioral classification, and high-recall first-pass detection followed by smarter filtering and narrative assembly.

Your recurring requirement was that models should not merely tag words. They needed to retain surrounding context and distinguish a meaningful pattern from a misleading isolated phrase.

Across this first half of October, the central problem was increasingly clear: many capabilities existed in code, catalogs, tests, or separate services, but the integrated user-facing application still did not expose them as a dependable workflow.

### 10. October 16–17: Memory, documentation, and architecture reconciliation

You requested a review of the accessible project conversations and preservation of their important content in Engram.

The initial classification was too broad.

October 16–17 — You corrected the distinction between platform development and casework.

Your rule was:

> If it's dev related it's Propria. If it's actually using the platform and sorting things and processing things, that's going to be custody case.

The distinction was based on the nature of the work, not the ChatGPT project or repository containing it.

A correction pass separated the reviewed architecture/development records from the actual legal casework records.

October 17 — Major stale-architecture cleanup. You wanted the documentation and persistent memories corrected so future agents would not keep following superseded directions.

The cleanup reported verified changes to the Propria repository, Docstore, Claude memory, and Memsearch. It preserved historical sources while correcting current instructions.

The documented pre-pivot architecture at that moment was:

| Component     | Recorded role on October 17                                                       |
| ------------- | --------------------------------------------------------------------------------- |
| PostgreSQL    | Canonical relational/JSON data, normalized messaging, metadata, lineage, receipts |
| `pg_duckdb`   | DuckDB processing and analysis inside PostgreSQL                                  |
| Weaviate      | Platform context and search projections                                           |
| Neo4j/DozerDB | Specialized graph extraction and analytical paths                                 |
| SurrealDB     | Governed temporal/analytical aggregation and walk engine                          |
| Temporal      | Durable execution and workflow history                                            |
| n8n           | Visual integrations and automations                                               |
| Go engine     | Bounded processing and invocation                                                 |
| ContextForge  | MCP federation                                                                    |
| Portkey       | Model routing at that time                                                        |

Supabase, Qdrant, and Chroma were no longer considered active Propria platform stores. Graphiti/AgentOS were retired operationally; Agno was reduced to a disabled bounded library adapter.

This October 17 architecture was subsequently superseded by your October 26 pivot. It belongs in the history, not in a new agent's current implementation instructions.

The cleanup record also shows the scale of the memory-governance problem: stale or wrongly scoped source material had entered agent memory, creating a risk that later agents would treat outdated architecture as current authority.

### 11. October 18–20: You define the actual analysis products and richer review behavior

Your direction became substantially more specific about what the Workbench needed to produce while the source corpus was still being processed.

You wanted work products that developed alongside review—not outputs that could only begin after every original had been processed and formally promoted.

The working products discussed were:

- Chronology: source-linked events, uncertain dates, participants, and timeline relationships.
- Claim/proof chart: what is claimed, by whom, and which source records support, contradict, or leave it unresolved.
- Rolling case assessment: an evolving analysis rather than a one-time final report.
- Brainstorming and unanswered questions: hypotheses, missing information, possible explanations, and investigation needs.
- Contradictions and discrepancies: conflicting statements, changed accounts, and independently sourced comparisons.
- Event/commitment outcomes: agreements, cancelled arrangements, changed plans, and what actually occurred.
- Investigation and deposition preparation: questions and tasks generated from gaps and conflicts.
- Hearing/trial notebook: assembled from the same reusable source-linked information.

You did not want these postponed to a hypothetical future trial phase.

The key requirement was a persistent working factual record, with multiple views over it, rather than a new AI summary reconstructed from scratch for every question.

This direction is compatible with the fact-management and verification concepts contained in the research materials you supplied, including keeping claims, source support, conflicts, and review status distinct.&#x20;

The Complete Guide to Legal Fact Management.md



#### October 18 — Graphs, timelines, and hindsight

You revisited Neo4j versus SurrealDB, graph extraction, and use of the existing Timesketch fork.

At that time, the design still contemplated Neo4j/DozerDB for broader extraction and SurrealDB for selected analytical material.

You also wanted a saved Hindsight checkbox to mark material for later review, without rewriting the understanding available during the original events.

The two temporal perspectives remained important:

- As-lived: events and information considered in the order it became available.
- Hindsight: later-discovered information, contradictions, and interpretations that can now be connected to those events.

A related requirement was foreshadowing—flagging a source that becomes important later without contaminating the earlier as-lived reconstruction.

#### October 18–19 — Exact message and normalized-record inspection

Workbench development included comparing raw extracted fields against PostgreSQL normalized messages, opening surrounding conversations, and following the relationship back to the source.

You wanted to inspect whether messages were normalized correctly—not merely accept a cleaned text representation.

The same discussion covered entity extraction, graph edges, participant identity, attachments, and whether normalized material retained the original message's meaning.

#### October 19 — Portable AI conversation master

You corrected the direction of AI conversation consolidation.

The master was not supposed to be just a database table or a flattened transcript. You wanted a portable, independently reconstructable source package that could be reopened without depending on a particular database or the original scattered exports.

It needed to preserve complete conversation trees, alternate branches, tool exchanges, attachments, created documents, provenance, and source-native fields.

Attachments should be stored once where appropriate, with references retaining their individual conversation relationships.

This became particularly important in the later Synapse-based pivot.

### 12. October 18–20: MCP tools, discovery, memory, and the thinking-plugin correction

Several parallel discussions concerned making the platform's capabilities discoverable and usable.

MCP platform: You wanted the actual registered operations exposed through meaningful, individually selectable tools, organized by function and domain. A generic wrapper or menu that concealed most of a service's abilities was not sufficient.

You discussed separate short endpoints for documentation, storage, platform tools, search, thinking, infrastructure administration, and workflows, federated through ContextForge.

Docstore: You wanted convenient access to individual operations, including the ability to determine whether a local copy exists, inspect records, synchronize/index content, and create or submit memories.

Thinking skills: You distinguished three invocation modes—manual selection, a combined workflow, and automatic routing—and three levels of execution depth: Micro/Reflex, Focused, and Full.

Manual selection was not to be silently overridden. Nor was an AI allowed to invent and impose global rules without your approval.

An assistant accidentally introduced a Docstore operation menu while working on the thinking menu. You corrected the assumption that accidental work should automatically be removed. You wanted the potentially useful functionality evaluated on its own merits.

You also required testing by a separate agent without the creator's context, to establish whether the resulting tool or skill could genuinely be discovered and operated.

Provider-cost complaint: You challenged an agent's use of GLM through Cloudflare without authorization or a clear cost basis, especially when known free providers were available.

The lasting correction was provider selection discipline. Later clarification allowed GLM in the model inventory, but not as an unapproved default.

### 13. October 21–25: Multiple agents, release ownership, and the usable Workbench

Your instructions repeatedly emphasized coordinating existing chats and agents rather than creating new overlapping development lanes.

You wanted specialists working in parallel, lower-cost agents for bounded research and reading, and one accountable integration/release owner.

A proposed multi-model harness assigned architecture and sign-off to Opus, code execution to Sonnet, and cross-session relay work to Haiku. This was evaluated as a coordination strategy, not a blanket authorization to use those paid models for every Propria task.

#### October 22–23 — Container-sprawl complaint

You were dissatisfied with the number of containers being accumulated.

Your stated target was approximately 14 total containers, give or take, instead of more than 55.

You wanted existing Coolify services used wherever practical, minimal duplicate infrastructure, and redundant containers removed only after their purpose and retention requirements had been checked.

You specifically objected to creating numerous containers for SurrealDB, Temporal, or multiple layers that could share an existing deployment safely.

#### October 24 — One Workbench release owner

The recorded Workbench parent retained sole integration and release authority while specialized agents handled bounded areas:

| Assignment | Main responsibility                                                           |
| ---------- | ----------------------------------------------------------------------------- |
| U01        | Source/collection authority, revisions, stable resume, workflow contracts     |
| U04        | Sources, reader, BFF, source selection and return                             |
| U09        | Document upload resolution, Python processing stages, publication/checkpoints |
| U10        | Native editing and source-bound modification                                  |
| U12        | Retained lineage/edge and source fixture work                                 |

Downstream legal reports, Workdesk, and Family Law integrations were explicitly required to consume the existing reader/API contracts rather than create competing services.

You also placed conflicting-account and conflicting-version reconciliation inside collection review, not in an optional cleanup after processing.

The distinction between a claim, a supporting source, an acquired third-party account, and an AI retelling remained critical.

#### October 24–26 — Workbench reader increments

The records report successful deployments and authenticated browser tests of selected existing-human-message functionality.

One verified increment loaded roughly 60 existing human messages and supported keyboard selection, exact references after reload, original-conversation return, and no write requests.

Additional work on Activity status, source selection, and reader behavior was tested in subsequent increments.

But important dependencies remained unresolved: selected-object intake, full SMS/media viewer behavior, document publication, and the complete integrated analysis experience.

Your complaint remained that progress on individual increments was not delivering the complete usable system you needed.

### 14. October 26: The major Propria architecture pivot

This is the largest design change recorded during the 60-day period.

You concluded that Propria's existing architecture had become too fragmented: applications, wrappers, services, databases, APIs, and processing stages were connected in ways that made the whole workflow unreliable.

You directed a fresh integrated implementation of Intake and Probata, while preserving everything valuable from the work already completed.

The target was one coherent private application, not several standalone donor programs connected by navigation links and additional adapters.

#### The new database and processing roles

| Component                         | October 26 direction                                                                            |
| --------------------------------- | ----------------------------------------------------------------------------------------------- |
| PostgreSQL                        | Canonical application controls, identities, source membership, claims, provenance, and receipts |
| DuckDB                            | ELT, cleaning, transformations, and analytical preparation                                      |
| SurrealDB                         | Unified graph relationships, vectors/search, derived knowledge, and agent memory                |
| SurrealDB namespaces              | Exactly `intake` and `analysis`                                                                 |
| SurrealFS                         | Persistent operational workspaces and access to stored derived content                          |
| Temporal / existing Go processing | Reuse durable orchestration, checkpoints, and proven activities wherever suitable               |
| n8n                               | Existing integration/automation capabilities rather than another orchestration replacement      |

This direction replaced the earlier need for separately maintained Neo4j/Weaviate graph and vector services in the new application processing path.

It did not authorize deleting old data before verified migration or replacing original files with normalized derivatives.

#### The new intelligence components

You selected several substantial donor implementations:

Synapse (`jawciu/synapse`) was not optional. It was to be a critical part of ingesting and understanding AI conversations, extracting graph relationships, preserving historical context, and supporting longitudinal analysis.

INITE Brain was selected for domain packs, typed knowledge structures, evidence-sensitive governance, candidate validation, and richer agent knowledge processing.

Taro was chosen for the investigation/tool harness and execution patterns.

SurrealFS was adopted for persistent agent and unit workspaces even though it was beta. Beta status was not grounds for excluding it.

You also wanted the relevant SurrealDB ecosystem tools investigated, including `surrealdb_extra`, `surrealdb-extras`, and `surqlize`.

The target was a functioning intelligence system capable of connecting conversations, events, claims, relationships, uncertainty, and source evidence—not just an LLM answering questions over text chunks.

### 15. October 26: You correct what “rebuild” actually means

This was a particularly important correction.

You did not authorize throwing away months of mature engineering simply because the surrounding application was being redesigned.

Your recorded instruction was:

> Absolutely reuse existing Propria structures and implementations, many worked out and iterated over months. It was just the workflow that was very broken.

The interpretation you approved was to preserve mature parsers, extraction logic, data models, source identities, provenance handling, and specialized UIs, while replacing the broken orchestration and application integration.

You wanted the underlying implementations adapted into the new system, not either of these extremes:

- Leaving disconnected donor applications running with links between them.
- Rewriting their working algorithms and losing features that had already been developed and tested.

This became a donor-preservation requirement.

#### The donor functionality you required retaining

| Donor / existing module            | Functionality to preserve                                                                    |
| ---------------------------------- | -------------------------------------------------------------------------------------------- |
| SBV forensic fork                  | SMS/MMS parsing, messaging, conversation review, contacts, attachments, media, source return |
| RAGFlow                            | RAG inspection, chunks, retrieval context, source-linked previews and grounding              |
| Timesketch                         | Full timeline investigation, linked events, temporal exploration                             |
| Retab / Extend                     | Document extraction, structured previews, review and editing features                        |
| Synapse                            | AI conversation intelligence and historical knowledge extraction                             |
| INITE Brain                        | Domain knowledge, schema/governance patterns, candidate validation                           |
| Taro                               | Investigation agents, tools, and execution harness                                           |
| SurrealFS                          | Persistent workspaces, logical files, derived work                                           |
| CocoIndex / existing indexing      | Source discovery, indexing, incremental processing                                           |
| Vestigia / TraceIQ                 | Geospatial and temporal analysis                                                             |
| Existing Workbench / legal modules | Proven processing, review, editing, legal reports, and usable interface components           |

You explicitly confirmed that both RAGFlow and Timesketch must remain. RAGFlow was not to replace the timeline module, and Timesketch was not to be dropped in favor of a simplified event chart.

You also considered borrowing RAGFlow's shapes and interface patterns to close immediate functionality gaps. That discussion did not establish that RAGFlow should replace the entire Propria architecture.

### 16. October 26–27: Five-source acceptance and an end-to-end pipeline

You directed the agents to stop proving small pieces in isolation and test the complete flow across representative source families.

The five required families were:

| Source family      | Required preservation and processing behavior                                                                         |
| ------------------ | --------------------------------------------------------------------------------------------------------------------- |
| AI conversations   | All branches, tools, created works, attachments, messages, timestamps, and native identifiers                         |
| Human messaging    | Participants, threads, message ordering, edits/reactions/deletions, media, and first-/third-party attribution         |
| Documents          | Original source, pages, blocks, tables, layout, chunks, metadata, and traceable extraction                            |
| Images/screenshots | EXIF when available, image identity, OCR coordinates, camera metadata, and screenshot-versus-photo treatment          |
| Geodata            | Native timestamps, coordinates, device/source identity, uncertain and inconsistent points, and temporal relationships |

The intended acceptance tests were supposed to demonstrate actual routing, stage order, retries, idempotency, source-version retention, publication, and source return.

You wanted the system to be usable across heterogeneous files without losing details because a parser assumed everything was an ordinary document.

Crucially, these fixtures were to identify where the workflow wiring failed versus where a specific parser or processing unit was genuinely defective.

### 17. October 27: Dremio, DuckDB, CocoIndex, and atomic-unit collections

Several further technical decisions refined the pivot.

#### Dremio remains important

You explored using Dremio's Spaces, folders, and virtual datasets to represent logical groupings of atomic source units and derived data.

When alternatives such as Polaris were discussed, you objected to losing Dremio's distinctive logical-organization functionality.

The retained direction was for Dremio to be a first-class candidate for SQL-based logical collections, classification views, and dataset composition.

It was not to become a second authoritative source-membership database.

PostgreSQL would still own accepted canonical package membership and source identity. Dremio would provide useful logical and semantic presentations over that authoritative data.

Polaris and Hive Metastore were investigated as alternatives or complementary catalog components, but adding another catalog service was not a settled requirement.

#### Standalone DuckDB

You explicitly changed the DuckDB deployment direction.

Instead of relying on the PostgreSQL-embedded `pg_duckdb` extension, you wanted DuckDB 2.0 as a separate standalone server, using its remote-serving capability where appropriate.

The migration was required to preserve PostgreSQL authority and existing data. Removing the extension was a target change, not something the records establish had already been safely completed.

#### CocoIndex

You wanted CocoIndex used for folder monitoring and change detection.

The intended mechanism included incremental watching of supported local paths and a suitable B2/object-inventory update mechanism, instead of repeatedly performing whole-corpus processing.

The existing OpenList access to B2 was also relevant as a possible input surface.

Your local `ccc` command remained the literal CocoIndex CLI interface, not a conceptual label for some unrelated index.

#### Atomic units and logical workspaces

The underlying atomic unit could be a source package, a conversation, an acquired export, or another bounded selection of source members.

You wanted the user to be able to select and manage these as meaningful collections, not merely navigate raw storage folders.

Once accepted and ingested, the unit was meant to be represented operationally in SurrealDB/SurrealFS, while preserving links to PostgreSQL's accepted membership and B2's immutable source versions.

### 18. October 27–28: The new Unit Workspace design

You supplied and approved a visual direction for a new Propria intelligence workspace.

Approved design direction

<!-- First paste ended here, mid-section. Second paste follows. -->

## Propria history — continuation: the missing decision-level record

The earlier overview did not go far enough into the original development journals. I've now recovered several specific discussions from August 31 through September 12 that were missing from that account. They establish important requirements and explain some of the problems that resurfaced in October.

### Additional decisions recovered: August 31–September 12, 2026

| Date     | Discussion or your direction                                                                                                         | Historical outcome                                                                                                                                                          |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Aug. 31  | Reconcile the database's `reference` and `registry` schemas, migration history, and project decisions before continuing development. | A broad find-and-replace had broken Go compilation. Migration `0062_registry_split`, missing decision D-120, and inconsistent schema references remained open.              |
| Sept. 1  | Consolidate current project status, ownership, incomplete work, and failure-prevention instructions into persistent memory.          | `MEMORY.md` and `memory_summary.md` were updated and checked for broken references.                                                                                         |
| Sept. 2  | Investigate why Go processing services were not fully operational.                                                                   | The parser activity runtime was reported live with 11 parsers, but other services were blocked by competing case-registry identities.                                       |
| Sept. 3  | Design large-file processing around bounded, recoverable work rather than one fragile multi-gigabyte job.                            | You discussed chunking large files early, running smaller Go processing tasks, limiting retries, and avoiding a complete restart after a partial failure.                   |
| Sept. 4  | Repair the processing/vector pipeline where schema dependencies were missing or incorrect.                                           | A missing chunk/relationship table and hard-coded embedding-model selection were identified. This was a real integration defect, not simply a documentation issue.          |
| Sept. 5  | Explore terminology for distinct storage, repository, and vault functions.                                                           | Latin naming alternatives were discussed, including terminology later associated with Consignatio. No universal renaming decision is established by that exchange alone.    |
| Sept. 6  | Correct the distinction between reference information and analytical data.                                                           | You approved moving `human_label*` reference/benchmark information out of the analytical schema and into the reference side of the model.                                   |
| Sept. 7  | Challenge the unnecessary use of SurrealDB in one application.                                                                       | That application's storage configuration was simplified to SQLite. This was local, not a global rejection of SurrealDB.                                                     |
| Sept. 10 | Clean persistent memories without discarding useful history.                                                                         | You specified retaining decisions, corrections, preferences, technology choices, completed work, and conventions while removing noise and duplicate records.                |
| Sept. 10 | Resolve duplicate or conflicting plugin installations.                                                                               | You preferred your own named sequential-thinking implementation and the current CocoIndex skill while reviewing competing handoff and memory-reader implementations.        |
| Sept. 11 | Assemble the forensic repair toolkit from the useful parts of existing versions.                                                     | Missing v1 files were recovered into the v2 toolkit; superseded duplicates were quarantined. A proposed `mutool` dependency was rejected after a failed quality comparison. |
| Sept. 12 | Preserve a trusted private Tailscale access route when making applications available publicly.                                       | The access design explicitly separated the unrestricted trusted-tailnet path from the public Authentik-protected browser route.                                             |
| Sept. 12 | Make the Family Court application actually accessible, not merely visually complete.                                                 | The local UI work was reported largely complete, but authenticated web delivery, sidecar integration, and real case-data journeys were not proven.                          |

Source checkpoints: Propria Memsearch journals `2026-08-31.md` (18:20, 18:22), `2026-09-02.md` (13:18), `2026-09-03.md` (12:44), `2026-09-06.md` (19:01), `2026-09-10.md` (10:50, 11:24), `2026-09-11.md` (21:44), and `2026-09-12.md` (23:45).

### Two earlier decisions that materially affect the current project

Large-file orchestration was already a settled design concern in early September. You were not asking for another unbounded background parser. You were trying to retain the simplicity of one logical processing workflow while splitting the actual work into units small enough to retry, resume, and verify. That is directly relevant to the October 26 instruction to retain mature parsing implementations and repair the orchestration connecting them.

The Tailscale authentication complaint also predates October. On September 12, the intended policy already distinguished trusted network access from publicly accessible services. The repeated October login problems therefore weren't a newly introduced preference; they represented continued failure to consistently implement an earlier access boundary.

### Additional decisions recovered: September 13–21, 2026

| Date        | Decision, complaint, or instruction                                                                                      | Why it matters                                                                                                                                        |
| ----------- | ------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Sept. 13–15 | Keep Google Takeout exports as atomic source packages; combine only when contents are proven identical.                  | Near-duplicates must not be collapsed simply because they look similar.                                                                               |
| Sept. 14    | Federate MCP services through ContextForge and use Authentik for appropriate infrastructure logins.                      | The unified-access project was already active weeks before the October complaints.                                                                    |
| Sept. 14–15 | Make the Homepage editable without breaking its production configuration.                                                | A live-preview/editor experiment accidentally corrupted YAML and required repair from backup.                                                         |
| Sept. 16    | Investigate missing vault folders and the difference between source storage, indexed catalogs, and visible directories.  | A storage-browser view was not adequate proof that all source packages were preserved.                                                                |
| Sept. 16–17 | Repair Memsearch/Milvus reliability rather than treating every service problem as a reason to create another deployment. | Embedded etcd failures, stale instances, and confusing volume identities were investigated.                                                           |
| Sept. 17    | Stop asking again whether Intake's file-management coworker may perform ordinary file operations.                        | You had already specified that direct, requested file operations were permitted, while bulk relocation required separate approval.                    |
| Sept. 18    | OpenList should expose all configured roots, not just B2.                                                                | You wanted one accessible source surface covering desktop, Google Drive, OneDrive, R2, B2, volumes, and exchange locations.                           |
| Sept. 18    | Fix the source-processing architecture rather than raising large-file memory limits.                                     | You rejected an ad hoc whole-file memory workaround and wanted existing chunkers, DuckDB processing, and source-by-reference contracts used properly. |
| Sept. 18    | Preserve all meaningful original conversation and attachment data.                                                       | An implementation was found retaining selected messages while failing to preserve the complete payload relationships.                                 |
| Sept. 19    | Stop using manual Docstore projection/index operations as permanent workarounds.                                         | The durable publisher and synchronization workflow needed to operate correctly without repeated manual intervention.                                  |
| Sept. 19    | Simplify long, repetitive Docstore gateway and tool names.                                                               | A service name repeated two or three times was defeating the purpose of a discoverable tool catalog.                                                  |
| Sept. 19    | Protect governed memory/document operations from raw destructive tools.                                                  | You identified that direct deletion/update endpoints could bypass retention and governance behavior.                                                  |
| Sept. 20    | Fix plugin configuration errors at their source rather than relying on temporary environment changes.                    | A diagnostic workaround was not acceptable as a permanent solution to a broken plugin.                                                                |
| Sept. 20–21 | Preserve searchable messaging, preview, media, and source provenance functionality in the Workbench.                     | The forensic viewer needed to be useful before every downstream analysis feature was completed.                                                       |
| Sept. 21    | Replace the unmaintained `fastapi-mcp` integration with `fastmcp` for Advocatio.                                         | The legal API conversion tools were subsequently verified through the ContextForge route.                                                             |

Additional checkpoints: Memsearch journals `2026-09-15.md` (07:28), `2026-09-17.md` (08:40), `2026-09-18.md` (11:23, 22:11), `2026-09-19.md` (00:29, 05:32), `2026-09-20.md` (19:11), and `2026-09-21.md` (01:58).

#### September 18: An especially important historical complaint

The recovered September 18 discussion identifies a defect directly relevant to the latest rebuild: the conversation-processing implementation was retaining selected messages and attachment locators rather than consistently preserving the complete original conversation and recoverable attachment payloads.

You instructed the agent to inspect the established architecture before inventing another large-file processing path.

This connects directly to the October 19 portable AI conversation master, the October 26 Synapse decision, and the October 29 fresh-processing requirements. These were not three unrelated feature requests; they addressed different aspects of the same recurring loss-of-context problem.

#### September 19: The first explicit warning about gateway changes wiping authentication

Your September 19 notes warned that updating ContextForge gateway configuration without retaining existing headers could clear authentication information. Later, on September 28, a gateway rename did produce a backend authentication regression.

The historical record therefore shows both an earlier warning and a later failure of the same class.

This is exactly the kind of relationship a proper project history must preserve: an identified risk, a subsequent incident, the user correction, and the repair or unresolved outcome.

### Additional decisions recovered: September 22–30, 2026

This interval contains several further decisions that help explain the eventual monorepo and unified-application pivot.

| Date        | Owner direction or documented issue                                                                                            | Result or unresolved consequence                                                                                                                  |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| Sept. 22    | Source search must recognize both present filenames and original catalog paths, including names inside ZIP archives.           | Search was intended to eliminate dependence on remembering where files had been moved.                                                            |
| Sept. 22    | Use the available structured search and indexing capabilities rather than relying on crude recursive text searches.            | The complaint ultimately developed into tool-selection and discovery rules.                                                                       |
| Sept. 22    | Build and deploy a functioning Sources screen.                                                                                 | A Sources branch was merged and deployed, with the SuperIndex service serving as part of the retrieval infrastructure.                            |
| Sept. 23–24 | Coordinate work through documented orchestration state, domain coverage, handoffs, merge receipts, and live acceptance checks. | Multiple agent assignments existed; some implementation and deployment tasks remained blocked or incomplete.                                      |
| Sept. 24    | Respect the distinction between unrestricted Tailnet access and publicly authenticated interfaces.                             | The Intake security and UI handoffs explicitly carried the two access paths.                                                                      |
| Sept. 24    | Reuse existing agents and execution capacity rather than repeatedly creating new agents and exhausting concurrency limits.     | This became a recurring coordination requirement through October.                                                                                 |
| Sept. 25    | Improve repair workflows for damaged or truncated source material.                                                             | Recovery activities and proposed repair endpoints were developed in a branch, but merge and production activation were separate unresolved steps. |
| Sept. 25    | Add a way to identify information worth remembering or reviewing later.                                                        | A review/recall hook was reported implemented, contributing to the later Hindsight and investigation-task discussions.                            |
| Sept. 26    | Preserve existing worktrees, commits, patches, and valuable repository history during consolidation.                           | The monorepo migration recovered previously isolated work while identifying stale worktrees and build paths.                                      |
| Sept. 26    | Correct plugin/indexing instructions so current project structure and file boundaries were accurately represented.             | Stale `AGENTS.md` references and indexing scope errors were addressed.                                                                            |
| Sept. 27    | Stop ignoring the established specialized search tools in favor of recursive grep.                                             | You proposed a tool-use guard directing agents toward DuckDB, CocoIndex/`ccc`, Docstore, Memsearch, Claude Context, and Smart Explore.            |
| Sept. 27–28 | Agent-to-agent instructions are not equivalent to user authorization.                                                          | Teammates were not permitted to grant themselves new permissions or rewrite global policy through handoff messages.                               |
| Sept. 28    | Make permission classifications reflect legitimate infrastructure work.                                                        | You complained that stale automated restrictions were interrupting ordinary deployment and repair operations.                                     |
| Sept. 29    | All Docstore access should go through ContextForge.                                                                            | Client configurations were reconciled away from retired direct endpoints.                                                                         |
| Sept. 30    | Maintain one authoritative routing/preflight/Git-boundary documentation system.                                                | You wanted obsolete instructions and noisy memory entries removed so agents could recover the correct instructions quickly.                       |
| Sept. 30    | Confirm how deduplication affected the preservation of original source packages.                                               | The record explicitly identified missing per-source package reconstruction and earlier best-copy selection problems.                              |

Additional source checkpoints: `2026-09-22.md` (14:09, 18:58), `2026-09-24.md` (04:29), `2026-09-26.md` (21:16), `2026-09-27.md` (09:41), `2026-09-28.md` (04:47), `2026-09-29.md` (04:21), and `2026-09-30.md` (08:11, 14:53).

#### A significant source-preservation conflict emerged by September 30

The records describe a conflict between two approaches that had been treated as though they were equivalent:

Deduplicated content storage: Retain one good byte copy of identical files and keep references to all their known occurrences.

Original package preservation: Retain enough source-package structure, member relationships, versions, paths, and provenance to reproduce and verify the acquired source accurately.

Those are related, but they are not identical requirements.

The September 30 report stated that per-source package reconstruction had not been completed and that some best-copy choices had been based on storage location rather than the richer date-and-metadata rules you had discussed.

This matters because the October fresh-build requirement to preserve all valuable original source packages was correcting a known historical problem, not adding an unrelated new feature.

### Additional decisions recovered: October 1–7, 2026

Several of these are essential because they were explicit instructions that later agents misunderstood or contradicted.

| Date   | Decision or correction                                                                                           | Historical significance                                                                                                                                                                                                                            |
| ------ | ---------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Oct. 1 | Coolify auto-deployment was intentionally disabled.                                                              | You had already turned off automatic rebuilds for 35 applications around September 20. An agent mistakenly investigated missing webhook deployments and suggested re-enabling them. You corrected that this was deliberate manual release control. |
| Oct. 1 | Build the Case identity page using already-confirmed identities.                                                 | You wanted people, aliases, contact identifiers, extracted data, editable profiles, and an unknowns queue backed by existing authoritative records—not duplicate identities invented during UI development.                                        |
| Oct. 2 | AI chats were to go directly into Weaviate, not SurrealDB.                                                       | This was the explicit pre-pivot instruction. It governed that processing lane at the time and was superseded by the October 26 SurrealDB consolidation.                                                                                            |
| Oct. 3 | Correct the first-party versus third-party messaging classification.                                             | You established that the relevant source ownership comes from the originating device/account, not merely whether you participated in the conversation.                                                                                             |
| Oct. 3 | Automatically determine device ownership whenever source evidence is sufficient.                                 | You objected to repeatedly approving obvious imports. The system should escalate genuine conflicts, not every routine decision.                                                                                                                    |
| Oct. 4 | R2 is retired for active platform use.                                                                           | You explained that R2 still contained residual material because migration had not been completed correctly. Its physical presence did not make it an approved active storage destination.                                                          |
| Oct. 4 | Keep agent memory concise and useful, not full of agent chatter.                                                 | You distinguished durable memory from preserving the complete underlying conversation archive.                                                                                                                                                     |
| Oct. 5 | Select both the oldest credible original and the copy with the richest substantive metadata.                     | These are two separate selection criteria; neither can be replaced by choosing the file from a preferred folder.                                                                                                                                   |
| Oct. 5 | Separate Dev mode from ordinary feature flags.                                                                   | A disposable development state must not change shared Live data or roll back unrelated background changes when Dev is exited.                                                                                                                      |
| Oct. 6 | Deliver extracted, properly chunked, searchable artifacts.                                                       | You corrected an agent working on catalog mechanics rather than the requested processing results.                                                                                                                                                  |
| Oct. 7 | Keep as-lived reasoning after ingestion and use existing temporal fields.                                        | You rejected a new mandatory timestamp/discovery gate that would complicate or block processing.                                                                                                                                                   |
| Oct. 7 | Stop introducing new structures before inspecting existing implementation and data.                              | You required accounting for previously ingested records and the actual running system before making changes.                                                                                                                                       |
| Oct. 7 | Real processed AI conversations, entities, events, graph links, and created works—not just schemas or scaffolds. | You challenged completed-code claims when they had not produced inspectable, useful results from real source material.                                                                                                                             |

#### October 3 — First-party classification: a particularly consequential correction

The defect identified in `firstparty/plan.go` was selecting messages based on your participation, rather than the account or device that held the underlying source.

That meant a message originating from someone else's export could be misclassified as first-party simply because you appeared in it.

Your corrected definition was:

First-party: sourced from your own device or account.

Third-party: acquired from another person's device or account, even when the conversation includes you.

You also wanted the system to infer the source holder using sender/direction information, package metadata, backup structure, and related records. Only conflicting or insufficient evidence should require manual review.

The report identified 23,709 potentially affected messages for a proposed re-filing dry run. That figure was the reported correction scope, not proof that all those records had been repaired.

#### October 5 — Dev and Live were not interchangeable

You wanted Dev mode to operate on an isolated, disposable working state, retaining the same original source references where safe, without physically copying the entire vault.

Exiting Dev must not rewind the actual Live database or erase changes made by another process.

You separately distinguished ordinary feature flags from the Dev/Live operating mode. The records explicitly noted that some existing code still coupled case identity to operating mode incorrectly.

#### October 7 — The difference between source availability and later realization

This correction is important enough to preserve nearly verbatim in meaning:

An event's timestamp, when a source was acquired, when information was available to someone, when an agent processed it, and when someone later realized its significance are not the same timestamp.

You wanted the underlying original information ingested without a new AI-created restriction on what was allowed into the system.

The as-lived and hindsight interpretations should be generated afterward using appropriate source availability and temporal context.

This connects directly to the later SurrealDB graph, investigation timeline, and foreshadowing requirements.

### Additional decisions recovered: October 16–25, 2026

These records provide finer distinctions than the earlier summary, particularly around review controls, graph routing, and the point at which an original file becomes an operational collection.

| Date       | Owner decision or requirement                                                                                        | Status in the recovered record                                                                                                         |
| ---------- | -------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| Oct. 16–17 | Classify architecture/development history under `Propria` and actual processing/casework under `custody case`.       | Engram classification was corrected; historical misfiling was documented.                                                              |
| Oct. 17    | Correct stale architectural instructions, not just append another conflicting document.                              | A repository/Docstore/memory cleanup was verified, although subsequent October 26 decisions changed the architectural authority again. |
| Oct. 17–18 | Stop treating a selected source unit as just a folder in a filesystem.                                               | Collection/container-based review became a core UX requirement.                                                                        |
| Oct. 18    | Use Known original and Evidence candidate as distinct saved review marks.                                            | A detailed implementation contract was prepared; marks were not equivalent to evidence promotion.                                      |
| Oct. 18    | Keep Hindsight as a quick saved annotation/revisit control.                                                          | Its state was to be independent of evidence status, source identity, and Surreal selection.                                            |
| Oct. 18    | Make Send to Surreal an explicit, independent selection operation.                                                   | Selecting material was not proof it had been stored or analyzed; actual transfer required separate status and receipts.                |
| Oct. 18    | Automatically populate Timesketch from extracted source-grounded events.                                             | A manually entered timeline was not sufficient. Full integration remained open.                                                        |
| Oct. 18    | Retain relative dates, uncertain event boundaries, plans versus outcomes, and conflicting timelines.                 | Conflicts and chronology were given first-release priority.                                                                            |
| Oct. 18    | Expose original-versus-normalized fields and surrounding message context.                                            | An implementation was added to a Workbench branch; this was not full original-byte verification.                                       |
| Oct. 18–19 | Build an integrated design for the entire Workbench.                                                                 | A substantial proposed redesign package was produced, but design artifacts were not equivalent to deployed functionality.              |
| Oct. 19    | Preserve complete AI conversations, created works, branches, and attachments in a portable master.                   | A reusable source-package model was specified.                                                                                         |
| Oct. 19    | Treat one Facebook export as a parent package that may contain numerous separately navigable conversations.          | Nested logical units were discussed, without implying separate physical copies for each conversation.                                  |
| Oct. 19    | Preserve the accidental but useful Docstore helper alongside the thinking tools.                                     | Earlier unilateral rejection of that work was corrected; the feature's separate development scope was restored.                        |
| Oct. 20    | Independent tool testing must use an independently initialized approved configuration, not an unauthorized provider. | A GLM/Cloudflare test was recognized as not meeting your approval and testing requirements.                                            |
| Oct. 21–24 | Finish the narrative/source-reader workflow through existing agent assignments and one release owner.                | Bounded development and deployment receipts accumulated; complete processing remained open.                                            |
| Oct. 24    | Conflicting-account and timeline reconciliation belongs inside midpoint collection review.                           | This clarified where human correction and working interpretation must occur.                                                           |
| Oct. 24–25 | Keep downstream legal products attached to the existing source/reader contracts.                                     | A parallel legal reader or independent backend writer was not authorized.                                                              |

#### Three distinct review marks were specified

These are easy for a future implementer to conflate, so their distinctions should be preserved.

Known original meant you recognize a particular source representation as the original/canonical copy to use. It does not itself establish that the file is authentic or that its contents are true.

Evidence candidate meant an eligible item or passage should be considered in a later, governed evidence workflow. It was not approval to promote it or start full custody processing.

Hindsight meant a source or passage should be revisited with later knowledge. It could have a note and supporting links without changing the source or converting the later realization into an earlier fact.

Your October 18 specification also maintained that AI conversations and their derivatives were context, even if one of their original exports could be marked as a known original. Those older eligibility rules need explicit reconciliation with the later fresh implementation rather than being silently generalized.

#### The original-versus-hindsight example became authoritative documentation

You approved saving the intended use case in `AS-LIVED-HINDSIGHT-USE-CASE.md` in the Propria repository.

The documented example concerned an event such as a future meeting that was planned, with a later cancellation becoming known afterward.

An as-lived reconstruction should preserve what was known about the planned meeting at the relevant time. The later cancellation belongs in hindsight until the later event or information becomes available.

That behavior was approved and documented; its documentation was not proof that the complete timeline/graph implementation already worked.

#### October 19: Collections, not storage paths, became the review model

Your distinction was more precise than merely changing the label “folder” to “collection.”

A source can be physically stored in a particular B2 path, while its meaningful review units are conversations, accounts, packages, nested exports, or cross-source working groupings.

You asked how a Facebook export should be handled when the single export contains conversations with multiple people.

The resulting design direction preserved the original export as its source package while allowing individually navigable conversations and associated media to be represented as logical units with stable source links.

This did not require one physical copy per conversation or a new physical vector database collection for every Workbench collection.

Your source-placement correction also made the intake sequence explicit: find or upload material from any supported source, inspect and sort the selected complete unit, place it in its canonical B2 Case Vault home, then process and review it from that home.

### Recovered October 11–15 discussions that were missing from the journal search

A separate search of the original conversation history recovered these previously missing instructions and complaints.

| Date       | What you requested or reported                                                                                                                                                         | Documented outcome                                                                                                                                                                  |
| ---------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Oct. 11    | Sources must let you locate/upload material, inspect it, sort the selected source into its proper home, and then process it—without first completing organization of the whole corpus. | A code review found that the current interface lacked the complete placement operation and that uploads went straight into processing.                                              |
| Oct. 11    | Once a source/package is placed in its permanent home, do not keep moving it because its processing state changes.                                                                     | Source placement and processing were to be separate, with database state representing extraction and analysis progress.                                                             |
| Oct. 11    | Reconcile changes being made in other Propria conversations, clean stale documentation, and update Docstore and `AGENTS.md`.                                                           | A multi-agent plan was prepared, but an early assistant claim that agents had started was subsequently corrected: they had not actually been dispatched.                            |
| Oct. 11    | Use multiple subagents and cheaper models where suitable for reading/inventory work.                                                                                                   | This became part of the coordination approach; task delegation still required actual execution and verification.                                                                    |
| Oct. 11    | Retain working notes, theories, strategies, directions, draft material, and brainstormed ideas without forcing them into a final conclusion.                                           | Existing `StrategyNote` and related working-material concepts were identified, with source links and editing/review still needing integration.                                      |
| Oct. 13    | Conduct a substantial read-only analysis of the actual Probata implementation, without making changes.                                                                                 | The audit found rejected chunks remaining searchable, incomplete pagination causing misleading status, missing CI coverage, and cancellation UI behavior inconsistent with the API. |
| Oct. 14    | Test Probata like a human user, clicking through the actual application rather than just inspecting code.                                                                              | The first execution/handoff encountered access failures; the requested real workflow test was not established by that attempt.                                                      |
| Oct. 14–15 | Reconfigure the Propria Docstore plugin so the necessary operations were actually available.                                                                                           | The v0.9.1 baseline was accepted October 15, while ChatGPT OAuth discovery/authentication remained unresolved.                                                                      |
| Oct. 15    | Test the application aggressively, deliberately triggering errors and broken states.                                                                                                  | A set of 29 findings was consolidated into six proposed repair work packages. That report was not itself a product fix.                                                             |
| Oct. 15    | Make the failures actionable for an implementation agent, rather than issuing another diagnosis with no repair path.                                                                   | The proposed package prioritized repeated records, contradictory statuses, blocked extraction, and attribution defects.                                                             |
| Oct. 15    | Publish the TwelveLabs Propria plugin and provide an actual screen to operate it.                                                                                                      | PR #11 was reported published; media screen/backend and tests existed, but live deployment remained gated by configuration/schema requirements.                                     |

The October 14–15 user testing requests are particularly relevant. You were asking for a usability and failure-mode investigation because the application's behavior had been getting worse despite ongoing engineering work.

That explains the next change in emphasis: away from evaluating isolated code improvements and toward browser-level verification, coherent workflow states, and visible progress through real source material.

### Final decision-level supplement: October 26–30, 2026

The earlier history covered the major pivot. The following table preserves the individual corrections and implementation boundaries that were easy to lose when summarizing it as simply “move to SurrealDB.”

| Date    | Decision, direction, or complaint                                                                                        | Meaning and implementation status                                                                                                                     |
| ------- | ------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Oct. 26 | Treat the existing Propria repository and deployments as an inventory for a fresh unified Intake/Probata implementation. | The old application boundaries were not mandatory design constraints.                                                                                 |
| Oct. 26 | Preserve working internal implementations developed over previous months.                                                | Reuse parsers, schemas, algorithms, provenance, processing stages, and useful viewers; the broken orchestration did not justify deleting them.        |
| Oct. 26 | Make Synapse central to AI conversation intelligence.                                                                    | Graph extraction, historical context, and conversation structure were required functionality, not optional reflection features.                       |
| Oct. 26 | Adopt SurrealFS despite beta status.                                                                                     | Persistent workspaces became part of the target design, subject to protection of canonical source data.                                               |
| Oct. 26 | Retain both RAGFlow and Timesketch.                                                                                      | RAG/chunk inspection and full temporal investigation were separate capabilities that must both survive.                                               |
| Oct. 26 | Preserve previously selected donor capabilities.                                                                         | Every selected donor should be inspected and mapped to the integrated application rather than silently discarded.                                     |
| Oct. 27 | Use standalone DuckDB 2.0, retiring `pg_duckdb` only through a verified migration.                                       | PostgreSQL remains authoritative; DuckDB operates as an independent processing engine.                                                                |
| Oct. 27 | Use CocoIndex for monitoring and incremental source discovery.                                                           | Prefer changes-only processing over repeated whole-corpus scans.                                                                                      |
| Oct. 27 | Do not discard Dremio in favor of Polaris.                                                                               | Dremio's Spaces, folders, and virtual datasets were explicitly valuable to you for logical collections.                                               |
| Oct. 27 | Use the approved compact, expandable card model.                                                                         | Most-used information and controls should be immediately available; the full domain opens from the card.                                              |
| Oct. 28 | Prioritize functional desktop delivery rather than excessive support machinery and repeated mobile gates.                | One checkpoint explicitly acknowledged that too much effort had gone into testing infrastructure while the main desktop workflow remained incomplete. |
| Oct. 28 | Complete actual SurrealFS integration tests.                                                                             | Isolated PostgreSQL/B2/Temporal/SurrealFS tests passed; the full application cutover was still not proven.                                            |
| Oct. 29 | Put the new Unit Workspace into the existing Workbench application.                                                      | Nine-card shell deployed through the existing Homepage destination, without a second application stack.                                               |
| Oct. 29 | Finish logical package/container management before relying on the dashboard's source picker.                             | Selection, membership, placement, categories, and source-version receipts remained essential backend requirements.                                    |
| Oct. 29 | Treat previous processing outputs as historical/reference material for the fresh active-processing run.                  | Do not mark previously processed data as completed in the new pipeline without appropriate new processing and verification.                           |
| Oct. 29 | Store canonical originals in B2 and newly derived application work in SurrealDB/SurrealFS.                               | This superseded older derived-output assumptions for the fresh rebuild.                                                                               |
| Oct. 29 | Replace Portkey with LiteLLM in the active portal.                                                                       | The LiteLLM UI was reported healthy and the obsolete Portkey navigation removed.                                                                      |
| Oct. 29 | Keep regular Windows ChatGPT pointed at OpenAI; use the devbox for open-weight Codex.                                    | The workstation and OSS development environment were explicitly separated.                                                                            |
| Oct. 29 | Fix Authentik/OIDC, including callback mismatches and trusted Tailscale routes.                                          | Specific application callbacks were repaired; comprehensive platform access still needed verification.                                                |
| Oct. 30 | Consolidate Docstore tools and guidance into a more coherent plugin experience.                                          | The recorded OAuth test successfully loaded the native Docstore operations through the shortened route.                                                             |
| Oct. 30 | Restore a complete inventory of selected donor applications and assign specific audits.                                  | Synapse, RAGFlow, SurrealFS, Brain, and Taro remained active integration priorities.                                                                  |
| Oct. 30 | Use SurrealDB Studio on the devbox rather than continue relying on obsolete Surrealist.                                  | Studio installation was recorded, but complete interactive operation was not established.                                                             |
| Oct. 30 | Connect real source selection to the Unit Workspace and chunk reader.                                                    | Authenticated source/version navigation passed; fresh hosted chunk generation and complete analysis remained unverified.                              |

## Remaining historical contradictions that must not be silently resolved

These are the main areas where a future implementer could mistakenly take an older instruction as present authority.

| Apparent contradiction                                                                                  | Historically accurate interpretation                                                                                                                                                                                            |
| ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| “AI chats must never go into SurrealDB” versus “SurrealDB is the unified graph/vector/knowledge system” | October 2 prohibited Surreal for that AI-chat lane under the old architecture. October 26 changed the target architecture. The earlier prohibition remains historical, not automatically current.                               |
| “Start fresh” versus “preserve months of implementation”                                                | The intended distinction was fresh integrated workflow/application design while retaining verified, reusable internals, originals, schemas, and prior work.                                                                     |
| “One copy of identical data” versus “preserve original source packages”                                 | Byte deduplication and preservation of separate acquisition/package provenance are different requirements. Both must be satisfied.                                                                                              |
| “Use one application” versus “retain RAGFlow, Timesketch, SBV, and other donors”                        | Retain the functionality and mature implementations inside a cohesive application, rather than running a patchwork of disconnected shells.                                                                                      |
| “Collections, not folders” versus “keep canonical B2 source structure”                                  | The user-facing operational model is logical collections/units. The preserved physical source structure and source locators remain intact.                                                                                      |
| “Everything in SurrealDB” versus “PostgreSQL canonical”                                                 | The current intended division retains PostgreSQL for authoritative identities, controls, accepted membership, and receipts, while SurrealDB supplies derived operational knowledge, graph/vector functionality, and workspaces. |
| “Model memory” versus “shared agent/project memory”                                                     | INITE Brain and application memory support processing and analysis. Engram/Memsearch/Docstore also preserve project decisions, handoffs, and agent continuity; these purposes were not declared identical.                      |
| “A deployed feature is complete” versus “the user still cannot work”                                    | A passing component test or rendered card does not demonstrate a complete source-to-analysis workflow.                                                                                                                          |

## Source traceability for this reconstruction

The principal recoverable historical sources include the dated development journals, original Engram conversation records, repository decisions, and implementation handoffs.

| Source                                                  | What it establishes                                                                                              |
| ------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `2026-08-31.md` through `2026-10-07.md`                 | Earlier technical decisions, migration issues, source integrity, component failures, and direct user corrections |
| `docs/decisions/2026-09-26-monorepo-import.md`          | Repository-consolidation decision                                                                                |
| `Propria-Architecture-Cleanup-2026-10-17.md`            | October 17 architecture and documentation reconciliation                                                         |
| `AS-LIVED-HINDSIGHT-USE-CASE.md`                        | Approved temporal-reconstruction use case                                                                        |
| October 18 Workbench rebuild handoffs                   | Review marks, graphs, timeline, source-return, and inspection requirements                                       |
| October 18 current-phase case-development specification | Claim charts, chronology, assessment, contradictions, and working products                                       |
| October 26 pivot discussions                            | New storage responsibilities, donor adaptation, unified application, and five-source processing requirements     |
| October 27 unified-buildkit and GitHub planning issues  | Implementation assignments and proposed target contracts, not proof of completed implementation                  |
| October 28–30 deployment and runtime receipts           | Actual SurrealFS tests, deployed workspace behavior, source-selection tests, and unresolved integrations         |

The prior overview and this continuation together reconstruct the major directions, reversals, and documented failures from the requested period.

What remains incomplete: a line-by-line, exhaustive audit of every agent transcript, including all individual approvals, rejected proposals, superseded handoffs, and exact implementation outcomes. The earlier journals and recovered conversations provide substantial evidence, but they do not prove that every discussion from the 60-day window has been retrieved.

The most useful conclusion from the newly recovered material is that many of the October problems had already been identified in September or earlier. They include original-package preservation, source attribution, authentication routing, large-file recovery, tool discovery, agent coordination, and the distinction between a finished component and a usable application.

That recurrence—not just the final architecture choice—is an essential part of Propria's history.
