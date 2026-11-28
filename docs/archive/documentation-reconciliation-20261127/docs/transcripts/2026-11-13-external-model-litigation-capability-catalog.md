---
title: "External model output: Capability_Proposal"
source: "Codex_Graph_Handoff.zip inputs/Capability_Proposal.txt (zip sha256 fb6183261d7b65eb4d8b45043b97d65923f34028575fd731ec1a88d2dafeae9c)"
source_sha256: 5df2be8a40ae4ff404c751774755a0229f802187533e4b887c04e720fc081152
service: unknown external chat model (Matt pasted it; service not named in the file)
saved_by: Claude Code · Opus 5.5 · 2026-11-15
note: verbatim copy, design input only, not owner rulings
tags: [propria, intermediate-intelligence, external-transcript, design-input]
---

You're right. I've been repeatedly sending instructions to Deep Research instead of delivering the actual work.

Here is the artifact catalog you asked for. I'm treating your existing parsing, processing, storage, and retrieval system as operational. The missing layer is the collection of individual analytical artifacts, intermediate work products, investigative reports, and litigation documents it should generate.

# Litigation Artifact Specification

110 artifacts · 11 processing stages · dependency workflows · example outputs

This is an implementation-oriented catalog, not a list of software products. It combines conventional litigation work products with proposed AI-generated intermediate artifacts. The latter are design recommendations, not universally standardized legal documents.

## How to read the catalog

Priority: `P0` = foundational or essential; `P1` = high-value analytical product; `P2` = specialized or conditional.

Artifact class: `I` = intermediate processing output; `R` = investigative report; `W` = internal analytical or strategic work product; `D` = discovery preparation; `H` = hearing or court-facing candidate; `Q` = quality assurance.

Every artifact should retain references to its underlying sources, its generation and review history, and whether its contents are observed, reported, inferred, disputed, or verified. Internal strategy materials should be segregated from evidence and court-facing materials.

## Stage 1 — Source-level artifacts

Generated when documents, messages, recordings, or other records enter the analytical workflow. Updated upon ingestion or reprocessing.

| #   | Artifact                                     | Trigger and resulting work product                                                                                                                                                |
| --- | -------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 001 | Source Evidence Abstract `P0 · I`            | Each parsed document → concise description, author, date, participants, substantive content, potential significance, and precise source anchors. Feeds classification and review. |
| 002 | Source Provenance Report `P0 · Q`            | Source acquisition → origin, custodian, native format, hashes, collection method, metadata, transformations, and authenticity concerns.                                           |
| 003 | Document Structure Map `P0 · I`              | Document parsing → headings, sections, pages, paragraphs, tables, signatures, attachments, and citation locations.                                                                |
| 004 | Communication Thread Reconstruction `P0 · I` | Parsed messages or emails → reconstructed conversations, participants, chronological sequence, missing segments, and attachment relationships.                                    |
| 005 | Document Version Comparison `P1 · R`         | Multiple versions → additions, deletions, altered statements, changed dates, and significance candidates.                                                                         |
| 006 | Source Relevance Assessment `P0 · I`         | Newly parsed source → potentially related issues, relevance rationale, uncertainty, and review priority. Never automatically discards uncertain evidence.                         |
| 007 | Source Reliability Assessment `P1 · R`       | Source review → contemporaneity, firsthand basis, completeness, internal consistency, and potential limitations.                                                                  |
| 008 | Attachment Relationship Report `P1 · I`      | Message/document attachments → parent-child links, references, missing files, and mismatched attachment versions.                                                                 |
| 009 | Source Completeness and Gap Report `P1 · Q`  | Collection audit → missing date ranges, export gaps, broken threads, unavailable originals, and potential follow-up sources.                                                      |
| 010 | Source-Level Open Questions `P0 · I`         | Parsing ambiguity → questions that cannot be resolved from the source alone, with targeted next-review actions.                                                                   |

Processing handoff: These products feed assertion extraction, event reconstruction, source comparison, and investigative leads.

## Stage 2 — Statements, assertions, recollections, and observations

Generated from source passages, interviews, client notes, filings, testimony, and communications. Updated when a statement is extracted or new evidence changes its assessment.

