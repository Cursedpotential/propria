# facebook_meta

> **HARD RULES (Matt, 2026-11-16 02:05; full text at the top of the monorepo's `docs/OWNER-RULES.md`).**
> 1. **Never split a file**: one file is never cut into several packages or turned into many files.
> 2. **Dependent files stay with their file**: a package is a file plus the files and folders that depend on it.
>
> A detector reads names and headers, recommends candidates and stops; Matt reshapes them at approval.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (S5: names only; S5b: thread-folder packages, detector 3.0.0)._

Native detector: `propria_containerkit.detectors.facebook:FacebookDetector`.

- **The export is the candidate container; each thread folder with its media is a package** (owner 2026-11-01):
  `…/inbox|archived_threads|filtered_threads|message_requests/<thread>/` with its `message_N.json`,
  `message_N.html` and `photos/`, `videos/`, `audio/`, `gifs/`, `files/`, `stickers/` folders together.
- Every other file goes with the shallowest folder on its path that directly holds a file (an activity folder such
  as `your_facebook_activity/posts/` with its `media/`). A loose file in the export root and a ZIP are each their own
  package; a ZIP is never opened or cut up.
- Reads names only. No `message_N.json` is opened; no participant, title or message count is stored. A thread
  folder with media but no `message_N` file is flagged `media_only_fragment`.
- Package kinds: `human_conversation` (thread folders) and `unresolved` (activity folders, loose files, ZIPs; Matt
  names them at approval).
- The same boundaries serve catalog-only discovery (`facebook.boundaries`).

It emits reviewable candidates. It never modifies originals or auto-approves rules.
