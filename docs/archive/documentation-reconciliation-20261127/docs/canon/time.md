# Time: the three clocks

> **DRAFT — awaiting Matt's approval; not in force.**
>
> _Byline: Claude Code · Opus · 2026-11-15 (canonical draft)_
>
> **In force today:** `docs/OWNER-RULES.md` ("Time and hindsight", 2026-11-15) and `modules/Probata/probata/docs/AS-LIVED-HINDSIGHT-USE-CASE.md`. Seed: plan `VOCABULARY.md` §2 (commit `c7599488a`).

**[owner 2026-11-15 14:27]** "The only thing that needs to happen is proper Tri temporal fucking labeling. Accurately. And fucking proper graph labels." Tri-temporal, classified by when discovered; known = discovered **[owner 2026-11-09]**.

## The clocks

| Clock | Meaning | Who writes it | Source |
|---|---|---|---|
| `occurred_at` | When the thing happened. For a claim: when it was said; the event it describes has its own `occurred_at` | S2 for sources, S4 for events | name and claim rule [Claude·plan] |
| `discovered_at` | When it became known to Matt. Proposed from the source's dates and the file creation date; Matt approves it per file. For AI chats it is proposed from the chats' own message times and never from the file date, which stays provenance only | S2 proposes, S2b approves | [owner 2026-11-15 14:21; AI chats owner 2026-11-16 22:15, `docs/OWNER-RULES.md`] |
| `recorded_at` | When the system wrote it | Each writer, automatically | name [Claude·plan] |

## Rules

| Rule | Source |
|---|---|
| Unknown stays unknown. A clock may be empty; never fill it with ingest or processing time | [Claude·plan, from review C conflicts 3 and 6] |
| Hindsight is a query filter, `discovered_at <= horizon`. The mode is horizon delta: what was knowable at a point against what is known now | [owner 2026-11-15 14:26–14:28] |
| There are no walks: no walk workflow, walk memory, walk mode or walk-shaped store | [owner 2026-11-15 14:26] |
| The hindsight flag is a flag, not a clock | [owner 2026-11-15 14:26] |
| Time is never a graph edge. `known_from`, `recorded_at`, `message_sent_at` predicates become clock fields | [Claude·plan] |

## Precision [Claude·plan; replaces four lists]

One list: `exact`, `day`, `month`, `year`, `season`, `range`, `relative`, `unknown`. Relative phrases carry `relative_anchor` and `relative_offset` ("the morning after the hearing").

## Timezone

| Rule | Source |
|---|---|
| Each device's timezone and clock is kept | [owner ADR-0101 §9] |
| Store the original offset and its source (`tz_source`) beside UTC | [Claude·plan] |
| No hard-coded zone (today `facebook_messenger_html` hard-codes `America/Detroit`) | [Claude·plan, from review A §5] |
| A zoneless time is never read as UTC; the zone comes from the package's `device_timezone` | [Claude·plan, GOTCHAS S-7] |
| With no `device_timezone`, the time stays zoneless and is flagged for review | [Claude·new] |

## Known misnamed fields (to fix, not to copy)

- `knowledge_time` holds ingest time but is used as the hindsight filter (`server/contracts/records.py:89`). It maps to `recorded_at`, not `discovered_at` (GOTCHAS S-5).
- Brain `knownAt` replays the Brain's own write journal; it maps to `recorded_at`.
