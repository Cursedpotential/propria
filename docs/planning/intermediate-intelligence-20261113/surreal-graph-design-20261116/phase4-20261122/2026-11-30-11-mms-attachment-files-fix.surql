-- Fix: sms_backup_mms.attachment_files (03) threw "filter() ... none type" for an MMS whose parts carry no file,
-- which stopped every selected SMS publication (Stele TASK-21, 2026-11-30). Same meaning; NONE now reads as [].
-- Byline: Claude Code · Opus 5.5 · 2026-11-30.

USE NS analysis DB main;

DEFINE FIELD OVERWRITE attachment_files ON sms_backup_mms TYPE array<record<source_file>>
  VALUE (parts.*.file ?? []).filter(|$f: any| $f != NONE) ?? [] REFERENCE ON DELETE REJECT;
