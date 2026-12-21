# Observations, identity and event reconciliation

**Propria · Probata · Working specification 1 · 21 December 2026 · Codex**

**Status** — Owner-confirmed requirements and a proposed design for research review. No schema change, automatic merge policy, migration or release is authorized by this document.

**Outcome** — A person reading a history can find every account of an experience, see what changed as it was retold and follow each detail back to the words that support it. Five disclosures can describe one event. Resolving that event must leave all five disclosures independently accessible.

[Graph architecture](GRAPH.md) · [Delivery plan](PHASES.md) · [Research assignment](RESEARCH.md) · [Failure modes](GOTCHAS.md) · [Future implementation prompts](PROMPTS.md)

## 1. Governing decisions

> Extract and verify each observation against its own original source and surrounding context. Preserve every distinct source occurrence, including repeated, contradictory, overlapping and potentially duplicate accounts. Correct extraction errors without erasing provenance. Reconcile relationships between observations separately, without destroying the original observations.

This is the owner's confirmed requirement. The following requirements interpret it alongside the existing [Analysis graph](../analysis-graph.md), [Reference and data authorities](../../../../../../docs/specifications/PRP-003_Data_Knowledge_and_Storage.md) and [time and hindsight rules](../../AS-LIVED-HINDSIGHT-USE-CASE.md). The proposed mechanisms in sections 5–9 remain open to research.

| ID | Required behavior |
|---|---|
| R1 | Preserve source occurrences independently, including identical statements in different places. Preserve a record of each extraction attempt, its result and any subsequent correction. |
| R2 | Capture initial sentiment in the original conversational context before dividing the passage into isolated observations. Preserve changes in expressed sentiment across recollections. |
| R3 | Extract individual details in multiple source-bound passes. Verify meaning, attribution, classification, timing and sentiment against the source. Never use invented personal history to fill a gap. |
| R4 | Store the observations and disagreements before cross-source reconciliation. A conflict, suspected duplicate, failed check or missing fact cannot silently delete an account. |
| R5 | Keep occurrence, disclosure, discovery, applicable period and system recording times distinct. Preserve what a person could have known at a given point. |
| R6 | Recognize aliases and reuse reviewed identities across existing and future material. Case changes alone must not fragment a person's history. Shared spelling alone cannot establish identity. |
| R7 | Find possibly identical events even when people describe them differently. Allow common events to be combined and mistaken combinations to be undone while preserving source accounts. |
| R8 | Preserve iterative disclosure. Identify what was repeated, added, corrected or reinterpreted and when. Repetition from a common source cannot increase the independent source count. |
| R9 | Make decisions explainable, reviewable and reversible. Preserve exact prior revisions, competing readings, unresolved references and impacted downstream work. |
| R10 | Keep provider and model choices adjustable by task. Use selected real material for evaluation and keep source text, private locators and credentials outside Git. |

## 2. What each record means

| Concept | Question it answers | Information that survives later changes |
|---|---|---|
| Source occurrence | Where did these words occur? | Adopted package and occurrence, exact version, archive member, conversation and branch, native turn, field, character interval, source map, author and original timestamp |
| Account or recollection | What did this author communicate here? | Original wording, qualifying language, question or prompt context, reported speaker, knowledge basis, uncertainty and disclosure time |
| Observation | Which individual detail did we extract? | Exact supporting span or spans, role assignments, classification, sentiment reference, time expressions, method and verification history |
| Proposition | Which specific statement could be assessed across accounts? | Attributed support and opposition, scope, polarity, quantifiers and conditions |
| Mention | Which literal reference appears here? | Raw spelling, offsets, role and possible referents, including unresolved or competing candidates |
| Resolved entity | Who or what do references point to? | Stable Reference identity, scoped aliases, identifiers, applicable periods, review and redirect history |
| Event | Which occurrence or period may the accounts describe? | Stable event identity, attributed descriptions, participants and roles, places, times, contested attributes and related events |
| Decision | Why was a reading or relationship accepted, modified, held, rejected or reversed? | Reviewer, operation, affected revisions, supporting and conflicting sources, reason, time and previous state |

