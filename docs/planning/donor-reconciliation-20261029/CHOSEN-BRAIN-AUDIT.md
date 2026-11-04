# Chosen donor audit: INITE Brain

Date: 2026-10-30. Status: source reconciliation and port boundary assessment; no application code, database, service, or deployment changed by this audit.

## Contents

1. [Decision and verified state](#decision-and-verified-state)
2. [Existing Propria implementation](#existing-propria-implementation)
3. [Feature reconciliation](#feature-reconciliation)
4. [Domain packs and extension points](#domain-packs-and-extension-points)
5. [Source plane and external indexers](#source-plane-and-external-indexers)
6. [Examples, clients, plugins, and skills](#examples-clients-plugins-and-skills)
7. [Port tasks with bounded ownership](#port-tasks-with-bounded-ownership)
8. [Verification and remaining audit limits](#verification-and-remaining-audit-limits)

## Decision and verified state

INITE Brain is an explicitly chosen donor. Its useful scope is considerably larger than the three recovered Python helpers. The strongest additional contributions are versioned predicate/domain-pack validation, external extraction candidate contracts, source revision tracking, bounded provenance traversal, and scoped retrieval. Those components can become parts of the existing Intake and Probata application. Installing the donor as another application is not a prerequisite for using them.

Preserve the recovered implementation and extend it. Do not replace Propria's graph vocabulary with Brain's seed vocabulary, equate donor facts with established evidence, introduce embedded production SurrealDB, add a separate Brain container, or install automatic session-capture hooks as an incidental dependency.

| Evidence | Verified result | Meaning |
|---|---|---|
| Retained donor pin | `5ee96b159f31d3830187c4e784bc5acbe763ba17`; package version `2.5.1`; AGPL-3.0-or-later | This audit's implementation baseline. |
| Upstream main read during audit | `8fc353d68d4af5529e395ca99062e597d04c8e35`, commit timestamp `2026-10-30T00:13:03Z` | A later revision exists; it has not been adopted. |
| Source trees | Pinned tree: 3,058 entries; current tree: 3,071; both GitHub responses explicitly `truncated: false` | Complete path inventories, not complete line-by-line audits. |
| Revision comparison | 215 current blob paths are new or have different SHAs from the pin | This is not a count of all changes: deleted paths are not included. |
| Retained Propria work | `68e829f6d4c7a7c5c533d0120eeb7662586bcf12` in `_worktrees/wb-sbv-messaging-20261026` | All three Brain helpers and the focused test file are already retained. |
| Main checkout | HEAD `410a3915fd613751ee7a7113b8b015a9e81d66d8`; recovered `investigation/brain.py` exists and is untracked | Preserve it. Do not mistake an untracked-file omission from `git diff <commit>` for lost work. |
| Semantic comparison | Python AST of recovered main `brain.py` equals the file at `68e829f6d` | Current recovered differences are formatting, not another Brain feature implementation. |
| Application caller search | No caller/import of the Brain helpers found in the searched Intake backend source | The helpers are not proven connected to a runtime route. This is not an exhaustive repository-wide absence claim. |
| Runtime verification | None performed in this audit | No Brain deployment, hosted database integration, end-user screen, or newly passing tests are claimed. |

Primary revision references: [retained donor source](https://github.com/inite-ai/inite-brain-service/tree/5ee96b159f31d3830187c4e784bc5acbe763ba17), [current upstream commit](https://github.com/inite-ai/inite-brain-service/commit/8fc353d68d4af5529e395ca99062e597d04c8e35), and [retained Propria commit](https://github.com/Cursedpotential/propria/commit/68e829f6d4c7a7c5c533d0120eeb7662586bcf12).

The project boundaries carried into this assessment are: originals in the canonical B2 Case Vault; the existing catalog remains active for finding sources; derived application content in the hosted SurrealDB deployment, exposed through SurrealFS; one cohesive application; no new containers. The later discussion reopened some PostgreSQL custody/record retention wording. This document does not settle that ambiguity or authorize a database purge. It also does not reopen the separate agent-memory product lane.

## Existing Propria implementation

The implementation to retain is `modules/Consignatio/Intake/backend/src/casebible_index/investigation/brain.py`:

| Symbol | What it actually does | What it does not implement |
|---|---|---|
| `select_fact_centric`, current line 18 | Flattens already retrieved entity buckets, selects the globally highest-scoring facts within a bounded budget, rebuilds entity buckets, preserves fact dictionaries and entity priority, and limits returned entities. | No database search, embedding, graph walk, scoring model, ACL lookup, or source extraction. |
| `visible_at`, current line 48 | Applies explicit knowledge-time and validity-time checks to supplied rows. Rejects naive timestamps. Preserves unknown validity bounds. | Not the donor's complete SQL `buildBaseWhere`; no user/case scope, predicate, stale-version, PII, or contested-state filter. |
| `competing_assertions`, current line 89 | Groups stored rows by entity, predicate, and qualifiers; returns groups already marked `competing`, preserving alternatives with `resolved: false`. | Does not detect contradictions from text, score truth, close intervals, resolve disputes, or write facts. |

The first two derive from `src/search/internals/fact-centric.ts` and `where-builder.ts`. The third is a conservative Propria presentation helper, not a port of Brain's fact resolver. Keep this distinction in UI and API descriptions.

The recovered file and retained commit contain the same three functions. The retained focused suite has Brain checks named `test_brain_does_not_infer_factual_contradiction_from_text` and `test_brain_as_lived_fence_uses_recorded_at_and_known_at`. The wider file also exercises Taro and the historical graph adapter. It exists in the retained worktree; it is not present at the same path in the current main checkout. Historical “19 passed” is a prior checkpoint, not a fresh result from this audit. In particular, the historical suite's Neo4j graph assertions do not establish the owner's current hosted-Surreal-only graph direction.

The existing neighboring `investigation/taro.py` reads an exact source/version/generation and preserves source pins and locators. That is a suitable input boundary for a Brain-derived reader. Its bounded literal search is not Brain semantic retrieval. Its reduced display records omit `native`, while `explicit_assertions` needs `native.assertion.source_spans`; therefore do not chain the reduced display output into assertion extraction and expect full candidate data to survive.

The established graph requirements remain [37 graph families / 432 unique predicates](https://github.com/Cursedpotential/propria/blob/main/docs/planning/workbench-rebuild-20261018/references/graph-vocabulary.md), with [source-linked extraction and review lifecycle](https://github.com/Cursedpotential/propria/blob/main/docs/planning/workbench-rebuild-20261018/EXTRACTION-GRAPH-AND-LIFECYCLE.md). Brain's pack identifiers must map to that vocabulary rather than silently replacing it.

## Feature reconciliation

Evidence labels below are deliberate: **source inspected** means the relevant implementation or specified portions were read; **documentation inspected** means the donor describes the behavior but its full implementation was not verified here; **path identified** means only its presence was established. “Adapt” is an integration recommendation, not a completed port.

| Capability | Donor implementation and evidence | Existing Propria overlap | Reuse / adapt / exclude / gap |
|---|---|---|---|
| Global fact selection | `selectFactCentric`, `src/search/internals/fact-centric.ts`; full small module inspected | `brain.select_fact_centric`, AST-equivalent retained recovery | **Reuse existing port.** Add an actual scoped reader caller; do not rewrite this helper. |
| Temporal visibility | `buildBaseWhere`, `src/search/internals/where-builder.ts`; temporal and scope branches inspected | `brain.visible_at` | **Adapt contract.** Donor uses `validUntil`; local helper uses `validTo`. Keep knowledge-time and valid-time controls distinct. |
| Hybrid retrieval | `SearchRetrievalService.runRetrievalStage`, `runRelationLegStage`, `runSegmentLegStage`; orchestration inspected | No corresponding Brain pipeline in recovered helper module | **Adapt later within existing retrieval.** Donor takes a scoped hosted `Surreal` handle; vector and lexical legs use a shared base filter. Hybrid mode reports vector degradation; vector-only still fails. Do not create another retrieval service/container. |
| Ranking, graph expansion, backfill | Retrieval class inspected; `docs/architecture.md` describes fusion, PPR, rerank, entity backfill and identity reattribution | Existing graph contracts and vocabulary, not a proven Brain pipeline | **Partial source audit.** Inspect individual legs, fusion, scoring, PPR, backfill and identity handling before porting. Do not inherit identity merges as facts. |
| Multi-hop search | Architecture docs describe seed/subset/intersection/union hops and supporting fact IDs | No implementation found in the three helpers | **Retain as a later capability.** Needs bounded plan execution and a source-pinned supporting chain; planner/executor not audited here. |
| Citation-bearing synthesis | Architecture docs; `src/synthesize/synthesize.service.ts` path identified | No equivalent in recovered Brain module | **Adapt after retrieval.** Preserve supporting IDs and fail-closed unsupported-answer behavior. Exact generator/verifier code remains to inspect. Do not equate an LLM verifier with evidentiary validation. |
| Predicate registry and packs | `DomainPackManifest`, `validatePack`, `assembleSeed`, `composePredicateId`; contracts and validation inspected | Existing Propria graph vocabulary must remain authoritative for accepted names | **High-value port.** Versioned extraction rules, collision validation and explicit pack-to-Propria predicate mapping. Not wholesale seed installation. |
| Extraction profiles and fixtures | Manifest and validation dispatch; legal extraction examples and fixtures inspected | Existing parser/generation identity and assertions | **Adapt.** Attach extractor, pack version, model/settings and source pin to derived candidates. Use fixtures as examples, not proof of live extraction. |
| External candidate intake | `ExternalCandidatesService.submit`, binding/shape/source-version/claim validation and grounding portions inspected | Existing native parser/context and Temporal work provide the integration boundary | **High-value adaptation.** Accept candidate batches through existing processing, scoped to selected unit/version/generation. Donor service DI and tables are not drop-in. |
| Grounding checks | `groundExternalBatch`, `src/documents/candidate-grounding.ts`; full module inspected | Source locators, original source pins, `source_spans` | **Reuse algorithm with stronger local contract.** Presence of a name/object in text is not support for a predicate or relationship; retain exact spans and reject missing source references. |
| Provenance closure | `walkProvenanceClosure`, `harvestGrounding`, `collectChildren`, `collectEdges`, `admitEdgeChildren`; full module inspected | Existing exact-source reader and source locator contracts | **High-value port.** Bounded breadth-first traversal, batched reads, cycle termination and truncation flags. Adapt record/table IDs and independently fence edge targets. |
| Explicit competing assertions | Local conservative grouping; donor conflict-policy and scoring source inspected | `brain.competing_assertions` already preserves alternatives | **Reuse local behavior.** Candidate comparison can assist review; do not adopt automatic factual winner selection. |
| Conflict supersession and trust scoring | `src/ingest/conflict-resolver.ts`, `scoreFact`, `recencyWeight`, `SOURCE_TRUST`; policy/scoring inspected | No equivalent write behavior in local helper | **Exclude automatic adjudication from this port.** Donor source weights are application-specific and even rate assistant messages above human inbox messages. They are not Propria evidence weights. |
| Scenes and state projections | `ScenesService.getScene`, `listScenes`, `currentSceneWorld`; selected read/fence paths inspected | Selected-unit workspace can eventually display derived summaries/events | **Adapt read surface first.** Store generated scenes as traceable derived products; scene generation/composition not audited here. |
| Beliefs and consolidation | `BeliefsService.getBelief`, `listBeliefs`; selected read/fence paths inspected | No Brain belief writer in recovered module | **Deferred agent-memory lane.** Do not promote case assertions into agent beliefs or assume distilled text is nonsensitive. |
| Source connection/catalog separation | `Connector`, item/delta types and `SourceSyncService.sync`; contract and run paths inspected | Existing original catalog, source/version identities and placement | **Adapt onto existing catalog and workers.** Useful provider/revision/ACL/shape boundaries. It does not create a canonical B2 unit by itself. |
| Connector integrations and OAuth | Source-plane documentation and source paths; most connector implementations not read | Existing service integrations and remote access | **Per-connector audit outstanding.** No claim that every connector is safe or portable. Reuse only needed connectors after examining credentials, paging, revisions and deletion semantics. |
| Raw media and processors | Legal pack's media declarations; manifest and source-plane docs | Existing native parsers and original-byte/range reader | **Map capabilities to existing parsers.** Do not create duplicate media stores. Declaration alone does not prove a working OCR adapter. |
| SDK and framework tools | `Brain`, `BrainStore`, `brainTools`; client methods, store interface and full tool declarations inspected | Existing backend/API and tool gateway | **Adapt interface, not public endpoint defaults.** SDK expects Brain REST endpoints, not a raw SurrealDB URL. Preserve provenance omitted from the donor's compact recall-tool output. |
| MCP transport | `createBridgeServer`, `downstreamCapabilities`, `registerSamplingPassthrough`; bridge inspected | Existing ContextForge/MCP exposure | **Reference implementation for existing gateway.** No second MCP application required; avoid enabling upstream sampling/model execution implicitly. |
| Memory files | `BrainStore` implementation; memory-tool README | SurrealFS is the chosen view of database-backed derived works | **Deferred memory integration.** Brain's `/v1/memory-files` is a distinct REST contract, not SurrealFS. No evidence that the two are interchangeable. |
| Background jobs | Architecture docs describe a Surreal-native leased queue | Existing Temporal orchestration | **Reuse existing Temporal.** Carry work identity, retry, heartbeat and idempotency semantics into activities; do not add a competing job scheduler. Donor queue implementation not audited here. |
| Dreams, dedup and automatic resolution | Architecture docs describe automatic `identity_of` edges and superseding aged competing assertions | Source-linked assertions must remain qualified | **Exclude automatic case-evidence mutation.** Preserve useful suggestions only if later implemented as reviewable candidates. No dreams worker port proposed. |
| Tenant lifecycle, erasure, admin marketplace | Data-model/domain-pack docs; service-specific architecture | Existing case/unit boundaries and administration | **Exclude donor application scaffolding from direct reuse.** Do not create a database per unit merely because donor creates a database per company. Do not import destructive forget/cascade behavior. |

The retrieval and temporal source references are [fact selection](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/search/internals/fact-centric.ts), [query constraints](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/search/internals/where-builder.ts), and [retrieval orchestration](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/search/search-retrieval.service.ts). Broader pipeline descriptions come from [architecture](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/docs/architecture.md), not a claim that all those stages were source-audited.

### Temporal and permission details that must survive adaptation

Donor historical `asOf` is primarily a valid-time query. Its query builder explicitly does not add a `recordedAt` cutoff merely because `asOf` is present. Propria's explicit `known_at` query is a different, useful question: what was known at that time. Keep both axes, map `validUntil` to the accepted local field, and specify whether unknown bounds are allowed. Do not “fix” the local helper by silently removing its knowledge-time fence.

The donor documentation says its database-level PII permissions are inert for the privileged `brain_caller` system user; actual filtering occurs at the application layer. Therefore copying its schema or running as a system account does not establish case/unit isolation. Scope filters must apply before every source, assertion, edge, provenance and content read. The helper's timestamp check alone is insufficient. See [architecture, permission caveat](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/docs/architecture.md#notable-design-points).

`walkProvenanceClosure` expects an already authorized root, applies its callback to fetched child facts, and drops invisible subtrees. Its edge callback is caller-supplied; returned edge records are collected before child fact visibility filtering. A Propria adapter must authorize edge endpoints or suppress identifying edges to hidden records. The algorithm also accepts the first well-formed character span per episode; that is not verification against the original text. Preserve Propria's potentially multiple exact spans instead of silently reducing them. See [provenance closure source](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/facts/provenance-closure.ts#L316).

## Domain packs and extension points

The actual builtin list is **only `CODE_MEMORY_PACK`** at the audited pin. The other first-party packs are distributable and installed per tenant; they do not automatically seed every database. The file comment mentioning future runtime installation is stale relative to the larger implementation/docs, so the exported arrays and actual runtime callers must take precedence over that comment. See [pack index](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/ai/domain-packs/index.ts#L14).

The source tree contains these pack modules: `code-memory`, `file-memory`, `web-memory`, `mail-memory`, `chat-memory`, `crm-memory`, `relationship`, `legal`, `real-estate`, `fintech`, `medical`, `insurance`, and `hr`. Only the legal pack was inspected in detail here. Their existence is not approval to install all of them.

| Extension | Concrete donor contract | Propria treatment |
|---|---|---|
| Predicate definitions | Local IDs, semantics (`append_only`, `single_active`, `bitemporal`), PII class and datatype validation; composed IDs use `<pack>__<local>` | Preserve established Propria names. Maintain an explicit mapping and collision checks; do not prefix or rename all 432 predicates implicitly. |
| Extraction profile | Guidance, few-shot examples and profile validation | Reuse structure to version domain instructions independently from parser code. Profiles produce candidates with source spans. |
| Evaluation fixtures | Text plus expected facts; legal pack has five concrete fixtures | Reuse small fixture format. Add only cases that verify a changed behavior, then validate an actual selected source live. |
| Seed documents | Bounded count and text sizes | Reference material only; do not seed demonstration evidence into fresh Intake/Probata data. |
| Integrity and upgrades | Manifest checksum, signature and upgrade helpers exported; docs describe immutable versions and yanking | Useful design, but checksum/signature/upgrade implementation bodies remain unaudited. Do not claim signature verification from manifest presence. |
| Indexer descriptor | Virtual/dedicated/external modes, relevance and dedicated settings | Map to existing worker/Temporal execution; no new donor deployment. |
| Pack MCP tools | At most eight declarative or external tools; validation and consent structure | Reuse allowlisted declarations with existing tool authorization. Do not treat a signed manifest as authorization to call arbitrary external endpoints. |
| Memory model | Scene/state/attention/verification/retention/media declarations | Separate case-derived scene configuration from the deferred agent-memory product. Do not apply automatic retention hints to originals. |
| Sources | Native/MCP/external source kinds; document/conversation/binary/structure shapes; content and deletion policies | Map to catalog categories, unit/source identity and existing processing. Connector type is not itself the unit semantic category. |
| Marketplace and paid access | Registry/distribution and commercial features described in docs | Not required for Propria pack validation. Do not import a marketplace, billing, public accounts or another admin app. |

Primary contracts: [manifest](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/ai/domain-packs/manifest.ts), [validation and assembly](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/ai/domain-packs/validate.ts), and [domain-pack documentation](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/docs/domain-packs.md).

### Legal pack: useful pattern, not the project's custody ontology

`LEGAL_PACK` is version `0.4.0`. Its five predicates are `governed_by`, `party_to`, `obligation`, `effective_from`, and `terminates_on`. Its examples concern contracts, governing law, parties, deadlines and termination language. Its matter/agreement/obligation state models are generic legal/business models. They do not implement the project's parenting interactions, contradictions, alternative explanations, chronology or all existing graph families.

Reuse its emphasis on verbatim legal language and explicit dates as a profile-authoring pattern. Do not import its state names as legal conclusions, or assume “breached,” “judged,” or similar states are established because an extractor emits them. Source-linked allegations and review status remain explicit.

There is a concrete comment/source discrepancy: lines 203–210 say OCR is deliberately absent, but the actual `processors` array includes `image_ocr` at line 220. The executable declaration wins; adapter availability still requires verification. The pack omits `rawEvidence`, intentionally denying raw-serving permission in the donor. Propria already needs authorized original-file reopening, so adopt its explicit permission concept rather than blindly inheriting the denial. See [legal pack source](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/ai/domain-packs/legal.pack.ts#L202).

## Source plane and external indexers

### Source plane is a connector/catalog pattern, not a unit-placement solution

The donor distinguishes a connection from a source item and from derived facts. A source item is keyed by its connection and external identity; it keeps observed revision separately from fetched revision, provider ACL groups, original URI, shape, and fetch/index status. That is useful for preserving occurrences when identical content exists at different locations.

`Connector.enumerate` yields upserts, gone events and checkpoints. `fetch` obtains one item in a typed shape. Optional operations include search, watching and principals. `SourceSyncService.sync` handles full/incremental scans, bounded enumeration, changed-item fetching, deletion policy and checkpoint bookkeeping. It skips linked-mode connections and agent-host connections in the server worker. Feeds that only return new items are not treated as full listings, avoiding a false “everything old disappeared” interpretation. These behaviors were inspected in [connector contracts](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/source-plane/connector.ts) and [sync implementation](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/source-plane/source-sync.service.ts#L59).

Important adaptations:

- Keep the original catalog active. Add or map connection/revision metadata without copying it into a second autonomous catalog.
- Preserve unit membership and package boundaries through the existing placement service. A Brain source item is not equivalent to a Propria unit container; no canonical B2 move is implemented by the inspected sync class.
- Keep “gone at provider” separate from “delete original.” The owner's preservation policy forbids turning a missing source listing into deletion of originals or retained case content.
- Review fetch-budget resumption before reuse. The inspected loop stops when budget is consumed; the same sync can still record a successful checkpoint. The class alone does not prove that unfetched changed items will be retried correctly by another path.
- Preserve useful per-item failure status. `summary.failed` can increase while the overall run reaches `succeeded`; a single green run indicator must not hide failed imports in Propria.
- Provider-principal sync runs after items and throws on failure. That provides an error signal, but does not by itself establish atomic visibility during the interval before ACL synchronization. Bind publication to Propria's authorization state.

The documentation names server connectors for local files, S3, URLs, MCP, Google Drive, OneDrive, Dropbox, Gmail, IMAP, Slack, Telegram, GitHub, GitLab, Notion, Confluence and several CRMs/record sources. These are **available donor candidates**, not individually source-audited integrations. This report does not add them all to the implementation queue. See [source-plane documentation](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/docs/source-plane.md).

### External extraction provides a useful boundary for existing workers

The documented work identity is `(document, pack ID, pack version)`. Claims and run IDs prevent unrelated or expired workers from committing to another run; source-version stamps distinguish derivations from different upstream states. `ExternalCandidatesService.submit` checks key/pack binding, shapes, source version and claim fields, then grounds candidates against source text. Pending work and candidate acceptance are distinct from final fact commit. See [protocol](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/docs/indexer-protocol.md) and [candidate service](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/documents/external-candidates.service.ts).

For Propria, extend the work identity to the existing matter/unit/occurrence/provider-version/generation pin. Run extraction through existing Temporal activities and existing parser/donor workers. Preserve idempotency and leases, but do not install a parallel Brain poller or job scheduler.

`groundExternalBatch` normalizes source text, removes ungrounded entities, remaps entity indexes, rejects facts with absent objects, and removes relations whose endpoints were dropped. It does **not** establish that the source supports a relationship merely because both endpoints appear. Grounded candidates must retain verbatim spans and attribution; a passed containment check must not promote a disputed assertion into accepted fact. See [grounding module](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/src/documents/candidate-grounding.ts#L37).

The actual final `candidate-commit.service.ts` implementation was not audited in this pass and changed between the retained donor pin and current main. It is a required narrow follow-up before borrowing write behavior. The service's existence is not proof that it obeys Propria's review and source-preservation rules.

## Examples, clients, plugins, and skills

There is no separately named cookbook path in the complete pinned tree search. Practical examples and integration guidance do exist. They must be evaluated individually rather than describing the donor as “three functions” or assuming every example is production-ready.

| Surface | What was inspected | Reconciliation |
|---|---|---|
| `examples/reference-indexer.ts` | Runnable one-pass Node reference; extraction example and protocol calls | Reuse request/workflow shapes. Its small regex extractor is a demonstration, not a useful case extractor. Do not run its demo extraction against originals as an acceptance test. |
| `examples/sdk-quickstart/index.ts` | Full quickstart: remember demo content, wait, recall, synthesize, timeline | Useful API sequence. It writes invented sample content; do not use it to populate the fresh application. |
| `clients/brain-sdk/src/client.ts` | `Brain.remember`, `recordFact`, `recall`, `answer`, `timeline`, `entity`; request boundary and options | A REST client, not a database adapter. Public default is `https://brain.inite.ai`; adaptation must require the approved local application route. |
| `clients/brain-sdk/src/tools.ts` | Full four-tool wrapper | `recall_memory`, `answer_from_memory`, `remember`, `memory_history`. Compact recall returns statement/time/status but omits important fact/source provenance fields. Preserve IDs, source pin, locator, attribution and review state in Propria tools. |
| `clients/brain-sdk/src/store.ts` | Structural LangGraph-style `BrainStore`: get/put/delete/search/listNamespaces | Targets Brain memory-file REST routes; not verified as a full drop-in `BaseStore` across library versions. Deferred agent-memory lane; not a replacement for SurrealFS. |
| `clients/brain-mcp/src/bridge.ts` | Full bridge | Mirrors upstream tool/resource capabilities and supports reverse sampling when the harness advertises it. Reuse capability-handling ideas in the existing gateway, not a duplicate MCP service. |
| `clients/brain-mcpb/README.md` | Full desktop-extension documentation | A bundled version of the stdio shim. Optional client packaging, not required for the web workspace. Bundle code/build not audited beyond path/revision presence. |
| `clients/brain-agent/README.md` | Full local-agent documentation | Supports file/git/stdio-MCP/database source reads, roots/globs, redaction and checkpoint sync. Uses another resident service on macOS/Linux; Windows service manager is not implemented. Reuse only needed connector internals after source review; existing Kasm/Windows worker path remains. |
| `clients/brain-memory-tool/README.md` | Full documentation | Implements an Anthropic memory-file command surface over REST; client-side read-modify-write. Not verified for concurrent edits or mapped to SurrealFS. Deferred, not installed. |
| `plugins/inite-brain/.mcp.json` and `hooks/hooks.json` | Full configuration | MCP points to the public donor endpoint. Hooks recall at session start and capture before compaction/end. Do not install these by default into this project. |
| `plugins/inite-brain/README.md` | Full feature and transmission documentation | Six skills: recall, search, write, bitemporal reasoning, conflict handling, setup. Live mod also recalls each prompt and adds `/brain`. Individual skill bodies, hook implementation and mod behavior were not source-audited here. |

Client references: [SDK](https://github.com/inite-ai/inite-brain-service/tree/5ee96b159f31d3830187c4e784bc5acbe763ba17/clients/brain-sdk/src), [MCP bridge](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/clients/brain-mcp/src/bridge.ts), [reference indexer](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/examples/reference-indexer.ts), [SDK example](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/examples/sdk-quickstart/index.ts), and [plugin](https://github.com/inite-ai/inite-brain-service/tree/5ee96b159f31d3830187c4e784bc5acbe763ba17/plugins/inite-brain).

The plugin docs say capture sends the user's messages rather than assistant replies/tool output, and hooks can fail silently. That is a donor privacy/operation policy, not the project's retention rule or proof of reliable ingestion. Propria keeps AI conversations attributed as context and preserves work products; adopting this plugin wholesale would not fulfill that requirement. No plugin, hook or local-agent service was installed by this audit.

The local-agent docs describe secret redaction before transmitted source content. Redaction is useful for selected derived views, but modifying source text before it becomes the only stored copy would conflict with exact original preservation. Keep immutable originals, record any redaction as a separate derived transformation, and do not use `mtime:size` as a substitute for the source hash/version contract. See [agent documentation](https://github.com/inite-ai/inite-brain-service/blob/5ee96b159f31d3830187c4e784bc5acbe763ba17/clients/brain-agent/README.md).

## Port tasks with bounded ownership

These are concrete next implementation boundaries, not claims that they have run. Use one existing worktree chosen after reconciliation. Preserve recovered files and licenses before integration. Each task needs a small output and a reader-visible acceptance result; avoid another broad “integrate Brain” assignment.

| Task | Exact source/target ownership | Deliverable and completion evidence |
|---|---|---|
| B0 — retain and expose existing reader | Existing `investigation/brain.py`; one explicit caller in the existing context/investigation API; retained Brain-focused tests only. Do not modify Taro or graph storage in the same task. | Keep AST-equivalent helper behavior. Read actual stored assertions under a full source pin; show known-time/valid-time and explicit competing groups through an existing route. No synthetic claims or invented retrieval scores. |
| B1 — pack contract and predicate mapping | Source: `domain-packs/manifest.ts`, `validate.ts`, `index.ts`, legal profile as example. Proposed target: one `investigation/brain_packs.py` module and a reviewed vocabulary mapping artifact. | Validate duplicate IDs, versions and allowed predicate mappings. Map to existing graph families without replacing vocabulary. Store pack/version provenance with derivations in hosted Surreal. No marketplace, tenant bootstrap or installation UI. |
| B2 — candidate validation adapter | Source: `candidate-grounding.ts` and validated portions of `external-candidates.service.ts`; inspect final commit service before any writer port. Proposed target: `investigation/brain_candidates.py` plus the existing processing activity call site, assigned to the same worker. | One real parser/donor batch carries unit/source/generation/pack identity and exact spans. Reject wrong-source or ungrounded items visibly. Persist unreviewed candidates without automatic supersession or final-fact promotion. Use existing Temporal retries/idempotency. |
| B3 — provenance closure | Source: `facts/provenance-closure.ts`. Proposed target: `investigation/brain_provenance.py` and one existing hosted-Surreal store read method. Do not overlap B0's route file until integration. | Bounded batched traversal returns exact source links, all retained relevant spans, truncation flags, and no hidden edge endpoints. Selecting a derived assertion opens its actual original location in the existing reader. |
| B4 — source revision adapter | Source: `source-plane/connector.ts` and `source-sync.service.ts`; inspect only the required concrete connector next. Target existing catalog/placement/worker adapter, not another catalog application. | Selected package retains provider occurrence/version/hash and unit membership; changed revisions reprocess idempotently; failed/deferred items remain visible. Verify canonical placement through the existing service, not the donor source-sync status alone. |
| B5 — retrieval completion | Source: inspected retrieval orchestrator plus a bounded follow-up on legs/fusion/fences. Target existing retrieval provider and a single adapter module; preserve B0 helper. | A real query returns source-linked stored assertions, with explicit degradation if vector retrieval fails. Apply case/unit/source/PII/time fences before ranking. Prove against selected hosted records before UI claims. |
| B6 — SDK/tool presentation | Source: SDK tool types and MCP bridge. Target existing ContextForge tool handlers; no new service or plugin installation. | Read tools return IDs, source pin, locator and review state. Errors are distinguishable from empty results. Public donor URLs and automatic session writes are absent from the chosen integration path. |

B1 and B3 can be prepared independently after the exact record contract is fixed. B2 must wait for the narrow candidate-commit audit; B5 must wait for the retrieval-leg audit. B4 belongs with the existing Intake placement work, and does not block documenting Brain's other selected capabilities. B6 follows stable backend responses. Scene read projections, multi-hop and synthesis remain explicit later capabilities; memory beliefs, capture hooks and automatic dreams are outside this current port.

Do not dispatch all seven coding tasks simultaneously. They describe file boundaries for small successive assignments. Integrating one real source-pinned path and verifying it live is preferable to accumulating unused helper modules.

## Verification and remaining audit limits

### What was actually checked

- Public upstream commit metadata and both complete recursive tree responses.
- Pinned implementation contracts and selected concrete source paths listed throughout this report.
- Full small implementations for fact selection, candidate grounding, provenance closure, SDK tool wrappers and MCP bridge; larger modules were inspected by relevant method/branch rather than exhaustively.
- Domain-pack manifest, validator entry points and collision assembly; the legal pack's complete source, including its contradictory OCR comment/declaration.
- Source sync's main control flow, item delta handling, fetch budget, checkpoint and principal sync behavior.
- Donor architecture/data-model descriptions and the named example/client/plugin documentation.
- Retained Propria source and focused test source; current recovered Brain file existence/untracked status; AST equality with retained `68e829f6d`.

No application tests, upstream donor tests, containers, migrations, credentials or live data writes were executed for this audit. Existing test names and prior checkpoint counts are source/history evidence only. This report is not a “full donor integrated” receipt.

### Required narrow follow-ups before affected ports

1. **Candidate writer:** inspect `candidate-commit.service.ts`, transaction boundaries, source-version drift handling and actual record contract. It changed upstream after the retained pin.
2. **Retrieval:** inspect selected legs, fusion/scoring, edge fence, backfill and reranker/identity handling. PPR, retrieval profile and `search.service.ts` changed after the pin.
3. **Pack integrity:** inspect checksum/signature/upgrade, memory-model validation and source-consent implementations before exposing install/update operations. Registry's latest commit concerns paid-pack access; commercial behavior is not needed for Propria.
4. **Required source connector only:** examine actual source, credential handling, paging, revision/hash and retry semantics. The source-plane documentation is not proof for every connector.
5. **Scene/asset processors:** inspect composer/promoter and actual enabled OCR/media adapters before displaying generated scenes or claiming media capability. A manifest declaration is insufficient.
6. **Hooks/skills, if the owner later chooses that lane:** review individual skill instructions and hook/mod implementation. Their existence and README features are recorded; they are not adopted.

The comparison against current upstream is intentionally conservative. Among inspected source paths, many core modules are unchanged, but candidate commit/extraction orchestration, entity/fact ingest, selected retrieval modules, code-memory pack, webhook schemes and the live plugin mod changed. Keep the retained pin for reproducible ports until each required change is reviewed. Do not silently upgrade the donor during reconciliation.

The final acceptance for a Brain-derived feature is a live application path: select a real unit and exact source version; retrieve a stored derived assertion; inspect its status and time fields; follow its provenance to actual content; and confirm the same hosted records remain visible after another request. Source inspection, a passing fixture, a package install or a healthy container cannot substitute for that journey.
