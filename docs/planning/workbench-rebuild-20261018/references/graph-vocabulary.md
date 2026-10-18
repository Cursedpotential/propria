# Verbatim graph/model vocabulary appendix

Source: Complete Custody-Analysis Graph and Agent System Design.md, retained unchanged in source-designs. These are exact model/catalog excerpts; current storage overrides and mapping restrictions in graph-contract.md control their use. The catalog contains 37 graph families. Descriptive node names and shorthand illustrations are not deployable endpoint schemas.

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

