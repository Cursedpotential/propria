# Analysis graph and work-product reconciliation receipt — 2026-11-28

Audit-only. Current authority is modules/Probata/probata/docs/contracts/analysis-storage-mapping.md, specifications/intermediate-work-products.md, specifications/work-product-capabilities.md, contracts/intermediate-work-products.md and specifications/analysis-delivery-plan.md. Source baseline ba3ae36b864ebdc4a653c333db2f9f79201a4b49, prior typed coverage dated Nov23, original 42-file handoff. All 41 manifest-listed original files verified against original SHA-256; manifest retained. Six previously omitted Python/JSONL files copied byte-for-byte. The original manifest is the receipt for these six additions; do not change the earlier snapshot manifest.

Original 20 foundation and 11 extension type names all exist in the current intermediate.py union. Lexical field-name comparison found 122/122 declared foundation fields and 101/101 declared extension fields present. This does not prove type constraints or runtime semantics. Lexical annotation differences include 13 foundation and four extension classes; inspect actual annotations/defaults/validators before declaring equivalence. AnalyticalRecord uses shared temporal/provenance envelope and adds source_role/topics. No executable schema or data change. The source-account representation is adapted to original source pointers rather than permanent AI turn rows. For all rows, target is reconciled design; exact live persistence, enum/ref constraints, actual producer and writer acceptance remain TASK-16/21/22/23. A = analysis/main; R = reference/case.

## 44 record/artifact obligations

| ID | Original coverage row | Current storage/contract mapping |
|---|---|---|
| T01 | Source revision and source span | Original/version/span; Platform index, Analysis native source provenance/anchors; no AI turn rows |
| T02 | Assertion | A claim and separate proposition |
| T03 | Attributed report and quotation | A claim statement kind, original attribution and origin chain |
| T04 | Observation report | A claim observation; separate behavior_observation for defined conduct |
| T05 | Allegation | A claim allegation and source occurrence |
| T06 | Admission | A claim admission with exact wording |
| T07 | Denial | A claim denial, stance and original scope |
| T08 | Recollection | A recollection |
| T09 | Event candidate | A event and reviewed reconciliation |
| T10 | Event date/place qualifier | A event temporal/place fields and source basis |
| T11 | Thought by function | A interpretation.thought_function or appropriate distinct open item |
| T12 | Interpretation | A interpretation |
| T13 | Question | A question |
| T14 | Evidence lead | A lead |
| T15 | Interest | A interest |
| T16 | Issue | A issue |
| T17 | Issue definition | R issue_definition; A pinned projection |
| T18 | Theory, including hypotheses | A theory; separate pattern_hypothesis for patterns |
| T19 | Condition | A condition |
| T20 | Assessment | A assessment |
| T21 | Strategy option | A strategy |
| T22 | Decision about strategy/action | A decision, distinct from review/processing receipt |
| T23 | Task | A case task; actual workflow state PG/Temporal |
| T24 | Review result | A review; domain review_decision separate from held Brain review and PG receipts |
| T25 | Correction and previous version | A item_revision and correction review/decision; corrects where applicable |
| T26 | Proposition identity | A proposition, separate statement occurrence |
| T27 | Report | A report and exact work revision pointer |
| T28 | Behaviour definition | R behavior_definition; A pinned copy |
| T29 | Behaviour observation | A behavior_observation |
| T30 | Behaviour annotation | A behavior_annotation |
| T31 | Association candidate | A association_candidate |
| T32 | Pattern hypothesis | A pattern_hypothesis |
| T33 | Behaviour reified evidence relation | A evidence_relation, not Evidence layer admission |
| T34 | Draft work | R draft_work |
| T35 | Draft revision and branches | R draft_revision and draft_revision_disposition; A pinned projections |
| T36 | Case law citation as written | R case_law_reference; unverified citation until checked |
| T37 | Brain-selected pack provenance | Brain actual pack/version and native review result; A/R provenance pins; PG receipt |
| T38 | Processing run and knowledge snapshot | PG operational run; A analytical processing_run and knowledge_snapshot |
| T39 | Conversation Analysis Packet | A conversation_analysis_packet |
| T40 | Event Reconciliation Record | A event_reconciliation |
| T41 | Evidence Assessment Card | A evidence_assessment |
| T42 | Issue Analysis Card | A issue_analysis |
| T43 | Investigation Gap Ticket | A investigation_gap |
| T44 | Change Impact Record | A change_impact |

