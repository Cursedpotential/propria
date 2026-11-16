# snapchat

> **HARD RULES (Matt, 2026-11-16 02:05; full text at the top of the monorepo's `docs/OWNER-RULES.md`).**
> 1. **Never split a file**: one file is never cut into several packages or turned into many files.
> 2. **Dependent files stay with their file**: a package is a file plus the files and folders that depend on it.
>
> A detector reads names and headers, recommends candidates and stops; Matt reshapes them at approval.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (S5: no record read; S5b: file and folder packages, detector 3.0.0)._

Native detector: `propria_containerkit.detectors.snapchat:SnapchatDetector`.

- **The export is the candidate container; each file or folder, with its dependents, is a package.**
- Each file in `json/` and `html/` is its own package. `json/chat_history.json` is ONE package: one file, never cut
  into per-counterpart record ranges.
- An HTML page with its same-named folder of subpages is one package (`html/chat_history.html` +
  `html/chat_history/`, `html/snap_history.html` + `html/snap_history/`).
- `memories/` (with `memories.html` and its media) and every other folder are one package each. A loose root file
  (`index.html`) and a ZIP are each their own package.
- No JSON record is read; no usernames, friend names or record counts are stored. The account username is read from
  a bounded prefix of `json/account.json`. The export's HTML indexes are checked against the files present (counts
  only: subpage names carry usernames).
- The same section in JSON and HTML is linked as `SAME_SECTION_CANDIDATE` (contents not compared).
- Package kinds: `human_conversation` (chat history), `snap_activity` (snap history), `media_collection` (Memories),
  `unresolved` (everything else; Matt names it at approval).
- The same boundaries serve catalog-only discovery (`snapchat.boundaries`).

It emits reviewable candidates. It never modifies originals or auto-approves rules.
