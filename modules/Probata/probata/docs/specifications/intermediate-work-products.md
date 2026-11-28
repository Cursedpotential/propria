# Intermediate work products — design specification

**Scope:** persistent analytical material and living work products. This working specification preserves the original owner-directed 110-capability scope without creating 110 report generators, a new record store, or an additional workflow engine. The [Analysis graph design](analysis-graph.md) governs extraction, attribution, time and relationships. [Work-product contracts](../contracts/intermediate-work-products.md) govern assembly, validation and revision semantics. Substantive forensic algorithms and Evidence design remain TASK-30/31; this is their required output boundary, not their implementation design.

## 1. Eight living outputs

| ID | Living work product | Required content |
|---|---|---|
| WP01 | Evidence and Assertion Ledger | Source accounts and exact spans; assertions, recollections, direct and reported knowledge; provenance, independence, context, evidence links, extraction uncertainty. |
| WP02 | Master Chronology and Event Dossiers | Candidate and reviewed event identities; competing accounts, uncertain time intervals, communication episodes, chronology filters, date conflicts and event changes. |
| WP03 | People Witness and Knowledge Map | Existing Reference identities, aliases and relationships; witnesses, firsthand/reported knowledge, reporting chains, custodians and knowledge-at-the-time. |
| WP04 | Parenting Time and Court Order Ledger | Versioned orders, operative clauses, effective periods, obligations and exceptions; scheduled/requested/offered/exercised/canceled/disputed/makeup time, care history and child needs. |
| WP05 | Issue Allegation and Proof Matrix | Issues, attributed allegations and responses, supporting/contrary proof, candidate and reviewed contradictions, reconciliations, changing narratives, legal factors and foundation gaps. |
| WP06 | Investigation and Discovery Plan | Open questions, interests, leads, discriminating evidence, custodians, scoped requests, responses, deficiencies, examination topics, tasks and closure criteria. |
| WP07 | Case Strategy and Adversarial Assessment | Individually addressable theories, strategy alternatives, assessments, strengths/vulnerabilities, concerns, conditions, decisions, dormant options and linked draft branches. |
| WP08 | Litigation and Hearing Package | Purpose-scoped proof map, selected chronology, factual narrative, exhibit candidates, foundation, witness outlines, verified authorities, exact draft revisions and release state. |

These are living views over independently versioned atomic records. A view is not another writable truth. A purpose-specific export or issued document freezes exact input revisions and dependencies. Preserve adverse material and limitations even in a focused packet. No automatic finding of truth, evidence promotion or authorization to act follows from a product name.

## 2. Persistent record families

| ID | Family | Semantics |
|---|---|---|
| R01 | Source account | Exact discussion, document or source span with speaker, capture time, context, original locator and attachment links. Reuse existing source and span identities; original AI chats remain accessible by source map rather than durable per-turn Analysis rows. |
| R02 | Statement | One attributed assertion or recollection. Distinguish observation, allegation, admission, denial, reported knowledge, inference and uncertainty. |
| R03 | Event | Candidate occurrence, time range, participants, source accounts, competing versions and disputed attributes; reversible identity merges/splits. |
| R04 | Open item | Question, unexplained detail, interest or investigative lead; significance, needed information and recheck/closure trigger. |
| R05 | Issue | Material question with necessary propositions, applicable authority, support, contrary material and gaps. |
| R06 | Theory | Proposed explanation, assumptions, support, contrary evidence, alternative explanations and disconfirmation tests. Distinguish factual, legal and narrative theories. |
| R07 | Assessment | Evaluation of a specified revision: strength, vulnerability, concern, opportunity or feasibility; evaluator, basis, reason, consequence, mitigation and as-of scope. |
| R08 | Strategy option | Objective, proposed actions, alternatives and prerequisites. Lifecycle, viability, selection and authorization are independent states. |
| R09 | Condition | Testable predicate, evaluated basis, satisfied/unsatisfied/unknown/disputed status and recheck trigger. |
| R10 | Decision | Actual choice, rejection, deferral, reopening or permission, actor, exact target revision, source wording, scope and limits. |
| R11 | Work and revisions | Continuing work identity plus immutable exact draft/report revisions, parent branches, dependencies, content and purpose-specific disposition. Reference owns created-work identity; appropriate Analysis/Legal scopes use revision-pinned links. |
| R12 | Review and change | Source checks, factual/legal cite checks, correction, processing provenance and change impact; use existing operational receipts and task systems, not a competing journal. |

