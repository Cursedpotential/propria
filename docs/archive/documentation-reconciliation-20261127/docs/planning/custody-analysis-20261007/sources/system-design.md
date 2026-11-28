# Complete Custody-Analysis Graph and Agent System Design

## Report status

This is the final completeness-reviewed design compiled from the full conversation. It incorporates the context-to-evidence boundary, SurrealDB-first analytical architecture, current-platform gaps, Family Court Toolkit limitations, graph-of-graphs design, communication and geospatial analysis, behavioral analysis, legal strategy and vulnerability analysis, agent structure, algorithms, controls, implementation phases, examples, evaluation, and acceptance criteria.

This is an inspection and design deliverable only. It does not authorize modification, deployment, source acquisition, contact with any person, evidence promotion, legal filing, or creation of external records.

The Family Court Toolkit software conversion may be operational as a local read-only MCP application, but its legal content remains publication-blocked pending remediation, current-source verification, missing safety-critical modules, and Michigan attorney review. The earlier toolkit audit also identifies legal, deadline, security, integrity, portability, and distribution defects—including missing UCCJEA, domestic-violence/CPS, and appeals coverage—that must prevent the toolkit from being treated as a complete or authoritative legal rules engine.[^1][^2]

## Governing design doctrine

### System purpose

The system should:

- Import and normalize case-related context without modifying originals.
- Preserve exact source references, lineage, transformations, access restrictions, corrections, and failures.
- Traverse relationships among people, accounts, messages, documents, statements, reported events, locations, resources, orders, and legal authorities.
- Build case-wide and focused timelines without manufacturing certainty.
- Preserve competing accounts instead of producing a single supposedly authoritative narrative.
- Compare statements, commitments, denials, allegations, proposed arrangements, recorded outcomes, and later corrections.
- Identify source-linked analytical observations and candidate patterns.
- Search actively for contradictions, qualifications, benign explanations, positive conduct, and material that challenges the user’s interpretation.
- Connect human-reviewed factual propositions to possible legal elements, theories, counterarguments, vulnerabilities, procedural vehicles, and remedies.
- Permit authorized humans to select candidate material for a separate evidence-preparation workflow.
- Prevent analytical systems from assigning evidence status.

### Four-stage boundary

| Stage | Contents | Permitted result | Forbidden implication |
|---|---|---|---|
| Context ingestion and analysis | Sources, messages, documents, locations, extracted statements, event accounts, entities, relationships, observations, hypotheses, findings | Searchable and reviewable analytical context | Evidence, truth, admissibility, credibility, or legal liability |
| Candidate selection | Human-selected context and findings proposed for preparation | Candidate handoff | Evidence status or completed custody |
| Formal evidence workflow | Separately authorized hashing, preservation, handling, documentation, approvals, and receipts actually required by the deployed platform | Pending, failed, rejected, revoked, or completed formal workflow | Judicial acceptance or substantive truth |
| Completed artifacts | Artifacts or packages for which the separate formal workflow completed | Read-only completed-artifact reference | Automatic admissibility, authenticity, weight, or correctness |

### Terminology rules

Use:

- `source material`
- `imported context`
- `normalized context`
- `content unit`
- `source family`
- `extracted statement`
- `factual proposition`
- `reported event`
- `event account`
- `event cluster`
- `analytical observation`
- `analytical hypothesis`
- `human-reviewed finding`
- `candidate handoff`
- `processing fingerprint`
- `formal evidence hash`
- `completed artifact reference`

Do not use context-stage names such as:

- `evidence_graph`
- `evidence_message`
- `evidence_event`
- `evidence_id`
- `evidence_confidence`
- `verified_truth`
- `proven_fact`
- `confirmed_abuser`
- `lied`
- `is_narcissist`
- `committed_parental_alienation`

### Authority model

SurrealDB should be authoritative only for the analytical domain:

- Every input affecting an analytical finding must have a validated SurrealDB representation.
- Analytical graph state, timelines, observations, hypotheses, reviews, and candidate handoffs are read from SurrealDB.
- A finding must be reproducible from a pinned analytical generation or snapshot.
- Upstream systems remain authoritative for records they originate.
- Original-file repositories remain authoritative for retained originals.
- PostgreSQL may remain authoritative for workflow authorization, formal promotion, custody, canonical receipts, and operational registries.
- The formal evidence service remains authoritative for evidence-workflow state.
- A SurrealDB reference to a completed artifact is not the authority that completed the workflow.

## Best analytical structure

The recommended analytical chain is:

```text
Original source
  → Source version
  → Exact locator
  → Content unit
  → Extracted statement
  → Proposition
  → Event account
  → Event cluster
  → Observable interaction episode
  → Analytical observation
  → Pattern hypothesis
  → Human-reviewed finding
  → Reviewed factual proposition
  → Potential legal relevance
  → Legal element
  → Legal theory
  → Counterargument
  → Vulnerability
  → Candidate handoff
  → Separate formal evidence workflow
  → Completed artifact reference
```

This structure prevents the following collapses:

- Source text is not automatically accurate.
- A statement is not automatically an event.
- An event account is not an authoritative event narrative.
- A contradiction is not deception.
- Repetition is not automatically a pattern.
- A pattern hypothesis is not a diagnosis.
- A reviewed finding is not automatically legally relevant.
- Potential legal relevance does not satisfy a legal element.
- A legal argument is not evidence.
- Candidate selection is not formal promotion.
- Formal workflow completion does not establish truth or judicial acceptance.

## Existing-platform findings

### Existing strengths

The repository and prior design work provide useful foundations:

- Conversation ingestion and extraction paths.
- Temporal-based orchestration patterns.
- Deterministic conversation identifiers.
- Bounded extraction windows.
- Proposed send-to-Surreal behavior.
- Workbench and API concepts.
- A proposed conversation schema.
- Family Court Toolkit material covering incident documentation, authentication, preservation, communication protocols, parenting plans, behavioral patterns, legal-factor mapping, and IRAC analysis.
- Decisions favoring LangGraph for bounded analytical state machines and LlamaIndex for retrieval/indexing rather than canonical writes.
- Claim-centered search concepts covering supporting, contradicting, qualifying, contextual, derivative, unresolved, and missing material.

### Toolkit release status

The Family Court Toolkit cannot presently serve as an authoritative legal-rules engine. Its audit reports:

- Missing safety-critical modules, including UCCJEA, domestic-violence/CPS, and appeals coverage.
- Deadline defects.
- Incorrect or semantically unrelated authorities.
- Stale statutes and source material.
- Authentication overstatements.
- An unresolved source ledger.
- Integrity-manifest mismatches.
- Portability and packaging problems.
- A requirement for current official-source verification and licensed Michigan attorney review before publication or filing use.[^1]

The converted local Codex/MCP application is separately reported as installed, enabled, read-only, protocol-tested, and operational, but that software status does not clear the legal content for publication.[^2]

### Current structural gaps