| #   | Artifact                                     | Trigger and resulting work product                                                                                                      |
| --- | -------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| 011 | Atomic Assertion Record `P0 · I`             | Each material proposition → speaker, exact language, asserted date, event date, knowledge basis, source, and verification state.        |
| 012 | Assertion Context Brief `P0 · I`             | Extracted statement → surrounding conversation, qualifications, earlier references, and later clarifications.                           |
| 013 | Recollection Record `P0 · I`                 | Client/witness memory → remembered event, date of recollection, firsthand basis, certainty, later information, and corroboration needs. |
| 014 | Direct Observation Record `P0 · I`           | Personally observed occurrence → observer, sensory basis, time, place, and limitations of observation.                                  |
| 015 | Reported Information Record `P0 · I`         | Secondhand statement → original speaker if known, reporting chain, date, source, and unresolved hearsay concerns.                       |
| 016 | Inference and Interpretation Record `P0 · I` | Interpretive conclusion → underlying observations, reasoning, assumptions, alternatives, and evidence needed to test it.                |
| 017 | Admission and Concession Register `P1 · R`   | Statements acknowledging potentially material facts → exact quotations, context, qualification, and related issues.                     |
| 018 | Denial and Dispute Register `P1 · R`         | Express denials or contested assertions → disputed proposition, speaker, timing, supporting sources, and competing accounts.            |
| 019 | Assertion Corroboration Map `P0 · R`         | Multiple sources concerning one proposition → supporting, qualifying, and opposing evidence, with independence assessment.              |
| 020 | Assertion Verification Queue `P0 · Q`        | Unverified or consequential statements → verification task, evidence needed, priority, reviewer decision, and unresolved uncertainty.   |

Important: A statement made in a sworn filing is evidence that the statement was made under oath. That alone does not establish the truth of its contents.

## Stage 3 — Event reconstruction and timelines

Generated when statements or records describe occurrences. Updated whenever new sources change an event's participants, timing, outcome, or evidentiary status.

| #   | Artifact                                     | Trigger and resulting work product                                                                                                         |
| --- | -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| 021 | Event Candidate Record `P0 · I`              | Event-like statement → possible occurrence, time range, location, actors, source assertions, and uncertainty.                              |
| 022 | Event Identity Resolution Report `P0 · I`    | Multiple event candidates → same-event/related-event/different-event determination and rationale.                                          |
| 023 | Event Reconstruction Dossier `P0 · R`        | Material occurrence → narrative, source sequence, competing accounts, verified details, contradictions, and missing evidence.              |
| 024 | Master Chronology Entry `P0 · I`             | Reviewed event → standardized timeline entry with status, sources, actors, legal relevance, and confidence limitations.                    |
| 025 | Issue-Specific Chronology `P0 · R`           | Selected issue → filtered and contextualized sequence of all potentially material events.                                                  |
| 026 | Order-Aware Event Analysis `P0 · R`          | Event during a court-order period → governing provisions, documented conduct, exceptions, and possible compliance questions.               |
| 027 | Temporal Ambiguity Report `P1 · Q`           | Conflicting or approximate dates → competing timestamps, timezone issues, precision, and resolution tasks.                                 |
| 028 | Event Sequence and Causality Review `P1 · R` | Related occurrences → sequence, temporal associations, competing explanations, and unsupported causal inferences.                          |
| 029 | Event Evolution Report `P1 · R`              | Additional evidence or changing accounts → history of how the event reconstruction and descriptions changed.                               |
| 030 | Critical Period Reconstruction `P1 · R`      | Selected hearing, allegation, separation, order change, or incident → high-resolution timeline spanning relevant before-and-after context. |

An Event Reconstruction Dossier should be one of the central products of the entire system. It becomes the common source for chronology entries, allegation analyses, discovery planning, and potential exhibits.

## Stage 4 — People, relationships, witnesses, and knowledge

Generated from entity extraction and cross-source relationship analysis. Updated as identities, roles, or sources of knowledge are clarified.

