# Handoff System — How It Actually Works

## The mechanism (Claude Code, this machine)

| Event | Hook | What it does |
|---|---|---|
| **PreCompact** | `~/.claude/hooks/precompact_handoff.py` | Prints `precompact-handoff-prompt.md` to stdout. Claude Code appends it to the compaction prompt as the instructions for the summary (10,000 char limit per hook). |
| **SessionStart (compact)** | `~/.claude/hooks/sessionstart_compact_handoff.py` | Re-anchors after a compaction: warns that handoffs are historical evidence and not authority over later corrections; lists up to 3 `HANDOFF-*.md` from cwd/docs; loads a same-session `TODO-SNAPSHOT-*.json` row if one exists. |
| **PreCompact has no `additionalContext`** | — | Emitting `hookSpecificOutput` on PreCompact fails schema validation and discards the entire hook output. PreCompact takes plain text on stdout with exit 0. Verified 2026-07-31. |

Hooks load at session start. An edit to the prompt `.md` takes effect on the next compaction with no restart; an edit to a registered script runs on that hook's next firing.

**To change what every compaction is told:** edit `~/.claude/hooks/precompact-handoff-prompt.md`.

## What was wrong (v2, 2026-11-10) and what changed (v3, 2026-11-17)

Three sessions between 2026-11-15 and 2026-11-17 lost rulings, resurrected dead systems and repeated the same conversation six times. The v2 prompt had no slot for the state that was being lost.

| Gap in v2 | What it cost | v3 fix |
|---|---|---|
| No DEAD section | Superindex killed 09:18, still referenced afterwards | **New §0 DEAD block** — systems/files/queues killed, owner's words, what replaced each |
| No PIVOTED section | Superindex → Holdings rename never propagated | **New §0 PIVOTED block** — old → new, plus every place still using the old name |
| No RULINGS section | 05:24 ruling (chat text = pointers only) violated at line 1049 of session 294667b2 | **New §0 RULINGS block** — verbatim, each with what it SUPERSEDES. "A ruling that is not written here is a ruling the next instance will violate." |
| No UNCOMMITTED section | Uncommitted work ignored or redone (owner rule 2026-11-16) | **New §0 UNCOMMITTED block** — why uncommitted, is it sound, continue or set aside |
| READ-FIRST content buried at §9 | Agents acted before reading | **New §0 sits at the top**, is never omitted, and §11 RESUME HERE repeats the DEAD warning |
| Completion claims needed no evidence | "Saved to memory" when the shell had failed; "COVERAGE 110/110" with 23 groups missing | **§3 now requires** commit hash on main, path:line, test command + result, or live readback — no evidence moves the item to IMPLEMENTED BUT NOT VERIFIED |
| Superseded instructions left live side by side | Old rules resurfaced | **§2 now requires** naming what a correction supersedes instead of leaving both live |
| "Last user request" only | Multiple outstanding requests dropped | **§10 now requires** listing all outstanding requests, not only the most recent |
| Repeated corrections not flagged | Same correction given 3–4 times in one session | **§6 now requires** explicitly saying when a correction had to be repeated, and quoting it |
| Nothing about Engram IDs | Handoff didn't point at the searchable record | **§4 now lists** Engram conversation IDs among resumable identifiers |

v3 body is 7,967 characters — under the 10,000 limit. Prior version preserved at `precompact-handoff-prompt.md.bak-20261117`.

## A live contradiction that was also fixed

`sessionstart_compact_handoff.py` line 43 told every session *"never hard-delete (quarantine instead)"*. That contradicted the owner's 2026-11-17 ruling: deletion requires his direct authorization, **but when he says delete it means actually delete**. The line now states the real rule and adds a pointer to `Propria/docs/DEAD-PIVOTED.md`. Backup: `sessionstart_compact_handoff.py.bak-20261117`. All 4 tests in `test_sessionstart_compact_handoff.py` pass.

## Handoff files vs handoff prompt — different jobs

| Artifact | Job |
|---|---|
| `precompact-handoff-prompt.md` | Tells the model **how to write** the compaction summary, every session |
| The compaction summary itself | The state carried across a context eviction **inside** one session |
| `HANDOFF-*.md` in cwd/docs | Durable file the next session finds on start; historical evidence, not authority |
| `TODO-SNAPSHOT-*.json` | Same-session task capture, reconciled against later completions and cancellations |
| **Engram** `Propria \| YYYY-MM-DD \| topic` | Cross-platform, cross-agent, searchable record. Verbatim owner messages, verbatim agent replies, summary only as a separate labelled message |

Chat-only reporting is never a handoff. Git commits and local memory files do not replace Engram, and an Engram save does not establish Docstore publication.

## Owner rules that govern handoffs

- A handoff the owner asks for is written to a file in the same turn, not only into chat (2026-11-12).
- Record a change in ONE place. Handoffs summarize and hold no facts (2026-09-15, "fucking consolidate them").
- Engram records verbatim, not summaries (2026-11-16 19:46).
- Never trust a subagent's summary of the owner's words; read the source message (2026-11-15).
- Read the documentation and check the memories BEFORE starting work, not after (2026-11-17).

---

_Byline: Micah (Letta) · 2026-11-17. Replaces handoff-schema-v2.md, which described an idealized schema that was never wired to anything._