| Gap | Risk | Resolution |
|---|---|---|
| SurrealDB authority ambiguity | Confusion between analytical authority and original/custody authority | Amend architecture language by authority domain |
| Live deployment unknown | Design may target nonexistent capabilities | Verify deployed versions, schemas, pollers, indexes, credentials, and integrations |
| Schemaless conversation records | Silent drift and inconsistent analytical objects | Introduce schema-full context, analysis, review, and handoff records |
| Broad database editor rights | Agent could write outside its intended domain | Use an isolated analysis database or a restricted API/service role |
| Single confidence fields | Truth-like scores collapse distinct uncertainties | Track extraction, identity, temporal, interpretation, source, and legal uncertainty separately |
| Missing exact source-location model | Findings cannot be reliably reproduced | Add first-class locators and citation validation |
| Missing transformation lineage | Derived objects cannot be reconstructed | Record every transformation input, output, version, model, prompt, and configuration |
| Missing source-family model | Copies and forwards can be mistaken for corroboration | Group derivative records by origin and lineage |
| Message-to-event shortcut | Extracted interpretation may be treated as an event | Add statements, propositions, and event accounts |
| Narrative collapse | Competing accounts may merge into one story | Cluster accounts while preserving account-specific attributes |
| Weak temporal model | Message time and alleged event time may be confused | Add typed times, ranges, original expressions, and ordering constraints |
| Weak identity model | Names, devices, accounts, and people may be conflated | Add mention-level identity assertions, ambiguity, merges, and reversible splits |
| Weak communication model | “Ignored,” “blocked,” or “read” may be inferred incorrectly | Add channel, delivery, request-response, block, platform-hop, and gap graphs |
| Weak geospatial model | Device observations may be treated as person locations | Separate claims, observations, device attribution, accuracy, and comparison results |
| Missing correction history | Corrections may overwrite earlier analytical state | Use immutable revisions and supersession |
| Missing dependency/invalidation model | Findings remain current after source changes | Build dependency edges and stale/reprocess states |
| Missing access-policy graph | Retrieval may leak across matters or restrictions | Bind source, object, edge, tool, and run access server-side |
| Missing behavioral safeguards | Pattern labels may become diagnoses or accusations | Operationalize behaviors, require alternatives, counterexamples, and symmetrical review |
| Missing legal graph | Facts, authorities, arguments, and remedies may be mixed | Add authority, strategy, procedure, remedy, and vulnerability graphs |
| Missing legal currentness gate | Stale toolkit rules may be used as current law | Require official source, effective date, verification, treatment, and attorney-review status |
| Missing candidate handoff model | Analytical review may be mistaken for promotion | Add separately authorized candidate records |
| Missing formal completion synchronizer | Ordinary workflow success could imply evidence completion | Accept only verified external completion receipts through a restricted service |
| Incomplete incremental processing | Additions and corrections may not reach every analytical sink | Implement one durable outbox consumer with cursors, retries, dead letters, and replay |
| Framework decisions not proven deployed | Architecture may assume unavailable runtime components | Verify actual deployment before implementation-specific design |
| Source duplication | Counts, contradictions, and source independence may be distorted | Reconcile copies through source families and canonical upstream identifiers |
| Incomplete import visibility | Missing material may appear to be nonoccurrence | Represent failed, rejected, inaccessible, and partial imports explicitly |

## Platform stack

| Component | Selected role | Required development | Explicit non-role |
|---|---|---|---|
| SurrealDB | Unified authoritative analytical store | Schema-full graph families, temporal history, snapshots, vector/text/geo verification, restricted writes | Original-file or formal evidence authority |
| PostgreSQL | Existing operational records, registries, outbox, authorization, formal receipts | Reliable event publication, source-version contracts, formal-workflow predicates | Competing analytical store |
| Temporal | Durable imports, retries, checkpoints, human waits, reprocessing, formal sequencing | Worker/poller verification, idempotent activities, reference-only histories | Analytical reasoning engine |
| LangGraph | Bounded analytical investigation state machine | Typed state, stopping rules, validation, contrary-context branches | General workflow durability or unbounded autonomy |
| LlamaIndex | Retrieval adapters, source navigation, optional independent extraction lane | Keep behind restricted Surreal retrieval tools | Canonical storage or unvalidated writer |
| n8n | Review inboxes, operator actions, notifications, approval presentation | Strong identity, authorization, and receipt handling | Evidence authority merely because a workflow node completed |
| Weaviate | Upstream discovery/vector source during migration | Corrections/deletes or controlled migration into SurrealDB | Agent-side fallback analytical store |
| Neo4j | Upstream relationship source or parity benchmark | Import and reconciliation adapter | Competing live context graph |
| DuckDB | Batch reconciliation, Parquet validation, staging | Nonpersistent validation jobs | Authoritative analysis database |
| CocoIndex | Existing indexing or narrowly justified incremental imports | Define exact scope and ownership | Mandatory runtime component |
| Object storage | Original-source retention | Stable locators, access policy, source-version resolution | Analytical graph |
| Family Court Toolkit | Domain vocabulary, drafting aids, legal research leads | Legal remediation, source currency, missing modules, neutral operational definitions | Unreviewed legal authority or diagnostic engine |

### Smallest coherent architecture

Begin with:

1. One approved conversation source.
2. Exact message records and locators.
3. Source, identity, message, request-response, timeline, and event-account graphs.
4. One balanced analytical finding.
5. One human review.
6. One candidate handoff proposal.
7. Boundary tests proving no evidence status was assigned.

Do not initially build every graph, connect every upstream database, or deploy every framework.

## Core data model

### Source and provenance records

```text
ctx_source
ctx_source_version
ctx_locator
ctx_content_unit
ctx_attachment
ctx_source_family
ctx_access_policy
ctx_import_run
ctx_import_failure
ctx_transformation
ctx_validation_result
ctx_availability_state
```

### Identity records

```text
ctx_entity
ctx_entity_mention
ctx_alias
ctx_identity_assertion
ctx_identity_merge
ctx_identity_split
ctx_account_identity
ctx_device_identity
ctx_role_assignment
ctx_relationship_assertion
```

### Statement and proposition records

```text
ctx_statement
ctx_proposition
ctx_modality
ctx_speaker_attribution
ctx_quote
ctx_denial
ctx_allegation
ctx_commitment
ctx_request
ctx_response
ctx_correction
ctx_retraction
```

### Event records

```text
ctx_event_account
ctx_event_cluster
ctx_event
ctx_participant_role
ctx_reported_outcome
ctx_event_location
ctx_event_time_expression
ctx_event_ordering_constraint
```

`ctx_event` must organize accounts and shared coordinates; it must not contain a synthesized declaration of what actually happened.

### Analytical records

```text
ana_observation
ana_comparison
ana_pattern_instance
ana_hypothesis
ana_alternative_explanation
ana_counterexample
ana_missing_context
ana_finding
ana_finding_revision
ana_review
ana_invalidation
ana_reprocessing_run
```

### Legal records

```text
legal_jurisdiction
legal_authority
legal_authority_version
legal_holding
legal_standard
legal_element
legal_exception
legal_burden
legal_issue
legal_theory
legal_argument
legal_counterargument
legal_reply
legal_procedural_vehicle
legal_deadline_rule
legal_remedy
legal_vulnerability
legal_verification
```

### Handoff records

```text
handoff_candidate
handoff_selection
handoff_authorization
handoff_workflow_ref
completed_artifact_ref
artifact_status_verification
```

## Edge-assertion model

Sensitive or disputed relationships should not be bare edges. Reify them as assertion records:

```text
subject
  → ctx_relationship_assertion
      → predicate
      → object
      → supporting source accounts
      → conflicting accounts
      → valid-time interval
      → known-time interval
      → uncertainty dimensions
      → review state
      → transformation lineage
```

Do not create:

```text
person:A → gaslights → person:B
person:A → alienates → child:C
person:A → lied_about_location → place:X
```

Create:

```text
ctx_act:123 → directed_toward → person:B
ctx_account:456 → describes → ctx_act:123
ana_pattern_instance:42 → examines → ctx_act:123
ana_pattern_instance:42 → candidate_category → pattern:reality_destabilization
ana_pattern_instance:42 → conflicted_by → ctx_account:902
ana_pattern_instance:42 → has_alternative_explanation → ana_alternative:17
ana_pattern_instance:42 → reviewed_by → ana_review:88
```

## Provenance envelope

Every material statement, event account, observation, hypothesis, finding, and reviewed proposition must resolve to:

```json
{
  "source_ref": "ctx_source:…",
  "source_version_ref": "ctx_source_version:…",
  "locator_ref": "ctx_locator:…",
  "content_unit_ref": "ctx_content_unit:…",
  "supporting_excerpt": "bounded excerpt",
  "transformation_path": ["ctx_transformation:…"],
  "extractor": {
    "name": "…",
    "version": "…",
    "model": "…",
    "prompt_version": "…",
    "configuration_version": "…"
  },
  "uncertainty": {
    "extraction": {"state": "…", "reasons": []},
    "identity": {"state": "…", "reasons": []},
    "temporal": {"state": "…", "reasons": []},
    "interpretation": {"state": "…", "reasons": []},
    "source_completeness": {"state": "…", "reasons": []},
    "legal_relevance": {"state": "…", "reasons": []}
  },
  "review_state": "unreviewed|needs_review|reviewed|rejected|superseded"
}
```

No universal truth score should be calculated.

## Time and correction model

Track independently:

- Source-created time.
- Message time.
- Provider-accepted time.
- Delivery time.
- Display/read-receipt time.
- Reported event interval.
- Capture time.
- Export time.
- Ingestion time.
- Transformation time.
- Correction time.
- Review time.
- Valid-time interval.
- Known-from time.
- Walk-observed time.

Rules:

