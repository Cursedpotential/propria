# Analysis graph design for SurrealDB 4.0.1 (advice, not applied)

> _Byline: Claude Code · Fable 5.2 · 2026-11-16; mismatch status updated by Claude Code · Opus · 2026-11-17._ Saved at Matt's go-ahead (23:38 EST, "Yes, save it"). Produced by the Surreal orchestrator (analyst → graph adviser → specialist → readiness review) on Matt's request of 21:58–21:59 EST for "this is how you should design the graph".

**Status: advice only.** No DDL was applied, nothing was written to any database, nothing moved. Nothing here is approved by Matt. Target and rulings: `../COVERAGE.md` and `../handoff-original/`.

## Files, in reading order

| File | What it is |
|---|---|
| `DISCUSSION-NOTES-20261116.md` | Matt's words from 19:12–21:32 EST and the session's notes. Later rulings (21:53–21:56) are at the top of `../COVERAGE.md` |
| `00-common-constraints.md` | The brief every specialist got |
| `01-analyst.md` | Evidence on what exists (Sonnet) |
| `02-orchestrator-live-read.md` | Read-only live INFO and counts |
| `03-graph-adviser.md` | The design: graph model, IDs, DDL, queries, temporal, revisions, copies, performance, decisions (Opus) |
| `04-specialist.md` | 4.0.1 verdicts on every form, with corrections (Opus). Its fetched doc pages were not copied into the repo |
| `05-graph-adviser-rev.md` | **The corrected DDL and queries.** Replaces §3 and §4 of `03` |
| `06-readiness.md` | What must be true before any DDL is applied |
| `first-draft-superseded.md` | The earlier single-adviser draft, kept for history. Superseded by `03` + `05` |

## Main session's check of `05` against Matt's rulings

Read in full by the main session: `05` only. `03`, `04` and `06` were not read line by line by the main session.

**Matches his rulings**
- Unknown number is just an `identifier` row; a person appears only through `identifies` (19:41, 19:42).
- Aliases, identities, parse keys and created works live in a reference home; created works are never removed (21:30, 19:58).
- SMS, MMS and call records keep every attribute as its own field, verbatim, with an `extra` catch-all for attributes nobody listed (19:03, 19:36).
- Only threads Matt selected get a `thread` row (`thread.selection` is required) (19:36).
- A provenance table with proposed values beside decided ones (19:38).
- Normalized `message` is rebuildable from raw + provenance + identity.
- Three timeline lanes: believed, literal, and GPS read from geo (19:57).
- `review_decision.decided_by` can only be `matt`; corrections are re-applied over every re-extraction.
- No person-to-person edges such as "manipulated"; behaviour is observation + versioned definition + hypothesis (handoff `Graph_Semantics.md`).
- The pre-DDL export is treated as a copy and waits for Matt (11:22 hold).

**Mismatches found, and where each now stands** (items 1–5 are folded into `05`, section "Matt's rulings in this design", and `06`, by Claude Code · Opus · 2026-11-17)
1. **Parties.** Resolved by Matt's ruling below: no party label is stored; `holder` names the person and `device.third_party_device` is the one flag (`05` §1.1, §1.3).
2. **AI-chat all-data home.** Resolved by Matt's ruling below: `chat_turn` is gone; analysis holds only the kept derivative works with `context_anchors` pointers; the full export stays in the context store, all fields in `ai_chat_record` (a [Claude] name, `05` "Matt's rulings", ruling 2).
3. **Hashes in working steps.** `record_sha256` stands (Matt 02:11); the MMS attachment sha256 is that file's initial hash (D11); the body sha256 inside `match_key` is kept as a [Claude] default under Matt's 02:11–02:13 ruling, vetoable (D4b, `05` §4).
4. **Home.** Matt said "in the analysis database next to the … Geo" (21:53). The design's home is `analysis/main`, the adviser's and specialist's recommendation (D1), in the same `analysis` namespace as geo, with geo moved into it once. The geo move waits on Matt's 11:22 hold; nothing in the design needs it first (`06` build order, last step).
5. **The SMS field list.** Generated from SyncTech's field page, saved word for word at `docs/references/files/sms-backup-restore/synctech-xml-fields.md`; no file is scanned (`05` §1.3).
6. **Ten syntax forms are untested on 4.0.1** (U1–U10 in `05` §1.8), and no query plan has been checked.
7. **What Matt's tick means (Q26b)** is still open with Micah.

## Matt's rulings after the check

**Mismatch 1, parties (Matt, 2026-11-17 00:00 EST, verbatim):** "ok My preference would be to be as unambiguous as possible. So using fucking actual God damn names would be ideal. Maybe we add a flag for first party devices. Just so it's easier to query later."

**Which way the flag points (Matt, 2026-11-17 00:01 EST, verbatim):** "Or rather 3rd party. Access Katrina's devices. As if they're not mine. There's fewer of those. There's fewer instances of. Potential evidence that. Did not belong to me that I now have. Does that make sense?"