| #   | Artifact                              | Trigger and resulting work product                                                                                        |
| --- | ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| 031 | Person Profile `P0 · I`               | Identified actor → role, aliases, involvement periods, relevant communications, events, and source references.            |
| 032 | Identity Resolution Report `P0 · Q`   | Ambiguous names, numbers, or accounts → candidate identities, matching evidence, conflicts, and review decision.          |
| 033 | Relationship History `P1 · R`         | Repeated interactions → documented relationship roles and changes over time, without inferred psychological diagnoses.    |
| 034 | Witness Knowledge Matrix `P0 · R`     | Identified witness → personally observed facts, reported information, relevant events, and evidentiary limitations.       |
| 035 | Witness Interview Plan `P1 · W`       | Potential witness → interview objectives, neutral questions, documents to review, and follow-up needs.                    |
| 036 | Witness Statement Comparison `P1 · R` | Multiple accounts → agreements, discrepancies, omissions, chronology, and possible explanations.                          |
| 037 | Information-Origin Map `P1 · R`       | Repeated allegations → who originally reported the information and who subsequently repeated it.                          |
| 038 | Custodian and Records Map `P0 · D`    | Missing information → likely record holder, systems, date ranges, record types, and authorized acquisition route.         |
| 039 | Knowledge-at-the-Time Report `P1 · R` | Disputed decision or communication → what each actor demonstrably knew at the relevant time.                              |
| 040 | Witness Preparation Dossier `P1 · W`  | Material witness → relevant chronology, statements, supporting and contrary records, questions, and evidentiary concerns. |

The distinction between what a person knew then and what they learned later is especially useful when analyzing changing explanations.

## Stage 5 — Communication and longitudinal pattern analysis

Generated from normalized communications across months or years. Updated incrementally, with periodic full-period review.

| #   | Artifact                                             | Trigger and resulting work product                                                                                                   |
| --- | ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| 041 | Communication Episode Dossier `P0 · R`               | Material conversation → complete sequence, participants, subject, context, outcome, and linked events.                               |
| 042 | Request–Response–Outcome Ledger `P0 · R`             | Requests about parenting, scheduling, records, or decisions → request, response, delay, outcome, and follow-up.                      |
| 043 | Parenting-Time Communication Analysis `P0 · R`       | Exchange-related messages → requests, proposed arrangements, cancellations, explanations, agreements, and outcomes.                  |
| 044 | Narrative Evolution Report `P1 · R`                  | Repeated accounts of one issue → wording and substance changes across messages, letters, filings, and testimony.                     |
| 045 | Communication Consistency Report `P1 · R`            | Related communications → internally consistent and inconsistent propositions, with context and limitations.                          |
| 046 | Longitudinal Theme Report `P1 · R`                   | Large communication corpus → recurring topics, changing frequencies, representative examples, and exceptions.                        |
| 047 | Communication Conduct Matrix `P1 · R`                | Relevant exchanges → documented conduct by each participant, assessed against defined, neutral criteria.                             |
| 048 | Agreement and Commitment Tracker `P1 · R`            | Express proposals or commitments → terms, acceptance status, deadlines, subsequent actions, and disagreements.                       |
| 049 | Conversation Gap and Missing Context Report `P1 · Q` | Incomplete threads → absent replies, missing attachments, unexplained breaks, and risks of selective interpretation.                 |
| 050 | Communication-to-Filing Comparison `P0 · R`          | Court allegation about prior communications → original messages, filing characterization, differences, and possible reconciliations. |

These reports should not attempt to diagnose personalities or infer intent from communication style alone. They should describe observable conduct and test competing explanations.

## Stage 6 — Custody, parenting time, and court-order analysis

Generated by linking reconstructed events to court orders, parenting arrangements, and the applicable legal issues.

| #   | Artifact                                            | Trigger and resulting work product                                                                                                                     |
| --- | --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 051 | Court Order Abstract `P0 · I`                       | Each order → operative provisions, dates, obligations, exceptions, parties, and superseded terms.                                                      |
| 052 | Court Order Evolution Report `P0 · R`               | Multiple orders → chronological comparison of changed rights, obligations, restrictions, and parenting arrangements.                                   |
| 053 | Order Obligation Matrix `P0 · R`                    | Operative orders → obligation, responsible party, effective period, conditions, required conduct, and supporting provision.                            |
| 054 | Order Compliance and Deviation Report `P0 · R`      | Events linked to obligations → documented compliance, possible deviations, explanations, exceptions, and unresolved questions.                         |
| 055 | Parenting-Time Opportunity Ledger `P0 · R`          | Orders, calendars, communications → scheduled, offered, exercised, canceled, disputed, and made-up parenting time.                                     |
| 056 | Parenting-Time Interference Assessment `P0 · R`     | Disputed parenting-time incidents → documented conduct, asserted reasons, possible legitimate explanations, pattern evidence, and gaps.                |
| 057 | Custody Best-Interest Factor Matrix `P0 · W`        | Verified evidence → evidence supporting, qualifying, or opposing each applicable statutory factor, including missing proof.                            |
| 058 | Child-Centered Impact Assessment `P1 · R`           | Child-related records → documented consequences, professional observations, changes over time, and limits on causal interpretation.                    |
| 059 | Parenting History Reconstruction `P0 · R`           | Eight-year record → caregiving, contact, schooling, medical involvement, routines, transitions, and documented changes.                                |
| 060 | Custody and Parenting-Time Relief Analysis `P1 · W` | Existing orders, procedural posture, legal issues, evidence → possible requested relief, necessary showings, evidentiary support, and vulnerabilities. |