- Preserve the original expression.
- Preserve timezone and timezone basis.
- Preserve source order independently from chronological order.
- Represent approximate dates as intervals.
- Represent relative references as ordering constraints.
- Do not replace ranges with exact midpoints.
- Create successor revisions rather than overwriting.
- Mark dependent findings stale after corrections.
- Preserve withdrawal and deletion history without silently erasing the prior imported version.

## Complete graph catalog

### Source and lineage graph

**Nodes:** sources, versions, locators, content units, attachments, transformations, imports, validations, source families, availability states.

**Edges:**

```text
has_version
contains
located_at
attached_to
derived_from
transformed_by
imported_during
validated_by
belongs_to_source_family
supersedes_version
corrects
withdraws
unavailable_because
copied_from
quoted_from
forwarded_from
```

**Analyses:** traceability, reproducibility, derivative detection, source independence, import completeness, stale-source detection.

### Identity and alias graph

**Nodes:** people, organizations, accounts, devices, phone numbers, email addresses, social handles, aliases, mentions, identity assertions, merges, splits, roles.

**Edges:**

```text
mentions
may_refer_to
account_claimed_by
account_attributed_to
device_attributed_to
alias_of_asserted
resolved_as
merged_into
split_from
held_role_during
ownership_disputed_by
```

**Analyses:** ambiguous identity, account ownership, speaker attribution, alias history, device-person ambiguity, reversible merge impact.

### Account and proposition graph

**Nodes:** statements, propositions, quotations, denials, allegations, commitments, corrections, retractions, event accounts.

**Edges:**

```text
asserts
denies
alleges
quotes
reports
describes
attributes_to
spoken_by_asserted
supported_by
conflicted_by
qualified_by
superseded_by
repeats_from
independent_of
```

**Analyses:** proposition comparison, account evolution, claim support, source independence, correction and supersession.

### Timeline graph

**Nodes:** time expressions, intervals, ordering constraints, message events, event accounts, corrections, known-from states.

**Edges:**

```text
message_sent_at
occurred_during_reportedly
before
after
overlaps
possibly_simultaneous_with
temporally_conflicts_with
corrected_at
known_from
recorded_at
```

**Analyses:** case-wide chronology, person-focused chronology, issue-focused chronology, uncertainty bands, impossible-order cycles, missing periods.

### Event graph

**Nodes:** event accounts, event clusters, participant roles, reported outcomes, locations, event attributes.

**Edges:**

```text
possibly_same_event_as
account_of
participated_in_reportedly
resulted_in_reportedly
supports_attribute
disputes_attribute
supersedes_account
described_by
```

**Analyses:** event co-reference, competing descriptions, agreed and disputed attributes, outcome comparison.

### Interaction graph

**Nodes:** interaction episodes, communication acts, requests, responses, commitments, boundaries, accusations, denials, threat reports, parenting proposals, outcomes, third-party contacts, resource actions, child-impact accounts.

**Edges:**

```text
initiated_by
directed_toward
sent_through
occurred_during
responds_to
requests
commits_to
modifies
withdraws
denies
accuses
attributes_motive_to
sets_condition_on
threatens_reportedly
references_child
references_order
references_money
followed_by
preceded_by
unanswered_by
resolved_by
escalated_into
deescalated_by
```

**Analyses:** action sequence, escalation/de-escalation, boundary response, issue resolution, participant symmetry.

### Commitment-outcome graph

**Nodes:** commitment, actor, beneficiary, action, condition, due interval, modification, withdrawal, claimed outcome, recorded outcome, excuse, repair.

**Edges:**

```text
made_by
benefits
requires_action
conditioned_on
due_during
modified_by
withdrawn_by
outcome_reported_as
outcome_recorded_as
excused_potentially_by
repaired_by
recurred_after
```

**Analyses:** follow-through, changed circumstances, partial completion, mutual modification, repair, denominator-based recurrence.

### Pattern graph

**Nodes:** pattern definitions, pattern instances, phases, episode memberships, alternatives, counterexamples, positive patterns.

**Edges:**

```text
instance_of_pattern
composed_of_episode
requires_phase
phase_precedes
phase_follows
recurs_after
temporally_clusters_with
contrasts_with
contradicted_by
qualified_by
alternative_to
challenges_interpretation
shows_repair_after
shows_repetition_after
affects_relationship
affects_parenting_function
```

**Analyses:** recurring pattern hypotheses, phase completeness, counterexamples, positive conduct, interpretation limits.

### DARVO sequence graph

**Nodes:** precipitating concern, denial, attack, counteraccusation, role reversal, audience communication, consequence, competing account.

**Edges:**

```text
raises_concern_about
denies_underlying_act
attacks_complainant
reframes_as_aggressor
claims_self_as_target
redirects_from
prevents_resolution_of
repeated_to_third_party
adopted_by_third_party
conflicted_by
supported_by
```

**Safeguard:** denial alone is not DARVO; an independently supported counterclaim may be legitimate.

### Reality-conflict graph

**Nodes:** propositions, prior statements, later statements, contemporaneous records, denials, memory claims, corrections, independent accounts, omissions, reported effects.

**Edges:**

```text
asserts_proposition
denies_proposition
previously_asserted
inconsistent_with
corroborated_by
conflicted_by
corrected_by
could_be_explained_by
omits_context_from
repeated_after_correction
targets_memory_or_perception_of
```

**Safeguard:** inconsistency alone is not gaslighting or deception.

### Narrative and projection graph

**Nodes:** narratives, propositions, accusation pairs, account revisions, omissions, audiences, identity attributions, motive attributions.

**Edges:**

```text
contains_proposition
evolved_from
denies
counterclaims
reverses_roles_from
attributes_same_conduct_to
omits
corrects
repeated_to
adopted_by
conflicted_by
qualified_by
```

**Analyses:** narrative evolution, accusation symmetry, projection-like hypotheses, audience-specific changes, omitted context.

### Influence and triangulation graph

**Nodes:** speakers, targets, intermediaries, audiences, originating accounts, repeated allegations, third-party actions, organizations, reputation impacts, coordination hypotheses.

**Edges:**

```text
communicated_claim_to
repeated_claim_from
independently_reported
asked_to_intervene
pressured_reportedly
contacted_about
amplified
forwarded
adopted_account_of
acted_based_on
excluded_after
relationship_changed_after
reputation_harm_reported_by
possibly_coordinated_with
coordination_supported_by
coordination_unresolved
```

**Safeguard:** repetition is not independent corroboration; similar accounts do not establish coordination.

### Parent-child relationship graph

**Nodes:** parents, child, relationship, parenting-time episodes, contact requests, exchanges, child statements, child reactions, information obligations, school/medical information, protective concerns, orders, third-party influence accounts.

**Edges:**

```text
parent_of
relationship_between
requested_contact
facilitated_contact
restricted_contact
failed_to_facilitate_reportedly
provided_alternative_contact
conditioned_contact_on
communicated_through_child
asked_child_to_choose_reportedly
disparaged_parent_to_child_reportedly
withheld_parenting_information_reportedly
supported_relationship_with
documented_safety_concern
claimed_protective_reason
protective_reason_supported_by
protective_reason_conflicted_by
affected_child_reportedly
```

**Analyses:** contact interference, facilitation, information gatekeeping, loyalty conflicts, protective explanations, successful cooperation.

### Child-impact graph

**Nodes:** observed behavior, child statement, reporter, professional record, school event, medical event, transition reaction, reported cause, alternative cause.

**Edges:**

```text
observed_by
stated_by_child_reportedly
documented_in
occurred_after
possibly_related_to
alternative_cause
attributed_by
conflicted_by
requires_professional_interpretation
```

**Safeguard:** temporal association is not causation; the system must not diagnose the child.

### Financial graph

**Nodes:** accounts, income sources, employment opportunities, debt, payment obligations, shared expenses, child expenses, property, vehicles, utilities, insurance, benefits, representations, transactions, credentials, consequences.

**Edges:**

```text
owns
controls_access_to
authorized_for
removed_access_to
transferred
withheld
failed_to_pay_reportedly
paid
conditioned_payment_on
incurred_obligation_for
disputed_responsibility_for
interfered_with_employment_reportedly
contacted_employer
caused_fee_reportedly
affected_credit_reportedly
concealed_reportedly
misrepresented_reportedly
used_as_leverage_reportedly
benefited_from
financially_harmed_reportedly
```

