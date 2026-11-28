_Byline: Claude Code · Sonnet · 2026-11-15 (inventory slice C, read-only)_

# Slice C: time labels, graph labels, identity, review states

Scope: storage schemas and vocabularies for TIME, GRAPH, IDENTITY and REVIEW STATE. Read-only; no code changed. Paths are relative to `E:/AI_Workspace/Projects/Propria/modules/` unless they start with `docs/`. `P` = `Probata/probata`. `BRAIN` = `P/modules/forks/inite-brain`.

Owner yardstick (docs/OWNER-RULES.md:64-70, 2026-11-15): "proper Tri temporal labeling. Accurately. And proper graph labels." Hindsight is a query filter; the mode is horizon delta. Clock definitions used below:

- **C1 happened** = event/occurrence time (valid time).
- **C2 discovered/known** = when it became known (owner 2026-11-09: "when it became known and when it was discovered are the same thing"). Per fact and per actor, not per row-write.
- **C3 recorded** = when a system wrote the row (audit).

Brief check: the brief matched the code, with these corrections. (a) `ai.disclosure_horizon` and `knowledge_time` exist in the PG snapshot `P/sql/bootstrap/schema_snapshot_20260907.sql` and in the canonical Python contract, but OWNER-RULES says PG is "process journaling only" and platform data goes to SurrealDB. So the PG time columns are a live-but-demoted lane; I could not confirm which PG tables are still the live write path (not checked). (b) The "Known original / Evidence candidate / Hindsight / Send to Surreal" marks exist only as planning docs plus one front-end/bulk-review surface; `known_original`/`evidence_candidate` appear in the workbench bulk-review writer (`P/modules/workbench/api/app/service/bulk_review.py`) and in `portable_master/schema.json`; the stored columns were not read (not checked).

---

## 1. TIME fields

### 1a. Canonical context record and PG lane (S2/S3, plus horizon reads at S6)

| Field | Where (path:line) | Stage | Meaning / clock | Precision, tz, unknown? |
|---|---|---|---|---|
| `NormalizedRecord.occurred_at` | `P/server/contracts/records.py:88` | S2 | C1 happened ("valid time") | `datetime \| None`; tz-naive is silently forced to UTC (`:93-97`). No precision field. Unknown = `None` (OK). No original-offset kept. |
| `NormalizedRecord.knowledge_time` | `records.py:89`, stamped `:479-496` | S2 | **Labelled "when the platform learned it" = C3 row-write, stamped `now()` at normalize.** Comments call it AUDIT ONLY (ADR-0045 §A superseded). | `None` is replaced with `now()` by `finalize()`. Not C2. |
| `NormalizedRecord.disclosure_tier` | `records.py:90`, enum `:34-37` | S2 | `contemporaneous \| hindsight \| discovered` = a per-record category of C2. Default `contemporaneous`; every parser I saw hard-codes `contemporaneous` (e.g. `P/server/tools/parsers/messaging/sms_xml.py:183`). | A label, not a timestamp. Unknown is not expressible. |
| `working.source_available_from(record_id)` | `P/sql/bootstrap/schema_snapshot_20260907.sql:2911-2937`, alias `visible_from` `:3408` | S3/S6 | The horizon clock: first-party = `occurred_at`; acquired third-party = approved acquisition `acquired_at`; NULL fails closed. This is the closest thing to C2 ("when it became knowable to the owner"). | NULL = unknown (fails closed). Good. |
| `working.horizon_visible(...)` | `schema_snapshot...sql:2779-2797` | S6 | Pre-filter using `row_knowledge_time <= p_horizon AND row_disclosure <> 'hindsight'`. Uses `knowledge_time` (C3) as the horizon predicate. | Contradicts `P/server/evidence/AGENTS.md:27-29` ("never use knowledge_time as the horizon predicate"). CONFLICT, see 5a. |
| `horizon_axes()` | `P/server/evidence/store.py:665-730` | S3 | Weaviate projection: `source_available_from` (horizon), `knowledge_time` = MAX (audit), `disclosure_tier` = hindsight if ANY record is, `occurred_at_min/max` (display). `knowledge_actor` from `attrs`, default `"owner"`. | Fail-closed when any acquired message lacks acquisition clock. Weaviate is retired for the platform (OWNER-RULES), so this is a legacy projection (live status not checked). |
| `analysis.time_assertion` | `schema_snapshot...sql:6966-6995` | S4/S6 | The only schema with all three clocks: `valid_earliest/latest/point` (C1), `discovered_at` + `discovery_source` + `disclosure_horizon` (C2), `ingested_at` + `sys_period` (C3), plus `ts_raw`, `ts_utc`, `tz_offset_minutes`, `tz_source`, `certainty ai.precision_class (exact/approximate/inferred/uncertain)`. | Best precision/tz/uncertainty model in the repo. `valid_earliest/latest` NOT NULL, so "fully unknown" needs an interval of unbounded sentinels (not checked how callers do it). |
| `analysis.timeline_event` | `schema_snapshot...sql:7005-7040` | S6 | `valid_earliest/latest/point`, `current_certainty`, `disclosure_horizon`, `temporal_class (historical/current/future)`. No `discovered_at` here; lives on `time_assertion`. | Nullable valid bounds (unknown OK). |
| `timeline.event_candidate` | `schema_snapshot...sql:10991-11008` | S4/S5 | `occurred_at` (C1), `valid_from/valid_to` (interval), `temporal_precision` CHECK `point/interval/uncertain`, `temporal_confidence` real 0-1, `created_at` (C3). | Third precision vocabulary (see 5c). No C2 column; C2 comes only through `source_available_from` at projection. |
| `ProjectedMember.source_available_from` / `display_at_utc` | `P/server/timeline/models.py:60-90`, `generation.py:152-160` | S6 | `display_at_utc` = first non-null of `occurred_at, valid_from, valid_to, source_available_from`. | **Falls back to C2 when C1 is absent: a "when it became available" value is displayed as "when it happened".** Documented, but it is two clocks in one display field. |
| Timesketch `datetime` / `pca_occurred_at` / `pca_valid_from/to` | `P/modules/forks/timesketch/personal_case_authority/importer.py:114-130` | S6 view | `datetime` = `display_at_utc`; `pca_*` carry the defended interval. No `source_available_from`/C2 exported to Timesketch (not seen in the mapping lines read). | Importer maps defended interval to bounded attributes: OK. C2 not exported, so a Timesketch user cannot filter by horizon. |
| `context.record_foreshadowing_flag.knowledge_time` | `P/scripts/2026-09-25-context-review-overlay.sql:99,132`; Go `P/modules/engine/postgres/context_review_store.go:77` | S5 | "When the owner flagged it (row-write audit time)". Same column name as record `knowledge_time` and same meaning (C3). The hindsight-ness is carried by a separate `horizon='hindsight'` column. | OK as C3; name collides with the C2 meaning. |
| `ReviewRevision.recorded_at` | `P/modules/workbench/api/app/types/context_review.py:46` | S5 | C3 for the review row. | -- |
| `humancontext` Source/Manifest | `P/modules/engine/humancontext/contracts.go:30-50` | S2 | No time fields in the field list I read (`ordinal`, `format`, `perspective_*`). | not checked beyond line 50 |

