# google_takeout

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; full text at the top of the
> monorepo's `docs/OWNER-RULES.md`). A detector reads a file, fingerprints it, says what it is and recommends a
> package, then it stops. It never splits a file, never extracts members, never stores normalized messages, parsed
> text or chunks. A package keeps its files, folders, ZIPs and folder structure together, exactly as they arrived.
> One source file or one export is one package, never one per thread, contact, conversation or message.

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task S5, detector 2.0.0)._

Native detector: `propria_containerkit.detectors.takeout:TakeoutDetector`.

- **One package per Takeout export**: every `takeout-<stamp>-<job>-NNN.zip|tgz` part of the series, or every
  file of one extracted `Takeout/` folder. ZIP entries are never members and get no `zip:/` pointers.
- Products (`Takeout/<product>/`) are named from the ZIP central directory as fingerprint metadata, not packages.
- `archive_browser.html` is checked against the observed names (`takeout_export_index_unresolved`) and gives the
  account e-mail signals.
- Package kind: `service_collection`.

It emits reviewable candidates. It never modifies originals or auto-approves rules.