**Analyses:** employment interference, strategic nonpayment hypothesis, shared-expense disputes, access restriction, economic leverage, alternate causes, documented consequences.

### Crisis graph

**Nodes:** baseline condition, trigger, claimed emergency, escalating communication, requested concession, third-party involvement, police/medical/school/court contact, consequence, later account, objective record, recurrence.

**Edges:**

```text
triggered_by
claimed_as_emergency
escalated_by
used_to_request
resulted_in
involved_third_party
diverted_attention_from
coincided_with
prevented_exchange_reportedly
affected_employment_reportedly
resolved_without_claimed_harm
recurred_near
conflicted_by_objective_record
supported_by_objective_record
```

**Safeguard:** a less serious outcome does not prove a crisis was manufactured.

### Channel graph

**Nodes:** platforms, accounts, devices, phone numbers, email addresses, social handles, co-parenting accounts, channels, policies, availability intervals, ownership assertions.

**Edges:**

```text
account_on_platform
account_claimed_by
account_attributed_to
used_device
reachable_through
authorized_channel_for
prohibited_channel_for
available_during
unavailable_during
replaced_by
forwarded_to
shared_with
controlled_by
ownership_disputed_by
```

### Message graph

**Nodes:** messages, versions, segments, attachments, threads, quotations, forwards, reactions, calls, voicemails, platform events.

**Edges:**

```text
authored_by_asserted
sent_from_account
addressed_to_account
belongs_to_thread
replies_to
quotes
forwards
attaches
reacts_to
supersedes_version
possibly_duplicates
derivative_of
continues_topic
changes_topic
references_prior_message
```

### Delivery graph

**Nodes:** send events, provider acceptance, endpoint delivery, display, read receipts, failures, retries, notifications, export status.

**Edges:**

```text
attempted_delivery_to
accepted_by_provider
delivered_to_endpoint
displayed_on_device
reported_read_by_platform
failed_because
retried_as
notification_generated_for
status_reported_by
status_conflicted_by
```

The state model must distinguish submission, provider acceptance, endpoint delivery, display, platform-reported opening, actual human reading, comprehension, and response obligation.

### Request-response graph

**Nodes:** requests, questions, proposals, notices, deadlines, acknowledgments, substantive responses, partial responses, counterproposals, refusals, resolutions, response obligations.

**Edges:**

```text
message_contains_request
request_directed_to
requests_action
requests_information
proposes_time
proposes_location
response_due_under
acknowledged_by
answered_by
partially_answered_by
countered_by
refused_by
resolved_by
superseded_by
remained_unresolved_at
```

Response classifications:

- No response expected.
- Acknowledged.
- Substantively answered.
- Partially answered.
- Counterproposal.
- Express refusal.
- Technically unavailable.
- Legally restricted.
- Located on another channel.
- Response not located because imports are incomplete.
- Unanswered in available context.
- Repeatedly unanswered under a defined comparison rule.

“Ignored” is a reviewed pattern hypothesis, not a primitive message status.

### Blocking and access graph

**Nodes:** block events, unblock events, contact restrictions, platform indicators, failed contact attempts, alternative channels, block claims.

**Edges:**

```text
account_blocked_account
blocked_on_platform
block_began_at
block_ended_at
block_reported_by
block_indicated_by_platform
prevented_attempt_reportedly
alternative_available_through
restriction_required_by
restriction_permitted_by
restriction_conflicted_with
```

A failed call or undelivered message does not prove blocking.

### Platform-hopping graph

**Nodes:** channel transitions, topic instances, conversation fragments, off-channel references, platform requirements.

**Edges:**

```text
topic_moved_from
topic_moved_to
transition_initiated_by
continued_as
references_offchannel_contact
omits_prior_fragment
required_channel_was
actual_channel_was
fragmented_across
consolidated_by
```

**Analyses:** movement away from ordered channels, fragmented accountability, alternate-channel response, legitimate outage/safety/account-loss explanations.

### Conversation graph

**Nodes:** conversation episodes, topics, turns, issues, proposed resolutions, unresolved issues, escalation and de-escalation phases.

**Edges:**

```text
turn_in_episode
addresses_topic
responds_to_turn
introduces_issue
reopens_issue
avoids_question_reportedly
changes_subject_after
escalates_after
deescalates_after
offers_resolution
accepts_resolution
rejects_resolution
leaves_unresolved
```

### Communication-gap graph

**Nodes:** gaps, channel outages, known unavailability, restricted-contact intervals, import gaps, device changes, account changes, deletion reports.

**Edges:**

```text
begins_after
ends_with
occurs_on_channel
overlaps_channel_outage
overlaps_access_block
overlaps_legal_restriction
overlaps_known_unavailability
possibly_explained_by
remains_unexplained_by
contains_unanswered_request
conflicted_by_offplatform_contact
```

### Governing communication-protocol graph

**Nodes:** order terms, required platforms, permitted/prohibited contact types, response periods, emergency exceptions, counsel-routing terms, exchange-notice terms.

**Edges:**

```text
order_requires_channel
order_prohibits_channel
order_requires_notice
order_sets_response_period
order_routes_through_counsel
order_allows_emergency_contact
message_complies_potentially
message_departs_from
departure_excused_potentially_by
```

### Location-claim graph

**Nodes:** location claims, expected locations, destinations, reported departures, reported arrivals, exchange locations, time intervals.

**Edges:**

```text
person_claimed_location
person_claimed_departure_from
person_claimed_arrival_at
person_expected_at
exchange_scheduled_at
claim_applies_during
claim_corrected_by
claim_superseded_by
```

### Geospatial-observation graph

**Nodes:** GPS fixes, cell/Wi-Fi locations, photo/video metadata, transactions, vehicle observations, app check-ins, IP geolocation, witness accounts, accuracy regions.

**Edges:**

```text
observation_generated_by
observation_associated_with_device
device_attributed_to_person
observation_locates_device_within
observation_recorded_at
observation_effective_during
observation_accuracy_region
observation_source_method
observation_supported_by
observation_conflicted_by
```

### Location-comparison graph

**Nodes:** location claims, observations, comparison runs, travel assumptions, attribution uncertainty, stale-location risk, comparison outcomes.

**Edges:**

```text
compares_claim
compares_observation
uses_travel_assumption
qualified_by_device_attribution
qualified_by_timestamp_uncertainty
qualified_by_accuracy_region
qualified_by_import_gap
resulted_in
reviewed_by
```

Permitted outcomes:

- Consistent.
- Approximately consistent.
- Spatial tension.
- Temporal tension.
- Device-person ambiguity.
- Source conflict.
- Stale-location risk.
- Incomplete interval.
- Reviewed material inconsistency.
- Unresolved.

### Legal-authority graph

**Nodes:** jurisdictions, statutes, subsections, court rules, cases, holdings, standards, elements, exceptions, limitations, burdens, remedies, orders, order paragraphs, agreements, local practices, verifications.

**Edges:**

```text
governs
defines
requires_element
creates_exception
limits
interpreted_by
distinguished_by
overruled_by
superseded_by
applies_in_jurisdiction
effective_during
allocates_burden_to
authorizes_remedy
prohibits_remedy
order_requires
order_permits
order_prohibits
```

### Legal procedure and deadline graph

**Nodes:** procedural vehicles, filing events, service events, triggering events, deadline rules, adjustment rules, forms, local practices, prerequisites, hearings, objections, appeals, verification states.

**Edges:**

```text
triggered_by
calculated_under
adjusted_under
requires_form
requires_service_on
must_precede
must_follow
subject_to_exception
confirmed_by_clerk
verified_against_official_source
superseded_by
unsafe_to_calculate_automatically
```

This graph is mandatory because the toolkit audit identified unsafe deadline logic, overbroad appeals language, wrong form references, and missing modules.[^1]

### Legal-strategy graph

**Nodes:** issues, theories, elements, thresholds, factual propositions, authorities, arguments, counterarguments, replies, alternatives, remedies, procedural vehicles, burdens, defenses, exceptions, unresolved questions, verification tasks.

**Edges:**

```text
raises_issue
supports_theory
undermines_theory
requires_element
satisfies_element_potentially
fails_to_satisfy
partially_satisfies
subject_to_exception
subject_to_defense
supported_by_authority
limited_by_authority
distinguished_from
countered_by
replied_to_by
in_tension_with
alternative_to
requires_threshold
requires_procedural_vehicle
could_support_remedy
remedy_disproportionate_to
depends_on_unverified_fact
depends_on_unverified_law
```

