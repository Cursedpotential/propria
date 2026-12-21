# Whole-chat extraction and draft Graph

Session: 01a29793-5e8b-7f20-8e77-03c6e2ab15cc · 2026-12-21

- **DEAD** — None.
- **PIVOTED** — One Workbench action now starts the approved conversation and opens one Graph while the worker analyzes its windows. The earlier manual baseline is separate.
- **RULINGS** — Matt asked to make whole-chat extraction part of Workbench, then run and finish it. Drafts remain reviewable against exact versioned originals.
- **UNCOMMITTED** — None for this slice. The shared working checkout and its other edits were preserved using explicit temporary Git indexes.
- **BLOCKED ON OWNER** — None for extraction. Existing case publication decisions are separate.

## Source and deployment

Main changes `a81346d02`, `2c8ce093c`, and `e771bdf45`. Exact source revisions were preserved on the shared deployment branches. Workbench starts a durable Go Temporal parent and pins its saved mode once. The parent uses the existing source-window extraction activity workflow, with one active window at a time. The Graph pages candidates by parent run and keeps each candidate linked to an exact versioned original. The target was the existing approved conversation and its 34 non-overlapping human-source windows across 48 user turns.

Worker source `5f5fd5bc4` and compiled worker `a81346d02` finished in Coolify job `fcdwjpnbkaxuo1vrhfe7x8oe`. API source `5e16f41bc` and compiled Workbench `5552a919d` finished in job `ok95vobrgfjofu5rcblji5kj`. SHA-256 checks matched both transferred builds before Linode loaded them. A live selection dry read matched the previous 34-window exact source manifest. Two live Graph paging reads over an existing approved run returned distinct saved candidates. The first two browser attempts exposed an identity-route omission and a missing helper, both corrected forward with the same compiler.

## Live whole-chat run

The browser launch used the saved **Clean first pass** mode, which starts with sentiment and runs a source extraction pass with JSON repair. Revision and source windows are pinned in Temporal. The known manual baseline is separate and stayed deferred. No draft was accepted or published.


## Continuation plan

Coordination receipt P5-05-694d94298. The source is [the complete assignment and acceptance index](HANDOFF-2026-12-21-continuation-05-timeline.md) at `694d94298`. This plan retains all assigned checks and the owner's newer priority to finish the native whole-chat run. The browser-launched run was at 25 of 34 windows, 198 drafts and zero failures on the last live read. Workbench recovered from a brief 502, and the same durable run continued. Finish the remaining windows, verify the aggregate Graph and exact source links, then clear the hold for the next shared release.

- **TASK-316** — Verify authorized bounded Graph and People traversal, exact identity revisions, source return and temporal semantics. Keep the deferred published dated event check separate from the extraction result. Carry the same scoped selection through the investigation views where their contracts allow.
- **TASK-317 with 04** — Reconcile reviewed observation and assessment links against exact originals and retain supported alternatives. Test the relevant producer outputs before assembly.
- **TASK-318 after both** — Reconcile typed writers and readers, prove interrupted publication and retry, then show lineage, exact source return and correction impact in assembled work. Retain original revisions and review history. Transfer reviewed derivatives to Legal only through the existing scoped authorization.

The 45 capabilities are tracked by product and remain open except for the verified extraction and source-return components.

| Product or shared check | Assigned capability IDs |
| --- | --- |
| Parenting Time and Court Order Ledger | CAP-051–056, 058–059 |
| Issue, Allegation and Proof Matrix | CAP-050, 057, 081–082, 086 |
| Investigation and Discovery Plan | CAP-071–080, 090, 100 |
| Case Strategy and Adversarial Assessment | CAP-060, 083–085, 088–089 |
| Litigation and Hearing Package | CAP-087, 091–099 |
| Shared lineage, temporal, impact and release checks | CAP-105–106, 109–110 |

Assembly covers all eight living products. WP01 uses attributed assertions and source review. WP02 pairs chronology with event reconciliation. WP03 carries exact people and knowledge references. WP04–WP08 use the scoped checks above. For the six intermediate artifacts, obtain the Conversation Analysis Packet from extraction, build the Event Reconciliation Record with the producers, bring in 04's Evidence Assessment Card, Issue Analysis Card and Investigation Gap Ticket, and track corrections into the Change Impact Record. These are acceptance steps. The draft Graph verifies an upstream source return.