## 32 relation obligations

| ID | Original coverage row | Current storage/contract mapping |
|---|---|---|
| E01 | Source revision contains span | Native original source and span; A anchors/provenance |
| E02 | Account attributed to speaker | A said_by; R identity |
| E03 | Mentions person or identifier | A mentions; R identity |
| E04 | Account describes event | A describes |
| E05 | Identity participates in event | A participated_in |
| E06 | Event occurred before event | A occurred_before |
| E07 | Same reconciled event | A same_event_as from applied event reconciliation |
| E08 | Reified supports/challenges/qualifies/repeats/context/insufficient relation | A evidence_relation |
| E09 | Observation classified under definition | A behavior_annotation and pinned R behavior_definition |
| E10 | Pattern membership and alternatives | A association_candidate and pattern_hypothesis |
| E11 | Information transmission and unknown links | A source-grounded transmission/account chain; exact schema mapping pending |
| E12 | Decision selects or defers an option | A decision and records_decision_about |
| E13 | Draft expresses strategy | R draft revision pin; A expresses |
| E14 | Report lineage | A report.included_revisions/depends_on |
| E15 | Three-lane mismatch | A lane_mismatch; Geo separately scoped |
| E16 | Identifies and holder of | R identifies/holder_of; A pinned projections |
| E17 | Same message | A same_message; independent occurrence retained |
| E18 | Foundation `supports` | A supports (not evidence_relation) |
| E19 | Foundation `contradicts_candidate` | A contradicts_candidate |
| E20 | Foundation `repeats` | A repeats |
| E21 | Foundation `elaborates` | A elaborates |
| E22 | Foundation `narrows` | A narrows |
| E23 | Foundation `broadens` | A broadens |
| E24 | Foundation `competes_with` | A competes_with |
| E25 | Foundation `replaces` | A replaces |
| E26 | Foundation `forks_from` | A forks_from |
| E27 | Foundation `depends_on` | A depends_on |
| E28 | Foundation `reopens` | A reopens |
| E29 | Foundation `expresses` | A expresses |
| E30 | Foundation `assesses` | A assesses |
| E31 | Foundation `records_decision_about` | A records_decision_about |
| E32 | Foundation `corrects` | A corrects; validate allowed endpoints |

## Known source gaps

- Old intermediate store enforces propria/platform and refuses Analysis publication; retain useful contract validation and reconcile callers, not a new parallel storage adapter. Source: server/analysis/intermediate/store.py. TASK-23/16.
- P3 projection still uses local type selection, context_record IDs and legacy source fields. Map actual selected native Brain pack/predicate/review result to exact scoped typed record and original export anchors. TASK-22/23.
- Reference draft_revision has content/content_ref, revision parents and immutability, but exact hash/media/size/attachment/redline/issued evidence representation needs field-level crosswalk. TASK-23/32/38.
- Separate PostgreSQL operational processing receipts from Analysis analytical run/snapshot lineage. TASK-15/16.
- 110 unique capability rows extracted from Capability_Proposal.txt and Capability_Crosswalk.json; 8 outputs, 12 families, 7 views, 6 optional presets, 10 recipe obligations, 16 integration checks and 8 graph-query checks preserved. Substantive analysis/Evidence design remains TASK-30/31, not an extraction gate.
- Earlier Nov23 table absence observations are historical, not a current live schema claim. Current executable artifacts preserved; no new DDL. Exact qualified schema and semantic verification remain open.