These are semantic distinctions. They do not imply eight new tables. One passage can contain several observations. One observation can cite several spans. One account can describe several events. One event can have several accounts. A name, role or communication address is a reference with context, never the stable identity key.

## 3. Source processing and verification

### 3.1 Read the approved material

Bind the original selection and its context before inference. Reopen the adopted version through the existing reader. Preserve the native conversation branch, author, turn order, exact offsets and the relationship between chunk coordinates and the original. Use half-open character spans with the coordinate system recorded. Keep context-only text distinguishable from the target. Preserve both sides of a meaningful question and answer.

Assistant text may explain what prompted a disclosure. It cannot independently establish that the human said, agreed with or experienced something. Preserve reported speech, quotations, speculation, negation and hypotheticals. Distinguish reporter, quoted speaker, actor, subject, recipient and affected person. Leave a role open when the wording cannot settle it.

### 3.2 Initial sentiment

Capture expressed sentiment while the full selected passage and surrounding exchange are available. Attribute the expression to a particular speaker, target and span. A person can express different reactions toward different subjects in one message. Preserve mixed, changing, unclear and unexpressed sentiment. Distinguish lack of a result from neutral sentiment.

Proposed fields include expression, target, direction, intensity where supported, cues, uncertainty, context references and model or rule revision. Research the vocabulary and calibration before choosing a scale. Keep the initial reading and any later detail-specific refinement separately. Do not copy one conversation-wide label onto every observation. Preserve a stated feeling separately from a model's interpretation of tone. A quoted person's anger must not become the narrator's anger.

Sentiment provides context for how something was expressed. It cannot establish truthfulness, motive, mental health, intent or the underlying event. A later calm account and an earlier distressed account can both be accurate. A failed sentiment attempt remains visible and retryable. Preserve other obtainable work with an explicit gap. Apply backfill to existing observations by reference, preserving their identifiers, revisions and decisions.

### 3.3 Multiple readings of the same source

The following are coverage areas. Research can combine or separate model calls. No requirement exists for one call per row.

| Area | Preserve |
|---|---|
| Statements and questions | Assertions, reported statements, observations, recollections, thoughts, explicit and implied questions, admissions, denials and uncertainty |
| Entities and relationships | Names, aliases, organizations, places, roles, relationships and identifiers as used in context |
| Events | Actions, participants, objects, circumstances, locations, sequence, consequences and whether events were proposed, denied, planned or claimed to have happened |
| Time | Each literal expression, its clock, precision, anchor, relationship and uncertainty |
| Financial and quantitative details | Amount, unit, frequency, duration, payer, recipient, total versus recurring amounts, inclusions, exclusions and stated consequences |
| Context and explanation | Reasons the speaker gave, qualifications, conditions, motivations they expressed and what prompted the disclosure |
| Leads | Referenced communications, documents, recordings, witnesses or other material worth locating, with the exact basis for the lead |

Preserve the relationship between a detail and its qualifier. An amount, frequency, period and exclusion may be separately searchable while remaining parts of one account. A reason is not necessarily the only reason. Keep calculated values distinguishable from stated values. A period of recurring payments does not prove individual transactions.

A coverage check may reread original words to find details a prior pass missed. Its remit ends at the supplied material. There is no independent investigation of the owner's personal history and no separate task to invent alternative accounts. Preserve ambiguity present in the words. Unlocated supporting material remains a lead.

### 3.4 Verify locally and retain the result

| Situation | Required handling |
|---|---|
| Quote or role fails an exact source check | Preserve the attempted proposal and failure reason in restricted processing history. Withhold unsupported attribution from verified observations. Reopen before repair. |
| Literal quote matches but meaning is wrong | Identify the disputed field and supporting wording. Append a corrected interpretation with its own verification. Keep the original reading and the relationship to the correction. |
| Classifier disagrees or lacks context | Record the model judgment and its limits. Escalate unresolved meaning for review. Agreement between models is not ground truth. |
| An observation conflicts with another occurrence | Retain both. Only a separate reconciliation step examines their relationship. |
| A source is temporarily unavailable | Record the failed attempt. Preserve existing observations. On recovery verify the same version and resume without duplicate publication. |

