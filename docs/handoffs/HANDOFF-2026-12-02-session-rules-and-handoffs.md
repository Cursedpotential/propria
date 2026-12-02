# HANDOFF — session rules, hooks and handoffs (2026-12-02)

Session: 85ed5c1e-205c-4eba-95a5-1cbd90c3dfd6
Task: Stele TASK-250 (comment, not a claim). Matt's words: "REFLECT REALLY AND REVIEW REALLY HARD.. EVAL THE HOOK AND GUIDANCE SYSTEMS. LETS TRY AND MAKE THEM MORE EFFECTIVE"; "more worried about the right handoff getting picked up"; "there has to be a better way like properly updating adrs and docs".

## Where it stands

- Done and verified:
  - **Session gate** (`~/.claude/hooks/session_gate.py`, wired in `~/.claude/settings.json`). Seen live: it blocked an edit until Matt's go, and it prints the gate and the session id every turn.
    - Go words unlock changes: yes, go, ok, do it, approved, `/handoff`.
    - Stop and correction words lock them again.
    - Other messages leave the approval alone.
  - **`MEMORY.md` trimmed** from 17 KB to 4.9 KB: hard rules and topic indexes only. Seen loaded in this chat.
  - **context-handoff and anchor-memory plugins:** turned off by Matt. Their folders are gone (checked).
  - **Root `AGENTS.md` rule 5** names the application code (`65fc7508d`).
  - **Handoff convention** (`93ab736fb`, `4c74e5e67`, `628f65298`, `ee762c053`): facts go to their home first, the handoff stays short, and each handoff carries a `Session:` line.
- Done, not yet seen in real use:
  - **Start-up hook** (`sessionstart_compact_handoff.py`): now runs on startup, clear, resume and compact, and reads `docs/handoffs/`. A new chat lists the newest handoffs and asks Matt which to resume.
  - **`/handoff` skill rewritten.** This handoff is its first run.
  - **docs-keeper agent** (`~/.claude/agents/docs-keeper.md`): runs only on settled decisions. Another chat suspended its Docstore step (Matt 11:13).
  - **CNF recall cap** (propria-plugins `ae207f2`): tested with an oversized input.
  - **Compaction prompt:** links settled items instead of copying them.
- Not done:
  - Everything under `~/.claude` (hooks, skill, agent, global `AGENTS.md`) is not in any git repo.
  - The matt_sms_boost move and the index shape from 2026-11-25 are not part of this session's work. See `docs/handoffs/HANDOFF-2026-11-25-workflow-pass-and-index-shape.md`; another chat has since worked that path.

## Tried and failed (do not repeat)

- **Gate locked on any message without a go word** → Matt's mid-work information would have cancelled approved work → only explicit stop or correction words lock.
- **Regex written through a heredoc in a normal Python string** → `\b` became a control character → write regex lines as raw strings, and check for `\x08`.
- **A handoff that re-copies DEAD, PIVOTED and RULINGS** → copies go stale and conflict → link the home document instead.

## Next step

Start a new chat in this folder and say "resume from my handoff". Confirm the start-up hook lists this file and asks which handoff to resume. Then go back to the open Propria work, Matt's pick.

## Changed this session

- `docs/handoffs/HANDOFF-CONVENTION.md`: facts-to-home table; what a handoff holds; `Session:` line; docs-keeper settled-only.
- Root `AGENTS.md`: rule 5; handoff section.
- Memory: `why-the-cycle-repeats.md` (correction rule: stop, state back, wait; the gate is mechanical); `no-patching-no-hardcoding-one-source.md` (a workaround is a patch); `MEMORY.md` plus `index-other-notes.md`.
- Engram: `conv_PyDPRfYBbWG972K30TdUY`.
