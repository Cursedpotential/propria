---
title: "External model output: Intermediate_Layer_Proposal"
source: "Codex_Graph_Handoff.zip inputs/Intermediate_Layer_Proposal.txt (zip sha256 fb6183261d7b65eb4d8b45043b97d65923f34028575fd731ec1a88d2dafeae9c)"
source_sha256: 5ac848a93ed42c3e1bf18f95acdbfa16920e0ab77c0a1198c15612d1b9e61b10
service: unknown external chat model (Matt pasted it; service not named in the file)
saved_by: Claude Code · Opus 5.5 · 2026-11-15
note: verbatim copy, design input only, not owner rulings
tags: [propria, intermediate-intelligence, external-transcript, design-input]
---

What you're describing is the intermediate intelligence layer between parsing evidence and producing the eight consolidated litigation artifacts.

Your system already processes conversations and documents. The missing piece is what happens when the AI encounters something potentially important: a recollection, statement, event, observation, allegation, contradiction, theory, or investigative lead.

My recommendation: create small, typed, persistent knowledge objects from each conversation, then progressively reconcile, enrich, and assemble those objects into larger analytical artifacts.

Not everything becomes a document. Not everything becomes an event. And not everything the AI extracts should immediately become part of the accepted case history.

# 1. The processing model

Existing parsed conversation

Messages · timestamps · speakers · attachments · source references

Conversation Analysis Packet

Assertions

Events

Recollections

Observations

Thoughts

Questions

People

Evidence leads

Relationships

Structured extraction, not yet accepted as established facts

Canonical Case Knowledge

Reconciled objects · source links · competing accounts · review decisions · relationships

Eight Living Litigation Artifacts

Evidence · chronology · people · parenting · issues · discovery · strategy · hearing

The Conversation Analysis Packet is the intermediate artifact I'd introduce first.

It represents everything analytically extracted from one conversation or bounded segment of a long conversation. It provides a reviewable processing result before the extracted items are reconciled with the rest of the case.

The individual objects are then stored persistently and can participate in analyses across all eight years.

## 2. What becomes an individual stored object?

You need a small vocabulary of object types, not 110 different document schemas.

| Object          | When to create it                                               | What makes it distinct                                     |
| --------------- | --------------------------------------------------------------- | ---------------------------------------------------------- |
| Assertion       | Someone says something that could be true or false              | Records what was claimed, not whether it happened          |
| Event           | A real-world occurrence is described or documented              | Represents the occurrence being reconstructed              |
| Observation     | Someone describes something they personally perceived           | Retains the observer and limits of observation             |
| Recollection    | Someone remembers a past occurrence                             | Separates the date of remembering from the date remembered |
| Thought         | Someone expresses an interpretation, concern, idea, or strategy | Not treated as an evidentiary fact                         |
| Hypothesis      | A testable explanation is proposed                              | Tracks evidence for and against it                         |
| Question        | Something important remains unknown                             | Becomes a target for further investigation                 |
| Evidence lead   | A possible source of additional information is identified       | Records what to obtain and why                             |
| Relationship    | Two objects have a meaningful connection                        | Links statements, events, people, sources, and issues      |
| Review decision | A person or process evaluates an extracted item                 | Records acceptance, rejection, correction, or uncertainty  |

These objects are supported by existing source records, source spans, people, court orders, and legal issues.

### The critical distinction

Imagine a conversation contains:

> "I remember waiting at the exchange location for almost an hour."

That should not automatically create a verified event saying the parent waited an hour.

Instead, it creates a recollection object:

- The person remembers waiting.
- The recollection was recorded on a particular date.
- It concerns a possible event on another date.
- The claimed duration is approximate.
- The original recollection has a source reference.
- Supporting evidence has not yet been established.

The system can then propose an event candidate and look for GPS history, messages, receipts, photographs, or other records that might corroborate or challenge the memory.

