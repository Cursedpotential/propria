# sms_backup provider

> **HARD RULE: DETECTORS ONLY DETECT. PACKAGES STAY WHOLE** (Matt, 2026-11-16 00:22; full text at the top of the
> monorepo's `docs/OWNER-RULES.md`). A detector reads a file, fingerprints it, says what it is and recommends a
> package, then it stops. It never splits a file, never extracts members, never stores normalized messages, parsed
> text or chunks. A package keeps its files, folders, ZIPs and folder structure together, exactly as they arrived.
> One source file or one export is one package, never one per thread, contact, conversation or message.
> Matt, C3: an SMS Backup & Restore XML is one package, not 300.

> _Byline: Claude Code · Opus 5.5 · 2026-11-05; header-only, one package per file, detector 2.0.0: Claude Code ·
> Opus 5.5 · 2026-11-16 (task S5)._

Android "SMS Backup & Restore" exports: `sms-*.xml` (`<smses>`) and `calls-*.xml` (`<calls>`).

- **One package per backup file**: kind `human_conversation` for `<smses>`, `call_log` for `<calls>`.
- Members are the XML (role `sms_backup_xml`) plus the engine's derived output beside it (`<xml>.derived/`,
  role `derived_output`). No record pointers.
- The detector reads only the first bytes: the content signature and the root element's `backup_set`,
  `backup_date` and `type`. It never streams records, so it stores no contact names, counterpart numbers, message
  or call counts, or dates. The phone owner's numbers come from the container (`sms_sets.py`).
- Rules: `detectors/sms_backup.py` docstring. Tests: `tests/test_sms_backup_detector.py`.