### 1b. Go engine and Surreal context graph (S3/S4)

| Field | Where | Stage | Meaning / clock | Notes |
|---|---|---|---|---|
| `ContextGraphNode.OccurredAt *time.Time` | `P/modules/engine/surrealsink/context_graph_contract.go:59` | S3/S4 | C1 for turns and units | pointer = unknown allowed. |
| `ContextGraphNode.SourceAvailableFrom` | `:58` | S3/S4 | C2-ish horizon clock | optional. |
| `ContextGraphNode.TimePrecision` | `:60` | S3/S4 | free string, only a length check (`<=80`, `:154`) | **No vocabulary**: not `exact/approximate/...`, not `point/interval/uncertain`. |
| `ContextGraphNode.RelativeAnchorRef` | `:61` | S3/S4 | anchors a relative time ("yesterday") to another node | Good: unknown-but-anchored is expressible; Python has the same idea in `context.*_relative_time_anchor` tables. |
| `before` edge rule | `:206-211` | S4 | requires both endpoints to be source turns with `OccurredAt` and strictly ordered | a C1 edge with a hard precondition. |
| `events.Proposal` | `P/modules/engine/extraction/events/event.go:55-110,141-144` | S4 | `OccurredAt`, `SourceAvailableFrom`, `TemporalPrecision`; "precision unknown becomes `uncertain`" | matches `timeline.event_candidate`. Event code states "dated by the SOURCE record's own time, never by when the owner clicked" (`:256`). |
| `ctx_approved_*` tables | `P/modules/engine/surrealsink/approved_graph_schema.go:44-72` | S7 | all fields `string`/typed per list; I did not enumerate the time ones | not checked |

### 1c. Python intermediate contracts (S6)

| Field | Where | Meaning |
|---|---|---|
| `TemporalBindings.occurrence_time_refs / statement_time_refs / applicability_time_refs` | `P/server/contracts/intermediate_graph.py:24-37` | Three REFERENCES to existing time objects: C1 (occurrence), "statement" time (when it was said), "applicability" (period it applies to). Empty occurrence = unspecified, "not the ingestion timestamp" (docstring `:27`). |
| `TemporalBindings.knowledge_snapshot_ref` (required) | `:35` | Which knowledge snapshot the analysis used = the horizon (C2 as a query input). |
| `TemporalBindings.unresolved: list[Text]` | `:36` | Explicit "unknown" list. Good. |
| `ConditionPayload.evaluated_at`, `AssessmentPayload.as_of` | `P/server/contracts/intermediate_payloads.py:140-160` | free `str`, no datetime type; "as_of" is ambiguous between C1 and C2 |

Python is reference-only: it holds no timestamps itself, so it relies on a "temporal adapter" (docstring `:28-29`) that I did not find named (not checked).

### 1d. Brain (inite-brain), S4/S5