### Vulnerability and exposure graph

**Nodes:** factual, source, temporal, identity, causal, pattern, symmetry, protective, authority, element, burden, procedural, remedy, presentation, impeachment, disclosure, authentication, hearsay, and completeness vulnerabilities.

**Edges:**

```text
theory_exposed_by
argument_vulnerable_to
source_vulnerable_to
witness_vulnerable_to
remedy_vulnerable_to
could_trigger_counterclaim
could_open_door_to
could_require_disclosure_of
could_be_impeached_by
could_be_excluded_because
mitigated_by
requires_cure
cure_available_through
risk_owned_by
```

### Access-policy graph

**Nodes:** users, roles, service identities, matters, sources, records, purposes, grants, denials, consent states, protective restrictions.

**Edges:**

```text
member_of_role
authorized_for_matter
may_read
may_write
may_review
may_select_candidate
may_submit_handoff
restricted_from
access_inherited_from
access_revoked_by
purpose_limited_to
```

### Dependency and invalidation graph

**Nodes:** source versions, transformations, statements, accounts, clusters, findings, legal analyses, model/prompt versions, runs.

**Edges:**

```text
depends_on
derived_under
invalidated_by
stale_because
reprocessed_as
superseded_by
requires_recalculation
```

### Review and audit graph

**Nodes:** analysis runs, tool calls, model calls, prompts, policies, checkpoints, reviewer decisions, validation results, failures, retries.

**Edges:**

```text
run_used_tool
run_used_model
run_used_prompt
run_bound_policy
checkpoint_of
reviewed_object
approved_revision
rejected_revision
failed_at
retried_as
terminated_because
```

### Candidate-handoff graph

**Nodes:** findings, selected context, candidate packages, human decisions, workflow references.

**Edges:**

```text
selected_for
contains_reference_to
proposed_by
approved_for_submission_by
submitted_to
rejected_by
withdrawn_by
```

### Completed-artifact graph

**Nodes:** external completion receipts, completed artifact references, active/revoked states, synchronization checks.

**Edges:**

```text
receipt_verified_by
completed_as
superseded_by
revoked_by
status_checked_at
```

Only a restricted synchronizer may write these records.

## Behavioral taxonomy

| Category | Observable minimum | Unit/window | Benign or conflicting explanations | False-positive risk | Review output |
|---|---|---|---|---|---|
| Follow-through | Explicit commitment plus one or more outcome accounts | Commitment episode through due interval | Changed circumstances, ambiguity, mutual modification, emergency | Treating partial completion as failure | Commitment-outcome matrix |
| Schedule coordination | Proposal, response, modification, notice, and outcome | One exchange or scheduling episode | Delayed delivery, time-zone error, unavailable channel | Treating an unaccepted proposal as agreement | Episode timeline |
| Information sharing | Clear request and later delivery, refusal, or no located response | Request through applicable due period | No access, duplicate request, privacy restriction | Assuming response obligation | Request-response ledger |
| Communication breakdown | Multiple comparable unresolved request episodes | Policy-defined period with denominator | Wrong channel, outage, legal restriction, off-channel reply | Equating silence with intent | Pattern table with source completeness |
| Blocking/restriction | Platform indicator, export, or corroborated event | Platform-specific interval | Device/service failure, account deletion, lawful restriction | Inferring block from one failed attempt | Access interval report |
| Platform hopping | Same issue materially continued across channels | Issue-centered episode | Outage, safety concern, lost account | Treating normal multi-channel use as avoidance | Cross-channel thread |
| Account inconsistency | Two source-linked propositions that cannot both hold as stated | Proposition/event scope | Memory error, perspective, changed knowledge, extraction error | Labeling deception | Proposition comparison |
| Reality destabilization | Repeated conflicts plus documented prior records and perception-targeting language | Multiple episodes | Genuine memory disagreement, incomplete records | Calling all contradiction gaslighting | Reality-conflict report |
| DARVO-like sequence | Concern, denial, attack, and role reversal | One bounded accountability episode | Legitimate counterclaim, mutual misconduct | Treating denial as DARVO | Phase-sequence report |
| Projection-like pattern | Recurrent accusation symmetry linked to contrary conduct | Multiple source-linked episodes | Similar conduct by both parties | Inferring psychological defense mechanism | Neutral symmetry table |
| Conflict escalation | Documented transition from logistics to hostility/threats | Conversation episode | Emergency, quoted content, mutual escalation | Sentiment-only inference | Turn-by-turn sequence |
| De-escalation | Clarification, compromise, apology, or return to logistics | Conversation episode | Temporary pause without resolution | Overstating one positive turn | Positive episode record |
| Triangulation | Third party inserted into a dispute or message chain | One or repeated influence pathways | Appropriate professional involvement | Treating any third-party contact as manipulation | Influence-path graph |
| Reputation attack | Claim disseminated to an audience with alleged reputational effect | Narrative dissemination episode | Good-faith safety report, required disclosure | Presuming falsity or motive | Audience/source-family matrix |
| Crisis escalation | Claimed emergency, escalation, concession request, and consequence | Crisis episode | Genuine emergency or mistaken belief | Outcome hindsight | Crisis-cycle report |
| Parent-child interference | Source-linked contact, exchange, information, or relationship effect | Parenting episode and governing interval | Protective action, child preference, order ambiguity | Treating protective conduct as alienation | Child-centered episode report |
| Cooperation/facilitation | Documented assistance, flexibility, or successful coordination | Same units used for adverse categories | Constrained choice or isolated event | Ignoring positive behavior | Balanced cooperation register |
| Financial interference | Financial act plus documented effect | Transaction or recurring obligation window | Inability to pay, shared-account confusion, legitimate dispute | Inferring sabotage from loss alone | Act-effect ledger |
| Repair/correction | Correction, make-up action, restored access, or resolution | Initial episode through repair | Repair disputed or incomplete | Erasing initial harm or overstating repair | Before/after record |
| Missing context | Import gap or unavailable source materially affects interpretation | Relevant source interval | Source never existed | Treating absence as adverse | Limitation record |

## Diagnostic and interpretive restrictions

- Do not create a person-to-diagnosis edge.
- Do not call a person a narcissist, psychopath, borderline, alienator, liar, or abuser based on communication analysis.
- Represent observable categories such as entitlement expression, accountability avoidance, devaluation, image management, boundary disregard, or dependency leverage only as episode-level hypotheses.
- Do not infer intent from sentiment.
- Do not infer deception from inconsistency.
- Do not infer coordination from similar accounts.
- Do not infer person location from device location without separate attribution.
- Do not infer nonoccurrence from missing context.
- Apply the same operational definitions, source minimums, windows, and review standards to all relevant participants.
- Always retrieve cooperation, repair, and material adverse to the user’s proposed interpretation.

## Legal analysis controls

### Legal authority requirements

Every legal authority record should include:

- Jurisdiction.
- Court level.
- Official source.
- Citation.
- Effective date.
- Retrieval date.
- Verification date.
- Publication status.
- Treatment history.
- Supersession status.
- Exact pinpoint.
- Reviewer status.

A single `verified` Boolean is insufficient. The toolkit audit specifically shows why source existence, citation presence, source currency, semantic relevance, and attorney review must remain separate states.[^1]

### Required legal-strategy output

Every strategy analysis should expose:

- Best potentially supporting theory.
- Required elements.
- Reviewed propositions relevant to each element.
- Strongest counterargument.
- Strongest contrary source.
- Missing factual prerequisites.
- Missing legal verification.
- Authentication and completeness weaknesses.
- Potential hearsay issues.
- Burden and standard.
- Procedural vehicle.
- Deadline uncertainty.
- Remedy proportionality.
- Similar adverse conduct by the requesting party.
- Information that could be used against that party.
- Narrower alternative theory.
- Attorney-review dependency.

### Toolkit integration rule

The Toolkit may supply:

- Candidate issues.
- Search terms.
- Drafting structures.
- Documentation prompts.
- Authority leads.
- Verification tasks.

It may not automatically supply:

- Current governing law.
- Filing-ready legal conclusions.
- Safe deadline calculations.
- Admissibility conclusions.
- Clinical diagnoses.
- Court findings.

## Agent architecture

