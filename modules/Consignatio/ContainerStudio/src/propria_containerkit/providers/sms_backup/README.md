# sms_backup provider

> _Byline: Claude Code · Opus 5.5 · 2026-11-05_

Android "SMS Backup & Restore" exports: `sms-*.xml` (`<smses>` with `<sms>` and `<mms>`) and `calls-*.xml`
(`<calls>`), one provider (owner 2026-11-05: real call data is XML; messages and calls per number, as packages).

- One package per number or MMS group across every backup in the folder: kind `human_conversation` when the
  number has messages, `call_log` when it has only calls. Calls join their number's package.
- Members are the backup files with a `sms_backup:thread/<key>` record pointer and per-file counts, plus the
  engine's derived thread NDJSON (`<xml>.derived/threads/`) when that backup was derived.
- Home: `containers/messaging/sms-backups/`.
- Ported from Probata `server/tools/parsers/messaging/sms_xml.py` (record mapping) and the engine's
  `derive/smsthreads` `ConversationKey` (thread identity). Rules: `detectors/sms_backup.py` docstring.
  Tests: `tests/test_sms_backup_detector.py`.
