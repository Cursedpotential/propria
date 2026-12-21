# Phased design and implementation plan

**Planning baseline · 21 December 2026 · Codex · Research first**

Read the [requirements](README.md), [research brief](RESEARCH.md) and [failure modes](GOTCHAS.md). Phase order expresses dependencies, not permission to deploy. Complete the comparison of design alternatives before choosing schema, automated matching policies, model thresholds or migration behavior. Pending observations remain useful while resolution is under development.

## Where work starts

The [prior live handoff](../../../../../../docs/handoffs/HANDOFF-2026-12-21-chat-passes-live.md) records a historical sample, not a target count. After storage recovery the original conversation reopened with all 110 turns and 182 pending readings. The sample covered 48 human turns with local processing, some manually divided. Model-assisted runs covered two turns. Thirteen of fifteen proposed events had reciprocal account links. Six person occurrences pointed to one identity, nine remained unresolved. Candidate links are not published graph proof.

The prior candidate inspection found no initial sentiment fields in those 182 rows. The initial checker disagreed on 34 role assignments and returned no answer for nine. A revised prompt gave a better result on a narrow excerpt, with unresolved reference warnings. No general accuracy conclusion follows. The historical benchmark matched four of seven exact typed spans with rules and three with the model plus reread. Capture fresh measurements before comparing a new method. The existing activity name `find_chat_omissions` does not authorize speculation or external investigation.

## Decision points

- Before coding, agree how sentiment and attribution are evaluated, how a rejected proposal is retained safely and how backfill attaches to existing IDs.
- Before implementing resolution, select identity and event matching methods, define what is automatically normalized versus reviewed and specify dated aliases and explicit exceptions.
- Before persistent merges, compare the [graph options](GRAPH.md) and approve stable ID, conflict, reversal, history, access control and migration contracts. Agree how a later independent decision survives an undo.
- Before broader processing, compare measured results with the same owner-reviewed sample, report false positives and false negatives separately and agree operating limits. No performance threshold is assumed.

## Dependencies and integration

Phase 0 records the existing system. Phases 1–3 produce source-bound observations. Phases 4–5 offer candidate comparisons. Phase 6 applies reviewed decisions. Phase 7 revisits affected accounts. Phase 8 validates the full journey. Progressively expose review UI with each phase. Keep the OpenAPI contract and typed Workbench client synchronized. Preserve existing controls, settings, decisions, source locators and older workflow histories. Keep backfill bounded and resumable, confirm counts by readback, and document recovery before altering stored relationships.

## Phase 0 — Establish the baseline

**Scope** · R1, R9, R10 · G1 G9 G10

Recheck the current commits, deployed settings, source reader, storage authority, registry, graph writer and queue. Inventory any release holds. Compare the prior annotated sample and live selection with exact saved receipts. Agree on evaluation labels, privacy scope and research decisions before implementation.

**Exit criterion** — One approved passage and both neighbors reopen under the original pin. The recorded baseline distinguishes pending, kept and published rows, lists model and workflow revisions and records missing fields without changing data.

## Phase 1 — Capture initial sentiment

**Scope** · R2, R3, R10 · G2 G3 G9

Map existing messaging sentiment capabilities to the AI-chat source contract. Capture speaker-target sentiment before detail extraction. Store versioned observations, explicit uncertainty and failures. Backfill the selected existing material by reference. Expose the initial context beside later readings.

**Exit criterion** — A real passage with mixed or reported speech shows the correct speaker, target, cues and uncertainty after reload. Backfill and replay preserve every earlier candidate ID and disposition. A missing check remains visibly missing.

## Phase 2 — Verify and retain individual observations

**Scope** · R1–R4, R10 · G1 G2 G3 G9 G10

Inventory native positions. Separate repeated occurrences, extraction revisions and retries. Compare rule and model readings to annotated spans. Verify roles, quotations, conditions and classifications, preserving errors and corrections. Reconcile no other accounts here.

**Exit criterion** — A repeated real detail at different positions survives twice, an identical replay adds zero rows, and a verified correction retains the initial interpretation. The report counts missing details, unsupported readings, wrong roles, false alarms and absent checks against reviewed labels.

## Phase 3 — Preserve temporal and disclosure history

**Scope** · R5, R8 · G2 G6

Resolve expression-specific clocks and anchors. Support several disclosures per account, different knowledge holders and unknown dates. Link the prompting question where the source establishes it. Distinguish first available mention from first knowledge.

**Exit criterion** — For an authorized real account with multiple time expressions, the owner can reopen each expression and compare an earlier knowledge view with hindsight. A later correction stays absent from the earlier view and an unknown day remains unknown.

## Phase 4 — Resolve people, identifiers and places

**Scope** · R6, R9 · G4 G7 G8

Build scoped candidate lookup against the shared Reference authority. Show raw names, known aliases, temporal conflicts and unresolved mentions. Persist reviewed mappings, distinct decisions and exceptions. Preview retroactive effects before changing existing decisions.

**Exit criterion** — A case-only variant retrieves the same eligible identity, a genuine namesake stays separate, and an ambiguous mention remains unresolved. A reviewed alias finds prior and later references within scope. Reopening a historical source shows the original spelling.

## Phase 5 — Find and compare candidate events

**Scope** · R7, R8 · G5 G6 G7

Rank possible matches across wording variations. Keep overlapping episodes, repeated conduct, related occurrences and competing accounts distinguishable. Provide a manual compare path even when automated retrieval misses a pair.

**Exit criterion** — The reviewer can compare real paraphrased accounts, preserve a distinct recurrence and defer an ambiguous pair. Every proposed match exposes supporting and conflicting signals and source links. No score alone changes the graph.

## Phase 6 — Apply and reverse reviewed resolutions

**Scope** · R6–R9 · G4 G5 G7 G8 G10

Implement reviewed link, combine, split, separate, defer and reversal operations for both identities and events. Preview affected references, protect against stale revisions, handle retries and keep stable redirects. Verify current and historic queries.

**Exit criterion** — On authorized records, merge then replay then reverse without losing any original span, relationship, decision or later independent edit. Old identifiers remain navigable. A stale decision cannot partially apply. Read both directions of published relations after owner approval.

## Phase 7 — Reconcile iterative disclosures

**Scope** · R4, R5, R7–R9 · G1 G5 G6 G7

Align supported propositions in successive accounts. Preserve changes in sentiment and knowledge. Apply the disclosure vocabulary from section 7. Reconsider affected pairs after reviewed changes. Track which evidence is dependent.

**Exit criterion** — A reviewer can trace multiple independently stored accounts of one event, identify what each added, see a contradiction without losing either account and distinguish repeated disclosure from independent support. Running reconciliation again with unchanged inputs creates no new decisions.

## Phase 8 — Verify the complete Workbench journey

**Scope** · R1–R10 · G1–G10

Run the agreed assessment with real source material and approved operations. Compare the same inputs and baseline. Follow every path through the user interface after reload and compare to storage. Record quality limits, cost and remaining unverified cases.

**Exit criterion** — A reviewer can start from a person or event, inspect individual observations, original wording, initial sentiment and chronological changes, then reopen the same state after reload. The report separates measured coverage, semantic errors, unverified decisions, live deployment and owner acceptance.

## Required evidence for each phase

Record branch and source revision, deployed runtime, selected settings and input versions, authorized action, expected and observed results, exact-source and UI readback after reload, retries, unverified cases and next corrective action. Keep restricted selectors in the private receipt. If an appropriate real case or an owner decision is missing, label that check unverified. Do not create fictitious records to close it.
