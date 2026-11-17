# Graph semantics for the intermediate intelligence layer

Status: proposed implementation handoff. The user has selected eight primary living work products and requested Pydantic contracts. Repository mappings and temporal bindings remain to be resolved by the receiving Codex session. This document does not install global rules or authorize deployment.

## The graph must distinguish representation from reality

The graph stores what a source says, what occurrence is being reconstructed, what an analyst proposes, what evidence bears on a proposition, and what the user has actually chosen. These are different records even when they describe the same subject.

Keep the source statement and its asserted proposition distinguishable. Two people can assert the same proposition at different times with different knowledge bases. Retain two statement occurrences; link to a shared proposition only after identity reconciliation. A source proving that an accusation was made does not necessarily support the accused event occurring.

Do not create an unqualified person-to-person edge such as `manipulated`, `lied_to` or `weaponized_child` from an AI classification. Preserve a behavior description and a separately attributable pattern hypothesis. User-supplied labels remain in the original account; they need not be erased, and they are not silently adopted as diagnoses or findings.

## Persistent objects and graph roles

| Role | Record and minimum meaning |
|---|---|
| Source foundation | Existing source, source revision and exact span; retain original message/speaker identifiers |
| Attributed account | Assertion, recollection or observation report; records speaker, proposition, knowledge basis and uncertainty |
| Subject being reconstructed | Existing entity and event candidate identities; contested attributes are supported by separate accounts |
| Analytical observation | Specific described conduct anchored in accounts and context, with source-limited knowledge basis |
| Classification | Versioned behavior definition applied to observations, with matched/unmet criteria and alternative readings |
| Association | A proposed temporal, sequential or information-flow connection between independently recorded items |
| Pattern hypothesis | A proposed recurring explanation, episode membership, comparison population, exceptions and falsification tests |
| Evidentiary relationship | A source-to-proposition assessment with stance, exact question, rationale, limitations, independence and temporal context |
| Working analysis | Evidence assessment, issue card, reconciliation proposal, open gap and change-impact record |
| Deliberation | Theory, strategy, condition, assessment and decision, independently versioned |
| Created work | Stable work identity and immutable exact revisions, including alternatives, rough drafts and issued versions |

These are graph roles, not instructions to create a table or microservice for each. The earlier model's 20 payload forms and this extension's 11 forms are contract variants, not additional living documents. Map overlap to existing repository records before adding types. `BehaviorObservation` may be an existing observation subtype; `PatternHypothesis` may extend an existing hypothesis; `InvestigationGapTicket` may map to an existing lead/task composite.

## Which links can be simple and which need a record

| Link | Treatment |
|---|---|
| source revision contains span | Structural edge with precise locator and revision identity |
| account attributed to speaker | Structural/source-extraction link; unresolved speaker identity remains reviewable |
| assertion describes event | Candidate semantic link with basis; does not assert the event happened |
| evidence supports/challenges proposition | Reified EvidenceRelation record; direct graph edge is only a projection of that record |
| observation classified under definition | BehaviorAnnotation record, not a trait assigned to a person |
| episodes exhibit a pattern | Pattern hypothesis plus explicit membership basis and reviewed episode identities |
| person transmitted information to another | Source-grounded communication event or relationship claim; do not infer transmission from later agreement |
| strategy depends on condition | Versioned semantic dependency; evaluate against the requested knowledge snapshot |
| decision selects or defers option | Exact target revision and scope; selection is distinct from action authorization |
| draft expresses strategy | Version-pinned linkage, separate from whether the draft was approved or issued |
| report derived from records | Version-pinned lineage used for reproducibility and impact traversal |

An evidence link needs its own identity because its meaning can change. Example: a message supports “a request was sent” but is insufficient for “the recipient read it” or “the exchange occurred.” Those are separate propositions and separate evidence assessments. Repeated accounts need an origin chain; repetition is not automatically independent corroboration.

## Bitemporal binding

Use the repository's existing system/transaction-time mechanism. Do not add a competing timestamp authority in these payloads. Bind occurrence, statement and applicability times to existing temporal objects. An analysis additionally pins the knowledge snapshot available to it.

Occurrence time describes the event; statement time describes when the account was expressed; applicability time describes when a relationship, baseline or condition applies. System time describes when a representation was recorded or superseded. These roles are not interchangeable even if the implementation stores them in fewer physical structures.

The proposed TemporalBindings model contains opaque revision references so Codex can connect it to the actual implementation. It intentionally does not decide timestamp encoding, interval closure, temporal uncertainty representation, clock source or database field names. Empty occurrence references mean unknown; they must not default to ingestion time. Approximate times keep their existing uncertainty representation.

