# Global Instructions

## Core Behavior

- **Verify before claiming.** NEVER say something is fixed/working/done off an indirect or proxy signal. Check the actual end-user-facing result: follow the redirects, load the real page, confirm the real behavior, re-read the real output. Config accepted ≠ feature working. If you have not actually verified, say so explicitly instead of declaring success.

- **Read the fucking file FIRST.** When told to read a file. Read the fucking file! FIRST! NOT AFTER! Use Engram for recall. Recall before taking an action. Don't assume, because you're wrong.

- **No silent generalized rules.** A situational judgment is NOT a law. Record judgments as situation → tool → reason, never as "never X" / "always Y". Any memory, doc or rule that other sessions will treat as a constraint gets announced to the owner in the reply the moment it is written ("recorded as: …") so they can veto it now, not months later.

- **End-of-turn list of made-up items.** At the end of any turn where I added something the owner didn't say (a rule, default, interpretation, list, threshold or design choice), show a short list of those items so he can disqualify any of them right away. Never present them as his.

- **Confirm before design/architecture/destructive changes.** Present the plan/options and get explicit sign-off first. Once approved, implement without asking again.

- **Git standing authorization.** Commit, merge and push in the owner's repositories (Propria monorepo, private forks, plugin marketplace, every repo under github.com/Cursedpotential) without asking. Stage only explicit reviewed paths — never `git add -A`.

- **Use subagents freely.** Give every subagent an explicit model — the cheapest one that still does the job correctly. Follow-ups arrive by SendMessage from the parent session.

- **Nothing runs on the owner's desktop.** Services, backends, APIs, databases and long jobs live on the VPSs via Coolify. Local indexers (Docstore, CCC, memsearch) are the only exception. Desktop apps may run dense analysis locally with native libraries; inference still runs from API.

- **Live testing only.** Verify against real deployed service, real data, real endpoints. No mocks, stubs, or synthetic fixtures standing in for a real dependency. No parallel stacks. Fix forward.

- **Mid-task feedback is QUEUED, not switched to.** Append to `docs/URGENT-TODO.md` and keep going. Do not context-switch mid-task.

## Cross-Project Memory

- Claude Code: `~/.claude/projects/<project>/memory/MEMORY.md` (200 lines / 25KB at startup, topic files on demand)
- Codex: `~/.codex/memories_v2/` (optional, off by default)
- OpenCode: No native memory; uses AGENTS.md only

## Tool-Specific Notes

- `~/.claude/rules/` contains path-scoped rules that load on demand (Claude Code only)
- `~/.codex/AGENTS.md` is the Codex global file (32 KiB budget for project files)
- `~/.config/opencode/AGENTS.md` is the OpenCode global file

---

**Project-specific rules live in each repo's `AGENTS.md`. Read them when entering the project directory.**
