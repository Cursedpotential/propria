# Pre-Implementation Decision Register for the Custody Analysis Agent

## Purpose

The earlier report correctly identified required decisions but did not resolve enough of them. This register converts those questions into binding defaults, live-verification gates, narrowly scoped owner choices, and explicit stop conditions so an implementation agent does not improvise architecture or silently choose policy.

This register authorizes **inspection and design only**. It does not authorize schema changes, database writes, deployment, source ingestion, workflow creation, external communication, evidence promotion, or modification of original material.

## Decision statuses

- **RESOLVED:** The implementation agent must treat the decision as binding unless the owner expressly changes it.
- **VERIFY:** The policy is resolved, but a live deployment fact must be inspected before implementation details are selected.
- **OWNER CHOICE:** A genuine product or case-policy choice remains. A recommended default is supplied so the owner can approve or replace it.
- **BLOCKER:** Implementation touching that area must stop until the stated condition is satisfied.

## Binding architecture

### D-01 — SurrealDB authority

**Status: RESOLVED**

SurrealDB is the authoritative store for the **analysis domain only**:

- Imported analytical context.
- Source-linked content units.
- Normalized entities and identity assertions.
- Statements, propositions, event accounts, and event clusters.
- Timelines and temporal constraints.
- Communication, interaction, location, financial, behavioral, influence, parent-child, crisis, and narrative graphs.
- Analytical observations, hypotheses, findings, revisions, and reviews.
- Candidate handoffs.
- Read-only references to completed artifacts returned by the separate evidence workflow.

SurrealDB is not authoritative for:

- Original source bytes.
- Original-source preservation.
- Formal custody.
- Owner authorization.
- Evidence identity.
- Formal evidence hashing.
- Promotion approval.
- Canonical evidence-workflow receipts.
- Truth, admissibility, or judicial acceptance.

The older platform lineage treated rebuildable graph and vector projections as subordinate to the canonical record store, while the newer design requires SurrealDB to unify analysis. The safe reconciliation is domain authority: SurrealDB controls analytical state, while source and formal-workflow authorities retain their own domains.[^1]

### D-02 — SurrealDB placement

**Status: RESOLVED, exact identifiers VERIFY**

Use a **dedicated SurrealDB analytical database**, not the provisional shared `fct/case` target.

Recommended logical placement:

```text
namespace: fct
database: analysis
```

If those names collide with deployed objects, the inspection agent may recommend equivalent names but may not silently place the schema in a shared operational or evidence database.

Reasons:

- Database-level editor permissions must not expose formal evidence or operational records.
- Analytical retention and reprocessing differ from custody and promotion rules.
- The graph-of-graphs requires many schema-full analytical tables.
- A dedicated database makes credential isolation and backup testing clearer.

**BLOCKER:** Verify the deployed SurrealDB version, namespace inventory, database inventory, permission behavior, backup procedure, vector support, full-text support, geospatial support, transaction behavior, and migration mechanism before choosing exact DDL.

### D-03 — Matter isolation

**Status: RESOLVED**

Every analytical record and request must carry:

```text
matter_id
access_policy_id
source_access_tier
created_by_service
analysis_generation
```

Server-side authorization must bind the matter before retrieval. A model-supplied `matter_id` is never sufficient authorization.

Default isolation:

- One analytical database may contain multiple matters only if deployed record-access controls and service mediation are proven.
- Agents receive no general Surreal editor credential.
- All agent access goes through a restricted analytical API.
- Cross-matter edges are prohibited unless a separately authorized relationship explicitly permits them.
- Matter leakage terminates the run and records a security event.

If the deployed Surreal version cannot enforce the required isolation, use one database per matter or a service-enforced partition. Do not weaken the requirement to fit the installed version.

### D-04 — Schema lineage

**Status: RESOLVED**

The new `ctx_*`, `ana_*`, `legal_*`, and `handoff_*` model becomes canonical for analysis. Existing `conv_*` objects may coexist temporarily as an import/staging compatibility layer.

Required migration approach:

1. Inspect whether `conv_*` exists live.
2. Freeze its role as staging or legacy compatibility.
3. Map `conv_thread` and `conv_message` into `ctx_source`, `ctx_source_version`, `ctx_locator`, and `ctx_content_unit`.
4. Map extraction outputs into statements, event accounts, and identity assertions—not directly into findings.
5. Dual-read only during verification.
6. Switch analytical reads to the new schema.
7. Retain compatibility views or adapters for existing callers.
8. Do not delete legacy objects without separate approval and successful rollback testing.