Queries should support “what does the current record support about the earlier event?” and “what did the system support as of the earlier knowledge snapshot?” Use a separate comparison output to explain changes. A later correction must not rewrite an issued historical report.

## Six reusable intermediate artifacts

1. ConversationAnalysisPacket freezes a bounded extraction attempt: source scope, proposed record references, proposed link references, errors and processing identity. Objects are stored independently; the packet references exact revisions.
2. EventReconciliationRecord records new/same/related/split/defer proposals and their evidence. Application to canonical identities uses the repository's existing review mechanism. Similarity alone cannot decide recurring-event identity.
3. EvidenceAssessmentCard assembles scoped EvidenceRelation records for one proposition. Support for the statement being made is separate from support for its underlying contents.
4. IssueAnalysisCard assembles relevant propositions, assessments, adverse material and gaps for an issue. Legal relevance does not automatically establish evidentiary sufficiency.
5. InvestigationGapTicket states a missing fact, discriminating information, possible custodian, proposed route and closure basis. The ticket is not an authorization to contact anyone or serve discovery.
6. ChangeImpactRecord identifies affected revisions and dependency paths after a new source, correction, review or condition change. It proposes rechecks or new revisions rather than deleting history.

Reconcile snapshots to independently stored objects rather than treating a packet as a second canonical store. A new extractor run can produce a new packet without duplicating real-world events or replacing earlier human review. Preserve unmatched or rejected candidates and why they were not adopted.

## Behavioral analysis underneath the same six artifacts

The behavior extension adds observations, annotations, associations, pattern hypotheses and evidentiary relationships. It does not add a ninth living litigation product. The Evidence Ledger shows accounts and observations; Chronology shows the events; People maps information paths; Parenting/Orders links actual baselines; Issues compares accounts; Investigation tracks missing information; Strategy holds competing explanations and decisions; the Litigation Package selects reviewed material for a stated purpose.

Definitions should be versioned data with inclusion criteria, exclusions, examples, scope and evaluation notes. Proposed detector targets include affectionate/reassuring communication, demands and conditional access, account denial/revision, third-party message transmission, social or practical constraint, reconciliation attempts and reported adverse conduct. Broader hypotheses such as coercive control, gaslighting, triangulation or concealment are interpretations to test across episodes, not automatic diagnoses or predicates of identity.

For affection/adverse-conduct comparisons, record the affectionate communication and adverse-event account separately, then create an AssociationCandidate. Use existing temporal outputs to assess overlap. Include a reference population, non-overlapping episodes and counterexamples before proposing recurrence. Do not infer concealment, knowledge or motive merely from temporal overlap. Record them as separate questions or hypotheses when supported by a stated basis.

Third-party analysis should distinguish actual messages, attributed reports of messages, repeated allegations, recipient reactions and changes in behavior. A relationship change alone does not establish who caused it or what was said. The graph can retain suspected links as candidates with questions attached.

## Persistence and processing boundaries

Suggested operation boundaries are validate_bundle, persist_candidate_records, persist_packet_snapshot, propose_reconciliation, record_review, evaluate_evidence, build_issue_analysis, propose_change_impact and render_living_view. These are interface responsibilities, not repository function names or new infrastructure.

Use an existing transaction/outbox/workflow mechanism to avoid publishing a packet that references missing objects. Where atomic writes across stores are unavailable, stage the bundle and expose it only when reference validation succeeds. Derived graph projections should be idempotent and replayable from accepted records and review history. Do not use vector similarity or a projection's recency as canonical authority.

Re-extraction creates new candidate revisions and links prior review decisions. It must not reset reviewed records to the new model's interpretation. Changed classifications require new annotation revisions; changing a definition should mark affected annotations for reevaluation without rewriting past runs.

## Queries that define successful behavior

- Retrieve all statements about one event, including incompatible accounts and their knowledge bases.
- Retrieve a behavior hypothesis with supporting and contrary episodes, source independence and review scope.
- Compare affectionate communications with adverse-event records without converting overlap into motive.
- Trace an allegation through independently documented transmission paths while showing unknown links.
- Retrieve all viable, conditional and dormant strategies with assessments, prerequisites, decisions and draft branches.
- Reconstruct what a specific report depended on at its knowledge snapshot.
- Identify which reports or draft paragraphs require review after a source correction.
- Show exactly why an item is source-checked without claiming it is factually established.
