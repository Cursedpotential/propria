-- Indexes for deduping and pattern search on message and call (Stele TASK-21).
-- Owner 2026-11-30 11:56: "index times callers and such so we can start deduping and looking for patterns."
-- Extends 03 and 08; existing indexes stay (message: sender/device/thread/counterpart + occurred_at, discovered_at,
-- body FULLTEXT case_text; call: sender/device/counterpart + occurred_at, discovered_at).
-- A recipient's person resolves through identifies (identifies_person, 02); the raw number is the identifier record.
-- Duplicates: non-unique composite, no hashing (owner rule); nothing is rejected or dropped, dedup is a later review.
-- Byline: Claude Code · Opus 5.5 · 2026-11-30.

USE NS analysis DB main;

BEGIN TRANSACTION;

DEFINE INDEX OVERWRITE message_time        ON message FIELDS occurred_at;
DEFINE INDEX OVERWRITE message_sent_time   ON message FIELDS sent_at;
DEFINE INDEX OVERWRITE message_recipients  ON message FIELDS recipients.*;
DEFINE INDEX OVERWRITE message_holder_time ON message FIELDS holder, occurred_at;
DEFINE INDEX OVERWRITE message_direction   ON message FIELDS direction, occurred_at;
DEFINE INDEX OVERWRITE message_kind        ON message FIELDS kind, occurred_at;
DEFINE INDEX OVERWRITE message_dup         ON message FIELDS occurred_at, sender, recipients, body;

DEFINE INDEX OVERWRITE call_time        ON call FIELDS occurred_at;
DEFINE INDEX OVERWRITE call_recipients  ON call FIELDS recipients.*;
DEFINE INDEX OVERWRITE call_holder_time ON call FIELDS holder, occurred_at;
DEFINE INDEX OVERWRITE call_direction   ON call FIELDS direction, occurred_at;
DEFINE INDEX OVERWRITE call_dup         ON call FIELDS occurred_at, sender, recipients, duration_s;

COMMIT TRANSACTION;