The current parser/schema history contains multiple dead and live lineages and explicitly warns that repository design is not proof of live migration deployment.[^2][^1]

### D-05 — Schema style

**Status: RESOLVED**

Use schema-full records for material analytical objects wherever the deployed SurrealDB version supports the required constraints.

Required families:

```text
ctx_source
ctx_source_version
ctx_locator
ctx_content_unit
ctx_source_family
ctx_transformation
ctx_import_run
ctx_validation_result
ctx_import_failure
ctx_entity
ctx_entity_mention
ctx_identity_assertion
ctx_statement
ctx_proposition
ctx_event_account
ctx_event_cluster
ctx_relationship_assertion
ana_observation
ana_pattern_instance
ana_hypothesis
ana_alternative_explanation
ana_missing_context
ana_finding
ana_finding_revision
ana_review
legal_authority
legal_element
legal_theory
legal_argument
legal_vulnerability
handoff_candidate
handoff_authorization
handoff_workflow_ref
completed_artifact_ref
```

Do not use one universal confidence value. Store extraction, identity, temporal, source-independence, and interpretation uncertainty separately.

### D-06 — Graph modeling rule

**Status: RESOLVED**

Sensitive interpretations must be reified as analytical objects rather than encoded as direct accusations.

Prohibited:

```text
person:A -> gaslights -> person:B
person:A -> alienates -> child:C
person:A -> lied_about_location -> place:X
```

Required pattern:

```text
source -> content unit -> statement/event account -> observable episode
observable episode -> analytical pattern instance
pattern instance -> supporting/conflicting/qualifying material
pattern instance -> alternative explanation
pattern instance -> human review
```

This applies to DARVO, gaslighting-like conduct, parental interference, triangulation, reputation attacks, financial sabotage, crisis manufacture, projection-like patterns, communication obstruction, and legal relevance.

## Orchestration decisions

### D-07 — Temporal, LangGraph, LlamaIndex, and n8n

**Status: RESOLVED**

- **Temporal:** Durable orchestration, retries, checkpoints, resumability, long-running waits, reprocessing, and human-review signals.
- **LangGraph:** Bounded analytical state machine within a Temporal activity or child workflow.
- **LlamaIndex:** Internal retrieval/indexing adapter where it adds value; never an independent source of truth or alternate agent-facing store.
- **n8n:** Human-facing review, operator triggers, notifications, and approval presentation; never canonical orchestration or evidence authority.

A successful n8n node or Temporal workflow does not establish formal evidence completion.

### D-08 — Other stores

**Status: RESOLVED**

- PostgreSQL remains an upstream operational, registry, authorization, and formal-workflow source where currently established.
- Weaviate may serve migration/discovery support but must not contribute directly to analytical findings unless the required context has first entered SurrealDB.
- Neo4j may remain an upstream relationship source or parity benchmark but is not the graph queried by the custody-analysis agent.
- DuckDB may perform batch validation and staging but is nonauthoritative.
- CocoIndex may support existing intake indexing only where justified.
- No agent may silently move analysis to another store because a SurrealDB feature is inconvenient.

An older architecture used PostgreSQL as the system of record and Weaviate/Neo4j as rebuildable projections, while SurrealDB was deferred at that point; that history must not be mistaken for the newly approved SurrealDB-first analytical policy, but it remains relevant to migration inspection.[^1]

### D-09 — Incremental processing

**Status: RESOLVED**

Implement one durable change-propagation mechanism:

- Transactional outbox or equivalent durable source event.
- Idempotency key.
- Per-sink cursor.
- Retry policy.
- Dead-letter record.
- Replay operation.
- Correction and withdrawal semantics.
- Dependency-based invalidation.
- Reprocessing receipt.

Do not create multiple competing synchronization paths.

## Import decisions

### D-10 — Authorization to send context to SurrealDB

**Status: RESOLVED**

Use a two-level authorization model:

1. **Source enrollment requires an owner-authorized action.** The owner selects the source, scope, matter, and access policy.
2. **Incremental synchronization may run automatically after enrollment** for the approved source and scope.