The recollection remains intact even if later evidence changes the event reconstruction.

That separation is essential.

# 3. A common object envelope

I would give every extracted object the same outer structure, with type-specific content inside it.

```

{
  "id": "rec_01HXYZ",
  "type": "recollection",

  "content": {
    "text": "I remember waiting nearly an hour.",
    "recalled_event_date": "2023-06-17",
    "estimated_duration_minutes": 60
  },

  "provenance": {
    "source_id": "interview_004",
    "span_id": "span_118",
    "recorded_at": "2026-11-13T14:30:00-05:00",
    "speaker_id": "person_A"
  },

  "epistemic": {
    "knowledge_type": "personal_recollection",
    "extraction_status": "source_checked",
    "factual_status": "unverified",
    "uncertainties": [
      "Duration is approximate",
      "Exact arrival time unknown"
    ]
  },

  "links": {
    "event_ids": ["evt_204"],
    "issue_ids": ["parenting_time"],
    "supporting_source_ids": [],
    "contrary_source_ids": []
  },

  "workflow": {
    "review_status": "needs_corroboration",
    "sensitivity": "case_sensitive",
    "processing_version": "extractor_v3"
  }
}

```

The important sections are:

Content — what the object represents.

Provenance — exactly where it came from.

Epistemic status — how the information is known, whether the extraction was checked, and whether the underlying proposition is established, disputed, or unresolved.

Links — how it connects to the rest of the case.

Workflow — what still needs to happen.

The common envelope makes every type available to the same search, linking, review, and artifact-generation machinery.

You don't need to generate a separate Markdown file for every object. Store the structured record as the authoritative version, with readable views generated when needed.

# 4. What happens when a conversation is processed?

Here's a complete hypothetical example.

### Original conversation

Parent B · June 17, 9:42 AM

She's sick today. I don't think the exchange should happen.

Parent A · June 17, 9:50 AM

Can we arrange make-up time if today doesn't work?

Parent B · June 17, 10:03 AM

We'll figure something out later.

The extraction process should create several separate objects.

Assertion

A-001: Parent B stated that the child was sick.

Source: message 1 · Factual status: unverified

Assertion

A-002: Parent B expressed opposition to the scheduled exchange occurring that day.

Source: message 1 · Exact wording and qualification retained

Observation

O-001: The message record shows Parent A asking about make-up parenting time.

Source: message 2 · Documented communication, not proof of the final exchange outcome

Event

E-001: Candidate parenting-time exchange on June 17.

Links A-001, A-002, O-001 · Actual outcome unresolved

Question

Q-001: Did the scheduled exchange ultimately occur?

Investigation needed · Possible sources: later messages, calendar, exchange records

Evidence lead

L-001: Locate subsequent communications establishing whether make-up time was agreed upon or exercised.

Links E-001 and Q-001

That is six knowledge objects from three messages.

But the system shouldn't produce six separate reports. It stores six linked objects and one conversation-level extraction result.

Later, suppose a court filing states that Parent A voluntarily declined the visit.

The system creates a new assertion from that filing and links it to E-001. It then creates a candidate contradiction between the filing's characterization and the contemporaneous conversation.

The original records remain unchanged.

# 5. The intermediate artifacts you actually need

I would condense the entire intermediate processing workflow into six reusable artifact types.

These are different from the eight final living artifacts.

| Intermediate artifact              | Purpose                                                                               | Storage and lifecycle                         |
| ---------------------------------- | ------------------------------------------------------------------------------------- | --------------------------------------------- |
| 1. Conversation Analysis Packet    | Captures everything extracted from a conversation segment                             | Versioned extraction output                   |
| 2. Event Reconciliation Record     | Resolves whether new information belongs to an existing event or creates a new one    | Persistent, updated as evidence arrives       |
| 3. Evidence Assessment Card        | Evaluates support, contradiction, reliability, and uncertainty for a proposition      | Recomputed when linked evidence changes       |
| 4. Issue Analysis Card             | Connects relevant evidence and events to a specific custody or litigation issue       | Persistent, incrementally enriched            |
| 5. Investigation Lead / Gap Ticket | Tracks an unanswered question, potential source, or required investigative action     | Open until resolved, abandoned, or superseded |
| 6. Change Impact Record            | Identifies what previously generated analyses must be reconsidered after new evidence | Created on meaningful changes                 |