For Michigan, the factor analysis would incorporate MCL 722.23, while custody modification, parenting-time modification, and enforcement would have separate legal analyses.

## Stage 7 — Contradictions, investigative hypotheses, and adversarial analysis

Generated through cross-source comparisons and focused investigations. Candidate findings must be reviewed before being characterized as material contradictions.

| #   | Artifact                                              | Trigger and resulting work product                                                                                                                            |
| --- | ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 061 | Contradiction Candidate Record `P0 · I`               | Potentially incompatible assertions → exact passages, propositions, dates, and conflict type.                                                                 |
| 062 | Verified Contradiction Report `P0 · R`                | Reviewed candidate → precise inconsistency, contextual analysis, possible reconciliations, and significance.                                                  |
| 063 | Allegation Evolution Report `P0 · R`                  | Repeated allegation → original account, subsequent versions, additions, omissions, and documentary support.                                                   |
| 064 | Allegation–Response–Evidence Matrix `P0 · R`          | Material allegation → opposing accounts, support, contrary evidence, unresolved questions, and legal relevance.                                               |
| 065 | Investigative Hypothesis Register `P1 · W`            | Emerging explanation → hypothesis, predictions, supporting and opposing evidence, tests, and status.                                                          |
| 066 | Alternative Explanation Analysis `P0 · W`             | Proposed conclusion → reasonable competing explanations, evidence discriminating between them, and uncertainty.                                               |
| 067 | Adverse Evidence Report `P0 · W`                      | Material evidence unfavorable to your position → what it establishes, limitations, possible responses, and remaining risks.                                   |
| 068 | Evidence Independence and Reliability Report `P1 · R` | Multiple corroborating sources → original information sources, dependence, reliability limitations, and corroboration strength.                               |
| 069 | Investigation Gap and Priority Report `P0 · R`        | Unresolved important propositions → missing information, possible custodians, methods of resolution, and significance.                                        |
| 070 | Adversarial Case Reconstruction `P1 · W`              | Existing evidence and pleadings → strongest reasonable opposing account, supporting proof, vulnerabilities in your position, and questions requiring answers. |

One of the most valuable outputs here is #070. It forces the system to stop simply reinforcing the account it was given.

## Stage 8 — Discovery preparation and management

Generated from unresolved factual questions, legal issues, source maps, and procedural requirements.

| #   | Artifact                                           | Trigger and resulting work product                                                                                                        |
| --- | -------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| 071 | Discovery Objectives Memorandum `P0 · D`           | Material disputed issues → what discovery must establish, disprove, authenticate, or clarify.                                             |
| 072 | Facts-to-Prove and Discovery Matrix `P0 · D`       | Legal issue and disputed propositions → existing proof, missing proof, discovery targets, and priority.                                   |
| 073 | Discovery Source and Custodian Plan `P0 · D`       | Evidence gaps → likely holders, records, relevant dates, scope, access method, and preservation concerns.                                 |
| 074 | Request for Production Drafting Worksheet `P0 · D` | Needed records → specific request language, relevance, proportionality, format, and anticipated objections.                               |
| 075 | Interrogatory Drafting Worksheet `P1 · D`          | Missing factual explanations → questions, purpose, legal limits, and expected follow-up.                                                  |
| 076 | Request for Admission Worksheet `P1 · D`           | Narrow disputed facts or authenticity issues → proposed admissions, foundation, and procedural review.                                    |
| 077 | Subpoena and Third-Party Records Plan `P1 · D`     | Records held by nonparties → custodian, scope, authority, notice, privacy, and protective requirements.                                   |
| 078 | Discovery Response Deficiency Report `P0 · D`      | Responses received → unanswered portions, objections, incomplete production, inconsistencies, and follow-up actions.                      |
| 079 | Discovery Meet-and-Confer Dossier `P1 · D`         | Disputed responses → request history, objections, deficiencies, correspondence, proposed resolution, and motion considerations.           |
| 080 | Deposition Examination and Exhibit Plan `P1 · D`   | Witness knowledge and disputed propositions → examination objectives, question sequences, source-backed exhibits, and follow-up branches. |

