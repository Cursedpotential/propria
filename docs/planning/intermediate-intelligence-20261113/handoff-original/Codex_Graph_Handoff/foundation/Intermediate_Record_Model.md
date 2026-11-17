# Intermediate record families and reusable views

Prepared for Matthew Salem • 13 November 2026

## Recommendation

The primary system is the eight living work products in `Eight_Work_Product_Specification.md`. Underneath them, use **12 record families, 7 reusable view patterns, and optional packet presets**. These are internal implementation groupings, not competing primary artifacts. The attached 110-artifact proposal is useful as a capability inventory, but it should not become 110 separate generators, tables or mandatory reports. Several entries describe different views of the same records; others are fields, processing steps or review checks.

This is a proposed consolidation, not a claim that your existing system lacks these capabilities. Reuse its source, entity, container, task, provenance and retrieval interfaces. Add only the output contracts that are missing after mapping. No production changes are made by this package.

The intermediary work stays structured and reusable. A record answers “what is this individual thing?” A view answers “how do I review a selected set?” A packet answers “what do I need for this particular investigation, decision or hearing?”

## The 12 record families

| ID | Family | Smallest useful unit and essential contents |
|---|---|---|
| R01 | Source account | An exact discussion, document or source passage, with speaker, captured time, original reference and context. Reuse existing source and span records. |
| R02 | Statement | One attributed assertion or recollection. Preserve exact words, firsthand/reported/inferred basis, uncertainty, occurrence time and source. Observation, allegation, admission and denial are qualified forms, not separate subsystems. |
| R03 | Event | One candidate occurrence, with time range, actors, source statements, competing accounts and unresolved attributes. Event identity merges and splits remain reviewable. |
| R04 | Open item | One question, unexplained detail or investigative lead. Keep its kind, why it matters, what would resolve it and when to revisit it. Unknown significance is valid. |
| R05 | Issue | One question that matters to the case or requested outcome. Link necessary propositions, relevant authority, support, contrary material and gaps. |
| R06 | Theory | One proposed interpretation or explanation, with assumptions, competing explanations, support, counterevidence and disconfirmation tests. Factual and legal theories are labeled distinctly. |
| R07 | Assessment | One evaluation of another item: strength, vulnerability, concern, opportunity or feasibility. Preserve evaluator, reasons, consequence, mitigation and as-of date; allow disagreement. |
| R08 | Strategy option | One possible course of action, with objective, steps, alternatives, prerequisites and independent lifecycle, viability, selection and authorization states. |
| R09 | Condition | One testable predicate on which an option or theory depends, with satisfied/unsatisfied/unknown/disputed state, basis and recheck trigger. |
| R10 | Decision | One actual selection, deferral, rejection, reopening or permission, with actor, exact target version, source words, scope, time and limits. |
| R11 | Work and revisions | A continuing document identity plus immutable draft/report revisions, parent branches, source dependencies, content and purpose-specific approval. Rough drafts remain retrievable. |
| R12 | Review and change record | One source check, cite check, correction, processing receipt or change-impact finding, with target revision, result, rationale and unresolved work. Reuse existing task/activity records for actions. |

These are 12 conceptual families, not necessarily 12 database tables. The supplied starter schema has 20 payload forms because a statement and a recollection, or a draft work and a draft revision, need different required fields. Those forms map into these families; they are not 20 separate products.

Keep people, accounts, organizations and custody of records in your existing entity/relationship layer. A person profile or witness dossier is a view over that layer plus statements and events. Do not create a second competing person registry merely to generate a report.

## The 7 reusable views

| ID | View | What it shows | Replaces or absorbs |
|---|---|---|---|
| V01 | Tabular review | Any chosen row unit against explicit questions, with per-cell sources, answer state and review | Source review, witness knowledge, request-response outcomes, admissions/denials, production reconciliation, theme review |
| V02 | Fact chronology | Events with dates, precision, accounts, sources and disputes; filter by issue, person, order or period | Master, issue, critical-period, procedural, parenting, care and knowledge-at-the-time chronologies |
| V03 | Issue and proof matrix | Proposition, support, contrary material, competing account, foundation, gap and next step | Allegation-response matrix, claim elements, material facts, best-interest factor matrix, hearing proof map |
| V04 | Theory and strategy register | Alternative explanations and courses of action with assessments, conditions, selection and linked drafts | Hypothesis register, opposing case analysis, strengths/risks review, option comparison and conditional decision tree |
| V05 | Playbook deviation board | Versioned baseline, authority type, trigger, observed action, exception, explanation and review | Order obligations, compliance, agreement commitments and adopted workflow deviations |
| V06 | Matter board | Current objectives, questions, proposed/selected work, dependencies, blockers and decision needs | Investigation priorities, discovery tracking, readiness, follow-up and post-hearing action lists |
| V07 | Cite check and review queue | Factual support, authority checks, incomplete context, extraction errors, review decisions and stale outputs | Citation audits, unsupported conclusions, validation, temporal consistency, lineage and release checks |

