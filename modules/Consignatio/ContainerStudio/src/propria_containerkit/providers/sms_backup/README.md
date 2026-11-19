# sms_backup provider

> **HARD RULES (Matt, 2026-11-16 02:05; full text at the top of the monorepo's `docs/OWNER-RULES.md`).**
> 1. **Never split a file**: one file is never cut into several packages or turned into many files. Matt, C3: an
>    SMS Backup & Restore XML is one package, not 300.
> 2. **Never rip apart a dependent file structure**: a package is a file plus the files and folders that depend on it.
>
> A detector reads names and headers, recommends candidates and stops; Matt reshapes them at approval.

> _Byline: Claude Code · Opus 5.5 · 2026-11-05; header-only, detector 2.0.0: Claude Code · Opus 5.5 · 2026-11-16
> (S5); beside `attachments/` joins its backup, detector 2.1.0: Claude Code · Opus 5.5 · 2026-11-16 (S5b); viewer
> files (sms.js, *.css, *.xsl) flagged as resources, never members, detector 2.2.0: Claude Code · Opus 5.5 ·
> 2026-11-16 (task studio); no `.derived/` folder, detector 3.0.0: Claude Code · Opus · 2026-11-17; the invented
> "`<file>-drive-comments.html` is its own candidate" package removed, detector 4.0.0: Claude Code · Fable 5.2 ·
> 2026-11-19._

Android "SMS Backup & Restore" exports: `sms-*.xml` (`<smses>`) and `calls-*.xml` (`<calls>`).

- **One package per backup file, with its `attachments/` folder**: kind `human_conversation` for `<smses>`,
  `call_log` for `<calls>`.
- Members are the XML (role `sms_backup_xml`) and the plain `attachments/` folder in the same folder (role
  `attachment`; Matt 02:02: "it's part of the package ... because it is dependent"). `attachments/` is the only
  dependent folder. There is no `.derived/` folder (owner rule, 2026-11-17). **Shared folder:** when several backups share one `attachments/` folder, their XMLs reference
  files in it, stored once (Matt 02:08: "Do not want to be duplicating"), so those XMLs and the shared folder are ONE
  candidate package; `identity.shared_attachments` and an informational `shared_attachments_folder` finding name the
  folder and the backups. Without an `attachments/` folder each XML is its own package. A `calls-*` backup beside the
  folder joins too (the adoption check binds every file beside a dependent folder). Matt can split a package at
  approval only where every dependency stays intact. No record pointers.
- The detector reads only the first bytes: the content signature and the root element's `backup_set`,
  `backup_date` and `type`. It never streams records, so it stores no contact names, counterpart numbers, message
  or call counts, or dates. The phone owner's numbers come from the container (`sms_sets.py`).
- The viewer files beside a backup (`sms.js`, `*.css`, `*.xsl`) are resources: Matt, 2026-11-16 11:20, "That's a
  resource file / It has a different home", and 11:22, "That's also the parse key and extract key for any other
  process that needs it". They are recorded in a `resource_files` finding and are never package members.
- `<file>-drive-comments.html` files are not classified by this detector: they are undecided
  (`docs/OWNER-RULES.md:256`). They are not a resource and not a candidate, and the SMS folder route
  (`mount_listing.sms_backups`, `sms_sets.propose_group`) does not list them. A whole-folder scan
  (`grouping.py`) still puts a loose file beside a lone backup group into that candidate container, where the
  detector names it in the `candidate_companions` finding, like any other unrecognized file.
- `grouping.py` puts the XMLs and the beside `attachments/` folder in one candidate container.
- Rules: `detectors/sms_backup.py` docstring. Tests: `tests/test_sms_backup_detector.py`,
  `tests/test_detector_hard_rule.py`.