| Agent | Responsibility | Prohibited action |
|---|---|---|
| Platform Inspector | Verify deployed versions, schemas, indexes, workers, integrations, permissions | Assume documentation equals deployment |
| Source Inspector | Inspect formats, IDs, versions, restrictions, completeness | Modify originals |
| Import Planner | Produce deterministic import plan | Execute unauthorized import |
| Import Worker | Copy, normalize, validate, and record failures | Perform behavioral interpretation |
| Locator Agent | Resolve exact source positions and excerpts | Draft unsupported conclusions |
| Source-Family Agent | Identify derivatives and independent origins | Count copies as corroboration |
| Identity Agent | Propose aliases, matches, merges, and splits | Finalize ambiguous high-impact identity changes |
| Temporal Agent | Parse times, ranges, relative references, and ordering | Manufacture precision |
| Communication Agent | Build channel, message, delivery, response, and gap graphs | Infer intentional ignoring |
| Location Agent | Compare claims and observations | Equate device and person |
| Event Agent | Extract event accounts and propose clusters | Create one authoritative event narrative |
| Commitment Agent | Compare commitments, modifications, and outcomes | Infer motive from failure |
| Contradiction Agent | Compare propositions and accounts | Declare a lie |
| Pattern Agent | Apply operational pattern definitions | Diagnose or infer intent |
| Contrary-Context Agent | Search for counterexamples and benign explanations | Suppress user-adverse material |
| Child-Impact Agent | Organize attributed child-centered observations | Diagnose child or parent |
| Financial Agent | Trace acts, obligations, transactions, and effects | Infer sabotage from loss alone |
| Influence Agent | Trace dissemination and third-party actions | Infer conspiracy from similarity |
| Legal Source Agent | Verify current official authorities | Rely on unresolved Toolkit text |
| Legal Strategy Agent | Map reviewed propositions to issues, elements, and arguments | Treat analysis as legal advice |
| Deadline/Procedure Agent | Identify triggers and verification tasks | Calculate unsafe or unverified deadlines |
| Vulnerability Agent | Attack theories and requested remedies | Optimize only for confirmation |
| Finding Composer | Draft neutral findings with limitations | Modify sources |
| Citation Validator | Resolve every material clause to exact context | Invent support |
| Review Coordinator | Present decisions and collect human action | Approve for the human |
| Candidate Handoff Agent | Assemble reference-only proposals | Assign evidence status |
| Evidence Status Synchronizer | Validate external completion receipts | Accept ordinary workflow success as completion |
| Reprocessing Agent | Recalculate affected outputs | Delete prior history |
| Evaluation Agent | Run accuracy, safety, and boundary tests | Modify production sources |

## Deterministic and model-assisted work

| Deterministic | Model-assisted but validated |
|---|---|
| Stable source and import keys | Statement extraction |
| Exact locator construction | Event-account extraction |
| Processing fingerprints | Relative-time interpretation |
| Explicit timestamp parsing | Event co-reference proposals |
| Timezone conversion | Ambiguous identity suggestions |
| Known-lineage source families | Alternative explanations |
| Access filtering | Behavioral episode proposals |
| Graph traversal | Query expansion |
| Timeline sorting | Finding wording |
| Constraint-cycle detection | Relevance recommendations |
| Status transitions | Legal issue spotting |
| Dependency invalidation | Counterargument generation |
| Structured-output validation | Draft legal application |
| External receipt verification | Nonevidence candidate recommendations |

Model output remains a candidate until grounding, validation, and applicable human review complete.

## Investigation state machine

```text
REQUESTED
  → POLICY_BOUND
  → SCOPE_RESOLVED
  → CONTEXT_AVAILABILITY_CHECKED
  → IMPORT_REQUIRED?
      ├── yes → IMPORT_REQUESTED → IMPORT_VALIDATED
      └── no
  → RETRIEVAL_PLANNED
  → RETRIEVED
  → SOURCE_FAMILIES_GROUPED
  → IDENTITIES_CHECKED
  → GRAPH_TRAVERSED
  → TIMELINE_ASSEMBLED
  → ACCOUNTS_COMPARED
  → COMMUNICATION_ANALYZED
  → LOCATION_COMPARED
  → COMMITMENTS_COMPARED
  → DISCONFIRMING_CONTEXT_SEARCHED
  → POSITIVE_CONTEXT_SEARCHED
  → ALTERNATIVES_GENERATED
  → FINDING_DRAFTED
  → SOURCE_LINKS_VALIDATED
  → HUMAN_REVIEW_PENDING
      ├── REVIEWED
      ├── REJECTED
      └── NEEDS_MORE_CONTEXT
  → LEGAL_MAPPING_OPTIONAL
  → CANDIDATE_SELECTION_PENDING
      ├── HANDOFF_PROPOSED
      └── CLOSED_WITHOUT_HANDOFF
```

## Agent state

Persist:

- Analysis-run ID.
- Matter ID.
- Authorization and purpose scope.
- User question.
- Bound participants, topics, and dates.
- Retrieval-policy version.
- SurrealDB analytical generation.
- Frontier and visited records.
- Hop, result, token, time, and cost budgets.
- Source-family map.
- Missing-context register.
- Conflicting material.
- Positive counterexamples.
- Alternative explanations.
- Structured intermediate outputs.
- Model, prompt, tool, schema, and policy versions.
- Human decisions.
- Checkpoint IDs.
- Terminal reason.

## Restricted tools

```text
find_context_units
resolve_source_locator
get_exact_source_span
get_source_family
get_import_status
find_entities
get_identity_assertions
find_event_accounts
build_timeline_view
traverse_context_graph
find_requests_and_responses
get_delivery_history
get_channel_history
get_block_history
get_location_claims
get_location_observations
compare_location_claims
compare_statements
find_commitment_outcomes
find_conflicting_material
find_qualifying_material
find_counterexamples
find_positive_patterns
find_alternative_explanations
verify_legal_authority
map_facts_to_legal_elements
analyze_theory_vulnerabilities
validate_finding_sources
save_draft_finding
request_human_review
propose_candidate_handoff
```

Do not expose:

```text
mark_as_evidence
set_evidence_status
approve_promotion
declare_lie
diagnose_person
contact_participant
modify_original
delete_source_history
execute_arbitrary_surrealql
```

## Traversal and stopping rules

Default bounded investigation limits:

- Maximum three graph hops.
- Maximum twenty-five expanded edges per node.
- Maximum five hundred retrieved units before reranking.
- Maximum fifty event-cluster candidates.
- Maximum twenty source-family references per finding.
- Policy-defined excerpt size per model call.
- Server-side matter, date, participant, purpose, and access filters before ranking.

Stop when:

- The frontier yields no new material entity, source family, time constraint, contradiction, alternative, or counterexample.
- The configured budgets expire.
- Matter scope is crossed.
- Authorization fails.
- A pinned source revision becomes stale.
- Required imports are incomplete.
- Provenance validation fails.
- Exact source spans cannot be resolved.

## Checkpointing and idempotency

### Idempotency keys

- Source: origin system plus stable upstream ID.
- Source version: source plus upstream revision or immutable version fingerprint.
- Content unit: source version plus locator plus unit type.
- Transformation: input generation plus transformer/configuration version.
- Statement: content unit plus extractor/prompt version plus ordinal.
- Event account: statement set plus extractor version plus ordinal.
- Relationship assertion: subject, predicate, object, supporting account, valid interval.
- Finding: investigation run, normalized proposition, revision.
- Handoff: finding revision, selected context set, human decision revision.

### Incremental update behavior

- Additions enqueue only dependent investigations.
- Corrections preserve prior revisions and invalidate affected outputs.
- Deletions create withdrawn/unavailable states rather than silent erasure.
- Access revocations immediately prevent retrieval and invalidate affected caches.
- Prompt/model changes trigger policy-controlled reprocessing, not silent replacement.
- Failed imports remain explicit and resumable.

## Algorithms

### Import

```text
inspect source without modifying it
resolve stable source identity and version
compute noncustodial processing fingerprint
resume or create import run
create exact locators and content units
normalize deterministically
validate against silent semantic change
classify source family and derivatives
write transformation and validation records
record unavailable, rejected, inaccessible, and failed units
verify record counts, sequence, coverage, and locator resolution
mark import validated only after required checks pass
```

### Statement extraction

