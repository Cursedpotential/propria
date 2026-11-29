# Reader extraction: docs/reviews (minus docstore-publication-20261128, five-audit-status-20261128), docs/transcripts, docs/pending-review/ONTOLOGY-ADVICE-ASSESSMENT-20261026.md

Reader: read-only extraction, 2026-11-29. Base dir: `E:\AI_Workspace\Projects\Propria\docs\`. Paths below are relative to it. Line numbers are the Read-tool line numbers of the file.
Rule applied: reviews = who=agent unless the text quotes or attributes the owner (Matt / "owner"). External-model text is never an owner ruling. Agent proposals are not upgraded. Where an agent restates an owner rule without quoting, who=agent(cites owner) and the owner attribution is shown in the quote.
Count note: the brief said 10 files in `2026-11-15-vocabulary-alignment\`; the directory holds 9 (A, A2, B, C, D, E, F, G, H). No file was skipped.

Columns: source file:line | date | who | kind | verbatim or tight quote | topic tag

---

## 1. pending-review/ONTOLOGY-ADVICE-ASSESSMENT-20261026.md  (Codex GPT-6, read-only review; "records findings, not new owner decisions")

| source:line | date | who | kind | quote | tag |
|---|---|---|---|---|---|
| ONTOLOGY-ADVICE:12 | 2026-10-26 | agent | contract | "accepted bounded roles already exist" for LangGraph: DECISION_LOG D-143/D-144; "Earlier answer's 'possible design to evaluate' understated that decision" | langgraph-roles |
| ONTOLOGY-ADVICE:13 | 2026-10-26 | agent | contract | Multi-pass behavioral analysis is "core product purpose" (PROJECT_CANON lines 67-83; custody-analysis-20261007 behavioral taxonomy + investigation state machine); implementation completeness separate | behavior-multipass |
| ONTOLOGY-ADVICE:14 | 2026-10-26 | agent | contract | Existing source-defined vocabulary catalog: 37 families, 78 core types, 462 family edge entries, 432 distinct predicates (graph-vocabulary.json, sha256 3a38ce9c...); "Not deployable DDL" | vocabulary-catalog |
| ONTOLOGY-ADVICE:15 | 2026-10-26 | agent | contract | Graph routing: "broad Neo4j candidates, explicit selected Surreal analysis, later separate evidence promotion; AI remains context" (GRAPH-ROUTING-AND-HINDSIGHT.md; D-145). Surreal inclusion != evidence promotion | graph-routing |
| ONTOLOGY-ADVICE:16 | 2026-10-26 | agent | contract | Retained relationship extraction: 32-predicate subset, literal source support, unreviewed assertions (U12 retained_claims.go); "Not verified live" | relationship-extraction |
| ONTOLOGY-ADVICE:17 | 2026-10-26 | agent | acceptance | Full graph/behavioral journey deployed+accepted is UNVERIFIED; U12 Oct 24 receipt says module_complete=false, deployed=false | acceptance-gap |
| ONTOLOGY-ADVICE:25 | 2026-10-26 | agent | requirement | Red-team: GPS query must not match all GPSCoordinate nodes in a claim window "without person/device attribution or location comparison" | geo-attribution |
| ONTOLOGY-ADVICE:26 | 2026-10-26 | agent | requirement | Behavioral aggregation must not mix a PG message and an AI retelling in supporting_evidence_refs (inflates independent support) | independence |
| ONTOLOGY-ADVICE:27 | 2026-10-26 | agent | requirement | Do not replace reified allegations with direct SUBSTANTIATES/TRIANGULATED edges or set "verification by database origin" (narrative candidate must not become factual through projection) | reification |
| ONTOLOGY-ADVICE:28 | 2026-10-26 | agent | requirement | Append-only ledger claims ("immortal", 30-second rebuild) unsupported without cross-store transaction, crash recovery, checkpoint, replay verification | ledger |
| ONTOLOGY-ADVICE:32 | 2026-10-26 | agent | requirement | Useful kept ideas: division among "originals, canonical structured records, searchable context, broad graphs, selected analysis and durable exports"; hierarchical extraction; controlled vocabularies | layering |
| ONTOLOGY-ADVICE:36-38 | 2026-10-26 | agent | requirement | Pre-mortem: do not replace existing vocabulary/orchestration with generic design; iterative summaries must return to source episodes and contradictory material; source-level fixtures are not deployed end-to-end analysis | design-risk |
| ONTOLOGY-ADVICE:43 | 2026-10-26 | agent | acceptance | Implementation-completeness test (not run): "real selected-source extraction -> broad Neo4j assertion readback -> explicit selected Surreal readback -> behavioral finding -> exact source reopening" | e2e-acceptance |
| ONTOLOGY-ADVICE:47-50 | 2026-10-26 | agent | requirement | Verdict PARTIAL / FAIL "for using it as a Propria implementation specification as written"; would change verdict: "a current end-to-end receipt establishing the exact deployed source/model, graph mapping, selected Surreal persistence, bounded analytical execution and source reopening" | readiness |
| ONTOLOGY-ADVICE:52 | 2026-10-26 | agent | requirement | "map the existing vocabulary and behavioral definitions to explicit executable adapters and acceptance cases. Do not reopen accepted framework choices or create an alternate canonical ledger by assumption." | next-work |
| ONTOLOGY-ADVICE:21 | 2026-10-26 | agent | requirement | "local presence must not be represented as publication" (local U12 file 404 on GitHub) | publication-honesty |

## 2. reviews/review-2026-10-19-1851.md  (agent code review of unstaged changes; no owner text)

| source:line | date | who | kind | quote | tag |
|---|---|---|---|---|---|
| review-1019:14-21 | 2026-10-19 | agent | requirement | bucket_objects_load.py: stream objects.tsv into psql instead of reading whole TSV into SQL string (OOM at 500k-1M objects); use parameterized/dollar-quoted literals, not `replace("'", "''")` | casebible-load |
| review-1019:27-43 | 2026-10-19 | agent | requirement | flow_docs.py process_contextual_chunk: only pass `**derived` when row_type is ContextualChunkRow (TypeError otherwise) | docstore-flow |
| review-1019:46-54 | 2026-10-19 | agent | requirement | Make `operationScanBudget` a PreviewHTTPHandler field, not a mutable package global (data race) | proffer-preview |
| review-1019:57-59 | 2026-10-19 | agent | requirement | Use mode 'w' / verify checksum, not `open('x')`, so Temporal activity retry on same artifacts dir is idempotent | retry-idempotency |
| review-1019:62-66 | 2026-10-19 | agent | requirement | lake_publish_20261004.sh must tolerate absent `$REMOTE/LATEST` on first publication | lake-publish |
| review-1019:69-81 | 2026-10-19 | agent | requirement | recall.py keyword_query: sort merged by score DESC and slice to `limit` | docstore-recall |
| review-1019:88-90 | 2026-10-19 | agent | requirement | Cites monorepo root AGENTS.md rule: "Every tool, Activity, workflow, API route and MCP tool written from now on carries a docstring or doc comment. The first line is a one-sentence description. Below it go inputs, outputs, side effects, and when to pick it over its siblings." | docstring-standard |
| review-1019:93-102 | 2026-10-19 | agent | requirement | proffer_preview.go: select on ctx.Done() when acquiring worker slot | proffer-preview |
| review-1019:114-121 | 2026-10-19 | agent | acceptance | Verdict "Request Changes": 4 required actions (flow_docs unpack, operationScanBudget, open('x'), LATEST) | review-gate |

## 3. transcripts/2026-11-09-external-final-decision-reconciliation.md  (external assistant; saved verbatim; "the other assistant's reading of Matt's decisions, not Matt's own words")

| source:line | date | who | kind | quote | tag |
|---|---|---|---|---|---|
| ext-1109:8 | 2026-11-09 | unknown | requirement | Status: "check each claim against the Engram decision records before relying on it" | provenance |
| ext-1109:36 | 2026-11-09 | external-model (reading of owner) | ruling | Primary objective: "Consolidate the existing indexes, catalogs, and storage workflows through full adoption of Unity Catalog, while minimizing redundant systems." | unity-catalog |
| ext-1109:40 | 2026-11-09 | external-model (reading of owner) | ruling | Superindex = existing broad file/content indexing app; "capabilities are being converted into the new unified architecture" | superindex |
| ext-1109:44 | 2026-11-09 | external-model (reading of owner) | ruling | Probata Search: "A function, not a second independent search application or another competing index." | probata-search |
| ext-1109:48 | 2026-11-09 | external-model (reading of owner) | ruling | Unity Catalog = common catalog/metadata/governance/volume layer: discovery, container identity, membership, placement, lineage | unity-catalog |
| ext-1109:52 | 2026-11-09 | external-model (reading of owner) | ruling | SurrealDB = "selected destination for searchable vectors and platform analysis data. This supersedes the earlier tentative pgvector destination." | surrealdb-vectors |
| ext-1109:56 | 2026-11-09 | external-model (reading of owner) | ruling | Container Studio = single container/package creation and membership system; "Do not reproduce it through parallel Intake/Go implementations." | container-studio |
| ext-1109:60 | 2026-11-09 | external-model (reading of owner) | contract | Container: "top-level logical dataset, formed from selected physical files or directories. Not necessarily an export. No subcontainers." | container-def |
| ext-1109:68 | 2026-11-09 | external-model (reading of owner) | contract | Package: "file or coherent group of files/directories whose associated structure and dependencies remain intact. The processing unit." | package-def |
| ext-1109:68 | 2026-11-09 | external-model (reading of owner) | requirement | Detection: modular replaceable detectors; "Structure identification during assembly, not record-level parsing or normalization." | detectors |
| ext-1109:72 | 2026-11-09 | external-model (reading of owner) | contract | Storage: "B2 holds canonical originals. Each container has one Unity-managed volume as its designated home, with .propria/ inside it" | storage-home |
| ext-1109:76 | 2026-11-09 | external-model (reading of owner) | requirement | Work starts immediately when logical container exists; closing/physical consolidation are separate optional later operations | lifecycle |
| ext-1109:80 | 2026-11-09 | external-model (reading of owner) | requirement | Derived works in SurrealDB/SurrealFS, "logically associated with its originating container, package, and managed home" | derived-works |
| ext-1109:84 | 2026-11-09 | external-model (reading of owner) | contract | Delta Lake for new mutable catalog tables; "inventory.parquet remains the chosen Container Studio inventory artifact" | table-format |
| ext-1109:86 | 2026-11-09 | external-model (reading of owner) | ruling | Implementation direction: "Unity conversion, database migration, then retirement of the separate indexes and catalogs." | sequencing |
| ext-1109:108 | 2026-11-09 | external-model (reading of owner) | requirement | "An SMS XML must not be split into packages for every phone number. A Facebook export may have multiple username-based packages." Surveillance-video / CubeACR collections can be a container without being an export | package-boundary |
| ext-1109:110 | 2026-11-09 | external-model (reading of owner) | requirement | "accepted membership is versioned. Later rescans must not silently replace those decisions." Later corrections supersede export-only and record-range definitions | membership-revision |
| ext-1109:115-146 | 2026-11-09 | external-model | contract | Workflow DISCOVERY -> ASSEMBLY -> WORK -> OPTIONAL CONSOLIDATION; consolidation optional; container still modifiable after closing | workflow |
| ext-1109:147 | 2026-11-09 | external-model (reading of owner) | requirement | "indexed messages and other pre-intake search derivatives are not imported as platform records. Superindex finds the real source files. Propria processes those files using its own parsers after container creation." | superindex-boundary |
| ext-1109:154-182 | 2026-11-09 | external-model | contract | Responsibility table: Unity = registry of containers/packages/locations/volumes/lineage; SurrealDB = vectors, graph, working/derived data; SurrealFS = filesystem projection; B2 = originals/manifests/inventories; Container Studio = proposals/membership/revisions/consolidation plan; Probata = container-scoped parsing/extraction/analysis/review/search | responsibility-map |
| ext-1109:187 | 2026-11-09 | external-model | requirement | Constraint: Unity-managed volume paths allocated under configured storage root; external Unity volume cannot point at bucket root -> bucket-level external location/discovery connector for whole-B2 discovery + one named managed volume per container | unity-volumes |
| ext-1109:196-209 | 2026-11-09 | external-model | contract | Container volume layout: `container/{compressed,uncompressed,.propria/{container.yaml,manifest.json,inventory.parquet,verification.json,transfer-receipt.json,packages/{package_id}/{package.yaml,manifest.json}}}`; transfer receipt created on actual verified transfer; "Original extraction trees remain untouched." | propria-layout |
| ext-1109:213-219 | 2026-11-09 12:40 | external-model; pasted by Matt as confirmation | ruling | Part 2 "Confirmed. These are now the four governing architecture decisions" (doc says "pasted by Matt 2026-11-09 12:40 EST, verbatim"): (1) Go/Temporal workflows integrated into Container Studio as execution/orchestration, "One unified implementation, not a second Intake process" | go-temporal |
| ext-1109:219 | 2026-11-09 12:40 | external-model; recorded as approved | ruling | (2) Vector index: "Prefer one shared SurrealDB index for discovery and accepted containers, provided permissions can be enforced and Propria's own parsing remains independent." | surreal-index |
| ext-1109:219 | 2026-11-09 12:40 | external-model; recorded as approved | ruling | (3) Authority: "Unity Catalog governs registration and placement. Container Studio governs membership decisions and revisions. SurrealDB/SurrealFS holds linked working and derived data." | authority |
| ext-1109:220 | 2026-11-09 12:40 | external-model; recorded as approved | ruling | (4) Container identity: "Container Studio assigns one stable, deterministic ID at creation. Verify the existing ctr_ implementation before adopting its encoding." | container-id |
| ext-1109:243-249 | 2026-11-09 | external-model | acceptance | Still-to-verify: ctr_ id deterministic/created at right time/stable across rescans; discovery vs accepted-container access restrictions on shared Surreal vector index; inventory Go/Temporal workflows and integrate without duplicating business logic; validate Unity registration, membership-revision, Surreal-linkage contracts end to end. "Decision status: Architecture approved. Implementation not yet verified or completed." | verification-list |

## 4. transcripts/2026-11-13-external-model-intermediate-layer-proposal.md  (external model; "design input only, not owner rulings")

| source:line | date | who | kind | quote | tag |
|---|---|---|---|---|---|
| ext-1113a:7 | 2026-11-13 | unknown | requirement | "verbatim copy, design input only, not owner rulings" | provenance |
| ext-1113a:15-19 | 2026-11-13 | external-model | contract | Create small typed persistent knowledge objects per conversation, progressively reconciled into larger artifacts; "Not everything becomes a document. Not everything becomes an event." | intermediate-objects |
| ext-1113a:65-76 | 2026-11-13 | external-model | contract | Object vocabulary: Assertion, Event, Observation, Recollection, Thought, Hypothesis, Question, Evidence lead, Relationship, Review decision (each with creation rule) | object-types |
| ext-1113a:86-100 | 2026-11-13 | external-model | requirement | A recollection must not auto-create a verified event; recollection keeps recorded date vs date remembered, stays intact if event reconstruction changes | recollection |
| ext-1113a:103-164 | 2026-11-13 | external-model | contract | Common envelope: id, type, content, provenance{source_id,span_id,recorded_at,speaker_id}, epistemic{knowledge_type,extraction_status,factual_status,uncertainties}, links{event_ids,issue_ids,supporting_source_ids,contrary_source_ids}, workflow{review_status,sensitivity,processing_version} | object-envelope |
| ext-1113a:166 | 2026-11-13 | external-model | requirement | Structured record authoritative; readable views generated; no Markdown file per object | storage |
| ext-1113a:240-247 | 2026-11-13 | external-model | contract | Six intermediate artifacts: Conversation Analysis Packet, Event Reconciliation Record, Evidence Assessment Card, Issue Analysis Card, Investigation Lead/Gap Ticket, Change Impact Record (storage/lifecycle per artifact) | six-artifacts |
| ext-1113a:257-311 | 2026-11-13 | external-model | contract | Conversation Analysis Packet fields: packet_id, source_ids, conversation_period, summary, extracted{assertion_ids,observation_ids,recollection_ids,event_candidate_ids,thought_ids,question_ids,evidence_lead_ids}, relationships[], analysis{potential_issues,open_questions,requires_review}, processing{extractor_version,status,source_anchors_validated}; "processing snapshot. The canonical objects it references are stored independently." | packet-contract |
| ext-1113a:323-331 | 2026-11-13 | external-model | contract | Event Reconciliation Record fields: candidate event, existing candidates, match evidence, conflict evidence, resolution (new/merge/related/defer), rationale, review status | reconciliation-record |
| ext-1113a:333 | 2026-11-13 | external-model | requirement | "Do not allow semantic similarity alone to merge events." | event-merge |
| ext-1113a:337-357 | 2026-11-13 | external-model | requirement | Evidence Assessment Card fields (proposition, supporting, contrary, source independence, missing context, alternative explanation, assessment, next action); "never equate a high model-confidence score with a high probability that the underlying proposition is true" | assessment-card |
| ext-1113a:369-422 | 2026-11-13 | external-model | requirement | Thoughts/hypotheses/strategy kept out of factual record; strategy stored as restricted analysis, not auto-fed to evidence summary/production; "Merely labeling something privileged does not create legal privilege." | restricted-analysis |
| ext-1113a:426-428 | 2026-11-13 | external-model | contract | Recollection fields: recorded_at, recalled_event_time, original_words, memory_basis, certainty_as_expressed, prompt_or_question, subsequent_information_exposure | recollection-fields |
| ext-1113a:434-457 | 2026-11-13 | external-model | requirement | 8-step sequence: parse bounded segment (overlapping windows + final cross-window reconciliation) -> typed extraction (source anchors required) -> validate (schema, exact refs, speaker, quote, dates; invalid -> review queue) -> persist packet (versioned) -> reconcile -> promote/review (high-impact merges, contradictions, factual conclusions human-reviewed) -> derived analysis -> propagate to living artifacts | processing-sequence |
| ext-1113a:467 | 2026-11-13 | external-model | requirement | "processing must be idempotent... and human review decisions must survive re-extraction rather than being overwritten" | idempotency |
| ext-1113a:471-490 | 2026-11-13 | external-model | contract | Eight living artifacts are materialized views of case knowledge, not independent stores; dependency-driven updates (table of what each consumes) | eight-living-outputs |
| ext-1113a:492-526 | 2026-11-13 | external-model | contract | Change Impact record example (CI-027): new source, affected event, previous assessment, new info, required re-evaluation list, status | change-impact |
| ext-1113a:530-548 | 2026-11-13 | external-model | requirement | Store atoms/sources/links/uncertainty/review history; analyze; publish; "should not have to regenerate an entire eight-year analysis every time" | store-analyze-publish |

## 5. transcripts/2026-11-13-external-model-litigation-capability-catalog.md  (external model; "design input only, not owner rulings")

| source:line | date | who | kind | quote | tag |
|---|---|---|---|---|---|
| ext-1113b:7 | 2026-11-13 | unknown | requirement | "verbatim copy, design input only, not owner rulings" | provenance |
| ext-1113b:17 | 2026-11-13 | external-model | contract | 110-artifact catalog, 11 stages; "design recommendations, not universally standardized legal documents"; priorities P0/P1/P2; classes I/R/W/D/H/Q | artifact-catalog |
| ext-1113b:27 | 2026-11-13 | external-model | requirement | "Every artifact should retain references to its underlying sources, its generation and review history, and whether its contents are observed, reported, inferred, disputed, or verified. Internal strategy materials should be segregated from evidence and court-facing materials." | artifact-rules |
| ext-1113b:65 | 2026-11-13 | external-model | requirement | "A statement made in a sworn filing is evidence that the statement was made under oath. That alone does not establish the truth of its contents." | sworn-filing |
| ext-1113b:84 | 2026-11-13 | external-model | contract | Event Reconstruction Dossier (023) is "one of the central products"; source for chronology, allegation analyses, discovery planning, exhibits | event-dossier |
| ext-1113b:122 | 2026-11-13 | external-model | requirement | Communication reports "should not attempt to diagnose personalities or infer intent from communication style alone. They should describe observable conduct and test competing explanations." | no-diagnosis |
| ext-1113b:141 | 2026-11-13 | external-model | contract | Michigan: factor analysis incorporates MCL 722.23; custody modification, parenting-time modification, enforcement are separate legal analyses | mcl-722-23 |
| ext-1113b:145 | 2026-11-13 | external-model | requirement | Candidate contradictions "must be reviewed before being characterized as material contradictions" | contradiction-review |
| ext-1113b:179-181 | 2026-11-13 | external-model | requirement | Facts-to-Prove and Discovery Matrix (072) generated before discovery requests drafted | discovery-order |
| ext-1113b:236-332 | 2026-11-13 | external-model | contract | Workflows A (parsed evidence -> reconstructed events: 001,011,021,022,023,019,024), B (allegation -> discovery: 018,064,066,069,072,073,074-077), C (history -> hearing: 025+059,054+057,082,086+087,091,093,094-099) with decision gates | workflows |
| ext-1113b:338-363 | 2026-11-13 | external-model | contract | Event Reconstruction Dossier required sections (12) incl. neutral description, each participant account, independently corroborated details, disputed propositions, missing records, review decisions | dossier-spec |
| ext-1113b:369-389 | 2026-11-13 | external-model | contract | Allegation-Response-Evidence Matrix fields; must support allegation-first and evidence-first navigation | allegation-matrix |
| ext-1113b:391-427 | 2026-11-13 | external-model | requirement | Contradiction report must distinguish "a contradiction in wording, a contradiction in material fact, and a difference that can reasonably be reconciled"; finding wording "Potentially inconsistent...; not yet a verified contradiction" | contradiction-report |
| ext-1113b:429-449 | 2026-11-13 | external-model | contract | Investigation Gap and Priority Report fields; prioritize discriminating evidence over merely relevant records | gap-report |
| ext-1113b:451-468 | 2026-11-13 | external-model | requirement | Best-interest factor dossier per factor; "Do not assign arbitrary numerical scores to parents." | factor-dossier |
| ext-1113b:470-500 | 2026-11-13 | external-model | contract | Adversarial Case Reconstruction (070): strongest competing narrative, weaknesses, skeptical-judge questions, what would change assessment, remaining exposure | adversarial |
| ext-1113b:502-518 | 2026-11-13 | external-model | contract | Material Fact Register (091) fields; built "from verified propositions, not from persuasive summaries" | material-fact-register |
| ext-1113b:552 | 2026-11-13 | external-model | requirement | Pipeline "does not produce a finding of dishonesty. It produces a documented inconsistency candidate" | no-dishonesty-finding |
| ext-1113b:554-640 | 2026-11-13 | external-model | contract | "20 artifacts I would implement first": 001,011,019,021,023,024,025,050,052,053,054,055,057,059,062,064,067,069,072,091 | first-20 |
| ext-1113b:644-656 | 2026-11-13 | external-model | requirement | Five production rules: intermediate artifacts not disposable (preserve rejected matches, contradiction candidates, human decisions); reports regenerable (flag dependents); every important report includes adverse evidence; every conclusion has defined evidentiary status; internal analysis and court-facing products distinct (privilege/strategy/unverified AI never auto-flow to discovery/exhibits) | production-rules |
| ext-1113b:660-664 | 2026-11-13 | external-model | requirement | Need "artifact-production layer with defined triggers, dependencies, output specifications, verification gates, and regeneration rules"; shift "from source-centered processing to issue-centered analytical work products" | direction |

## 6. transcripts/2026-11-22-external-model-windows-hidden-console-launchers.md  (external model)

| source:line | date | who | kind | quote | tag |
|---|---|---|---|---|---|
| ext-1122:7 | 2026-11-22 18:50 | owner (recorded in front matter) | ruling | status "parked for later discussion (Matt 18:50: "File list for discussion later.")" | parked |
| ext-1122:8 | 2026-11-22 | owner (recorded) | open-decision | "Matt asked whether Rust/C++ would avoid terminal windows." context: A2A wake watcher wake-watcher.mjs started hidden by start-directory.ps1 | wake-watcher |
| ext-1122:9 | 2026-11-22 | unknown | requirement | "verbatim copy, design input only, not owner rulings" | provenance |
| ext-1122:12-80 | 2026-11-22 | external-model | open-decision | Options for no-console launch: .vbs wscript wrapper (Run ... 0, False); C WinMain + CREATE_NO_WINDOW exe; `bun build --compile --windows-hide-console`. Nothing chosen. | hidden-console |

## 7. transcripts/2026-11-24-google-ai-mode-ontology-datasets-dual-pipeline.md  (Google Search AI Mode; 10 responses, owner prompts NOT in the export)

| source:line | date | who | kind | quote | tag |
|---|---|---|---|---|---|
| ext-1124:1 | 2026-11-24 | owner (recorded in header comment) | ruling | "Not a ruling or a plan; the owner shared it for discussion at 22:50 EST." Saved verbatim from owner's export. | provenance |
| ext-1124:381-390 | 2026-11-24 | external-model | requirement | Premise "you are already using NVIDIA Nemotron-3.5-Embed-1B"; 2048-dim shared multimodal space; drop ColPali; `input_type="passage"` for stored, `"query"` for queries | embedding |
| ext-1124:403 | 2026-11-24 | external-model | requirement | Do not run a neural chunker across SMS/chat logs; keep each message atomic; build windows programmatically; Chonkie only for long ai_turn sessions and legal documents | chunking |
| ext-1124:559-563 | 2026-11-24 | external-model | requirement | Cross-platform dedup (+-5 min fuzzy), 4-hour episode gap, platform_hopped flag (Gemini-invented thresholds; later review CD:117 calls them Gemini's own inventions) | episode-stitching |
| ext-1124:713-745 | 2026-11-24 | external-model | requirement | Master spec rules: domain isolation of ai_turn vs p2p; ELT with SHA-256 raw tables; MRE 901 chain of custody; MRE 106 +-15-turn expansion; hybrid BM25+HNSW with search::rrf; statutory translation over clinical labels; ASCII-safe code | master-spec-rules |
| ext-1124:765-989 / 1125-1350 | 2026-11-24 | external-model | contract | Gemini master schema: ontology_concept, legal_factor, actor, actor_handle, raw_artifact, ai_turn, p2p_unified_message, p2p_context_window, case_event, legal_filing_claim, opposing_exhibit, edges exhibits_theme/provoked/deflected/escalated_to/contradicts/evidences_event/strategizes_event/supports_factor; 4-stage idempotent pipeline; routing threshold cosine >= 0.72 | gemini-schema |
| ext-1124:1011-1034, 1101-1121 | 2026-11-24 | external-model | contract | Reference datasets per concept (CodeSearchNet/WildChat; LegalBench/Pile of Law; NarrativeQA/Persona-Chat; CounselChat/ESConv; Diplomacy/GoEmotions; Social Chemistry 101; DailyDialog) with filter rules | seed-datasets |
| ext-1124:1359-1731 | 2026-11-24 | external-model | contract | seed_centroids.py (streams HF subsets, embeds, mean-pools L2, upserts via Surreal /rpc; defaults namespace forensic, root/root, calls NVIDIA directly) | seed-script |

(Transcripts have no owner prompts, rulings or accepted decisions. Review of this transcript against ours: see REVIEW-2026-11-24-gemini-schema-vs-ours.)