Automatic synchronization must stop when:

- Source authorization is withdrawn.
- Scope changes.
- Access policy changes.
- Identity of the upstream source changes.
- Validation fails materially.
- The adapter detects destructive drift.

This preserves meaningful owner control without requiring a click for every new message after a source has been deliberately enrolled.

### D-11 — First vertical-slice source

**Status: RESOLVED**

Use two successive fixtures:

1. **Synthetic fixture first** to validate schema, retries, corrections, timeline behavior, graph updates, and boundary enforcement without exposing case data.
2. **Owner-approved, sanitized SMS/MMS XML export second** because the repository reports a mature SMS/MMS parser lane and this source exercises messages, participants, timestamps, attachments, delivery-related metadata, and calls.[^2]

Then prioritize:

1. iMessage HTML/TXT/PDF.
2. Facebook Messenger JSON.
3. Email export.
4. Co-parenting application export.
5. Counsel and court correspondence.
6. Documents and orders.
7. Owner-authorized location exports.

Known parser gaps include WhatsApp/text media archives, native `chat.db`, standalone call logs, and MMS binary handling when the preferred lane is unavailable.[^2]

### D-12 — AI-chat handling

**Status: RESOLVED**

AI-chat transcripts may enter SurrealDB as **context** when the owner enrolls them, but they are permanently ineligible for direct evidence promotion.

Permitted uses:

- Recall of planning discussions.
- Identification of potential source locations.
- Documentation of analytical history.
- Prompt/version auditing.
- Comparison between prior hypotheses and later source findings.

Prohibited uses:

- Treating the assistant’s text as proof of a case event.
- Treating model-generated summaries as independent corroboration.
- Sending an AI-chat source directly into formal promotion.
- Converting an AI analytical finding into evidence merely because a human reviewed it.

### D-13 — Sources ineligible for formal promotion

**Status: RESOLVED**

The following are never directly eligible:

- AI-chat transcripts where the controlling policy excludes them.
- Embeddings.
- Vector-neighbor results.
- Model summaries.
- Extracted statements as standalone substitutes for original sources.
- Analytical observations.
- Pattern hypotheses.
- Findings and legal strategies.
- Synthetic fixtures.
- Unauthorized account/device acquisitions.
- Material outside the approved matter or access policy.

Original source material referenced by an analytical object may separately become a candidate if permitted by policy and processed through the formal workflow.

### D-14 — Original-source policy

**Status: RESOLVED**

Imports copy or reference approved material without modifying or deleting originals.

Every import must preserve:

- Origin system.
- Stable upstream ID.
- Source version.
- Original timestamp and timezone basis.
- Exact locator.
- Access restrictions.
- Processing fingerprint.
- Adapter and transformation versions.
- Validation result.
- Missing and failed units.
- Correction history.

Processing fingerprints are deduplication and drift-detection aids. They do not satisfy formal evidence hashing.

## Evidence-workflow decisions

### D-15 — Evidence authority

**Status: RESOLVED, deployed implementation VERIFY**

The custody-analysis system has no evidence authority.

Formal authority belongs to the existing owner-attributed promotion service and its canonical operational store. The analytical platform may:

- Propose candidate material.
- Package references and exact scope.
- Display external workflow state.
- Mirror a verified completed-artifact reference.

It may not:

- Approve promotion.
- Set evidence identity.
- Calculate a processing fingerprint and call it a formal hash.
- Manufacture a completion receipt.
- Bypass preservation or custody requirements.

**BLOCKER:** Inspect which deployed service, endpoint, role, and database currently implement promotion. Repository design alone is insufficient proof.

### D-16 — Completion receipt

**Status: RESOLVED contract, deployed shape VERIFY**

A completed-artifact reference may be created only when the restricted synchronizer verifies a canonical external receipt containing or resolving to:

- Owner-attributable authorization.
- Original-source identity.
- Exact promoted scope.
- Formal hash results required by the deployed workflow.
- Preservation/custody receipt required by the deployed workflow.
- Evidence/artifact identity.
- Completed workflow state.
- Completion time.
- Workflow and policy versions.
- Active, superseded, or revoked state.

Pending, failed, cancelled, stale, incomplete, mismatched, or revoked workflows cannot produce an active completed designation.