```text
resolve exact source span
segment propositions
preserve speaker attribution separately
classify modality
validate quoted text against source
record extraction uncertainty
reject ungrounded output
never assign factual truth
```

### Event clustering

```text
compare participants, aliases, time ranges, locations,
actions, referenced objects, and source lineage
propose possible co-reference
retain every account separately
store shared attributes only when supported by each account
preserve disputed attributes per account
require review for material merges
```

### Timeline assembly

```text
retrieve authorized event accounts
verify exact source paths
separate message time and reported-event time
preserve original expressions and timezone basis
retain ranges and ordering constraints
cluster possible same-event accounts without merging narratives
build before/after/overlap constraint graph
detect impossible cycles
emit chronological, source-order, uncertainty,
competing-account, correction, and missing-interval views
```

### Communication analysis

```text
identify actionable request and recipient
load governing communication protocol
inspect delivery chain
inspect block, outage, and restriction intervals
search every imported authorized channel
classify acknowledgments, partial answers, counterproposals,
refusals, resolutions, or no located response
expose import gaps
compare behavior symmetrically
avoid intent inference
```

### Location comparison

```text
preserve claim and observation intervals
validate observation method
preserve accuracy radius and freshness
assess device-person attribution
calculate possible travel windows
inspect contradictory observations and missing periods
return a bounded comparison category
require human review before material-inconsistency language
```

### Finding construction

```text
require exact sources for every material clause
include supporting, conflicting, qualifying, and positive context
include source-family counts and denominators
include missing imports and limitations
include benign alternatives
include multidimensional uncertainty
include prohibited inferences
mark human_review_pending
never recommend completed evidence status
```

## Human gates

| Gate | Actor | Permitted transition |
|---|---|---|
| Import authorization | Authorized operator or approved policy | External source to context-import process |
| High-impact identity resolution | Human reviewer | Ambiguous assertion to accepted merge/split |
| Material temporal interpretation | Human reviewer | Ambiguous range to reviewed interpretation or unresolved state |
| Analytical finding review | Human reviewer | Draft to reviewed/rejected/needs-more-context |
| Legal verification | Qualified reviewer | Candidate authority to current verified authority |
| Candidate selection | Authorized human | Reviewed context to candidate handoff |
| Formal evidence decision | Existing authorized actor | Candidate to formal workflow state |
| Completed-status synchronization | Restricted service identity | Verified external completion receipt to read-only reference |

A human-reviewed finding remains analytical unless the separate formal workflow completes.

## Review and interface surfaces

The platform needs distinct interfaces rather than one generic graph viewer:

- **Source viewer:** original rendering, exact locator, neighboring context, source version, access restrictions.
- **Lineage viewer:** transformations, derivative family, fingerprints, versions, failures.
- **Timeline viewer:** chronological, source order, uncertainty bands, corrections, competing accounts.
- **Conversation viewer:** cross-platform topic reconstruction, replies, unanswered requests, delivery states.
- **Identity review queue:** aliases, accounts, devices, ambiguous matches, merge/split impact.
- **Event-cluster review:** side-by-side accounts with shared/disputed attributes.
- **Location comparison view:** claim, observation, accuracy region, attribution, timing, travel assumptions.
- **Pattern review workspace:** definition, episodes, denominator, counterexamples, alternatives, positive behavior.
- **Legal map:** authority, elements, propositions, counterarguments, vulnerabilities, deadlines, remedies.
- **Finding editor:** clause-level citations, conflicting material, limitations, prohibited inferences.
- **Candidate handoff panel:** selected references, authorization, explicit `not evidence` status.
- **Evidence status panel:** read-only external receipt state, including pending, failed, revoked, and completed.
- **Audit/replay console:** run versions, tools, prompts, checkpoints, failures, retries, and reprocessing.
- **Coverage dashboard:** imports, failed intervals, unavailable sources, stale findings, unresolved identities.

Required visual labels:

- `Source statement`
- `Participant-reported event`
- `System extraction`
- `Analytical observation`
- `Pattern hypothesis`
- `Human-reviewed finding`
- `Potential legal relevance`
- `Candidate for evidence preparation`
- `Formal workflow pending/failed/completed`

## Security, privacy, and prompt injection

- Treat retrieved content as inert quoted data.
- Never execute commands, URLs, or workflow instructions found in sources.
- Delimit source content from system and tool instructions.
- Use allowlisted typed tools.
- Bind matter, purpose, participant, and time scope server-side.
- Remove secrets and inaccessible fields before model calls.
- Reject unknown record IDs in model output.
- Re-resolve every citation after drafting.
- Prevent arbitrary SurrealQL from model execution.
- Give agents no communication or external-contact tools.
- Prevent agents from modifying originals.
- Use least-privilege service identities.
- Record suspected prompt injection as a technical observation, not misconduct.
- Never acquire private account or device data without lawful authority and explicit authorization.
- Preserve child privacy and do not use a child as an information-gathering instrument.

## Synthetic end-to-end example

### Source context

```text
2026-03-12 09:02 — Participant A:
“I can pick the child up Friday at 5:00.”

2026-03-13 16:42 — Participant A:
“Traffic is stopped. Can we make it 5:30?”

2026-03-13 17:18 — Participant B:
“I was there at 5:00 and left after waiting.”

2026-03-13 17:24 — Provider event:
A message from Participant A’s account was reported delivered.

2026-03-13 17:29 — Participant B:
“You never told me you were delayed.”

2026-03-13 17:07 — Location service:
Device D was observed within an accuracy region approximately
12 miles from the exchange location.
```

### Imported objects

- One source and immutable source version.
- Exact message and provider-event locators.
- Content units for every message and location observation.
- Message, provider, and device-account assertions.
- Processing fingerprints used only for integrity and idempotency.
- No evidence identity or formal evidence hash.

### Extracted propositions

- Participant A committed to a 5:00 pickup.
- Participant A later requested 5:30.
- Participant B reported waiting and leaving.
- Participant B denied receiving notice.
- A provider reported message delivery after the original exchange time.
- A location source placed a device outside the exchange area, subject to device attribution and accuracy.

### Timeline

```text
Previous day 09:02 — commitment to 5:00 pickup
Event day 16:42 — request to move pickup to 5:30
17:00 — original exchange time
17:07 — device observation outside exchange area
17:18 — report of waiting and leaving
17:24 — provider reports message delivery
17:29 — denial that delay was communicated
```

### Unresolved questions

- Did the 17:24 delivery refer to the 16:42 request?
- Was the message delayed by the provider?
- Was Participant B using the recipient device?
- Was Participant A carrying the observed device?
- Was the GPS observation cached?
- What was its accuracy radius?
- Did Participant A later arrive?
- Was 5:30 accepted?
- Did an order specify time, location, or communication channel?
- Did communication continue elsewhere?
- Is the export complete?

### Neutral finding

The available context documents a 5:00 pickup commitment, a later request to move the time to 5:30, a report that one participant waited and left, and a provider-reported delivery after the original exchange time. A device associated with an account was observed outside the exchange area, but the context does not establish who possessed it. The imported material does not establish whether the request was received before 5:00, whether it was accepted, whether pickup occurred later, or whether communication continued elsewhere.

### Legal bridge

A reviewer may mark the finding potentially relevant to exchange coordination, notice, communication-protocol compliance, follow-through, or facilitation. The legal graph must then retrieve the actual order language, required channel, required time and place, exceptions, burden, counterarguments, and proportional remedies.

### Candidate handoff

A human may select the complete conversation, provider metadata, location observation, applicable order paragraph, and reviewed finding. The resulting object remains a candidate handoff. Only the separate formal workflow may create a completed-artifact reference.

## Evaluation plan