A key intermediate artifact is #072. It should be generated before discovery requests are drafted.

Otherwise, AI tends to produce generic discovery requests rather than requests designed to resolve specific weaknesses in the evidence.

## Stage 9 — Legal analysis and case strategy

Generated when the legal issues, factual record, and requested relief are sufficiently defined. These are internal analytical drafts requiring legal review.

| #   | Artifact                                                        | Trigger and resulting work product                                                                                                 |
| --- | --------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| 081 | Legal Issue Identification Report `P0 · W`                      | Reconstructed facts and procedural history → potentially applicable legal issues and governing authorities requiring verification. |
| 082 | Claims, Defenses, and Elements Matrix `P0 · W`                  | Legal issues → required showings, supporting evidence, opposing evidence, and unresolved elements.                                 |
| 083 | Case Theory Memorandum `P0 · W`                                 | Legal framework and verified evidence → coherent theory, essential propositions, supporting proof, and weaknesses.                 |
| 084 | Competing Case Theory Memorandum `P0 · W`                       | Opposing allegations and evidence → strongest plausible competing theory and how it could be presented.                            |
| 085 | Strengths, Weaknesses, Opportunities, and Risks Report `P1 · W` | Case analysis → advantages, vulnerabilities, evidentiary gaps, procedural risks, and mitigation options.                           |
| 086 | Proof Sufficiency Assessment `P0 · W`                           | Each necessary legal showing → available proof, missing foundation, evidentiary limitations, and readiness.                        |
| 087 | Evidence Admissibility and Foundation Audit `P0 · W`            | Proposed evidence → authentication, hearsay, relevance, completeness, and potential objections.                                    |
| 088 | Strategic Options and Decision Tree `P1 · W`                    | Procedural posture and objectives → available approaches, dependencies, risks, and potential outcomes.                             |
| 089 | Opposing Argument and Rebuttal Matrix `P1 · W`                  | Likely opposing positions → factual basis, legal theory, counterevidence, and unresolved weaknesses.                               |
| 090 | Case Readiness and Vulnerability Assessment `P0 · W`            | Consolidated evidence and procedural requirements → critical gaps, risks, deadlines, and readiness for the next legal step.        |

## Stage 10 — Hearing, trial, and presentation artifacts

Generated from reviewed factual and legal analyses. These are candidates for attorney review or court use, not automatically court-ready documents.

| #   | Artifact                                              | Trigger and resulting work product                                                                                               |
| --- | ----------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| 091 | Material Fact Register `P0 · H`                       | Reviewed evidence → prioritized factual propositions with exact support, contrary evidence, and legal relevance.                 |
| 092 | Verified Statement of Facts `P0 · H`                  | Selected material facts → chronological or issue-based narrative with verified citations and appropriate qualifications.         |
| 093 | Hearing Proof Matrix `P0 · H`                         | Required legal showing → proposition, evidence, witness, foundation, and unresolved deficiency.                                  |
| 094 | Exhibit Candidate Register `P0 · H`                   | Potential exhibits → source, purpose, relevance, authenticity, objections, and status.                                           |
| 095 | Exhibit Foundation Checklist `P0 · H`                 | Selected exhibit → required authentication, sponsoring witness, completeness, and evidentiary concerns.                          |
| 096 | Witness Examination Outline `P1 · H`                  | Witness dossier and proof matrix → testimony objectives, nonleading direct questions where appropriate, and supporting exhibits. |
| 097 | Cross-Examination Issue Outline `P1 · H`              | Prior statements and disputed evidence → precise propositions to test, sources, and anticipated explanations.                    |
| 098 | Hearing Chronology and Demonstrative Package `P1 · H` | Verified events → concise, comprehensible visual timeline and underlying evidence references.                                    |
| 099 | Hearing Preparation Notebook `P1 · H`                 | Final preparation → issues, witnesses, exhibits, authorities, objections, anticipated arguments, and procedural checklist.       |
| 100 | Post-Hearing Findings and Action Report `P1 · R`      | Hearing, ruling, or order → findings, operative terms, unresolved issues, compliance obligations, and next actions.              |

## Stage 11 — AI-specific intermediate and quality-control artifacts

Generated by the analytical system itself. These make the other 100 products auditable, reproducible, and safer to use.

