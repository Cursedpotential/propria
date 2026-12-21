# 03 · AI conversation extraction and identity proposals

Session: 01a299af-b205-7aa1-9c26-845a444c8ef6 · December 21, 2026

**Paste into the current chat**

> Continue assignment 03 from docs/handoffs/HANDOFF-2026-12-21-continuation-03-extraction.md on main. Reconcile your current work with the latest receipts, preserve prior decisions and finish the next authorized step. Report the resulting intermediate work, its exact source return and the remaining gap. Keep the shared release hold until 05 confirms clearance.

## State since the review

- **DEAD** — No new retirement. Retain existing original sources, decisions and published revisions.
- **PIVOTED** — Use the new whole-chat receipt for current progress. Preserve the older 15/34 baseline separately. Finish native extraction before the deferred comparison.
- **RULINGS** — Existing ownership and approval boundaries stand. The routing below is a coordination proposal.
- **UNCOMMITTED** — Shared main is divergent with concurrent edits. Compare Git objects before using local files. No runtime change by this handoff.
- **BLOCKED ON OWNER** — New substantive identity decisions require owner review. Existing selection and receipt checks can continue.

Compared 6c94405bf through b4dd318d4. At 13:22 Eastern, analysis/main held 553 candidates, 551 pending, one accepted and one edited. The 56 checked table counts changed only in analysis_candidate since the review. One draft assessment and zero rows in the other five dedicated artifact tables. Four separate context publications remain. Live Timeline returned one statement, one undated claim and zero events. Graph, People and both aggregate product routes returned 404. The active 34-window conversation subsequently reported running, 22 complete, zero failed, 171 candidates and 44 calls. This per-run count is distinct from the database total. Recheck before release.

**Start here.** Reconcile the real whole-conversation receipts with 05. Preserve the previous 15/34 manual checkpoint as a separate cohort. Produce a source-linked Conversation Analysis Packet with independently checkable readings, including omitted material and competing interpretations.

## What changed

TASK-314 reports a reversible grouping and suggestion exercise with production data rolled back. Three approved runs exposed 43 eligible drafts, nine proposed links, two unresolved references and two exclamations. Source 28ed51485 surfaces outstanding matches and duplicate contacts in Claims. The receipt names build 2702a35b7. Delivery to a registry and host does not prove the public UI. At the API check the new person-group and association operations were absent from OpenAPI.

## Next work in order

1. Read the saved run, approved chunk exclusions, branch, prompt versions and ordered enabled passes. Compare selections, expected attempts, newly written versus reused candidates, errors, model calls and per-window output. Never infer progress from the total candidate count. Coordinate the release revision with 02 and 05.
2. Inventory entire source passages before reviewing generated results. Link each question to its actual answer and surrounding turns. Separate human claims, recollections, observations, interpretations, thoughts, questions, leads, event descriptions and proposed decisions. Retain original attribution, quoted voices, partial assent, uncertainty, negative statements and unsupported assistant suggestions.
3. Verify initial expression capture before decomposition. Preserve multiple descriptions by the same speaker and multiple holder–target–cue combinations per description. Keep a cue at account level when precise scope is unknown. Check chat_configured_passes.py:70–82,239–249 and chat_claim_runs.py:183–186 for unrelated cues copied across one piece. A successful formatting repair still needs semantic review.
4. Verify replay against the complete evidence set. In chat_claim_runs.py:254–291, reuse compares the first span and reading. Demonstrate distinct repeated occurrences, secondary-span changes and preserved dispositions. Keep per-attempt results, checker disagreements and missing answers. Make a human correction visible alongside the prior reading.
5. Reopen individual mentions and the conflicting options. Preserve separate offsets for repeated names, identity revision, scoped alias and explicit link, separate or defer history. Inspect chat_claim_runs.py:440–454,552–560 for collapse to whole-claim spans. Keep reversible Analysis grouping distinct from a Reference identity change. Verify a later independent edit survives undo before expanding propagation.
6. Preserve the native time phrase, speaker, affected subject, statement date, reported occurrence, anchor revision, offset, range, precision, uncertainty and alternative interpretation. Supply unknowns explicitly to 05. An AI conversation supplies attributed accounts and investigative hypotheses. 02 supplies separately sourced activities.