The checker should explain which role, label, time or meaning is in question and cite the relevant words. Distinguish a validator rejecting a malformed reference from a model disputing a reading. Preserve available observations even if a later pass fails. Expose receipt status per pass, unsupported references, coverage limits, additions, reuses and outstanding work. A successful workflow status alone cannot demonstrate semantic accuracy.

## 4. Time and iterative disclosure

Retain each temporal expression with a literal span, source version, clock, affected subject, relationship, applicable anchor, precision, uncertainty, timezone basis where known, derivation and interpretation revision. Multiple expressions may concern different subjects. Preserve relative wording even after resolving a date. Retain competing anchors when ambiguous. Never substitute ingestion, extraction or publication time for unknown historical time.

| Clock or relationship | Meaning |
|---|---|
| Occurrence | When the underlying experience reportedly took place. May be a period, recurring schedule, relative interval or unknown. |
| Disclosure or statement | When this particular account was expressed. Later disclosures keep their own dates. |
| Discovery or knowledge | When a specified person learned something, when the source supports that inference. |
| Recollection | A separately stated act of remembering, if described. Otherwise the statement timestamp dates the disclosure only. |
| Applicability | When a name, identifier, role, relationship or other condition applied. |
| System history | When the source or interpretation was captured, revised or reviewed. Preserve the underlying historical dates. |

**Owner's illustrative chronology** — An experience occurs in 2022. Additional information becomes known in 2024. The first available AI disclosure is in 2025. A later account explains broader implications in 2026. Keep four distinct references. The later interpretation has its own statement time and links to the earlier experience. The first available mention cannot establish the first time someone knew, remembered or told anyone.

An as-lived view answers what was known to a specified person by a given time, using supported knowledge dates and the selected record revision. A hindsight view may use later material while identifying when it became available. Preserve uncertainty if knowledge time is unknown. Neither view should silently alter a prior report.

## 5. Proposed design and ownership

```text
Approved source and contextual turns
             |
      initial sentiment
             |
    source-bound readings ---- verification and corrections
             |                            |
             +---- stored occurrences ----+
                            |
                 separate reconciliation
                  /                     \
       Reference identities         Event candidates
                  \                     /
               review proposed relationships
                            |
       versioned graph, timeline and source drill-down
```

Use the existing Platform API and Workbench. Temporal coordinates durable activities and review. PostgreSQL retains operational state and receipts under the existing contract. The approved source reader remains authoritative for original text. Reference owns identities and aliases. Analysis owns typed derivatives and reviewed relationships within its established boundaries. Use the existing Conversation Analysis Packet and Event Reconciliation Record where applicable. Preserve original export and document ownership. Avoid a parallel identity registry, duplicate AI transcript store or a new ingestion metadata stage.

Keep the pending review queue and published graph distinguishable. Persist proposals, uncertainty, attempted checks and correction history before reconciliation. Only reviewed material enters the published knowledge view. An existing review or decision workflow must keep its exact revision and request identity. A correction to the extraction and a later correction by the original speaker are different historical acts.

### 5.1 Occurrence identity and replay

Use the existing source coordinates to distinguish occurrences and the extraction recipe, settings revision and selection to distinguish processing attempts. Compare these cases explicitly.

| Case | Expected result |
|---|---|
| Exact retry of a completed request | Same run outcome and candidate identifiers. No duplicate observations, decisions or edges. |
| Two overlapping chunks cover the same native span | Reuse the exact occurrence. Keep pass lineage and any distinct reading or changed boundary. |
| Same words twice in the same message | Two different native intervals remain separately addressable. |
| Same words in another conversation or branch | Preserve each independent occurrence and branch provenance. A shared ancestral turn retains its native identity and branch memberships. |
| New model reads an existing occurrence differently | Append the new interpretation, method and verification without erasing the old result or overriding its review. |
| Revised export or edited source | Retain the earlier pin and source map. Explicitly relate revisions when supported. Never silently repoint an old citation. |
| Several accounts repeat one underlying story | Keep all accounts. Record common origin or dependency when known. Count independent support separately. |

Content hashes, normalized text and embeddings may suggest similarity. None alone determines occurrence identity.

### 5.2 Models and traceability