The existing audit describes a target promotion design requiring owner authorization, reopening retained originals, independent hash recomputation, mismatch failure, atomic identity/custody/outbox finalization, reverification, revocation, and agent proposal-only access; it also reports that live conformance and several implementation components remained unverified or incomplete.[^1]

### D-17 — Write protections

**Status: RESOLVED**

- Import services write only approved `ctx_*` objects.
- Analytical services write only `ana_*` drafts and revisions.
- Legal-research services write only `legal_*` research objects.
- Human-review services append review decisions.
- Candidate services write proposal records only.
- Only a restricted receipt synchronizer may write `completed_artifact_ref`.
- No table used by ordinary analytical credentials may contain a writable evidence-completed flag.
- Database and API rules must reject direct candidate-to-completed transitions.

## Communication decisions

### D-18 — Communication graph family

**Status: RESOLVED**

Implement separate but connected graphs for:

- Channels and accounts.
- Messages and versions.
- Delivery and read-state metadata.
- Requests, questions, proposals, deadlines, and responses.
- Blocks and unblocks.
- Platform hopping.
- Conversation episodes and topics.
- Communication gaps.
- Governing communication protocols.

Do not encode `ignored` as a primitive fact. First determine whether a response was expected, whether delivery occurred, whether the recipient could access the channel, whether a response occurred elsewhere, whether direct communication was restricted, and whether imports are complete.

### D-19 — Court-order communication restrictions

**Status: RESOLVED policy, case fact VERIFY**

The system must model separately:

- Terms contained in an actual signed order.
- Counsel instructions.
- Participant preferences.
- Platform availability.
- Safety restrictions.

The project’s case-posture material reports a direct-communication restriction and a later mail-only instruction, but explicitly says it remains unresolved whether the narrowing appears in the order or only counsel correspondence.[^3]

Therefore:

- No communication analysis may assume the mail-only rule is a court order until the actual document is inspected.
- No agent may recommend opening a prohibited channel.
- Communication-gap analysis must account for lawful restrictions.

## Location decisions

### D-20 — Lawful location sources

**Status: RESOLVED policy, inventory VERIFY**

Initially support only owner-authorized, lawfully possessed sources:

- Existing message location attachments.
- Owner-provided location-history exports.
- Photo/video metadata from lawfully possessed files.
- Co-parenting or exchange-location records.
- Transaction or receipt locations already lawfully possessed.
- Vehicle or device exports from accounts the owner is authorized to access.
- Witness or participant location accounts, clearly labeled as accounts.

Do not:

- Access another person’s account or device.
- Circumvent passwords or platform controls.
- Scrape private accounts.
- Track anyone prospectively.
- Contact platforms or third parties.
- Acquire new location records without separate lawful authorization.

The first geospatial implementation uses synthetic records. Real source adapters require an approved inventory of actual sources.

### D-21 — Device-person separation

**Status: RESOLVED**

A device observation never automatically establishes a person’s location. Store separately:

- Device identity.
- Account identity.
- Person attribution.
- Attribution basis.
- Location observation.
- Accuracy region.
- Freshness/cache status.
- Observation time.
- Capture time.
- Export time.
- Import time.
- Travel feasibility.

Location comparison may output consistency, approximate consistency, spatial tension, temporal tension, device-person ambiguity, source conflict, stale-location risk, incomplete interval, reviewed material inconsistency, or unresolved. It may not output `lied`.

## Behavioral decisions

### D-22 — Behavioral taxonomy

**Status: RESOLVED**

Implement operational hypotheses for:

- Reality contradiction and destabilization.
- DARVO-like sequences.
- Blame displacement.
- Projection-like accusation symmetry.
- Double binds.
- Moving requirements.
- Circular conflict.
- Selective denial and minimization.
- Threats and intimidation reports.
- Communication restriction.
- Triangulation and third-party pressure.
- Reputation attacks and narrative propagation.
- Manufactured or escalated crisis hypotheses.
- Child-related contact or information interference.
- Financial interference and dependency leverage.
- Commitment/withdrawal cycles.
- Provocation-and-reaction framing.
- Apology-without-change cycles.
- Cooperation, follow-through, flexibility, de-escalation, repair, and relationship facilitation.

Do not infer diagnosis, narcissistic personality disorder, intent, credibility, deception, parental-alienation syndrome, abuse, contempt, or statutory violation from pattern matching.

