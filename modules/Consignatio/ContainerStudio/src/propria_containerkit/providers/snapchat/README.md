# snapchat

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; full text at the top of the
> monorepo's `docs/OWNER-RULES.md`). A detector reads a file, fingerprints it, says what it is and recommends a
> package, then it stops. It never splits a file, never extracts members, never stores normalized messages, parsed
> text or chunks. A package keeps its files, folders, ZIPs and folder structure together, exactly as they arrived.
> One source file or one export is one package, never one per thread, contact, conversation or message.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5, detector 2.0.0)._

Native detector: `propria_containerkit.detectors.snapchat:SnapchatDetector`.

- **One package per Snapchat export**: JSON, HTML, subpages, Memories and media together.
- Sections (`chat_history`, `snap_history`, `memories`, `account`, `friends`) are named from their paths in the
  fingerprint; they are not packages. No JSON record is read; no usernames, friend names or record counts are stored.
- The account username is read from a bounded prefix of `json/account.json`.
- The export's HTML indexes are checked against the files present (missing or moved subpages and Memories media).
- Package kinds: `human_conversation` (chat history present) or `export_collection`.

It emits reviewable candidates. It never modifies originals or auto-approves rules.
