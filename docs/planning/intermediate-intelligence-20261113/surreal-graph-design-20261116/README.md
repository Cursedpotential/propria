# Analysis graph design for SurrealDB 4.0.1 (advice, not applied)

> _Byline: Claude Code · Fable 5.2 · 2026-11-16._ Saved at Matt's go-ahead (23:38 EST, "Yes, save it"). Produced by the Surreal orchestrator (analyst → graph adviser → specialist → readiness review) on Matt's request of 21:58–21:59 EST for "this is how you should design the graph".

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

**Does not match, or is open (fix before use)**
1. **No second party.** `source_party` is `'first_party' | 'third_party'`. ADR-0101 §7 has first, second (Katrina Kinzel) and third. Her phone backup would be mislabelled.
2. **AI-chat all-data home is not stated.** `chat_turn` holds only the turns that anchor an item Matt kept. Where every field of the full AI-chat export lands is not designed here.
3. **Hashes in working steps.** `record_sha256` on raw records, the body sha256 inside `match_key`, and the MMS attachment sha256 are used. The owner rule allows only the original file's initial hash unless Matt's cited 02:11 exception covers these (D4b, D11).
4. **Home needs a geo move.** The default is `analysis/main` with geo moved in. Matt said "in the analysis database next to the … Geo" (21:53). A move is blocked by the 11:22 hold; building inside the geo database needs no move. Decision D1 is Matt's.
5. **The typed SMS field list is not from a real file.** Nothing is lost because of `extra`, but the row-zero test (every attribute in a real XML = fields stored, zero missing) has not run.
6. **Nine syntax forms are untested on 4.0.1** (U1–U9 in `05` §1.8), and no query plan has been checked.
7. **What Matt's tick means (Q26b)** is still open with Micah.

## Matt's rulings after the check

**Mismatch 1, parties (Matt, 2026-11-17 00:00 EST, verbatim):** "ok My preference would be to be as unambiguous as possible. So using fucking actual God damn names would be ideal. Maybe we add a flag for first party devices. Just so it's easier to query later."

**Which way the flag points (Matt, 2026-11-17 00:01 EST, verbatim):** "Or rather 3rd party. Access Katrina's devices. As if they're not mine. There's fewer of those. There's fewer instances of. Potential evidence that. Did not belong to me that I now have. Does that make sense?"

**Why (Matt, 2026-11-17 00:02 EST, verbatim):** "It would just be easier to flag the few instances of hers rather than flagging 85% of the corpus. That's mine'" and "Because it triggers all kinds of different things anyways down the road. Explanations on how I got it, extra legal steps, there's all kinds of shit. So it it. It's best to flag those anyways."

How the design changes (Claude's application, not his words):
- The flag is what later steps key on: a flagged source needs its acquisition recorded (how and when Matt got it; `acquired_at` and `acquisition_method` already exist on `source_file` in `05` §1.3) and the extra legal steps before it can be used as evidence. Those steps are not designed here.
- No `first_party | second_party | third_party` label is stored anywhere. Every source, device, thread and message names the actual person: the device holder as `person:matt_salem` or `person:katrina_kinzel`, and senders and receivers as named people (or the raw number when unnamed).
- A device or account carries one boolean flag, proposed name `third_party_device`: true when it did not belong to Matt Salem and he now has it (Katrina Kinzel's devices, for example). Unflagged means his own. The flagged ones are the few.
- `source_file.source_party` and `message.source_party` in `05` §1.3 are dropped; `holder` (a person link) and the device flag replace them.

**Mismatch 3, hashes: mostly not a mismatch (checked 2026-11-17 against `docs/OWNER-RULES.md:57`).**
- The per-record hash is Matt's own ruling for telling identical records apart across cumulative backups (2026-11-16 02:11): "fucking hash them. I'm talking about a file that's literally bite for byte identical, just with a couple extra days." So `record_sha256` stands.
- A decoded MMS attachment is a file of its own, and its sha256 is that file's initial hash, which the rule allows.
- Still open: the body sha256 inside `match_key` (decision D4b in `05`). Matt has not ruled on it.

**Mismatch 2, AI-chat all data (Claude's application of Matt's 21:54–21:56 words, not a new ruling):** the full AI-chat export, every field of every node, is kept in the context store that the Brain reads from. The analysis home holds only the items Matt kept, each pointing back to its exact turn. The design must name that all-fields context table; `05` does not.

## Not done
- No DDL parse check (the devbox client is 1.2.0).
- The identity registry has no export: it is not in Unity or B2, only in live PostgreSQL.
- Which hash Unity holds per file (sha1 or sha256) is unread.