The reconciled behavioral seed reportedly contains 153 categories but remains deployment-unverified; it also encodes critical warnings that patterns are hypotheses, the source ontology has a single-party perspective, detectors must run symmetrically, and uncertain cases should not be labeled.[^1]

### D-23 — Symmetry and contrary context

**Status: RESOLVED**

Every behavioral investigation must:

- Apply the same operational definition to all participants.
- Search for similar conduct by the requesting participant.
- Search for cooperation and repair.
- Search for protective or benign explanations.
- Preserve conflicting accounts.
- Count independent source families.
- Show denominators.
- Identify incomplete imports.
- Distinguish a single episode from recurrence.

No finding may be released to review without a completed contrary-context pass.

## Legal decisions

### D-24 — Jurisdictional scope

**Status: RESOLVED**

Use:

- Michigan statewide law as the core.
- A separately dated Genesee County/7th Judicial Circuit overlay.
- Matter-specific signed orders and agreements as their own governing layer.

Do not mix local practice into statewide law. Local practice must carry a verification date and should be confirmed with current official sources or the clerk when material.

The Family Court Toolkit audit identifies currentness and deep-link verification gaps for Michigan rules, evidence rules, forms, child-support materials, and Genesee practices. A separate remediation review identifies missing modules and material defects, including appeals, emergency ex parte authority, forms, authentication, recording law, and local/currentness issues.[^4][^5]

### D-25 — Governing documents to import

**Status: RESOLVED**

Eligible governing documents include, after owner enrollment:

- Signed court orders.
- Referee recommendations and adopted orders.
- Parenting agreements.
- Support orders.
- Docket entries.
- Filed motions and responses.
- Proofs of service.
- Counsel correspondence.
- Court notices.
- Relevant official statutes, rules, forms, and published cases.

Classify them distinctly. Counsel correspondence is not a court order; a filed allegation is not an adjudicated fact; a recommendation is not necessarily an effective order.

### D-26 — Legal-content release status

**Status: RESOLVED**

The Family Court Toolkit may support research organization and guarded analysis, but its legal content remains **publication blocked** until identified legal defects, missing modules, currentness checks, semantic citation review, and release gates are completed.[^6][^7][^4]

Therefore:

- The agent may use Toolkit taxonomies and workflow ideas.
- It may not treat every Toolkit legal proposition as verified.
- It must use a claim/source registry with separate authority, currency, pinpoint, and treatment fields.
- It must verify case-specific legal claims against current official primary material.
- It must label unresolved law rather than selecting the desired interpretation.

### D-27 — Legal-strategy review

**Status: RESOLVED**

Use three review levels:

1. **Analytical draft:** Machine-generated issue, rule candidates, factual mappings, counterarguments, and vulnerabilities.
2. **Owner-reviewed private work product:** The owner may review and use it for research planning, but it remains legal information and not attorney-reviewed.
3. **Court-facing or filing-ready use:** Requires separate human legal review; if licensed Michigan counsel is unavailable, the system must say so and cannot label the work attorney-reviewed or filing-ready.

Lack of affordable counsel must not become a dead end. The legal-content handoff calls for primary-source verification, adversarial independent-agent review, explicit uncertainty, and concrete guidance while accurately preserving the nonrepresentation boundary.[^7]

### D-28 — Legal currentness

**Status: OWNER CHOICE with recommended default**

Recommended default:

- Declare the legal-currentness date as the date of the final primary-source verification performed before release.
- Display statewide and Genesee-overlay verification dates separately.
- Reverify authorities used in a case-specific output at generation time or mark them stale.

Owner approval requested: accept this rolling currentness policy rather than selecting a fixed historical cutoff.

## Human decision rights

### D-29 — Identity merges

**Status: RESOLVED**

- Agents may propose matches.
- Deterministic exact upstream-ID matches may be accepted automatically.
- Ambiguous person merges require an authorized human reviewer.
- High-impact merges affecting legal, behavioral, location, financial, or parent-child findings require owner approval.
- Merges remain reversible.
- Splits preserve history.
- Dependent findings become stale and are reprocessed.

### D-30 — Finding review

**Status: RESOLVED**

A human reviewer may:

- Accept the finding as an analytical finding.
- Edit neutral wording.
- Reject it.
- Request more context.
- Mark an operational definition inapplicable.
- Select source material as a candidate handoff.

