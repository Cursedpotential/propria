# Graph labels: the one registry

> **DRAFT — awaiting Matt's approval; not in force.**
>
> _Byline: Claude Code · Opus · 2026-11-15 (canonical draft)_
>
> **In force today:** Matt's rule only: **[owner 2026-11-15 14:27]** "proper graph labels". No label set is approved. Seed: plan `VOCABULARY.md` §4 and `RELATIONSHIPS.md` (commit `c7599488a`). The old-name → target map stays in plan `VOCABULARY.md` §4 until the crosswalk JSON exists.

Rules:

- Every edge name used anywhere is in this table, or it is drift [Claude·plan].
- The content graph holds extractions only. Packages are not in it; package-to-package links form the separate **package graph** [owner 2026-11-15 09:37; 2026-11-14 16:12].
- Time is never an edge (see `time.md`) [Claude·plan].
- `repeats` is never support; retellings by one narrator are one origin [Claude·plan]. "The fortieth telling is as important as the first" [owner 2026-08-30].

## Content graph

"Lives in" follows `RELATIONSHIPS.md`; for `derived_from`, `turn_before`, `related_to` and `interacted_with`, which that file does not place, it is [Claude·new].

| Label | Endpoints | Lives in | Source |
|---|---|---|---|
| `derived_from` | record → its inputs | full record | [Claude·plan] |
| `depends_on` | analysis record → input revisions | full record | engine name kept [Claude·plan] |
| `said_by` | claim → person | Brain edge | [Claude·plan] (engine `spoken_by_asserted` if Matt prefers) |
| `describes` | claim → event | Brain edge | [Claude·plan] |
| `recollects` | person → event | Brain fact | Brain name kept |
| `participated_in` | person → event | Brain edge | Brain name kept |
| `occurred_before` | event → event | Brain edge | [Claude·plan] |
| `turn_before` | turn → turn (strict source order) | engine projection | [Claude·plan] |
| `same_event_as`, `related_event`, `split_from` | event ↔ event | full record; Matt decides | [Claude·plan] |
| `supports`, `contradicts`, `qualifies`, `context_for`, `repeats` | source → one exact claim or event | full record `support_link` + Brain `memory_support` | [Claude·plan] |
| `episode_member` | turn or claim → episode | Brain `meta` + episode record | [Claude·plan] |
| `exhibits_pattern` | episode set → `ep_*` hypothesis | Brain facts + pattern record | [Claude·plan] |
| `condition_of` | condition → strategy | full record | [Claude·plan] |
| `decides`, `defers`, `rejects` | decision → strategy revision | full record | [Claude·plan] |
| `draft_of`, `branch_of` | draft revision → work; revision → parent | full record | [Claude·plan] |
| `reported_to` | person → person, about a claim | Brain edge | [Claude·plan] |
| `related_to` {relation} | person → person | Brain edge | Brain name kept |
| `interacted_with` | person ↔ person in one episode | Brain edge | ai_chat pack name kept |
| `holder_of` | person → device or account | package record + Brain entity | [Claude·plan] |
| `custodian_of` | person or organization → record type | full record | [Claude·plan] |
| `governs` | order clause → obligation → parenting-time event | full records + `legal` pack | [Claude·plan] |
| `promoted_as` | primary source → evidence item | evidence namespace; Matt only | [Claude·plan] |
| `testifies_to` | person → claim or exhibit foundation | full record (plan B12) | [Claude·plan] |

## Structure

| Label | Endpoints | Source |
|---|---|---|
| `contains`, `has_version`, `member_of` | container → package → file; file → version | [Claude·plan] |

## Package graph [owner 2026-11-15 09:37: by fingerprint, to assemble partial packages against a template]

Labels: none proposed in the plan. OPEN. [Claude·new] candidates for Matt: `similar_to` (fingerprint), `fragment_of` (partial → assembled package), `matches_template`.