Expose independent tasks for initial sentiment, detail extraction, lightweight classification and role verification, plus other approved checks. Use the existing configurable provider and model settings. Heavy reading can use the selected VL model and bounded checks can use Lightning. Initial sentiment routing, batching and any later decision model remain research choices. Preserve gateway and direct connection options, configuration revision and actual provider, model and prompt revisions used. No hard-coded provider, destination, alias list, confidence cutoff or assumed fallback. Do not silently send private material to another provider.

Record failures per check. A global disagreement count must never substitute for comparing specific answers to owner-reviewed labels. Track role errors separately from exact quote errors. Reject claims of quality based on agreement rates alone.

## 6. Entity resolution

**Candidate generation.** Start with the literal mention and normalized lookup values. Use Unicode, case and whitespace normalization for retrieval while retaining punctuation, spelling and original offsets. Separate case variants from accent removal, transliteration and other transformations that may conflate distinct names. Look up reviewed aliases before using fuzzy matches.

**Evidence for a match.** Compare name variants, nicknames, honorifics, phonetic or transcription similarity, dated identifiers, contact records, relationships, contextual references, nearby participants, applicable periods and places. Distinguish pronouns from enduring aliases. A role such as a parent, party or former partner can change with time and context. A phone number can be shared, transferred or used by someone other than its holder.

**Decision.** If a known unique alias applies within the reviewed scope and period, use that reviewed mapping. When there are competing people, a conflicting identifier or no applicable decision, show alternatives and leave the mention unresolved. Preserve the difference between a retrieval match and an identity assertion. Unknown numbers remain identifiers. Registry unavailability cannot create new people.

**Reuse.** A confirmed alias should find eligible earlier mentions and apply to future matching material within its approved scope. Preserve raw alias assertion, source, account scope, effective dates, owner, decision revision and exceptions. Where an existing decision would change, present the impact for review. Keep negative decisions so an unchanged pair does not repeatedly resurface. Material new evidence can reopen the question with an explanation.

**Success case.** Searching for one reviewed person returns all resolved occurrences under their stable UUID, regardless of capitalization. Another person with the same name remains independently searchable. Ambiguous results appear separately. The reviewer can navigate from the person to all linked events and from any event to its participants and exact mentions.

## 7. Event resolution and development of accounts

### 7.1 Finding possibly identical events

Compare candidates using multiple independent signals. Preserve supporting evidence, contrary evidence, unknowns and dependencies separately. A candidate list must expose why each item was retrieved.

| Signal | Compare | Guard against |
|---|---|---|
| Participants and roles | Stable identities, unresolved mentions, actor, recipient and witness | Reversed roles or a guessed alias treated as confirmed |
| Time | Compatible ranges, relative order, recurrence, duration and precision | Using the conversation date as the event date or treating absent dates as disagreement |
| Place | Resolved locations, facilities, addresses and contextual references | Different incidents at a familiar place |
| Action and circumstances | Action, object, distinctive details, quantity, amount and outcome | Confusing intention with completion, or allegation with a finding |
| Sequence | Events immediately before or after, shared episode or dependencies | Assuming a temporal sequence proves causation |
| Source lineage | Same document, message, recording, prior account or shared retelling | Counting copied material as independent corroboration |
| Semantic similarity | Different language describing similar experiences | Merging repeated conduct or recurring payments solely on wording |

Prefer an explainable shortlist over an unexplained numerical cutoff. Research the retrieval method, comparison rules and calibration. A conflicting detail may reflect competing accounts of one occurrence. Preserve the discrepancy. If the evidence cannot distinguish two events, defer the match. Do not infer that A and C are the same just because each resembles B.

### 7.2 Two distinct sets of relationships

Event identity and the development of someone's account answer different questions. Preserve both. These labels describe intended meanings and remain subject to the existing predicate registry.

| Event relationship | Meaning and review action |
|---|---|
| Same event | Confirm one stable occurrence with independent accounts. |
| Possible same event | Keep both pending comparison without combining them. |
| Part of | Connect a component to a broader episode or period. |
| Related event | Preserve separate occurrences with a supported connection. |
| Precedes or follows | Record supported sequence and the time basis. |
| Recurring event | Link distinct instances to a recurring activity without inventing instances. |
| Same pattern | Preserve distinct incidents and qualify any proposed pattern. |
| Competing accounts | Attach inconsistent descriptions to a possible common event with separate provenance. |
| Distinct events | Retain a reviewed separation and prevent unchanged reproposals. |
| Unresolved | Keep the alternatives open and state what would distinguish them. |

