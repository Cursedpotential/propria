# Handoff Convention — One Place, One Name

## The consistent place

| Scope | Directory |
|---|---|
| Cross-module / platform / owner-facing | `Propria/docs/handoffs/` |
| Probata module work | `Propria/modules/Probata/probata/docs/handoffs/` |
| Consignatio / Intake work | `Propria/modules/Consignatio/docs/handoffs/` |
| Legal-desktop / Advocatio work | `Propria/modules/Legal-desktop/docs/handoffs/` |

Searchable index for all of them: **Engram**, conversation title `Propria | YYYY-MM-DD | <topic>`, tags `propria`, `handoff`, `session-end`, plus module and topic tags.

## The one name

```
HANDOFF-YYYY-MM-DD-<topic>.md
```

Uppercase `HANDOFF-` prefix, ISO date, lowercase-hyphenated topic. Example: `HANDOFF-2026-11-17-agents-md-restructure.md`.

**This exact shape is required, not stylistic.** `~/.claude/hooks/sessionstart_compact_handoff.py` finds dated `HANDOFF-YYYY-MM-DD-*.md` files in the session's `docs/handoffs/`, `docs/` and cwd. A handoff named anything else is invisible to the hook and will not be surfaced to the next session.

**Say which chat wrote it.** Put a `Session: <session id>` line near the top. Several chats often work in one folder, and this line is how the hook shows a resumed or compacted chat its own handoff first, ahead of other chats' newer ones. Claude Code prints the id every turn ("This chat's session id: …"). Codex and OpenCode write their own session or thread id. (Owner 2026-12-02: the right handoff must be picked up when several chats run.)

## The file is the artifact, Engram is the index

| Store | Job | Rule |
|---|---|---|
| Git file at the path above | The durable handoff a session finds on start | Written in the same turn the owner asks (owner 2026-11-12) |
| Engram | Cross-platform, cross-agent searchable record | Verbatim owner messages, verbatim agent replies; summary only as a separate labelled message (owner 2026-11-16 19:46) |

Chat-only reporting is never a handoff. Git commits and local memory files do not replace Engram, and an Engram save does not establish Docstore or other memory-system publication.

## All three harnesses, same obligation

| Harness | How the obligation reaches it | Enforcement |
|---|---|---|
| **Claude Code** | `~/.claude/AGENTS.md` + `~/.claude/hooks/precompact-handoff-prompt.md` (§0 READ FIRST) | PreCompact hook rewrites every compaction summary into the handoff; SessionStart(compact) hook re-anchors and lists `HANDOFF-*.md` |
| **Codex** | `~/.codex/AGENTS.md` + Propria root `AGENTS.md` | Instructions only — Codex has `notify` occupied by codex-computer-use.exe on `turn-ended`, and one notify program only. No preflight, by owner decision: "Codex doesn't need preflight. Codex knows better." |
| **OpenCode** | `~/.config/opencode/AGENTS.md` + Propria root `AGENTS.md` | Instructions only; no native memory, so the git file matters most here |
| **Letta (Micah)** | `~/.letta/mods/handoff-enforcer.ts` | Warn-only diagnostic on `conversation_close` when no handoff is detected. Blocks nothing. |

The owner's ruling on consistency: *"Handoff enforcement. Codex knows better, but we'll do both so it's consistent. And if we can get him to save it — and a consistent place, not [each] tool. Look for a consistent place."* Hence: one path shape, one filename, Engram as the shared index, and the obligation written into every harness's instructions rather than enforced by a gate.

## Minimum content

Follow the §0 READ FIRST block of `precompact-handoff-prompt.md`: **DEAD**, **PIVOTED**, **RULINGS**, **UNCOMMITTED**, **BLOCKED ON OWNER**, then objective, requirements, evidenced state, references, decisions, do-not-repeat items, blockers, resumption plan, outstanding requests.

A handoff missing DEAD, PIVOTED or RULINGS is how Superindex got resurrected, the Holdings rename never propagated, and the 05:24 ruling was violated within the hour.

## Do not create a fourth location

Do not write handoffs to a workspace-root scratch folder, `_receipts/`, a new `handoffs/` under some other path, or only into chat. Record the change in ONE place (owner 2026-09-15, "fucking consolidate them"). If a module lacks the directory, create `<module>/docs/handoffs/` and use the name above.

---

_Byline: Micah (Letta) · 2026-11-17_