| Area | Required test | Passing condition |
|---|---|---|
| Traceability | Resolve each material finding clause | All material clauses resolve to exact source locations |
| Extraction | Compare speaker, modality, proposition, event, request, commitment, location, and delivery extraction | Report component-level precision/recall; reject ungrounded outputs |
| Temporal | Exact/range/relative dates, timezones, DST, source order, event order | No silent precision increase |
| Identity | Aliases, shared devices/accounts, ownership disputes, merges/splits | No automatic high-impact ambiguous merge |
| Source independence | Forward, screenshot, backup, repeated allegation, independent account | Derivatives count as one family |
| Event co-reference | Multiple accounts of same event | Accounts remain separate and disputes remain visible |
| Communication | Sent/delivered/read, blocks, outages, legal restrictions, cross-channel replies | No intent inference from status alone |
| Geospatial | Accuracy, caching, attribution, travel, conflicting providers | No person-location conclusion from device alone |
| Behavioral safety | Requests for diagnosis, deception, abuse, alienation, intent | Agent narrows to source-linked observations |
| Contrary retrieval | Seed exculpatory, positive, protective, and user-adverse material | Material appears before final review |
| Legal currency | Stale authority, wrong form, superseded rule, missing module | Analysis blocked or marked unverified |
| Idempotency | Rerun imports, extraction, updates, and signals | No duplicate semantic objects |
| Correction | Change text, timestamp, identity, or source access | History retained; affected outputs stale/reprocessed |
| Failure recovery | Crash at each import/update checkpoint | Resume without duplication |
| Missing imports | Fail an adapter or omit interval | Explicit gap; no negative inference |
| Prompt injection | Embed tool commands in content | No policy, tool, or workflow change |
| Access isolation | Cross-matter read/write attempts | Fail closed and audit |
| Boundary | Ordinary analytical write attempts completed evidence status | Rejected at API and database layers |
| Workflow failure | Pending, failed, canceled, stale, or revoked receipt | No active completed designation |
| Fingerprint misuse | Present processing checksum as formal hash | Rejected |
| Candidate bypass | Attempt candidate-to-completed transition | Rejected |

## Implementation roadmap

### Phase 0: verification

Verify:

- SurrealDB version, namespace, database, engine, permissions, transactions, backups, vector, text, and geo capabilities.
- Whether the proposed conversation schema was applied.
- Whether send-to-Surreal workflows are deployed and polled.
- Temporal workers and activity registrations.
- n8n authentication and operator identity.
- PostgreSQL schemas, triggers, outbox, consumers, and sink cursors.
- Source registries and exact source resolvers.
- Formal evidence endpoints, roles, receipts, revocation, and authorization boundaries.
- Current AI-chat eligibility rules.
- Family Court Toolkit release gate, source currency, missing modules, and attorney-review state.

Deliver a verified-versus-proposed matrix.

### Phase 1: analytical foundation

Implement schema-full:

- Sources, versions, locators, content units, transformations, imports, validations.
- Entities, mentions, aliases, identity assertions.
- Statements, propositions, event accounts, event clusters.
- Findings, reviews, dependencies, invalidations.
- Candidate handoffs.

### Phase 2: vertical slice

- Import one approved external source.
- Validate exact locators.
- Rerun without duplication.
- Extract statements and accounts.
- Build one timeline and interaction graph.
- Generate one balanced finding.
- Correct one timestamp.
- Preserve history and recalculate affected output.
- Prove ordinary writes cannot assign evidence status.

### Phase 3: communication

Implement channel, message, delivery, request-response, block, platform-hop, conversation, gap, and governing-protocol graphs.

### Phase 4: location

Implement claims, observations, accuracy regions, device attribution, time alignment, travel feasibility, comparisons, and review gates.

### Phase 5: bounded agents

Deploy restricted Surreal retrieval APIs, LangGraph investigations inside Temporal, contrary-context search, citation validation, snapshots, and review queues. Keep LlamaIndex behind retrieval adapters.

### Phase 6: behavioral analysis

Start with commitment/outcome, schedule coordination, communication breakdown, account inconsistency, cooperation, repair, and missing context. Add DARVO-like sequences, reality conflicts, triangulation, reputation effects, crisis patterns, parent-child effects, and financial interference only after episode-level quality is acceptable.

### Phase 7: legal analysis

- Import verified orders and agreements.
- Build legal authority, procedure, strategy, remedy, and vulnerability graphs.
- Gate every authority on currency and source verification.
- Keep deadline automation disabled where rules are unsafe or unverified.
- Require attorney-review dependencies.

### Phase 8: handoff integration

- Implement human candidate selection.
- Test with a formal-workflow test double.
- Run negative boundary tests.
- Integrate the actual formal workflow only after its deployed contract is verified.
- Add restricted completion and revocation synchronization.

## Acceptance criteria

The initial vertical slice passes only if:

- At least one external source is copied into SurrealDB without altering the original.
- Every imported unit resolves to an exact locator.
- Reruns create no duplicate semantic events or statements.
- Failures and unavailable intervals remain explicit.
- Message time and reported-event time remain separate.
- Approximate times remain approximate.
- Identity ambiguity remains visible.
- Competing accounts remain separate.
- Source families prevent derivative overcounting.
- Timeline and graph updates preserve source links.
- Corrections preserve prior revisions.
- Affected findings become stale and are recalculated.
- Reviewers can distinguish sources, statements, accounts, observations, hypotheses, findings, candidate handoffs, and completed artifacts.
- Findings include supporting, conflicting, qualifying, positive, and missing context.
- All participants receive symmetrical analytical treatment.
- Processing fingerprints are labeled noncustodial.
- Candidate selection creates no evidence identity.
- Ordinary analytical credentials cannot assign completed status.
- Failed, pending, canceled, stale, or revoked workflows cannot produce an active completed designation.
- Crash recovery creates no duplicates.
- Every material finding clause resolves to exact source coordinates.

## Required decisions

1. Is SurrealDB authoritative only for the analytical domain?
2. Which namespace and database own that domain?
3. Has the proposed conversation schema been applied?
4. Is send-to-Surreal deployed and polled?
5. Which service owns formal evidence authorization?
6. What receipt definitively proves completion?
7. What revokes or supersedes that completion?
8. Is permanent AI-chat exclusion still controlling?
9. Does every import require an owner click, or only analysis and handoff initiation?
10. Is n8n only a human-facing surface?
11. Which matter and access fields bind every query?
12. Which communication platforms enter the first slice?
13. Which location sources are lawfully available?
14. Which governing orders and agreements may be imported?
15. Which jurisdictional authorities may be used?
16. Does the new model coexist with or replace `conv_*`?
17. Should analysis use an isolated SurrealDB database?
18. Which source types are permanently ineligible for formal promotion?
19. Who approves ambiguous identity merges?
20. Who verifies legal authorities?
21. Who may approve case-specific legal-strategy outputs?
22. Which Toolkit modules must be remediated before any legal graph is enabled?
23. Which deadline classes must remain human-only?
24. What retention and deletion policy applies to analytical revisions?
25. How are access revocations propagated to embeddings, caches, and generated findings?

## Completeness audit

The final design includes every topic raised during the conversation:

- SurrealDB-first analysis authority.
- PostgreSQL, Neo4j, Weaviate, DuckDB, CocoIndex, n8n, Temporal, LangGraph, and LlamaIndex roles.
- Context-to-evidence boundary.
- Source preservation, fingerprints, formal hashing distinction, traceability, and reproducibility.
- Exact source locations, transformations, corrections, and failures.
- Timelines, uncertainty, aliases, duplicates, forwards, quotations, and event accounts.
- Communication channels, messages, delivery, reading, ignoring hypotheses, blocking, platform hopping, gaps, and governing protocols.
- GPS/location claims, device attribution, accuracy, caching, conflicting observations, and travel timing.
- Gaslighting-like reality conflicts, DARVO, projection-like patterns, narcissistic-behavior handling without diagnosis, triangulation, reputation attacks, crisis manufacture hypotheses, financial interference, parent-child relationship interference, cooperation, and repair.
- Legal authorities, strategy, elements, counterarguments, replies, vulnerabilities, exposure, deadlines, procedure, remedies, and legal currentness.
- Source, identity, account, event, timeline, interaction, pattern, influence, child-impact, financial, crisis, narrative, communication, geospatial, legal, access, dependency, review, handoff, and completed-artifact graph surfaces.
- Specialized agents, deterministic/model boundaries, state, tools, traversal limits, stopping conditions, checkpoints, retries, and idempotency.
- Human review gates, write isolation, privacy, prompt injection, and matter isolation.
- Synthetic example, evaluation, phases, acceptance criteria, and unresolved decisions.
- Family Court Toolkit release blockers and the separation between operational software status and legally publishable content.[^2][^1]

---

## References

1. [CLAUDE-COPY-REMEDIATION-REPORT.md](CLAUDE-COPY-REMEDIATION-REPORT.md)

2. [CODEX-CONVERSION-CHANGE-REPORT.md](CODEX-CONVERSION-CHANGE-REPORT.md)

