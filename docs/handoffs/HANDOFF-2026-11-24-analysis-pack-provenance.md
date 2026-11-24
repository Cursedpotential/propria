# Analysis pack provenance correction — 2026-11-24

## DEAD

The persisted AI-chat domain list and domain-scoped Analysis packet keys are superseded. The corrected AI-chat path has no permanent per-message context rows.

## PIVOTED

Chonkie proposes subject-boundary chunks from the original export. The run waits for the owner's first approval before persisting application records. Approved chunks go to Brain and its relevance router chooses the pack. The owner reviews each typed candidate, and a kept revision reaches the appropriate typed Analysis table and links.

## RULINGS

The 22:30 and 06:57–07:01 owner decisions are in `docs/OWNER-RULES.md` at `2a2f7a2ad` and `2ddac2976`. The November 24 07:15 correction arrived from the review lane through the peer handoff. It specifies actual pack ID/version as the extraction provenance on each published record and replaces the earlier domain addenda. Analysis source links reopen the exact original export.

## UNCOMMITTED

The review, held-candidate contract and coverage audit describe the corrected contract. The November 23 DDL and its receipt remain available at their prior revisions. The graph-priority increment adds existing-relation projections to the Workbench API source. No DDL was applied and no runtime was deployed.

## BLOCKED ON OWNER

The follow-up schema requires separate approval after the Personal history and Legal packs' exact predicate vocabulary and proposed Analysis mapping have been reconciled. The existing parked AI-chat runs and prior retained source generations were left open as found. Existing source and data remain preserved.

## Live inventory and implementation effects

- Read-only `INFO` on 24 November returned 72 live Analysis tables. The same 54 tables carry `domain` and `source_chunk_refs`. In the named `source_chunk_provenance` type, `domain`, `segment_domain` and `taxonomy_version` are required and `secondary_segment_domain` is optional. `claim`, `event` and `conversation_analysis_packet` each returned zero rows. This makes the legacy shape a concrete compatibility issue even before a new AI-chat publisher can run.
- The affected tables are `assesses`, `assessment`, `association_candidate`, `behavior_annotation`, `behavior_observation`, `broadens`, `change_impact`, `claim`, `competes_with`, `condition`, `contradicts_candidate`, `conversation_analysis_packet`, `corrects`, `decision`, `depends_on`, `describes`, `draft_revision`, `elaborates`, `event`, `event_reconciliation`, `evidence_assessment`, `evidence_relation`, `expresses`, `forks_from`, `interest`, `interpretation`, `investigation_gap`, `issue`, `issue_analysis`, `knowledge_snapshot`, `lane_mismatch`, `lead`, `mentions`, `narrows`, `occurred_before`, `participated_in`, `pattern_hypothesis`, `processing_run`, `proposition`, `question`, `recollection`, `records_decision_about`, `reopens`, `repeats`, `replaces`, `report`, `review`, `review_decision`, `said_by`, `same_event_as`, `strategy`, `supports`, `task` and `theory`.
- The existing held-batch and legacy S5 projection build source links through persisted Intake context rows and code-point spans. The corrected implementation needs an approved chunk's source map to reopen the exact file/version, archive member when present, native conversation and message IDs, and exact statement offsets. The message identifiers are source coordinates. Verify the proof using original bytes and no newly written per-message context rows.
- The pre-correction source registry includes `ai_chat` and `legal`, while the existing `intermediate_context` adapter declares an intermediate payload vocabulary. Those declarations are historical input to the audit. The new coverage table must come from the actual Personal history and Legal pack manifests, one dispatch from versioned predicate to typed destination and permitted links. The existing historical episode-definition seed is still pending. Brain's internal extraction evidence and conflict logic do not grant an Analysis evidence disposition.

## Coordination and resumption

Review agent `agent-pid31968` replied on A2A task `01a20d7d-fb47-7b54-92df-19c3f6f49fe8` that the atomic packs are owned by the separate `Propria-0c24` Codex chat. The App planning handoff lane owns chunk transport. The pack lane has the work order and will send IDs, versions, exact predicates, payload fields and relationship definitions. The three incoming work-order and acceptance messages were acknowledged.

