# 02 · Contextual search and concrete message events

Session: 01a299af-b205-7aa1-9c26-845a444c8ef6 · December 21, 2026

**Paste into the current chat**

> Continue assignment 02 from docs/handoffs/HANDOFF-2026-12-21-continuation-02-search.md on main. Reconcile your current work with the latest receipts, preserve prior decisions and finish the next authorized step. Report the resulting intermediate work, its exact source return and the remaining gap. Keep the shared release hold until 05 confirms clearance.

## State since the review

- **DEAD** — No new retirement. Retain existing original sources, decisions and published revisions.
- **PIVOTED** — Use the new whole-chat receipt for current progress. Preserve the older 15/34 baseline separately. Finish native extraction before the deferred comparison.
- **RULINGS** — Existing ownership and approval boundaries stand. The routing below is a coordination proposal.
- **UNCOMMITTED** — Shared main is divergent with concurrent edits. Compare Git objects before using local files. No runtime change by this handoff.
- **BLOCKED ON OWNER** — Automatic staging timing is unresolved. GPS and substantive comparison deferred. Extraction can continue.

Compared 6c94405bf through b4dd318d4. At 13:22 Eastern, analysis/main held 553 candidates, 551 pending, one accepted and one edited. The 56 checked table counts changed only in analysis_candidate since the review. One draft assessment and zero rows in the other five dedicated artifact tables. Four separate context publications remain. Live Timeline returned one statement, one undated claim and zero events. Graph, People and both aggregate product routes returned 404. The active 34-window conversation subsequently reported running, 22 complete, zero failed, 171 candidates and 44 calls. This per-run count is distinct from the database total. Recheck before release.

**Start here.** Follow the latest extraction-first direction in Engram conv_ggvJ5P3MnNZvy5cex4Dde. Search native messages against abstract AI-chat claims. Recover each concrete activity and its roles before substantive comparison. Leave GPS analysis and automatic staging unresolved.

## What changed

- fed9eee7f and Engram conv_2b1EzgitTlEtAQNTrCEps record successful 8B reranker access, 63/63 indexed package passages and a semantic result reopening with six neighboring links. Global Search still reported an unconfigured vector lane. The passage result does not establish that the 8B model ranked it.
- b719261b7 and b4dd318d4 add and document server/analysis/message_events.py. A private 36-message pilot across seven versions produced 59 first-pass candidates and 64 after separate assistant review. All 142 role spans and 348 projected links survived the diagnostic round trip. These are local derivatives. No owner review or graph publication follows.
- The 281 seven-message windows across 17 versions round-tripped. An ambiguous fragment still produced an overstatement. Structured extraction recovered a cancellation and missed a shift. Preserve both failures as cases for evaluation.

## Next work in order

1. Freeze the eligible native-message inventory from 01. Reconcile every message ID against its original version, target offset, surrounding order and extraction attempt. Keep empty, skipped, timed-out, rejected, malformed and incomplete results separate. Recover missed activities before proposing comparison.
2. Preserve distinct events for schedules, trips, stays, work, changes, cancellations and requests. Capture actual versus proposed status, named or unresolved actors, recipients, destinations, places merely mentioned, time wording and alternative anchors. A person or place mention does not establish attendance. Allow several role spans per activity and several activities per message.
3. Retain sentiment, conduct and discourse attributes independently. Keep a one-word candidate in its full window. Distinguish speaker, addressee, quoted speech, a report of earlier conduct and an act performed in the message. Ontology supplies hints only. Record unsupported inference and disagreement for human resolution.
4. Compare lexical, vector, scoped combined and selectively reranked retrieval with the same frozen question and independently labeled passages. Include missed candidates outside the shortlist and contrary material. Show correct source, actor, target, abstention, cost and review time per additional supported result. Trace the actual scoring provider and distinguish package search from global availability.
5. Recheck the coordinated release. The 02 receipt names worker cc555193f and API candidate bdf1c203d over compiler 0826ae9e3. Compare with 03’s 2702a35b7 and current native fixes. After actual 05 clearance and under existing release authority, verify worker compatibility first, then API and UI. Save a permitted free selection, reload, run a bounded request, verify the effective route and restore the original setting.

