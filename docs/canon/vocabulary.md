# Vocabulary

> **DRAFT — awaiting Matt's approval; not in force.**
>
> _Byline: Claude Code · Opus · 2026-11-15 (canonical draft)_
>
> **In force today:** `docs/OWNER-RULES.md`, ADR-0101 §7–9, and Matt's rulings quoted in `docs/planning/intermediate-intelligence-20261113/VOCABULARY.md` (seed, commit `c7599488a`).
>
> **Scope [Claude·new]:** this file lists only the **target terms**. The map from every current code name to its target term stays in one place: the plan's `VOCABULARY.md` tables now, and the planned data file `modules/Probata/probata/modules/forks/inite-brain/propria/vocabulary-crosswalk.json` (phase B2) after it exists.

## 1. Names Matt set

| Term | Meaning | Source |
|---|---|---|
| container | A SurrealDB document with a SurrealFS file view over its B2 storage | [owner 2026-11-14 13:49–13:53] |
| package | The processing unit: one dependent group of files, its own folder; Matt types or edits its name | [owner 2026-11-14 16:02; 2026-11-15 06:52] |
| package graph | Fingerprint and template links between packages; separate from the content graph | [owner 2026-11-15 09:37] |
| extraction layer | Not "intermediate layer" | [owner 2026-11-14 15:54] |
| analysis payloads, analysis graph | The analysis-side records and their graph | [owner 2026-11-14 16:21] |
| horizon delta | The hindsight mode (see `time.md`) | [owner 2026-11-15 14:28] |
| flag | Used instead of the retired "mark" | plan `VOCABULARY.md` §0 [Claude·plan] |

**Retired words [owner 2026-11-09 12:15, 12:43]:** unit, accept, seal, kit, mark. Existing identifiers that contain them keep their names for now. Also retired: "walk" in any form [owner 2026-11-15 14:26].

## 2. Kinds of thing (never mixed) [owner 2026-11-15 14:33–14:35]

The kinds and their separation are Matt's; the one-line meanings are [Claude·new].

| Kind | One-line meaning [Claude·new] | Brain stored name (kept) |
|---|---|---|
| source | A native record or file as it came | `source_document` |
| claim | Something a person said or wrote was so | `asserts`, `reports`, `quotes` |
| recollection | A person's memory of an event | `recollects`, `recalls_uncertainly` |
| event | Something that happened; its account is a claim | `event_occurred` |
| support / contradiction link | A source bearing on one exact claim or event | `supported_by`, `conflicted_by` |
| potential evidence | A primary source not yet promoted; AI chats are never eligible [owner] | none |
| testimony | A person's own-knowledge statement for court | none (record designed in plan B12) |
| created work | A work made in a chat (draft, letter, code) | own Brain document |

- **The barrier [owner 2026-11-15 14:34]:** claims, stories and events can be flagged relevant and move to analysis. They never become evidence.
- **Kind label on every cited item [Claude·plan]:** `claim`, `recollection`, `event`, `primary_source`, `ai_context`, `needs_testimony`.
- **Renames proposed in the plan [Claude·plan]:** Legal-desktop `DocketEvent` → `docket_entry`; Python `EvidenceRelation` → `support_link`; Legal-desktop `assertion_id` → `approved_span_id`.

## 3. Entity types [Claude·plan]

`person`, `organization`, `location`, `event`, `document`, `account`, `device`. (`place` maps to `location`; `customer`, `staff`, `asset` are not used for the case.) The adapter's `source_passage` is OPEN.

## 4. Parties and devices [owner ADR-0101 §7–9, 2026-10-30]

| Field | On | Values / rule |
|---|---|---|
| `device_holder` | package | A named person. Resolved by the 2026-10-15 rule; path names are never proof |
| `device_id`, `platform`, `export_tool`, `export_format`, `device_timezone` | package | As recorded from the source |
| `acquired_at`, `acquisition_method` | package | As recorded |
| `source_party` | package | `first`, `second`, `third` (whose device or account) |
| `sender`, `recipients` | message | Named persons, each with its raw identifier |
| `communication_party` | conversation, message | Whether Matt took part |
| `unresolved: <raw id>` | any unknown person | Never guessed; a placeholder person is created [owner memory: unknown numbers get placeholder people] |

- Never write `me`, `them`, `other`, `receiver` [owner ADR-0101 §8], nor `self` [Claude·plan, from review A].
- Native sent/received flags are relative to the device holder and are converted using it [owner ADR-0101 §8].
- Field names are [Claude·plan]; the fields themselves are [owner].

## 5. Review state, relevance, stage, flags

| Field | Values | Source |
|---|---|---|
| `review_state` | `proposed` → `held` → `approved` / `corrected` / `rejected` | [Claude·plan] |
| relevance | `relevant`, `irrelevant`, `unmarked` on every review surface after intake | [owner 2026-11-15 14:32]. OPEN: `unmarked` contains the retired word "mark" [Claude·new noticed]; what each choice does is open (plan GAPS Q1) |
| `stage` | `context`, `analysis`, `evidence` (promoted primary sources only) | [owner 2026-10-31, 2026-11-11] |
| flags | `known_original`, `evidence_candidate` (never AI chats), `hindsight` | [owner 2026-10-18; hindsight 2026-11-15 14:26] |
| approval | Tick to approve; may narrow, never widen | [owner 2026-11-13 02:17] |

- `status` and `state` are always qualified in new code: `review_state`, `run_state`, `membership_state` [Claude·plan].
- "candidate" has five meanings; only Brain `candidate` and `evidence_candidate` are settled. OPEN (plan GAPS Q12).

## 6. Behaviour and classification

| Term | Rule | Source |
|---|---|---|
| `ep_*` (12 predicates) | Episode-level hypotheses, symmetric, with the quoted span and the strongest benign reading | [owner 2026-11-12 13:37] |
| episode | A conversation segment found by subject, not by time gaps | [owner 2026-09-24] |
| behaviour definitions | The `ep_*` cards; person-labelled categories (`npd_*`, `narcissistic_*`) are not used | [Claude·plan] |
| grouping views | OPEN: "This needs further discussions and brainstorming and testing." Never an extraction term | [owner 2026-11-12 15:29] |
| topic routing | Process metadata on the chunk, not knowledge | [Claude·plan] |
| mood, sentiment | OPEN (plan GAPS Q9) | none |
| deterministic facts | Sender, direction, timestamps, counts, reply gaps, night activity: computed in code, never by a model | [owner, Jev handoff rule 6] |