The 07:17 follow-up specifies one versioned predicate mapping as data for the publisher's output filter. Validate every keep against the existing Pydantic handoff contracts. Keep unmapped or invalid candidates held with the exact reason visible in review. Successful keeps carry pack ID/version, mapping version and contract version. The coverage audit now inventories all 37 existing `ai_chat` local IDs and the 19 external `intermediate_context` local IDs as provisional inputs.

Once available, reconcile each predicate against the original handoff's types, exact source and review requirements. Record missing predicates or targets in the coverage table and review the compatibility changes against the live schema before an apply is proposed. A real approved run must show the first-approval stop, Brain pack receipt and kept typed output with working original-export source links.

## Graph priority at 07:21

The review lane relayed that graph relationships belong to the first Analysis pass. Live reads verified `mentions`, `participated_in`, `occurred_before`, `same_event_as` and `contradicts_candidate` are already applied, with zero rows in each. This scope needs no new relation tables. `same_event_as` projects an applied `event_reconciliation`. A candidate contradiction retains both endpoint revisions, source basis and proposed status.

The existing Brain held relation wire carries indexes local to its run and chunk. The current AI-chat facts do not supply enough exact, reviewed Analysis endpoint IDs to publish participation, order or conflicts directly. The current graph writer has owner-selected `said_by` and `describes` paths. An upstream held-link contract needs explicit kept candidate or verified identity references and the relation's original-export span. Asked the review lane to identify the App planning handoff branch or contact for that agreement. The relationship tables exist, and this is a producer/publisher contract dependency.

Live Workbench still returned zero Claims and Timeline items for the adopted ChatGPT package. Its two existing executions remained parked at P1 and P2 with no held candidates. No run was started or advanced. This is the acceptance baseline for a future real reviewed graph.

The Workbench source update reuses `GET /api/timeline` with `view=events|claims` and `view=undated&kind=event|claim`. All four reads can bind `package` and `conversation` together. Claim and event-account results add `mentions`. Events add `occurred_before.earlier` and `occurred_before.later`. Each adds scoped `conflict_details.incoming` and `conflict_details.outgoing`. Relationship IDs, endpoint refs, stored basis/status and exact scoped source-span refs are carried through. The new detail projections omit rejected edges. Existing response fields remain available.

The three reader files compiled and imported on the VPS devbox. Their exact generated SELECT statements ran against live Analysis with an actual native conversation ID from the retained ChatGPT plan and returned zero rows in all four views. This verifies the query execution and scope plumbing against current empty data. The populated graph, UI wiring and original-export span reopening remain unverified.

## Review-to-commit proposal received on A2A

The review lane proposed owner review, then the Brain reviewed commit, then the Analysis output filter over committed records. App planning is verifying the actual read contract. The Analysis writer is paused at that boundary. Held entity indexes remain extraction coordinates.

- Brain's `POST /v1/documents/:id/review` calls `commitReviewed` and the first successful response returns `entityIds`, `factIds` and `edgeIds`. Its replay response supplies empty ID arrays. Candidate status updates record a per-candidate `commitRef`. Verify the authorized readback for the exact owner decision and its approved candidate IDs before using any committed objects. A document-level status or an unfiltered list of Brain records cannot stand in for that join.
- Committed fact source includes `objectMeta`, contributing indexer provenance and the leader's evidence span. The committed relation writer stores document ID, origin and confidence on the edge. An exact per-link span is absent in that write path. The candidate audit or a commit receipt therefore needs to preserve the approved relation span separately while the committed relation supplies its endpoints.
- Brain's folded-name grouping supplies Brain entity identity. The Analysis filter must resolve those IDs through its reviewed `person`, `identifier` and `identifies` records and surface unresolved identities. Event identity remains a separate applied reconciliation. No Brain review, Analysis write or deployment was executed to verify this proposal.