| Field | Where | Meaning / clock | Unknown allowed? |
|---|---|---|---|
| `knowledge_fact.validFrom` | `BRAIN/src/db/schema.surql:54` (reference only; runtime = migrations) | C1 start of validity | **NOT optional (`datetime`)**: a fact cannot be "start unknown". |
| `knowledge_fact.validUntil` | `:55` | C1 end | optional (NONE = still holds / unknown, indistinguishable). |
| `knowledge_fact.recordedAt` | `:56` | C3 (when Brain knew it) | default now(). |
| `knowledge_fact.retractedAt` | `:57` | C3 close (knowledge-time end) | -- |
| `knowledge_edge.createdAt / invalidatedAt` | `:105-106` | C3 open/close | -- |
| `knowledge_edge.validFrom/validUntil` | `BRAIN/src/db/migrations/0164_edge_valid_time.surql` | C1; migration states NONE = "began before anything recorded says" | **optional, and NONE has a defined meaning**. Better than facts. |
| `episode.occurredAt` / `recordedAt` | `0073_episode_substrate.surql:42-43` | C1 / C3 | `occurredAt` NOT optional. |
| `memory_episode.occurredFrom/occurredTo/recordedAt` | `0106_memory_episode.surql:68-70` | C1 interval / C3 | NOT optional. |
| `evidence_asset.occurredAt/recordedAt` | `0109_evidence_substrate.surql:94-95` | C1 / C3 | `occurredAt` NOT optional. |
| `source_document.occurredAt` | `0048_source_document.surql:47` | C1 of the document; `IndexDocumentDto.occurredAt` | NOT optional. |
| `semantic_belief.validFrom/validUntil` | `0120_semantic_belief.surql:91-92` | C1 | from NOT optional. |
| `brain_temporal_meta.since`, journal tables | `0173_temporal_content_history.surql`, `BRAIN/propria/TEMPORAL.md` | `asOf` = valid time; `knownAt` = application state learned through that instant (replayed from journal); `atInstant` = SurrealKV VERSION read of the DB. TEMPORAL.md: "No actor-discovery timestamp or historical observed-time write override is inferred." | `knownAt` is a C3-journal clock (when BRAIN wrote), not an owner-discovery clock. |
| `pack-seed-ingest` fallback | `BRAIN/src/documents/pack-seed-ingest.service.ts:157` | `occurredAt: seed.occurredAt ?? new Date().toISOString()` | **Ingest time stands in for event time** for pack seeds (not case data; still a precedent). |
| Propria chunk feed | `P/server/ai_chat_pilot/chunk_conversation.py:39-46`, `brain_extract.py:33-45` | chunk `occurredAt` = first dated turn else conversation `created_at` else **raises**; Brain uses it as the facts' `validFrom` | Raises rather than fabricating: good. But a message TIMESTAMP (C1 of the statement) becomes the fact's `validFrom` (when the stated thing was true). See 5e. |
| Pack timeline predicates | `BRAIN/propria/pack-mapping.json` graphCatalog "Timeline graph": `message_sent_at, occurred_during_reportedly, before, after, overlaps, possibly_simultaneous_with, temporally_conflicts_with, corrected_at, known_from, recorded_at` | time expressed as graph relations | `known_from` exists as a predicate but I found no column that holds its value; `recorded_at` as a predicate duplicates the `recordedAt` column. |

### 1e. Geo (S0-S6, own database `analysis.geo`)

| Field | Where | Meaning | Notes |
|---|---|---|---|
| `start_utc/end_utc` (visit, activity, path), `time_utc` (point) | `modules/vestigia-geodata_processor/vestigia/db/surreal/0001_geo_timeline.surql:35-36,59-60,84-85,98` | C1 as the device wrote it | NOT optional; UTC datetime. |
| `start_offset_min/end_offset_min` | `:37-38,61-62` | original UTC offset from the export | optional (unknown OK). Good. |
| `start_local/end_local/date_local/weekday/hour_local` | `0002_geo_derived.surql:75-80`, `0003_geo_review.surql:22-24` | derived; `fn::geo_local` converts to **Eastern** only (comment: "owner 2026-11-10: every derived or enriched view is in Eastern time") | One fixed display zone. The stored offset is not used for display. |
| `geo_source.first_start/last_end/loaded_at` | `0001:25-27` | loaded_at = C3 | -- |
| C2 for geo | none | no field says when Matt learned a location fact | MISSING. |
| `geo_source.subject` | `0001:21-22` | "Whose device/account produced it; set by the owner, never inferred" | = device holder, see 3. |

### 1f. Container Studio (S0/S1)

| Field | Where | Meaning |
|---|---|---|
| `package.first_at/last_at` | `Consignatio/ContainerStudio/schema/platform_store.surql:94-95` | C1 span of package content; optional |
| `proposal.proposed_at/decided_at`, `container.approved_at/created_at`, `membership_revision.committed_at`, `tagged.at` | `:29,39,57,59,162,146` | C3 (decision/audit) |
| `package.brain_processed_at` | `:114` | C3 |
| acquisition date and per-device timezone/clock (ADR-0101 §8-9) | `docs/decisions/2026-10-30-adr-0101-containers-packages-conversations.md:79-100` | The ADR requires "acquisition date and method" and "each device's timezone and clock" per package. **No `acquired_at`, `timezone` or `clock_offset` field is defined in `platform_store.surql`** (the field list I read: `identity`, `stats`, `detector`, `members.*.metadata` are free objects, so the values may live there; not checked). `acquired_at` is what `source_available_from` needs for acquired third-party messages. |

---

## 2. GRAPH labels