The six intermediate types are what feed the eight consolidated artifacts.

## Conversation Analysis Packet

This is the most important one to implement first.

For every processed conversation, produce a packet containing:

```

{
  "packet_id": "cap_2023_0617_001",
  "source_ids": [
    "msg_1001",
    "msg_1002",
    "msg_1003"
  ],
  "conversation_period": {
    "start": "2023-06-17T09:42:00-04:00",
    "end": "2023-06-17T10:03:00-04:00"
  },

  "summary": "Discussion of a scheduled exchange",

  "extracted": {
    "assertion_ids": ["A-001", "A-002"],
    "observation_ids": ["O-001"],
    "recollection_ids": [],
    "event_candidate_ids": ["E-001"],
    "thought_ids": [],
    "question_ids": ["Q-001"],
    "evidence_lead_ids": ["L-001"]
  },

  "relationships": [
    {
      "from": "A-001",
      "to": "E-001",
      "type": "describes"
    },
    {
      "from": "Q-001",
      "to": "E-001",
      "type": "seeks_resolution_of"
    }
  ],

  "analysis": {
    "potential_issues": ["parenting_time"],
    "open_questions": ["Q-001"],
    "requires_review": true
  },

  "processing": {
    "extractor_version": "v3",
    "status": "candidate",
    "source_anchors_validated": true
  }
}

```

The packet is a processing snapshot. The canonical objects it references are stored independently.

This distinction matters when you reprocess the same conversation with a better model. You can compare extraction versions without creating duplicate events or losing prior human review decisions.

## Event Reconciliation Record

When the system encounters a possible event, it must answer:

Is this a new event, another description of an existing event, or a related but distinct occurrence?

The reconciliation record should contain:

| Field               | Function                                               |
| ------------------- | ------------------------------------------------------ |
| Candidate event     | Newly extracted occurrence                             |
| Existing candidates | Possible matching events                               |
| Match evidence      | Date, participants, location, topic, source references |
| Conflict evidence   | Details suggesting different events                    |
| Resolution          | New, merge, related, defer                             |
| Rationale           | Why the resolution was selected                        |
| Review status       | Automatic proposal or human-approved decision          |

Do not allow semantic similarity alone to merge events. Two parenting-time exchanges may involve the same people, location, and recurring language while being separate incidents.

## Evidence Assessment Card

For any important assertion, generate a structured evaluation:

Proposition: Parent A voluntarily declined the June 17 visit.

Supporting material: Later court filing.

Potentially contrary material: Contemporaneous request for make-up time.

Source independence: Filing may rely on one parent's account.

Missing context: Complete communications and actual exchange outcome.

Alternative explanation: The parties may have agreed to reschedule.

Assessment: Disputed; insufficient information to determine whether the characterization is accurate.

Next action: Resolve Q-001 and retrieve related records.

This card can later feed the allegation matrix, contradiction analysis, discovery plan, and adversarial case assessment.

It should never equate a high model-confidence score with a high probability that the underlying proposition is true.

# 6. How to handle thoughts, theories, and personal recollections

This is where I'd be especially careful.

You may have years of notes containing ideas, frustrations, interpretations, suspicions, memories, and potential strategies.

They should be searchable and analyzable without being mixed into the factual record.

A thought can be valuable even if it is completely unproven.

### Classify thoughts by function