| #   | Artifact                                    | Trigger and resulting work product                                                                                                      |
| --- | ------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| 101 | Extraction Quality Report `P0 · Q`          | AI extraction run → precision/recall sampling, omissions, malformed outputs, and failure categories.                                    |
| 102 | Source Citation Validation Report `P0 · Q`  | Generated factual claim → source existence, exact anchor, quotation accuracy, and contextual support.                                   |
| 103 | Unsupported Conclusion Queue `P0 · Q`       | Generated analysis → assertions lacking sufficient evidence, improper inferences, and review tasks.                                     |
| 104 | Cross-Model Disagreement Report `P2 · Q`    | Multiple extraction or analytical passes → conflicting results, source comparisons, and adjudication needs.                             |
| 105 | Artifact Lineage Report `P0 · Q`            | Any generated report → originating sources, intermediate records, transformations, and reviewer decisions.                              |
| 106 | Temporal Consistency Audit `P0 · Q`         | Reconstructed chronology → impossible dates, conflicting order periods, timezone problems, and unresolved sequencing.                   |
| 107 | Retrieval Coverage Audit `P1 · Q`           | Issue-focused investigation → search methods, source coverage, missed known examples, and remaining blind spots.                        |
| 108 | Human Review Decision Log `P0 · Q`          | Review activity → accepted, rejected, revised, and unresolved findings with reasons.                                                    |
| 109 | Incremental Change Impact Report `P1 · Q`   | New evidence or corrected extraction → affected assertions, events, reports, conclusions, and documents requiring regeneration.         |
| 110 | Artifact Release Validation Report `P0 · Q` | Proposed final output → source support, legal review requirements, privacy/privilege screening, unresolved issues, and approval status. |

# The intermediate workflows that connect the artifacts

The important part is not generating 110 disconnected reports. It is creating a dependency-driven production system in which one artifact produces the information necessary for another.

## Workflow A — From parsed evidence to reconstructed events

001

Source Evidence Abstract

011

Atomic Assertions

021

Event Candidates

022

Event Identity Resolution

023

Event Reconstruction Dossier

019

Corroboration Map

024

Master Chronology Entry

Decision gates: Did the extraction preserve the original meaning? Are two statements about the same event? Is the event's date reliable? Does contrary evidence change the reconstruction?

## Workflow B — From an allegation to a discovery request

018

Denial and Dispute Register

064

Allegation–Response–Evidence Matrix

066

Alternative Explanation Analysis

069

Investigation Gap Report

072

Facts-to-Prove and Discovery Matrix

073

Source and Custodian Plan

074–077

Targeted Discovery Drafts

Decision gates: Is the missing fact legally material? Is the information already available? Who controls it? Is the proposed request proportional, permissible, and appropriately limited?

## Workflow C — From historical reconstruction to hearing preparation

025 + 059

Issue Chronology + Parenting History

054 + 057

Order Compliance + Best-Interest Matrix

082

Legal Elements Matrix

086 + 087

Proof Sufficiency + Admissibility Audit

091

Material Fact Register

093

Hearing Proof Matrix

094–099

Exhibits, Witnesses, Hearing Notebook

Decision gates: Does the evidence support the proposition? Can it be authenticated? Is the legal showing correct? What could the opposing side establish that changes the analysis?

# Detailed artifact specifications

These are examples of the actual document structures I would implement, rather than just artifact names.

## Artifact 023 — Event Reconstruction Dossier

Event Reconstruction Dossier

Investigative

Trigger: an event candidate becomes material or acquires multiple source accounts.

Required sections

1. Event identification, type, dates, and uncertainty.
2. Neutral event description.
3. Participants and witnesses.
4. Applicable order or other legal context.
5. Original contemporaneous records.
6. Account of each participant.
7. Independently corroborated details.
8. Disputed propositions.
9. Contradictions and potential reconciliations.
10. Missing records and unresolved questions.
11. Legal relevance and possible evidentiary limitations.
12. Review decisions and source citations.

Human review: verify quotations, event identity, dates, completeness, and whether the neutral summary fairly represents all material accounts.

Downstream: chronology, contradiction report, discovery gap, allegation matrix, exhibit register.

Refresh: whenever a linked source or material assertion changes.

## Artifact 064 — Allegation–Response–Evidence Matrix