| Store | Kind / relation names | Path | Style | Notes |
|---|---|---|---|---|
| Brain `knowledge_edge.kind` | free `string`, index `edge_kind_idx`; no ASSERT | `BRAIN/src/db/schema.surql:101` | open vocabulary, snake_case | Pack predicates "project" to it. |
| Brain support edges | `supported_by`, `contradicted_by`, `derived_from`, `reconstructed_from` | `BRAIN/src/common/support-edges.ts:25-31` | snake_case, past-participle | `supported_by`/`derived_from` also in Go ctx graph (as `derived_from`) and pack. `contradicted_by` vs pack `conflicted_by` (see below). |
| Pack predicates as edges | 37-family graphCatalog; predicateMappings map `chat_memory__X`, `relationship__X`, `ai_chat__X` to graph predicate `X`. About 180 mapped; shared graph names include `asserts, quotes, supported_by, conflicted_by, derived_from, contains, located_at, responds_to_turn, turn_in_episode, continues_topic` | `BRAIN/propria/pack-mapping.json` | snake_case; `*_reportedly`, `*_asserted`, `*_potentially` hedging suffixes | `automaticExtraction: false` on catalog families seen. Packs `ai_chat__recollects`, `ai_chat__event_occurred` are `none_context_only` (no edge). |
| Go context graph node kinds | `ctx_source, ctx_source_version, ctx_content_unit, ctx_entity, ctx_statement, ctx_proposition, ctx_event_account` | `P/modules/engine/surrealsink/context_graph_contract.go:20` | `ctx_` prefix, snake_case | Python `ai_context_graph.py:173-213` emits the same kinds. |
| Go context graph edge kinds | `has_version, contains, derived_from, authored_by_asserted, spoken_by_asserted, mentions, asserts, describes, depends_on, before` | `:21` | snake_case | 10 kinds; all but `depends_on` exist verbatim as pack predicates. |
| Go approved graph relations | `ctx_approved_provenance`, `ctx_approved_record_source` (relation tables, `kind` implicit) | `approved_graph_schema.go:61,67` | `ctx_approved_` prefix | provenance edge = a third name for "derived from / source of". |
| Python intermediate relations | `AssociationCandidate.relation`: `temporal_overlap, sequence, shared_participant, possible_information_flow, other_stated_relation`; `EvidenceRelation.stance`: `supports, challenges, qualifies, context_for, repeats, insufficient_to_assess`; `EventReconciliation.proposed_resolution`: `new, same_event, related_distinct, split, defer`; `ProposedAction` enums | `P/server/contracts/intermediate_graph.py:105-115,120-128` | verbs and noun phrases, mixed | "Convenient graph edges are projections" of these (docstring `:116`). |
| Geo relations | `geo_next`, `geo_within`, `geo_leg`, `geo_trip`, `geo_radar_match` | `vestigia/db/surreal/0002_geo_derived.surql:150,158`, `0018_geo_trips.surql:31,139`, `0020_geo_radar_match.surql:37` | table-per-relation with `geo_` prefix | disjoint domain; no overlap with pack names. `geo_review.before/after` are plain record fields, not relations (`0003_geo_review.surql:29-31`). |
| Container Studio | `tagged` relation (container or package to `tag`), `member` and `membership_entry` as tables | `platform_store.surql:144,123,167` | `source` field = `creation/adoption/owner` | membership is a table, not an edge. |
| Old Vestigia graph | `vestigia/db/graph/*.surql` | -- | -- | app archived 2026-11-12 (OWNER-RULES); not inventoried. |

Naming conflicts found:
- `contradicted_by` (Brain support edges) vs `conflicted_by` (pack catalog, 3 families) for the same idea. Also `conflicted_by` appears in both `chat_memory` and `relationship` packs; `supported_by` likewise (shared graph name, different pack ids).
- `derived_from` (Brain, Go ctx, pack) vs `ctx_approved_provenance` / `ctx_approved_record_source` (Go approved graph) vs Python `Provenance.input_revision_refs`: one relation under three names.
- `before` exists in Go ctx edges (strict turn order) and the pack timeline family (a looser "temporal" before). Same label, different preconditions.
- `recorded_at`, `known_from`, `message_sent_at`, `corrected_at` are pack predicates (edges) and also column names elsewhere; time as an edge versus time as a column, with different clocks (see 1d).
- `chat_memory__quotes` and `ai_chat__quotes` both map to `quotes`. Predicate-id prefixes are stripped, so "who/what pack said it" is lost at the graph level.
- Style mix: `ctx_*` (prefix), `geo_*` (prefix), Brain/pack bare snake_case, Python enum words. Not a conflict, but there is no single registry of edge kinds. (No `context graph` kind registry; Brain `knowledge_predicate` table exists, `createdAt/updatedAt`, not read.)

---

## 3. IDENTITY and person

ADR-0101 §7-9 requirements: source party per package; communication party per conversation and message; device holder as a named person; sender and each recipient as named persons plus raw identifiers; `unresolved: <raw id>`; never "me/them/other/receiver"; native sent/received converted using the holder; separate packages per device; per-device timezone/clock.