| Type               | Example                                                      | What the system does                               |
| ------------------ | ------------------------------------------------------------ | -------------------------------------------------- |
| Recollection       | “I remember this happening in 2020.”                         | Link to candidate event and seek corroboration     |
| Interpretation     | “I think that message meant the visit was canceled.”         | Preserve interpretation and test alternatives      |
| Hypothesis         | “Maybe the filing relied on an incomplete conversation.”     | Generate testable predictions and searches         |
| Concern            | “This statement seems inconsistent with an earlier message.” | Create a comparison task                           |
| Investigative idea | “Check whether the school has attendance records.”           | Create evidence lead                               |
| Strategy           | “This might support a request for make-up parenting time.”   | Store separately as restricted legal analysis      |
| Open question      | “Why did the account change?”                                | Link to competing assertions and investigation     |
| Reflection         | “I was upset and may not remember the exact wording.”        | Preserve as context relevant to memory reliability |

A single paragraph may produce several of these objects.

### Example thought object

```

{
  "id": "thought_0082",
  "type": "hypothesis",

  "content": {
    "hypothesis": "The later filing may have omitted
      relevant context from the exchange discussion.",
    "reasoning": "The original messages discuss
      postponement and possible make-up time."
  },

  "basis": {
    "assertion_ids": ["A-001", "A-002"],
    "event_ids": ["E-001"]
  },

  "testing": {
    "supporting_evidence_ids": [],
    "contrary_evidence_ids": [],
    "needed_evidence": [
      "Complete exchange communications",
      "Any subsequent agreement"
    ],
    "status": "untested"
  },

  "security": {
    "classification": "restricted_analysis",
    "privilege_status": "not_determined"
  }
}

```

A private strategy note should be stored in a restricted analytical area, not automatically fed into an evidence summary or production export. Merely labeling something privileged does not create legal privilege.

### Recollections need additional fields

For memories, I would specifically preserve `recorded_at`, `recalled_event_time`, `original_words`, `memory_basis`, `certainty_as_expressed`, `prompt_or_question`, and `subsequent_information_exposure`.

That last field matters: a recollection recorded after reading filings or discussing the event with others may reflect information learned later. The system should preserve that history rather than silently treating the recollection as a contemporaneous account.

# 7. The actual processing sequence

This is how I would connect the new layer to your existing parser.

1. Parse a bounded conversation segment.

   Preserve message IDs, participants, timestamps, attachments, and enough surrounding context to avoid extracting misleading fragments. Long conversations can be processed in overlapping windows with a final cross-window reconciliation.
2. Run typed extraction.

   Ask the AI to identify assertions, recollections, observations, thoughts, event candidates, questions, and evidence leads. Require source anchors for every source-derived object.
3. Validate the extraction.

   Check schema validity, exact source references, speaker attribution, quotation accuracy, and dates. Store invalid or ambiguous outputs in a review queue.
4. Persist the Conversation Analysis Packet.

   Save the extraction run, its source coverage, model and prompt version, and the candidate objects. This is an immutable or versioned processing result.
5. Reconcile with existing case knowledge.

   Match actors, propose event identity, link existing allegations, identify potential contradictions, and detect whether an item already exists.
6. Promote or review candidates.

   Accurate source extraction can be accepted as an extracted statement without accepting its factual truth. High-impact event merges, contradictions, and factual conclusions receive human review.
7. Create derived analysis.

   Generate or update evidence assessments, issue cards, investigation gaps, and contradiction candidates.
8. Propagate changes to the eight living artifacts.

   Update the chronology, evidence ledger, people map, parenting-time ledger, issue matrix, discovery plan, strategy analysis, or hearing candidate package as appropriate.

A conceptual implementation:

```
def process_conversation(conversation):    # Existing parsing has already happened.    packet = extract_typed_objects(conversation)    validate_schema(packet)    validate_source_anchors(packet, conversation)    run_id = save_extraction_run(packet)    candidates = persist_candidates(        packet,        extraction_run_id=run_id    )    affected = set()    for candidate in candidates:        match = reconcile_with_case(candidate)        result = stage_or_accept(            candidate,            match,            review_policy=REVIEW_POLICY        )        affected.update(result.affected_ids)    assessments = refresh_evidence_assessments(
```