## Deliver to the other chats

Give 03 the prompt, model, route and run provenance. Give 04 precise activities, roles, time alternatives, candidate links, missed windows and opposing results. Give 05 a source-linked candidate chronology with unresolved dates and per-query coverage. Distinguish discovery candidates from reviewed events. These feed the Conversation Analysis Packet, Event Reconciliation Record, Evidence Assessment Card and Investigation Gap Ticket.

**Exit.** Every eligible source in the selected scope has an accounted-for extraction outcome. Reopen a cancellation and a missed schedule change at their exact words. Report remaining misses. Do not expand into GPS reconciliation, deceptive-intent conclusions or unapproved case publication.

**Code and receipts.** See TASK-330/315, server/api/precision_search.py, server/analysis/behavioral/search_review.py, server/analysis/message_events.py and Probata docs/handoffs/HANDOFF-2026-12-21-contextual-search.md.

## Capability responsibilities for 02

- **CAP-021 · Event Candidate Record (WP02)** — Event-like statement → possible occurrence, time range, location, actors, source assertions, and uncertainty.
- **CAP-022 · Event Identity Resolution Report (WP02)** — Multiple event candidates → same-event/related-event/different-event determination and rationale.
- **CAP-023 · Event Reconstruction Dossier (WP02)** — Material occurrence → narrative, source sequence, competing accounts, verified details, contradictions, and missing evidence.
- **CAP-024 · Master Chronology Entry (WP02)** — Reviewed event → standardized timeline entry with status, sources, actors, legal relevance, and confidence limitations.
- **CAP-025 · Issue-Specific Chronology (WP02)** — Selected issue → filtered and contextualized sequence of all potentially material events.
- **CAP-026 · Order-Aware Event Analysis (WP02)** — Event during a court-order period → governing provisions, documented conduct, exceptions, and possible compliance questions.
- **CAP-027 · Temporal Ambiguity Report (WP02)** — Conflicting or approximate dates → competing timestamps, timezone issues, precision, and resolution tasks.
- **CAP-028 · Event Sequence and Causality Review (WP02)** — Related occurrences → sequence, temporal associations, competing explanations, and unsupported causal inferences.
- **CAP-029 · Event Evolution Report (WP02)** — Additional evidence or changing accounts → history of how the event reconstruction and descriptions changed.
- **CAP-030 · Critical Period Reconstruction (WP02)** — Selected hearing, allegation, separation, order change, or incident → high-resolution timeline spanning relevant before-and-after context.
- **CAP-041 · Communication Episode Dossier (WP02)** — Material conversation → complete sequence, participants, subject, context, outcome, and linked events.
- **CAP-042 · Request–Response–Outcome Ledger (WP02)** — Requests about parenting, scheduling, records, or decisions → request, response, delay, outcome, and follow-up.
- **CAP-043 · Parenting-Time Communication Analysis (WP04)** — Exchange-related messages → requests, proposed arrangements, cancellations, explanations, agreements, and outcomes.
- **CAP-044 · Narrative Evolution Report (WP05)** — Repeated accounts of one issue → wording and substance changes across messages, letters, filings, and testimony.
- **CAP-045 · Communication Consistency Report (WP05)** — Related communications → internally consistent and inconsistent propositions, with context and limitations.
- **CAP-046 · Longitudinal Theme Report (WP01)** — Large communication corpus → recurring topics, changing frequencies, representative examples, and exceptions.
- **CAP-047 · Communication Conduct Matrix (WP04)** — Relevant exchanges → documented conduct by each participant, assessed against defined, neutral criteria.
- **CAP-048 · Agreement and Commitment Tracker (WP04)** — Express proposals or commitments → terms, acceptance status, deadlines, subsequent actions, and disagreements.
- **CAP-049 · Conversation Gap and Missing Context Report (WP01)** — Incomplete threads → absent replies, missing attachments, unexplained breaks, and risks of selective interpretation.
- **CAP-107 · Retrieval Coverage Audit (WPSh)** — Issue-focused investigation → search methods, source coverage, missed known examples, and remaining blind spots.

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