| Store | How a person is represented | Path | Vs ADR-0101 |
|---|---|---|---|
| Canonical `NormalizedRecord` | `sender: str\|None`, `role: str\|None` (sender/author), `participants: list[str]`, `recipients: list[MessageParticipant{identity, role in from/to/cc/bcc/group}]`, `message_corpus first_party\|acquired_third_party` | `P/server/contracts/records.py:50-86` | Raw identity string only: no person ref, no separate raw-identifier field, no `communication_party`. `message_corpus` (2 values) ≈ source party coarse split (first vs acquired third party). No holder field. |
| `_source_parties.py` | `source_principal` payload key; `_SELF_LABELS`; `source_party_review_required` attr + review reasons `sender_unresolved`, `recipient_unresolved` | `P/server/tools/parsers/messaging/_source_parties.py:20-60`; `Intake/backend/.../package_process.py:119-125` | Flags unresolved but the literal `unresolved: <raw id>` string was not found in server parsers (grep hits are other uses, e.g. `intermediate_graph.py`; not checked line by line). |
| humancontext (Go) | `owner_person_ref`, `perspective_person_ref`, `perspective` | `P/modules/engine/humancontext/contracts.go:35-37` | Closest to "device holder as person" (`perspective_person_ref`). Values of `perspective` not found (not checked). |
| PG `registry.entity` | `entity_type ai.entity_type` (person, org, project, tech, location, concept, phone, email, handle, device, account, vehicle, address, court, attorney, school, doctor, institution, platform, ai_system, ...), `is_party`, `merged_into_id`, `first_seen_at/last_seen_at`, `review_status` | `schema_snapshot...sql:10843-10862`, enum `:513-537` | Has separate `phone/email/handle/device/account` entity types (raw identifiers as entities). |
| Brain `knowledge_entity` | `type` enum: customer, staff, asset, project, topic, location, **person, organization, event, document, account**, other; `canonicalName`, `aliases`, `externalRefs`, `mergedInto` | `BRAIN/src/db/migrations/0174_entity_types_personal_history.surql`; TS `BRAIN/src/ai/extractor-internals/types.ts:159-181` | `customer`, `staff`, `asset` are inherited upstream business types still in the closed enum. No `phone/email/handle/device`: raw identifiers go to `aliases/externalRefs` or `account`. No holder/party field. Identity edges in pack: `account_claimed_by`, `account_attributed_to`, `device_attributed_to`, `alias_of_asserted`, `resolved_as`, `merged_into`, `held_role_during`, `ownership_disputed_by`. |
| Go ctx graph | `ctx_entity` node = "source-asserted entity"; "never synthesized truth, canonical person identity" | `context_graph_contract.go:48-52` | Explicitly NOT a person. Speaker edges `authored_by_asserted`/`spoken_by_asserted` target `ctx_entity` only (`:200`). Resolution to a person happens elsewhere (`resolved_as` in Brain pack). |
| Python intermediate | `actor_refs`, `recipient_refs: list[RevisionRef]`, `author_ref` (`Provenance`) | `intermediate_graph.py:60-75` | refs to revisions, not persons by name. |
| Review overlay | `ReviewParty{label, entity_id}` for `addressed_to`/`about` | `P/modules/workbench/api/app/types/context_review.py:23-26` | A labelled party with optional entity id; uses `label` free text. |
| Container Studio | `Container.identity_basis="sms_backup_owner_person"`, `metadata.person`, `sms_owner_numbers`; findings `unknown_owner`, `owner_not_in_people_map`; `package.identity: object FLEXIBLE` | `Consignatio/ContainerStudio/src/propria_containerkit/sms_sets.py:196-226`; `platform_store.surql:92` | Holder = free `identity` object; `UNDETERMINED` sentinel. ADR fields (holder as named person, device id, platform, source party, acquisition date/method) are not typed columns (not checked inside `identity`/`metadata`). |
| Geo | `geo_source.subject: option<string>`, "Whose device/account produced it; set by the owner, never inferred" | `0001_geo_timeline.surql:21-22` | = device holder. Free text string, not a person ref. |

Findings:
- Device holder / source party / communication party: only partly present. `message_corpus`, `perspective_person_ref`, `geo_source.subject`, `Container.metadata.person` each carry a piece, with four different names and types (enum, ref, string, string).
- No store carries a `communication_party` per message.
- Unknown person: `unresolved: <raw id>` not found as a literal; Container Studio uses a sentinel `UNDETERMINED`, parsers use a review flag, Brain has no unknown-person state beyond not creating a `resolved_as` edge.
- Raw identifier plus resolved person together: only `registry.entity` (PG) types phone/email/handle separately; Brain needs `aliases/externalRefs`.

---

## 4. REVIEW / STATE fields

| Where | Values | Path | Stage |
|---|---|---|---|
| PG `ai.review_state` / `ReviewState` | `unreviewed, in_review, approved, rejected, needs_more_evidence` | `P/server/contracts/case_management.py:25-31`; snapshot `:643` | S5-S7 |
| Python `AnalyticalRecord.review_state` | `candidate, source_checked, reviewed, rejected` | `intermediate_graph.py:61` | S6 |
| `context_export.review_state` | `unreviewed, reviewed, disputed` | `P/server/contracts/context_export.py:93,127` | S5 |
| `InvestigationGapTicket.status` | `open, blocked, resolved, abandoned, superseded` | `intermediate_graph.py:~254` | S6 |
| `ChangeImpactRecord.state` | `proposed, pending_review, applied, closed_no_change` | `:~274` | S6 |
| `TheoryPayload.lifecycle` | `proposed, active, dormant, abandoned, superseded` | `intermediate_payloads.py:~133` | S6/S8 |
| `ConditionPayload.state` | `satisfied, unsatisfied, unknown, disputed` | `:~141` | S8 |
| Timeline `AuthorityState` | `candidate_context, evidence_approved, amendment_candidate` | `P/server/timeline/models.py:20` | S6/S7 |
| Timeline `VerificationState` | `unverified, disputed, verified, revoked, superseded` | `:21` | S6/S7 |
| Brain `knowledge_fact.status` | `active, competing, retracted, superseded, compacted, corroborating` | `BRAIN/src/db/schema.surql:64-65` | S4 |
| Brain `candidate.status` | `pending, committed, merged, duplicate, rejected, expired`; kind `entity, fact, relation, scene, state_delta` | `0049_candidates.surql:65-66`, `0110:51-52` | S4/S5 |
| Brain `source_document.status` | `received, indexing, indexed, committed, failed, purged` | `0048_source_document.surql:50-51` | S3/S4 |
| Brain `fact.grounding` | `grounded, ungrounded` | `0115_fact_grounding_status.surql:24` | S4 |
| Container Studio `proposal.state` | `proposed, approved, rejected` | `platform_store.surql:32` | S1 |
| `membership_revision.state` / `membership_entry.decision` | `preparing, committed` / `include, exclude` | `:153,171` | S1 |
| `package` confidence (detector) | `probable`, `candidate` seen in `sms_sets.py:204` | `ContainerStudio/.../sms_sets.py` | S0 |
| Message-data editor / review overlay | `relevant: bool\|None`, `about_child: yes/no/unsure`, `addressed_to`, `about`; append-only revisions | `P/modules/workbench/api/app/types/context_review.py:28-36` | S5 |
| Horizon in overlay API | `Horizon = "as_lived" \| "hindsight"` (read mode); flag `foreshadowing: bool`, `horizon` always `hindsight` | `context_review.py:20,54-62`; Go `context_review_api.go:10-14,128` | S5 |
| Source review marks (planning) | `Known original`, `Evidence candidate`, `Hindsight`, `Send to Surreal` | `docs/planning/workbench-rebuild-20261018/ORIGINAL-AND-EVIDENCE-MARKS.md`, `schema/DOCSTORE-SCHEMA.md:1164-1167`, `dispatch/U10-bulk-review.md:18` | S2b/S5 |
| Report `PortableMaster` | `portable_master/validation.py`, `schema.json` mention foreshadowing | `P/server/analysis/portable_master/` | not read |