**Why (Matt, 2026-11-17 00:02 EST, verbatim):** "It would just be easier to flag the few instances of hers rather than flagging 85% of the corpus. That's mine'" and "Because it triggers all kinds of different things anyways down the road. Explanations on how I got it, extra legal steps, there's all kinds of shit. So it it. It's best to flag those anyways."

How the design changes (Claude's application, not his words):
- The flag is what later steps key on: a flagged source needs its acquisition recorded (how and when Matt got it; `source_file.acquired_at` and `source_file.acquisition_method` in `05` §1.3) and the extra legal steps before it can be used as evidence. Those steps are not designed here.
- No `first_party | second_party | third_party` label is stored anywhere. Every source, device, thread and message names the actual person: the device holder as `person:matt_salem` or `person:katrina_kinzel`, and senders and receivers as named people (or the raw number when unnamed).
- A device or account carries one boolean flag, proposed name `third_party_device`: true when it did not belong to Matt Salem and he now has it (Katrina Kinzel's devices, for example). Unflagged means his own. The flagged ones are the few.
- `source_file.source_party` and `message.source_party` in `05` §1.3 are dropped; `holder` (a person link) and the device flag replace them.

**Mismatch 3, hashes: mostly not a mismatch (checked 2026-11-17 against `docs/OWNER-RULES.md:57`).**
- The per-record hash is Matt's own ruling for telling identical records apart across cumulative backups (2026-11-16 02:11): "fucking hash them. I'm talking about a file that's literally bite for byte identical, just with a couple extra days." So `record_sha256` stands.
- A decoded MMS attachment is a file of its own, and its sha256 is that file's initial hash, which the rule allows.
- The body sha256 inside `match_key` (decision D4b in `05` §4) is kept: [Claude] default under Matt's 02:11–02:13 ruling ("fucking hash them"; 02:12 "We're only normalizing one version. Per side of the conversation."; 02:13 "Just index that shit. If it's a … same. Hash it to be sure"); vetoable.

**Mismatch 2, AI-chat all data (Claude's application of Matt's 21:54–21:56 words, not a new ruling):** the full AI-chat export, every field of every node, is kept in the context store that the Brain reads from. The analysis home holds only the items Matt kept, each pointing back to its exact turn. `05` names that all-fields context table `ai_chat_record` in `propria/platform` (a [Claude] name; its DDL belongs to the context store's schema).

**Mismatch 5, the SMS field list (Matt, 2026-11-17 03:2x EST, verbatim, answering a request to count attribute names in a real file):** "Do you have the schema? You have a code, a key, you have every fucking field that there is without anything in it. You literally have it defined. That's what's pissing me the fuck off. It's not a question. There's no analysis needed. You have the fucking shit from the fucking company. So no, you don't have the fucking permission."

How the design changes (Claude's application):
- The field list is not guessed and no file is scanned for it. The source is SyncTech's official field page, saved word for word from Matt's paste at `docs/references/files/sms-backup-restore/synctech-xml-fields.md`, plus the export's own key files (`sms.xsl`, `calls.xsl`, the parse keys). The older mapping `modules/Probata/probata/docs/reference/sms-backup-restore-xml-fields.md` defers to it.
- Capture guarantee: every attribute lands verbatim under its original name, including the phone-specific "other columns" the page mentions; the completeness check per ingest is attributes in the source = keys stored, per element type, with the root `count` reconciled. The typed fields in `05` §1.3 are generated from the page.

**Mismatch 4, the home (Matt, same reply, verbatim):** "What the fuck did the fucking surreal specialist fuck? Fucking recommend." Answer: the reviewed recommendation (graph adviser, confirmed by the specialist; `05` §1.2, decision D1 default A) is **`analysis/main`, with geo moved into it once**. The main session's "build inside `analysis/geo`" option was the superseded first draft, and labelling it recommended was the main session's error. The geo move still waits on Matt's 11:22 hold.

**Mismatch 2 settled (Matt, 2026-11-17 05:24 EST, verbatim):** "The only thing that really goes into analysis. AI chats is the derivative works, the things that we're creating in the. Intermediate fucking creations plan. It's the works. That make it. To the next step. I don't need the fucking chats. The knowledge within them, that's fucking it."

How the design changes (Claude's application):
- From AI chats, analysis receives only the derivative works: the intermediate work products the handoff defines (claims, recollections, events, questions, leads, strategy and the rest) that Matt kept. The knowledge, not the chats.
- No chat text or chat turns are stored in analysis. The `chat_turn` table in `05` §1.3 is dropped from the analysis home. Each kept item carries a pointer (export, conversation, turn, span) back to where its words sit in the context store, so the source can still be opened.
- The chats themselves, with all their data, stay in context (the store the Brain reads).

## Not done
- No DDL parse check (the devbox client is 1.2.0).
- The identity registry has no export: it is not in Unity or B2, only in live PostgreSQL.
- Which hash Unity holds per file (sha1 or sha256) is unread.