| Field                   | Example (hypothetical)                          |
| ----------------------- | ----------------------------------------------- |
| Allegation              | Parent A voluntarily declined parenting time    |
| Allegation source       | Filing F-024, paragraph 17                      |
| Event                   | Exchange scheduled June 17                      |
| Response                | Parent A disputes voluntary refusal             |
| Supporting evidence     | Filing and any identified communications        |
| Contrary evidence       | Message requesting make-up time                 |
| Unresolved              | Complete conversation and final arrangements    |
| Alternative explanation | Parties may have agreed to reschedule           |
| Legal issue             | Parenting-time history and relevant order terms |
| Discovery lead          | Complete relevant communications                |
| Status                  | Disputed; further review required               |

This matrix should support both allegation-first and evidence-first navigation.

Allegation-first asks: What supports or refutes this allegation?

Evidence-first asks: Which allegations or legal issues are affected by this newly discovered record?

That second direction is essential because important evidence may emerge before anyone recognizes its significance.

## Artifact 062 — Verified Contradiction Report

A contradiction report should contain more than two quotes placed side by side.

Contradiction Report CR-014

Hypothetical example

Proposition A

“The parties agreed to postpone the visit.”

Source: later email · exact passage required

Proposition B

“The other parent voluntarily declined parenting time.”

Source: subsequent filing · exact passage required

Potential inconsistency

A mutual postponement and a unilateral voluntary refusal may describe different decisions.

Possible reconciliation

A parent may initially have declined, after which both parties agreed to postpone. The statements could therefore both be accurate.

Discriminating evidence

Complete messages, timing of responses, any agreed make-up date, and contemporaneous calendars.

Finding

Potentially inconsistent characterizations; not yet a verified contradiction.

The final report should explicitly distinguish a contradiction in wording, a contradiction in material fact, and a difference that can reasonably be reconciled.

## Artifact 069 — Investigation Gap and Priority Report

This is the report that turns a massive historical record into an actionable investigation.

| Field               | Required content                                                   |
| ------------------- | ------------------------------------------------------------------ |
| Missing proposition | Exactly what is not known                                          |
| Why it matters      | Legal issue or disputed fact affected                              |
| Current evidence    | Existing sources and their limitations                             |
| Expected source     | Specific document, person, or record system                        |
| Likely custodian    | Who may possess the information                                    |
| Retrieval route     | Existing corpus, voluntary request, discovery, subpoena, interview |
| Potential outcome   | What different answers would establish                             |
| Urgency             | Deadline or evidence-preservation risk                             |
| Review decision     | Pursue, defer, resolved, unavailable, or not legally material      |

A particularly useful advanced feature is discriminating-evidence ranking.

Instead of prioritizing records simply because they appear relevant, prioritize those most likely to distinguish between two competing explanations.

For example, a complete contemporaneous conversation may resolve a material dispute more effectively than hundreds of later messages repeating the same accusation.

## Artifact 057 — Custody Best-Interest Factor Dossier

Create a separate detailed report for each applicable factor, plus a consolidated matrix.

Each dossier should contain:

- Statutory factor and current legal interpretation requiring verification.
- Material factual propositions.
- Supporting and contrary evidence.
- Independent sources and witness knowledge.
- Relevant changes over the eight-year period.
- Evidence of the child's actual circumstances and needs.
- Disputed issues and alternative explanations.
- Missing information.
- Evidentiary limitations.
- Proposed factual findings, clearly marked as drafts.

Do not assign arbitrary numerical scores to parents. The applicable legal standards are not reducible to an AI-generated popularity or behavior score.

## Artifact 070 — Adversarial Case Reconstruction

This should be a deliberately skeptical analysis.

Opposing Case Reconstruction

1\. Strongest competing narrative

Present the strongest plausible interpretation of the evidence that favors the opposing position.

2\. Supporting evidence

Identify the documents, statements, and events that could support that account.

3\. Weaknesses in your evidence

Identify missing context, unsupported inferences, inconsistent recollections, authenticity issues, and unfavorable documents.

4\. Questions a skeptical judge might ask

Generate specific questions tied to the legal issues and the actual evidentiary record.

5\. What would change the assessment?

Identify evidence that would strengthen or weaken each competing explanation.

6\. Remaining exposure

Document unresolved factual, procedural, and legal risks.

This is different from a generic SWOT report. It is a structured attempt to falsify the preferred case theory.

## Artifact 091 — Material Fact Register

The register should be built from verified propositions, not from persuasive summaries.