The marks `known_original`, `evidence_candidate` and a Hindsight mark exist in the planning schema and bulk-review UI (`web/src/components/review/bulk-review-panel.tsx`, `web/src/lib/bulk-review-client.ts`); a persisted `record_foreshadowing_flag` table exists for hindsight only. A writer path exists in `P/modules/workbench/api/app/service/bulk_review.py` and `app/types/bulk_review.py` (also named in `P/server/analysis/portable_master/schema.json`); its stored value set and table were not read (not checked).

---

## 5. CROSS-WALK

Verdict key: MATCH = same meaning and name; ALIGN-WITH-RENAME = same meaning, different name or type; CONFLICT = same name/slot, different meaning, or contradictory rules; MISSING = needed and absent.

### 5a. The three clocks

| Clock | Canonical record (PG lane) | Python intermediate | Brain | Go ctx graph | Timeline/Timesketch | Geo | Container Studio | Verdict |
|---|---|---|---|---|---|---|---|---|
| **C1 happened** | `occurred_at` | `occurrence_time_refs` (refs) | `validFrom/validUntil` (fact, edge, belief) and `occurredAt` (episode, doc, asset) | `OccurredAt` | `occurred_at`, `valid_from/valid_to`; `datetime` = `display_at_utc` | `start_utc/end_utc/time_utc` + offset | `first_at/last_at` | ALIGN-WITH-RENAME. Four names (`occurred_at`, `occurredAt`, `validFrom`, `start_utc`). Brain splits "document occurred" from "fact valid"; nothing says they differ. |
| **C2 discovered/known** | `disclosure_tier` (category) + `working.source_available_from()` (computed); `knowledge_time` is mislabeled | `knowledge_snapshot_ref` (as query input) | none; `knownAt` is journal-based C3; TEMPORAL.md explicitly "No actor-discovery timestamp" | `SourceAvailableFrom` | `source_available_from` | none | `acquired_at` required by ADR-0101 but not a column | CONFLICT in meaning of `knowledge_time`; MISSING as a stored per-fact "became known to the owner" value everywhere except `time_assertion.discovered_at` (PG). |
| **C3 recorded** | `knowledge_time` (also `created_at`) | not owned (adapter) | `recordedAt`, `createdAt`, `invalidatedAt/retractedAt` | none | `created_at`, receipts | `loaded_at` | `created_at`, `*_at` decisions | ALIGN-WITH-RENAME. Brain `knownAt` = replay of C3. |

Per-axis verdict for the owner's rule "tri-temporal labels, hindsight = a filter":
- **Present and usable as the C2 basis:** `source_available_from` (PG function and Go/Timeline copies). It is derived (first-party = occurred_at; acquired third party = approved acquisition date), not a free-standing label.
- **Not present:** a per-fact, per-actor "when Matt learned this" (`discovered_at`) outside `analysis.time_assertion`. The "discovered" tier of `disclosure_tier` has no companion timestamp on the canonical record.