A reviewer cannot assign evidence status through analytical review.

### D-31 — Candidate handoff approval

**Status: RESOLVED**

Only an owner-authorized human action may submit a candidate handoff. Agents may assemble and recommend but cannot submit or approve it.

## Agent implementation contract

### Authorized first task

The implementation agent is authorized only to produce a **live verification packet** containing:

- Deployed versions.
- Live namespace/database inventory.
- Applied Surreal schemas and indexes.
- Existing service accounts and permissions.
- Temporal task queues and active pollers.
- n8n workflows relevant to review or handoff.
- PostgreSQL source tables and outbox state.
- Existing send-to-Surreal workflow deployment status.
- Existing evidence-promotion service, endpoint, roles, receipt schema, failure states, and revocation behavior.
- AI-chat eligibility enforcement at UI, API, workflow, and database layers.
- Existing matter and access-control fields.
- Actual available communication and location source types.
- Actual signed orders and governing-document inventory, without exposing unnecessary PII.

### Prohibited first-task actions

The agent must not:

- Apply DDL.
- Run migrations.
- Create a database.
- Change permissions.
- Start or deploy workers.
- Import case data.
- Modify workflows.
- Repair records.
- Promote material.
- Contact anyone.
- Obtain new external records.
- Change the Toolkit.

### Required verification output

For each item, report:

```text
Decision ID
Policy decision
Observed live state
Repository/documented state
Conflict or match
Blocking gap
Proposed implementation step
Rollback strategy
Approval required
```

## Remaining owner choices

Most architecture decisions are now resolved. Only these owner choices remain before implementation planning can be approved:

1. **Legal currentness:** Approve the recommended rolling final-verification-date policy.
2. **Real vertical-slice dataset:** Approve a specific sanitized SMS/MMS export after the synthetic fixture passes.
3. **Location inventory:** Identify which lawfully possessed location sources, if any, may be inspected after the synthetic geospatial slice.
4. **Governing-document inventory:** Approve which signed orders, agreements, docket materials, and counsel correspondence may be enrolled.
5. **High-impact reviewer:** Confirm whether the owner personally approves identity merges, candidate handoffs, and case-specific legal-strategy releases, or designate another named role.

No child name, full birth date, home address, school, medical identifier, account credential, or docket number is required to resolve these five choices.

## Immediate go/no-go gate

The agent may receive this packet now for inspection only.

Implementation remains **NO-GO** until all of the following are returned and approved:

- Live SurrealDB version and placement report.
- Confirmation whether the provisional `conv_*` schema exists.
- Confirmation whether `send_to_surreal_workflow` is deployed and polled.
- Confirmed matter/access-control enforcement.
- Confirmed formal-promotion owner, endpoint, and receipt.
- Confirmed AI-chat exclusion enforcement.
- Proposed migration and rollback plan.
- Synthetic vertical-slice test plan.
- Owner answers to the five remaining choices.

After approval, the first implementation authorization should cover only the synthetic vertical slice and negative evidence-boundary tests—not the complete graph-of-graphs system.

---

## References

1. [HANDOFF-2026-08-09-parser-schema-triage.md](HANDOFF-2026-08-09-parser-schema-triage.md)

2. [archive-triage-parser-schema-lineage-2026-08-09.md](archive-triage-parser-schema-lineage-2026-08-09.md)

3. [custodyguide_v1complete_20260812/Projects/custody-guide/DRAFTING-HANDOFF.md](custodyguide_v1complete_20260812/Projects/custody-guide/DRAFTING-HANDOFF.md)

4. [CLAUDE-COPY-REMEDIATION-REPORT.md](CLAUDE-COPY-REMEDIATION-REPORT.md)

5. [custodyguide_v1complete_20260812/Projects/custody-guide/toolkit-reference/references/audit/audit-high-risk-gaps.md](custodyguide_v1complete_20260812/Projects/custody-guide/toolkit-reference/references/audit/audit-high-risk-gaps.md)

6. [CODEX-CONVERSION-CHANGE-REPORT.md](CODEX-CONVERSION-CHANGE-REPORT.md)

7. [HANDOFF-2026-08-13-vlex-legal-completion.md](HANDOFF-2026-08-13-vlex-legal-completion.md)

