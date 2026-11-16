# facebook_meta

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; full text at the top of the
> monorepo's `docs/OWNER-RULES.md`). A detector reads a file, fingerprints it, says what it is and recommends a
> package, then it stops. It never splits a file, never extracts members, never stores normalized messages, parsed
> text or chunks. A package keeps its files, folders, ZIPs and folder structure together, exactly as they arrived.
> One source file or one export is one package, never one per thread, contact, conversation or message.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5, detector 2.0.0)._

Native detector: `propria_containerkit.detectors.facebook:FacebookDetector`.

- **One package per Facebook export**: the export folder or ZIP as it arrived, with every thread folder, its
  `message_N.json`/`message_N.html` files, media folders and the account files beside them.
- Reads names only. No `message_N.json` is opened; no participant, title or message count is stored.
- Fingerprint: file and byte totals; stats count thread folders by name. A thread folder with media but no
  `message_N` file is flagged `media_only_fragment`.
- Package kinds: `human_conversation` (thread folders present) or `export_collection`.
- Splitting by thread happens in processing, after Matt adopts the package.

It emits reviewable candidates. It never modifies originals or auto-approves rules.