Concrete clock conflicts:
1. **`knowledge_time` is named for C2 and holds C3.** `records.py:89` comment says "when the platform learned it"; `finalize()` stamps `now()` (`:479-496`); `evidence/AGENTS.md:27-29` says never use as horizon predicate. But `working.horizon_visible()` (`schema_snapshot...sql:2779-2797`) does use `row_knowledge_time <= p_horizon` (not checked whether still called), and the Go foreshadowing table has its own `knowledge_time` (also C3). One name, one wrong meaning; owner-rule hindsight filter built on it would filter on ingest time.
2. **Brain `knownAt` vs owner "known = discovered".** Brain defines `knownAt` as "application state learned through that instant" (journal of Brain writes). If Propria extraction runs today on a 2024 message, `knownAt` = today (C3), not when Matt learned it. TEMPORAL.md concedes "No actor-discovery timestamp ... is inferred." Horizon-delta over Brain would currently have to use `validFrom` plus `source_available_from` carried in `meta`, not `knownAt`.
3. **Message timestamp becomes fact `validFrom`.** `chunk_conversation.py:39-46`: the chunk's first dated turn is used as the facts' `validFrom` (`brain_extract.py:33`). That is "when it was said" (statement time) written into "when it was true". TemporalBindings keeps `statement_time_refs` and `occurrence_time_refs` apart; Brain has no statement-time column.
4. **Display time falls back to C2.** `timeline/generation.py:152-160` shows `source_available_from` as `display_at_utc` when occurrence is absent.
5. **Brain datetime columns cannot be unknown:** `knowledge_fact.validFrom`, `episode.occurredAt`, `memory_episode.occurredFrom/To`, `evidence_asset.occurredAt`, `source_document.occurredAt`, `semantic_belief.validFrom` are non-optional. The Propria feeder raises on an undated chunk (good, no fake date), so an undated source simply cannot be extracted. `knowledge_edge.validFrom` is optional with defined NONE semantics (0164), so edges and facts disagree.
6. **Ingest time stands in for event time:** `pack-seed-ingest.service.ts:157` (`?? new Date()`), and `NormalizedRecord.knowledge_time` default. `intermediate_graph.py:27` explicitly forbids it ("not the ingestion timestamp"), so the rule exists on one side only.
7. **Precision has three vocabularies:** `ai.precision_class` (`exact/approximate/inferred/uncertain`) on `time_assertion`; `point/interval/uncertain` on `timeline.event_candidate` and Go events; free string `TimePrecision` on Go ctx nodes; Brain has none; canonical record has none; Geo has none (provider probabilities only).
8. **Timezone:** canonical record keeps UTC only (naive forced to UTC, original offset lost). `time_assertion` and Geo keep offset/`tz_source`. Geo displays everything in Eastern regardless of stored offset. ADR-0101 "each device's timezone and clock is kept" has no typed home on a package.
9. **Time as graph edge:** pack predicates `known_from`, `recorded_at`, `message_sent_at`, `corrected_at` duplicate column clocks; `known_from` has no defined value type.
10. **Hindsight representation:** `disclosure_tier` (`contemporaneous/hindsight/discovered`, on records), `disclosure_horizon` (same enum, on `time_assertion`/`timeline_event`), `Horizon` (`as_lived/hindsight`, overlay read mode), `horizon='hindsight'` column on foreshadowing rows, `knowledge_snapshot_ref` (Python), `knownAt` (Brain). Six forms of "hindsight or not"; the owner's rule wants one query filter over time labels. Note `as_lived` here is a query mode name; OWNER-RULES says no "as-lived walk" process, so the name is only a read parameter, but it is a different word from `contemporaneous`.

### 5b. Graph label sets

| Relation idea | Brain / pack | Go ctx graph | Python | PG/other | Verdict |
|---|---|---|---|---|---|
| derived-from / provenance | `derived_from` | `derived_from` | `Provenance.input_revision_refs` | `ctx_approved_provenance`, `derived_from uuid[]` | ALIGN-WITH-RENAME (3 names + array columns) |
| support / conflict | `supported_by`, `contradicted_by` (support-edges.ts) and `conflicted_by` (pack) | none | `stance: supports/challenges/...` | -- | CONFLICT (`contradicted_by` vs `conflicted_by`) |
| speaker | `spoken_by_asserted`, `authored_by_asserted_*` | `authored_by_asserted`, `spoken_by_asserted` | `actor_refs` | -- | MATCH for the two edges (names equal) |
| mentions / asserts / describes | same names | same names | -- | -- | MATCH |
| before | `before` (pack timeline) | `before` (strict source-turn order) | `sequence` | -- | CONFLICT (same label, different preconditions) |
| container/membership | -- | `contains`, `has_version` | -- | Container Studio `member`, `package.owner`, `tagged` | ALIGN-WITH-RENAME |
| time as edge | `known_from`, `recorded_at`, `message_sent_at` | -- | -- | columns | CONFLICT (edge vs column, C2/C3 mixed) |
| geo | -- | -- | -- | `geo_next`, `geo_within`, `geo_leg`, `geo_trip`, `geo_radar_match` | MATCH within domain; no link to person/time labels, so MISSING cross-domain bridge |
| registry | no central edge-kind registry; Brain `knowledge_predicate` table and pack JSON; Go hardcodes list | -- | -- | -- | MISSING |

"Proper graph labels" per the owner: the three graph label sets (Brain pack, Go ctx edges, Python reified relations) overlap on about eight names and conflict on the three above. Only the Go list is closed and validated; Brain `kind` is open.

### 5c. Person identity

| Aspect | Verdict |
|---|---|
| Named person | ALIGN-WITH-RENAME: Brain `person` (entity), PG `registry.entity` person, canonical `sender` string; none is a shared person key. |
| Raw identifier kept next to the person | ALIGN-WITH-RENAME / partial: PG entity types phone/email/handle; Brain `aliases/externalRefs/account`; canonical `recipients.identity` string. |
| `unresolved: <raw id>` | MISSING as a literal and as a state; ad hoc flags/sentinels instead (`sender_unresolved`, `UNDETERMINED`, `unknown_owner`). |
| Device holder | CONFLICT (four names/types): `perspective_person_ref` (Go), `geo_source.subject` (string), Container `metadata.person`/`identity`, none in canonical record. |
| Source party (first/second/third) | ALIGN-WITH-RENAME: `message_corpus` has only first_party/acquired_third_party (no second party). |
| Communication party per message | MISSING. |
| Brain business types in the enum | CONFLICT with "personal history" use: `customer`, `staff`, `asset` still valid, no `device`/`phone`. |
| Go ctx graph entity | MATCH with ADR intent: source-asserted entity only, never canonical person. |

