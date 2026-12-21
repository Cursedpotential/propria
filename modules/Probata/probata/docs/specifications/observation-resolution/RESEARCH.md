# Research assignment · Observation and event reconciliation

**Ready to delegate · 21 December 2026 · Codex · Read-only research**

## Copy this assignment to the research agent

Investigate how Propria can preserve every disclosure while resolving fragmented people and events. Read the [working specification](README.md), the [graph architecture decision brief](GRAPH.md), [phased plan](PHASES.md), [failure modes](GOTCHAS.md), [Analysis graph contract](../analysis-graph.md) and [schema index](../../contracts/analysis-schema.md). Treat R1–R10 as constraints. Challenge every proposed mechanism. Report conflicts with deployed contracts, realistic alternatives, missing requirements and the smallest experiment that distinguishes the options. Do not implement, deploy, modify storage, merge records or decide any real candidate. Do not research the user's history or send case material, private names, receipts or source text to external services. Use public technical literature and official documentation for methods. Treat product performance claims as unverified until independently supported.

**Decision to enable** — Which approach preserves source fidelity and identity continuity while minimizing false merges, missed matches and unnecessary owner review? Support a decision about what to build first and which choices should wait.

## Questions that require evidence

| Topic | Compare | Deliver a concrete recommendation on |
|---|---|---|
| Initial sentiment | Whole-turn, speaker-target, clause and conversational-window methods. Explicit self-report versus inferred expression. | How to retain context, mixed sentiment, indirect speech, sarcasm, changing affect and abstention. How to backfill without replacing candidates. |
| Extraction and local verification | Rule-based and structured model extraction, evidence-constrained validation, independent checking versus repeated same-model calls | How to catch an incorrect label on an exact quote, separate omissions from disagreement, detect uniformly biased checks and retain failed attempts safely |
| Entity resolution | Unicode-aware normalization and reviewed aliases, probabilistic record linkage, contextual coreference, phonetics, approximate string retrieval and semantic retrieval | Handling collisions, ambiguous pronouns, relationship roles, changing names, shared or reassigned identifiers and confirmed nonmatches |
| Event resolution | Time and participant blocking, lexical and semantic retrieval, cross-document event coreference, pairwise ranking and constrained clustering | Recovering paraphrases with missing dates while separating recurrence, episodes, plans, denials and repeated accounts |
| Graph representation | Versioned memberships, canonical nodes with redirects, immutable decision history and materialized views | Stable identifiers, reversible merge and split, old links, concurrent edits, exact history and downstream recomputation |
| Temporal representation | Interval and relative-time models, applicability, transaction history and person-specific knowledge snapshots | How to avoid hindsight leakage, retain unknowns and precision, and re-evaluate anchors without rewriting prior reports |
| Iterative disclosure | Proposition-level alignment, source-dependency tracking, versioned attribution and change detection | How to identify repetition, elaboration, qualification, correction and contradiction within one account without treating repeated statements as corroboration |
| Workbench | Explainable match review, active learning, grouped review, conflict display and reversible operations | What the owner sees before a merge, how negative decisions persist, when to resurface a pair and how to control review workload |

## Required comparisons

1. Compare one connected typed graph with scoped views, independently maintained graphs, and derived subgraphs. Address access boundaries, high-degree nodes, source lineage, invalidation and old IDs after reversal. Establish the strongest deterministic baseline compatible with current Reference, Analysis, Temporal and Workbench contracts. Compare at least two plausible alternatives on the same criteria. Include a no-new-service option. Identify any proposed new dependency and what measurable gap justifies it.
2. Distinguish finding possible matches from deciding identity. Compare recall of the shortlist with precision of the final decision. For each method explain behavior on missing information, conflicting evidence, shared provenance and highly similar recurring events.
3. Walk through a false entity merge, a false event merge, a false split and a later correction. Show graph state before, immediately after and after reversal, including intervening independent edits. Explain how a tentative identity and event cannot mutually certify each other.
4. Compare error costs, explainability, privacy, maintenance, computational cost, indexing and update latency, model calls, reviewer minutes, implementation effort and reversibility. Do not invent numeric operating thresholds. Explain how thresholds would be calibrated and who approves automatic actions.
5. Reconcile recommendations with real project constraints. Examine the available model routes, the current Python activities and Go workflow, existing typed relations, the established retrieval path, Reference authority, and the distinction between a pending derivative and published knowledge. Verify the interfaces actually used. Flag undocumented assumptions.

## Evaluation protocol to propose

Use the approved private annotated sample and selected real conversations for later owner-authorized evaluation. Group related retellings, copied text and neighboring windows together when partitioning data so a near-duplicate does not inflate evaluation scores. Separate a development subset from held-out evaluation. Record uncertain ground truth and adjudicate ambiguous examples with the owner. Where no authorized example exists, report the missing test. Do not manufacture a passing fixture.

| Measure | What must be counted |
|---|---|
| Source and unit recovery | Exact typed span precision and recall, overlapping boundary errors, missing atomic details, unsupported additions, speaker swaps, negation and qualifier loss |
| Verification value | Known errors caught, known errors missed, correct readings incorrectly challenged, correct readings retained, abstentions and malformed or missing checks. Show a confusion matrix by task. |
| Sentiment | Per-speaker and target agreement, macro F1 where labels permit, mixed cases, calibration, context benefit and unsupported inferences |
| Identity and events | Recall at a stated shortlist size, pair precision and recall, cluster-level precision and recall, false merges, false splits and recurrence errors |
| Temporal quality | Correct clock, anchor, relation and precision, unknown times retained, unsupported date assignments and hindsight leakage |
| Durability and review | Occurrences retained, duplicate writes on replay, lost links, reversal fidelity, unresolved queue size, changes per review and time to decision |

Evaluate against the same observations before and after each proposed change. Report denominators and uncertainty. Exact span matches cannot establish semantic accuracy. An ambiguous reference warning cannot by itself establish a wrong attribution. No absent check may be counted as agreement.

## Return package

- A short decision memo with recommended path, credible alternative, risks and reasons to reject or postpone each other approach.
- A comparison matrix with dated primary sources, direct links, supported claims, contrary findings and limits of transfer to narrative AI chats. Distinguish published evidence, vendor claims, project observations and hypotheses.
- A diagram tracing one occurrence through alias resolution, event reconciliation and undo. Show where each reversible decision and original reference lives.
- A proposed evaluation plan and minimal live proof, with prerequisites, cost envelope, privacy boundaries and stopping conditions.
- A list of changes proposed to this spec by section and requirement ID, with decisions that still require owner approval. Keep research findings separate from settled requirements.