Each view is a query or projection, not another authority for the facts. Save a snapshot when it supports a decision or is issued externally; otherwise derive it from records. A one-off review table can have custom columns without requiring a new artifact type.

## Six optional packet presets

Generate a packet only when its event, issue, decision or procedural step warrants one. These share one assembly contract: question, scope, pinned inputs, findings, adverse material, unresolved points, next actions and review receipt.

| Preset | Contents and trigger |
|---|---|
| P01 Event or conversation reconstruction | Material or disputed episode → source sequence, accounts, event chronology, interpretations and gaps |
| P02 Person or witness dossier | Identified witness or custodian becomes relevant → identity, personal knowledge, statements, records and questions |
| P03 Issue investigation | A material proposition needs analysis → proof matrix, contradictions, alternatives, adverse evidence and discriminating missing records |
| P04 Discovery preparation | A gap has a justified acquisition route → objectives, custodian, narrow scope, mechanism, request drafts and response review |
| P05 Strategy decision | A real choice must be made → competing options, conditions, strengths, vulnerabilities, tradeoffs and exact decision requested |
| P06 Hearing or drafting | A defined hearing or document purpose → selected proof, chronology, exhibits, foundation, witness questions, verified law and draft revisions |

Custody-specific products are presets and filters within these structures. A best-interest factor dossier is an issue packet. A parenting-time ledger is a tabular view of event opportunities. A court-order history is a chronology plus versioned baselines. Do not generate a separate report for every statutory factor or every incident by default.

## Six processing passes

| Pass | Task | Persistent result |
|---|---|---|
| 1 Capture and decompose | Preserve source context; extract attributed statements, open items and event candidates | R01–R04 plus a review receipt |
| 2 Reconcile history | Match recurring ideas, event identities, corrections, decisions and recovered drafts without erasing alternatives | Revision/relationship proposals and identity exceptions |
| 3 Evaluate | Compare evidence, explanations, conditions, strengths and vulnerabilities | R05–R09 and their source-linked assessments |
| 4 Plan | Turn a consequential gap or option into scoped investigative work or a proposed decision | Open items, strategy options, tasks and decision candidates |
| 5 Compose | Render a chosen view or assemble a packet/draft from pinned records | R11 revision with dependency manifest |
| 6 Check and reopen | Check support and authority; identify downstream impacts of new information | R12 checks, stale markers and new revision proposals |

The more detailed recipes are task variants within these six passes. They are not additional mandatory stages. A simple account may stop after decomposition; a dormant idea may never become a report.

## What a two year discussion becomes

The original conversation remains intact. Its useful content becomes a growing collection of statements, theories, options, assessments, conditions and decisions. A repeated idea is linked to its prior identity. A changed formulation becomes a revision. A materially different objective becomes a separate option. Different evaluators can disagree. A later source can reopen an abandoned option.

Example state: a strategy is **dormant**, **conditionally viable**, **deferred**, and **not authorized for external action**. All four are meaningful. It can have one favorable assessment, two vulnerabilities, three unresolved conditions and two draft branches. Nothing needs to be flattened into a single “current strategy” summary.

Record the distinction between source fidelity and factual support. Source-checked means the extraction matches the source. It does not mean the event is true. A candidate contradiction can become a reconciled difference. Its original detection and resolution should remain visible.

## What to persist and what to render

Persist individual records, exact source anchors, revisions, decisions, relationships and review receipts. Store created draft contents or durable content references with hashes. Preserve relevant original AI outputs and processing inputs for reproducibility.

Render boards on demand. Generate prose packets only for an actual question or use. A row can show links to its supporting and contrary records without copying those records into six separate reports. Freeze issued packet versions and their dependencies so later updates do not rewrite history.

## What is deliberately consolidated

Source reliability and completeness become assessments and review fields. Direct observations and reported information become statement variants with knowledge basis. Allegation evolution and narrative evolution become version comparisons. Contradiction candidates and reviewed contradiction findings are states of the same analytical item. Source and event uncertainty remain fields and review tasks. Witness interview plans and examination outlines are purpose-specific work revisions. A release check is a review receipt, not a new substantive case report.

Cross-model comparison, longitudinal theme analysis, causal analysis and specialized admissibility work remain optional techniques. They are selected when they answer a useful question. Model agreement is not treated as proof. Current law and actual procedural context must still be checked before using any legal draft.

## How to review this package

Start with this condensed model and the seven templates. Use the worked example to see a remembered incident become competing theories, a conditional option, conflicting assessments, a scoped deferral and three draft revisions. The detailed specification explains the record fields and AI handoffs. The crosswalk accounts for all 110 items in the supplied proposal so condensation does not silently lose a capability.

The next implementation decision is which of these contracts already exist in your system and which gaps actually need work. The package makes that comparison possible; it does not presume an unbuilt system or authorize a platform redesign.