### 5d. Review / state

| Concept | Names found | Verdict |
|---|---|---|
| unreviewed to reviewed to approved/rejected | PG `unreviewed/in_review/approved/rejected/needs_more_evidence`; Python `candidate/source_checked/reviewed/rejected`; export `unreviewed/reviewed/disputed`; timeline `unverified/disputed/verified/revoked/superseded`; Brain `pending/committed/merged/duplicate/rejected/expired`; Container `proposed/approved/rejected` | ALIGN-WITH-RENAME at best: five vocabularies for "has a human looked", plus `rejected` in four of them with different effect. No shared mapping table. |
| candidate vs evidence | timeline `authority_state: candidate_context/evidence_approved/amendment_candidate`; Python `review_state=candidate`; planning mark `evidence_candidate`; Brain `candidate` table (extraction candidates) | CONFLICT on the word "candidate": it means extraction proposal (Brain), review stage (Python), authority state (timeline) and an owner mark (planning). |
| hindsight / foreshadowing | `record_foreshadowing_flag` (hindsight-only table) | MATCH for the write side. Read side is the 6-form problem in 5a.10. |
| Known original / Evidence candidate / Hindsight / Send to Surreal | planning schema, bulk-review UI and workbench API writer (`bulk_review.py`); persisted value set not read | not checked (exists, vocabulary unverified). |
| `status` word reuse | `knowledge_fact.status`, `source_document.status`, `candidate.status`, `InvestigationGapTicket.status`, `membership_revision.state`, `ConditionPayload.state` | CONFLICT-by-name (same word `status`/`state`, unrelated lifecycles). |

---

## 6. Concrete conflicts, ranked for the owner's rule ("accurate tri-temporal labels, proper graph labels")

1. `knowledge_time` is named and documented as "when the platform learned it" but is ingest time (C3). It cannot be the C2 hindsight label, yet `working.horizon_visible()` takes it as the predicate. (`records.py:89,479-496`; `schema_snapshot...sql:2779`; `evidence/AGENTS.md:27-29`.)
2. There is no stored per-fact "became known to the owner" (C2) outside `analysis.time_assertion.discovered_at`; elsewhere C2 is derived (`source_available_from`) or categorical (`disclosure_tier`). Brain `knownAt` is Brain's own write journal, not C2.
3. Brain facts, episodes, documents and assets require a non-null C1; a source with unknown date cannot be stored (the feeder raises). Only `knowledge_edge.validFrom` can be NONE.
4. A message timestamp is written to Brain as the fact's `validFrom` (statement time conflated with validity).
5. Six representations of the hindsight switch (5a.10).
6. Three precision vocabularies plus none in the canonical record and Brain.
7. `contradicted_by` vs `conflicted_by`; `derived_from` vs `ctx_approved_provenance`; `before` meaning two things; time predicates duplicating time columns.
8. Device holder, source party and communication party have no single typed home; `unresolved: <raw id>` absent.
9. Timezone: canonical record is UTC-only; Geo displays Eastern only; per-device clock/timezone from ADR-0101 has no column.
10. "Candidate" and "status" words each mean four different things.

## 7. What upstream stages must supply (for horizon-delta over labels)

| Stage | Must supply |
|---|---|
| S0/S1 | Per package: holder (named person ref), source party, acquisition date and method (the `acquired_at` that `source_available_from` needs), device timezone/clock offset. Currently only free-form `identity`/`metadata` (not checked inside). |
| S2 | Per record: `occurred_at` (nullable) with original offset and precision; `unresolved: <raw id>` for unknown sender/recipient plus raw identifier; communication party; native sent/received converted via holder. |
| S2b | Owner review marks and per-file metadata edits written as append-only revisions (the overlay table pattern at `context.record_*_revision`), including holder/date corrections. |
| S3 | Chunk carries C1 range, `source_available_from`, and statement-time separately from fact validity. |
| S4 | Extractors emit C1 interval, precision, and `unknown` explicitly (not `now()`); Brain columns need to allow NONE for facts. Edge kinds from one registry. |
| S5 | Review state mapped onto one vocabulary; hindsight flag as a time-label filter, not a table-only read mode. |
| S6 | Horizon filter takes `source_available_from` / discovered_at, never `knowledge_time` (C3). |
| S7 | Evidence promotion records C3 only (when promoted); no new clock. |

## 8. Not checked (explicit)

- Which PG time columns are still the live write path after the move to SurrealDB (OWNER-RULES) (only the 2026-09-07 snapshot read).
- Whether `working.horizon_visible()` is still called anywhere.
- Contents of `package.identity`, `package.detector`, `members.*.metadata` for holder, acquisition and timezone values.
- `humancontext` `perspective` values; `ctx_approved_*` time fields; `portable_master` schema.
- The "temporal adapter" named in `intermediate_graph.py:28`.
- The stored form of `known_original` / `evidence_candidate` in `bulk_review.py`.
- Old `vestigia/db/graph/*.surql` relations; Brain `knowledge_predicate` table contents; `BRAIN/propria/TEMPORAL-FILES.json`.
- Live databases were not queried; everything above is from schema and source files.