## Deliver to the other chats

Give 04 a packet containing exact extraction and proposed link revisions, original prompts and answers, disagreements, missing coverage and prior review dispositions. Give 05 citation and revision maps, timing, draft provenance and dependency inputs. Preserve earlier theories, conditions, vulnerabilities and decisions with the precise words that support them. Separate explicit drafts from fenced material and package-recovered file revisions.

**Exit.** An authorized reviewer can reload one packet, inspect its source and rejected alternatives, correct a role, reopen both revisions and verify that replay created no duplicate decisions. Show omitted units and each failure class. Confirm the served Claims controls before closing the UI work.

**Sources.** TASK-22/311/313/314 and TASK-17 for shared identity. Read server/api/{chat_claim_review,chat_person_groups,chat_associations}.py, server/analysis/{chat_configured_passes,chat_claim_runs}.py, modules/engine/chatshistory/claims_workflow.go, Probata docs/handoffs/HANDOFF-2026-12-21-configurable-chat-extraction.md and Engram conv_QzBCrsX61BHhZtqLkcnHD.

## Capability responsibilities for 03

- **CAP-011 · Atomic Assertion Record (WP01)** — Each material proposition → speaker, exact language, asserted date, event date, knowledge basis, source, and verification state.
- **CAP-012 · Assertion Context Brief (WP01)** — Extracted statement → surrounding conversation, qualifications, earlier references, and later clarifications.
- **CAP-013 · Recollection Record (WP01)** — Client/witness memory → remembered event, date of recollection, firsthand basis, certainty, later information, and corroboration needs.
- **CAP-014 · Direct Observation Record (WP01)** — Personally observed occurrence → observer, sensory basis, time, place, and limitations of observation.
- **CAP-015 · Reported Information Record (WP01)** — Secondhand statement → original speaker if known, reporting chain, date, source, and unresolved hearsay concerns.
- **CAP-016 · Inference and Interpretation Record (WP01)** — Interpretive conclusion → underlying observations, reasoning, assumptions, alternatives, and evidence needed to test it.
- **CAP-017 · Admission and Concession Register (WP01)** — Statements acknowledging potentially material facts → exact quotations, context, qualification, and related issues.
- **CAP-018 · Denial and Dispute Register (WP01)** — Express denials or contested assertions → disputed proposition, speaker, timing, supporting sources, and competing accounts.
- **CAP-019 · Assertion Corroboration Map (WP01)** — Multiple sources concerning one proposition → supporting, qualifying, and opposing evidence, with independence assessment.
- **CAP-020 · Assertion Verification Queue (WP01)** — Unverified or consequential statements → verification task, evidence needed, priority, reviewer decision, and unresolved uncertainty.
- **CAP-031 · Person Profile (WP03)** — Identified actor → role, aliases, involvement periods, relevant communications, events, and source references.
- **CAP-032 · Identity Resolution Report (WP03)** — Ambiguous names, numbers, or accounts → candidate identities, matching evidence, conflicts, and review decision.
- **CAP-033 · Relationship History (WP03)** — Repeated interactions → documented relationship roles and changes over time, without inferred psychological diagnoses.
- **CAP-034 · Witness Knowledge Matrix (WP03)** — Identified witness → personally observed facts, reported information, relevant events, and evidentiary limitations.
- **CAP-035 · Witness Interview Plan (WP03)** — Potential witness → interview objectives, neutral questions, documents to review, and follow-up needs.
- **CAP-036 · Witness Statement Comparison (WP03)** — Multiple accounts → agreements, discrepancies, omissions, chronology, and possible explanations.
- **CAP-037 · Information-Origin Map (WP03)** — Repeated allegations → who originally reported the information and who subsequently repeated it.
- **CAP-038 · Custodian and Records Map (WP06)** — Missing information → likely record holder, systems, date ranges, record types, and authorized acquisition route.
- **CAP-039 · Knowledge-at-the-Time Report (WP03)** — Disputed decision or communication → what each actor demonstrably knew at the relevant time.
- **CAP-040 · Witness Preparation Dossier (WP03)** — Material witness → relevant chronology, statements, supporting and contrary records, questions, and evidentiary concerns.
- **CAP-101 · Extraction Quality Report (WPSh)** — AI extraction run → precision/recall sampling, omissions, malformed outputs, and failure categories.
- **CAP-104 · Cross-Model Disagreement Report (WPSh)** — Multiple extraction or analytical passes → conflicting results, source comparisons, and adjudication needs.