| Field                 | Meaning                                                  |
| --------------------- | -------------------------------------------------------- |
| Material fact ID      | Stable identifier                                        |
| Proposed finding      | One precise, supportable factual proposition             |
| Legal relevance       | Why the proposition matters                              |
| Supporting evidence   | Exact source passages and exhibits                       |
| Contrary evidence     | Material evidence challenging the proposition            |
| Foundation            | How the evidence may be authenticated                    |
| Status                | Established by record, disputed, inferred, or unresolved |
| Presentation priority | Relative importance to the required legal showing        |
| Reviewer decision     | Approved, revised, deferred, or rejected                 |

The register can contain hundreds of candidate facts while the hearing preparation process selects only those necessary to establish the relevant legal propositions.

# Complete example: one parsed message through the artifact pipeline

Suppose the system ingests this hypothetical message:

> June 17, 9:42 a.m.: “She's not feeling well today. I don't think the exchange should happen.”

And a response:

> June 17, 9:50 a.m.: “Can we arrange make-up time if today doesn't work?”

Later, a filing states that parenting time was voluntarily declined.

ARTIFACT GENERATION TRACE

| 001 | Source abstract: two messages concerning a scheduled exchange                                   |
| --- | ----------------------------------------------------------------------------------------------- |
| 011 | Assertions: illness concern, proposed non-occurrence, request for make-up time                  |
| 021 | Candidate event: scheduled parenting-time exchange                                              |
| 023 | Event dossier: messages, applicable order, outcome unknown                                      |
| 024 | Chronology: exchange scheduled; communications documented; outcome unresolved                   |
| 050 | Communication-to-filing comparison: later characterization differs from contemporaneous wording |
| 061 | Contradiction candidate: voluntary refusal versus proposed postponement                         |
| 064 | Allegation matrix: competing accounts, evidence, unresolved context                             |
| 069 | Investigation gap: complete conversation and final exchange outcome                             |
| 072 | Discovery matrix: identify records needed to resolve the disputed characterization              |
| 074 | Draft production request: relevant complete communications                                      |
| 094 | Exhibit candidate: authenticated complete conversation and related order                        |

Notice that the pipeline does not produce a finding of dishonesty. It produces a documented inconsistency candidate, identifies what is missing, and develops a method for resolving it.

If subsequent evidence establishes a material contradiction, the verified contradiction report is updated. If the evidence reconciles the statements, that resolution is recorded instead.

That distinction is what makes the resulting work defensible.

# The 20 artifacts I would implement first

This is the highest-yield subset for a system whose parsing and storage already work.

Implementation checklist

0 of 20 completed

001

Source Evidence Abstract

011

Atomic Assertion Record

019

Assertion Corroboration Map

021

Event Candidate Record

023

Event Reconstruction Dossier

024

Master Chronology Entry

025

Issue-Specific Chronology

050

Communication-to-Filing Comparison

052

Court Order Evolution Report

053

Order Obligation Matrix

054

Order Compliance Report

055

Parenting-Time Opportunity Ledger

057

Best-Interest Factor Matrix

059

Parenting History Reconstruction

062

Verified Contradiction Report

064

Allegation–Response–Evidence Matrix

067

Adverse Evidence Report

069

Investigation Gap Report

072

Facts-to-Prove and Discovery Matrix

091

Material Fact Register

&#x20;Copy checklist

## Artifact production rules

For implementation, I would impose five rules across the catalog.

1\. Intermediate artifacts are not disposable. Preserve source abstracts, extracted assertions, rejected event matches, contradiction candidates, and human decisions. They explain how a final conclusion was reached.

2\. Reports must be regenerable. When a new document changes an event, the dependent chronology, allegation matrix, issue dossier, discovery plan, and hearing materials should be flagged for review or regeneration.

3\. Every important report must include adverse evidence. A report that only retrieves supporting material is an advocacy draft, not a complete investigative assessment.

4\. Every conclusion must have a defined evidentiary status. Documented communication, firsthand observation, recollection, allegation, inference, and judicial finding are not interchangeable.

5\. Internal analysis and court-facing products must remain distinct. Attorney strategy, potentially privileged communications, speculative hypotheses, and unverified AI analyses should never automatically flow into discovery productions or court exhibits.

## What this changes about your existing system

You don't need another generalized AI assistant that reads the corpus and answers questions.

You need an artifact-production layer with defined triggers, dependencies, output specifications, verification gates, and regeneration rules.

The most important transition is from source-centered processing to issue-centered analytical work products: individual events become dossiers; dossiers become chronologies and allegation matrices; those generate investigation gaps and discovery objectives; verified evidence then feeds legal analysis and hearing preparation.

The 110 artifacts above are the concrete deliverables I would use as the starting specification for that layer.