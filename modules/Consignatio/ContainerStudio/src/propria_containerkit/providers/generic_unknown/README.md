# generic_unknown

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; full text at the top of the
> monorepo's `docs/OWNER-RULES.md`). A detector reads a file, fingerprints it, says what it is and recommends a
> package, then it stops. It never splits a file, never extracts members, never stores normalized messages, parsed
> text or chunks. A package keeps its files, folders, ZIPs and folder structure together, exactly as they arrived.
> One source file or one export is one package, never one per thread, contact, conversation or message.

> _Byline: rule text, Claude Code · Opus 5.5 · 2026-11-16 (task S5)._

Native detector: `propria_containerkit.detectors.unknown:UnknownDetector`.

Package kinds: none. Strategy: never_classify_without_review. It reports the count of unrecognized files.

It emits reviewable candidates. It never modifies originals or auto-approves rules.