## Shared delivery agreement

These are continuation instructions for the existing assignments. Use current main, your previous recovery brief and the applicable original contracts. Check Stele and Engram before executing. Use Matt Pocock review and Unified Thinking for the existing workflow, SurrealDB for actual schema and readback, and Coolify for authorized deployment. Preserve concurrent edits, use the existing service and keep case excerpts, run IDs and private receipts outside Git. This handoff grants no new deployment, data mutation, external processing or legal authority.

### All six intermediate artifacts

| Artifact | Prepare | Hand to 05 for assembly with |
|---|---|---|
| Conversation Analysis Packet | 03 with 01/02 | Scope, input versions, errors, coverage, proposals and retained decisions |
| Event Reconciliation Record | 05 with 02/03/04 | Linked accounts, competing identities, alternatives and application decision |
| Evidence Assessment Card | 04 with 02 | Exact question, proposition, independent basis, limits and contrary material |
| Issue Analysis Card | 04 | Material issue, support, adverse references, alternatives and gaps |
| Investigation Gap Ticket | 04 with 01/02 | Missing information, discriminator, custodian, route and closure basis |
| Change Impact Record | 05 with all producers | Trigger, affected revisions and paths, stale outputs and disposition |

### All eight living products

| ID | Product | Contributors | Required result |
|---|---|---|---|
| WP01 | Evidence and Assertion Ledger | 03 + 04 | Attributed claim chart, original context, uncertainty, independent origins and review |
| WP02 | Master Chronology and Event Dossiers | 02 + 05 | Actual and reported intervals, uncertain anchors, alternate accounts, changes and cancellations |
| WP03 | People, Witness and Knowledge Map | 01 + 03 + 05 | Exact mentions, identities, roles, custodians, reporting chain and when each person knew |
| WP04 | Parenting Time and Court Order Ledger | 01 + 04 + 05 | Versioned operative clauses, exceptions, scheduled, requested, offered, exercised, canceled, disputed and makeup time |
| WP05 | Issue, Allegation and Proof Matrix | 04 + 05 | Proposition, response, support, adverse material, competing accounts, conclusions and limits |
| WP06 | Investigation and Discovery Plan | 04 + 05 | Unanswered questions, discriminating records, custodian, request scope, deficiencies and closure evidence |
| WP07 | Case Strategy and Adversarial Assessment | 04 + 05 with Legal | Alternative theories, assumptions, risks, mitigations, dormant options and separate authority |
| WP08 | Litigation and Hearing Package | 05 with Legal | Frozen proof map, chronology, exhibits, foundation gaps, witness outlines, verified authorities and exact drafts |

05 coordinates assembly. Reference owns continuing work identity and revisions. Analysis owns typed records and dependencies. Preserve the shared editable document operation before Legal. Advocatio owns statutes, legal factors, defenses, authority verification and legal release. Preserve evidence_promoted=false here.

The seven reusable views cover tabular review, chronology, proof matrix, strategy register, deviation board, matter board and citation checks. Optional packets cover event reconstruction, witnesses, issues, discovery, strategy and hearing preparation. Keep all ten recipes and IC01–16 from Probata docs/contracts/intermediate-work-products.md. Check docs/specifications/{analysis-graph,intermediate-work-products,work-product-capabilities}.md under modules/Probata/probata. Original scope lives in docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff. See 05 for the consolidated assignment index.

### Close out

Give the next chat exact reviewed revision references via authorized private storage, upstream dependencies, missing inputs, owner decisions still needed and one reproducible return path. Distinguish source, built, deployed, live API, live UI and owner acceptance. Report failures and exclusions. Check the existing task before closing it. Update its evidence and the handoff without overwriting another lane.

Companion index in [05](./HANDOFF-2026-12-21-continuation-05-timeline.md).