These are conceptual function boundaries, not assumptions about your existing codebase.

Two implementation details are critical: processing must be idempotent, so rerunning the same source does not duplicate objects; and human review decisions must survive re-extraction rather than being overwritten by a new model response.

# 8. How the eight artifacts consume the intermediate objects

The eight consolidated artifacts should be materialized views of the case knowledge, not independent stores of duplicated facts.

| Living artifact                   | Consumes                                                                                 |
| --------------------------------- | ---------------------------------------------------------------------------------------- |
| 1. Evidence & Assertion Ledger    | Assertions, observations, recollections, source references, evidence assessments         |
| 2. Chronology & Event Dossiers    | Reconciled events, time ranges, event assertions, sequence relationships                 |
| 3. People & Witness Map           | Actors, relationships, knowledge sources, statements, custodian leads                    |
| 4. Parenting & Orders Ledger      | Events, orders, obligations, parenting-time outcomes, communication episodes             |
| 5. Issues & Proof Matrix          | Assertions, issue links, corroboration, contradictions, legal elements, adverse evidence |
| 6. Investigation & Discovery Plan | Questions, evidence gaps, leads, custodians, discovery objectives                        |
| 7. Case Strategy Assessment       | Restricted hypotheses, competing theories, adverse facts, legal analysis                 |
| 8. Litigation Package             | Reviewed material facts, admissibility assessments, witnesses, exhibit candidates        |

A new recollection might initially affect only the evidence ledger and an event candidate.

If corroborating records arrive, it might affect the chronology and parenting-time ledger.

If the event becomes legally material, it might affect the issue matrix, discovery plan, and litigation package.

Not every extracted object should update every artifact. Updates should follow actual dependencies.

## 9. One additional mechanism: change-impact propagation

Suppose the system initially believes an exchange did not occur.

Later, you import a message establishing that the exchange happened two hours late.

The new evidence should trigger a change-impact record:

Change Impact: CI-027

New source: MSG-2098

Affected event: E-001

Previous assessment: Exchange outcome unresolved; possible missed visit.

New information: A message indicates that an exchange occurred later that day.

Required re-evaluation:

Event reconstruction

Parenting-time ledger

Issue and allegation matrix

Contradiction assessment

Discovery gaps

Any hearing materials referencing the event

Status: updates pending source and context verification.

This is how you avoid stale conclusions remaining embedded in reports after the underlying evidence changes.

It also gives you a defensible audit history showing why a finding changed.

# 10. The distinction between storing, analyzing, and publishing

This is the final architectural rule I'd establish.

Store

Atomic objects, sources, links, uncertainty, and review history

Analyze

Reconciliation, contradiction, corroboration, issue mapping, and hypotheses

Publish

The eight living artifacts and purpose-specific reports

The system should not have to regenerate an entire eight-year analysis every time you ask a question.

It should be able to retrieve the relevant atomic objects, traverse their relationships, evaluate the supporting and contrary evidence, and assemble the appropriate analytical view.

## The implementation decision I'd make

Add one typed extraction contract, one Conversation Analysis Packet, six intermediate artifact types, and dependency-based updates to your existing eight living artifacts.

That's enough structure to preserve individual thoughts, recollections, events, observations, and investigative leads without turning everything into a separate document.

And it retains the analytical depth of the original 110-artifact catalog.

The next thing I need to know is what your existing stack uses for processing, persistent records, and relationships—for example, Python, PostgreSQL, Neo4j, a document store, an agent framework, or something custom. With that, I can translate this into the exact object definitions, extraction contracts, persistence operations, and processing jobs that fit what you've already built, rather than designing another system around it.