The 20 foundation payload forms, 11 analytical extension forms and related auxiliary contracts are semantic variants under these families. Do not create one table or service per conceptual family. Shared Reference identities and approved native contracts remain the owners. Exact source and runtime symbols are routed by the [schema contract index](../contracts/analysis-schema.md).

## 3. Reusable views

| ID | View | Required content |
|---|---|---|
| V01 | Tabular review | Chosen row unit and versioned questions; source-linked answers and review state at cell level. |
| V02 | Fact chronology | Date ranges, precision, sources, actors, competing accounts and issue/person/order/time filters; undated material stays undated. |
| V03 | Issue and proof matrix | Proposition, supporting and adverse material, alternative accounts, foundation, gaps and next step. |
| V04 | Theory and strategy register | Alternatives, assessments, conditions, decisions, independently tracked states and exact draft revisions. |
| V05 | Playbook deviation board | Versioned baseline and authority type, trigger, observed action, exception, explanation, materiality and review. |
| V06 | Matter board | Objectives, questions, work, dependencies, blockers and decision needs; no implied action permission. |
| V07 | Cite check and review queue | Source and authority checks, errors, coverage, lineage, temporal consistency, corrections and release checks. |

## 4. Optional packet presets

All six use the same assembly contract: question, scope, pinned inputs, findings, adverse material, unresolved points, next work and review receipt.

| ID | Preset | Trigger and focus |
|---|---|---|
| P01 | Event/conversation reconstruction | Material or disputed episode; sequence, accounts, chronology, interpretations and gaps. |
| P02 | Person/witness dossier | Material witness or custodian; identity, knowledge, statements, records and questions. |
| P03 | Issue investigation | Material proposition; proof, contradictions, alternatives and discriminating missing records. |
| P04 | Discovery preparation | Justified acquisition route; custodian, narrow scope, mechanism, drafts and response review. |
| P05 | Strategy decision | Actual choice; competing options, conditions, assessments, tradeoffs and precise decision requested. |
| P06 | Hearing/drafting | Defined purpose; selected proof, chronology, exhibits, foundation, questions, verified law and draft revisions. |

These are optional presentations, not six additional mandatory pipeline passes.

## 5. Capability scope

The [capability requirements catalog](work-product-capabilities.md) preserves all 110 original IDs and their current homes. The first 100 describe required record/view/packet capabilities; IDs 101–110 describe shared verification. A capability can be implemented by a shared query, field, existing service, task or review, rather than a new artifact.

The original six broad analytical activities were capture/decompose, reconcile, evaluate, plan, compose, check/reopen. They describe output purposes, not a replacement for the approved source-specific intake or AI P1/P2/P3 workflows. Brain extraction must land correctly before downstream forensic evaluation is designed. Native human messages bypass mandatory Brain; use selected whole-thread processing. Do not automatically execute every recipe or create review work without supported material.

## 6. Deferred analytic functions

The original ten recipes define required future behavior, preserved in the [work-product contract](../contracts/intermediate-work-products.md). TASK-30 owns design of the substantive multipass analysis and TASK-31 owns Evidence. TASK-23 covers typed record and graph publication; TASK-21/22 cover selected native messaging and reviewed AI-derived publication. The eight living outputs retain their full intended capability; this specification does not assert they are all implemented or authorize a new database schema, automatic legal actions or deployment.