| Disclosure relationship | What changed between accounts |
|---|---|
| Repetition | Previously expressed information appears again. |
| Elaboration | Additional detail about an earlier account. |
| Clarification | Later wording resolves an earlier ambiguity. |
| Qualification | A condition, limit or exception changes the scope. |
| Correction | A speaker explicitly revises a prior statement. |
| Contradiction | Statements appear incompatible in a comparable scope. Preserve both. |
| Newly acquired knowledge | The person reports learning something subsequently. |
| Retrospective interpretation | The person describes how their understanding has changed. |

Assign at the smallest supported span or proposition. One disclosure can repeat one fact, qualify a second and introduce a third. Record direction and the exact earlier and later sources. Chronological order alone cannot establish correction or supersession. Silence about a previous detail does not retract it.

### 7.3 Iterative reconciliation without circular proof

A confirmed entity decision can identify event pairs worth reconsidering. An event match can surface unresolved participant references. Track the source and decision lineage of each signal. A suggested identity used to propose an event cannot return through that event as independent proof of the identity. Show shared dependencies and count the underlying basis once. Recompute only affected candidates after a material revision. Stop when the inputs and decisions are unchanged.

## 8. Workbench review, merge and reversal

Provide access from original passage, review queue, person, event, graph and timeline. A reviewer should be able to complete this sequence without searching for an internal ID.

1. **Find fragmentation.** Show suggested alias groups, possible event duplicates, unresolved references, rejected matches with new information, classification conflicts and observations missing sentiment. Filter by source, person, time, relationship and review status.
2. **Compare.** Present exact source words side by side with surrounding turns, speaker and reported roles, sentiment, stated time and occurrence time, source revision, shared details, conflicts, unknowns and dependencies. Highlight what appeared for the first time in the available material.
3. **Choose.** Offer link alias, select identity, keep distinct, merge selected, relate without merging, assign parent or recurring series, split, defer, and revisit. Keep owner choices for individual candidate dispositions separate from identity and event decisions.
4. **Preview impact.** Show which identities, mentions, accounts, edges, reports and pending reviews would change, plus counts before and after. Surface conflicting reviewed decisions and any new alias scope. Allow selecting only the supported subset.
5. **Apply.** Authenticate the reviewer, check source and target revisions, record the reason and evidence, and apply the decision once. Stale comparisons must refresh. On partial failure recover without publishing a mixed graph.
6. **Inspect and undo.** Old IDs remain resolvable. Show redirects, membership history, prior labels, relationships, conflicting values and reviewer history. Splitting can assign selected memberships to different identities. Undo restores the prior decision's effect through a new audited revision. Later independent work must survive or enter explicit impact review.

**Design candidates to research** — Versioned group membership with stable references, canonical records with reversible redirects, or a hybrid using existing graph contracts. Prefer preserving link provenance and a queryable audit trail. No destructive row collapse or forced winner for contested facts. A graph may display one connection with an expandable list of supporting observations. Its source list must remain complete.

## 9. Expected questions and release evidence

The system should answer each question with a path to the original passages and indicate whether the answer is proposed, reviewed, disputed or unknown.

- Which details appeared in the earliest available disclosure, and what was added later?
- Which questions prompted new details? Where did an account qualify or explicitly correct an earlier one?
- Which accounts predate a person's discovery of a fact? What was knowable then and what was interpreted later?
- Which references resolve to this identity, which remain uncertain and why?
- Which apparent duplicates are separate recurring events, and which refer to one occurrence?
- What leads did one recollection supply that the others lacked? How many genuinely independent sources support the proposition?
- Why were two records combined, what changed downstream, and how can the decision be reversed?

Use the [phase exit checks](PHASES.md) and [research evaluation brief](RESEARCH.md) to define acceptance. Report source fidelity, semantic accuracy, resolution quality, publication, reversal and owner acceptance separately. Keep current proof and unfinished work in the delivery plan.
