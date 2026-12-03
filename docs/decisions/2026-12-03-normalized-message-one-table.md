# ADR: One normalized message table for every platform; Katrina's thread only

Date: 2026-12-03. Status: accepted (Matt, 2026-12-03 EST). Built and verified on live `analysis/main` in commit 309a34a8f. Extends [2026-12-02-sms-raw-copy-run-tables.md](2026-12-02-sms-raw-copy-run-tables.md) (raw tables stay as they are). Stele: TASK-21.

## Decision
- Normalization covers only the threads named when it runs. In this build that is Katrina's thread (+18103533592). The other 23 exported threads stay in the raw run table only.
- One `message` table holds messages from every platform (SMS now, Messenger and later others). One `thread` table does the same. Rows from different platforms share the same field meanings, so they can be joined later.
- Message id is `[kind, content_hash]`. Thread id is `[platform, conversation_key]`. Device is optional.
- `delivery` has four values: `delivered`, `undelivered`, `read`, `unknown`; null only when the source has no status. The same four values apply across SMS, Messenger and later platforms. No SMS-only box values appear in normalized fields.
- Inbox status and similar platform signals are kept as they come from the source (no normalized join yet). The blocked / ignored / picked-up comparison is deferred (see Open below).

## Matt's words (EST, verbatim)
- 03:37 "First off, The only messages that are going. normalized table is katrinasd"
- 03:39 "the table its bad" (the old 34-field normalized `message` table)
- 09:24 "well for the sake of argument That is the point of normalization. To make everything. Match. Because at some point we do have to join them anyways. Because of the platform hopping and everything else so like. They are gonna come together. And also the. Uh, occurred at that. That just doesn't. That doesn't apply here. Not for these ones."
- 10:00 "we need to. Signify. For later graph analysis. Potential blocking behaviors. It's easier to see in the SMS than it is in. The Facebook, but it's pretty easy to see on Facebook with the screenshots."
- 11:37 "But it's a signal. From the message data." and "And with Facebook, super obvious. And when we adjust? Her messages? We get to see if they were actually blocked, if they were ignored, if they were picked up against my messages so we actually have the real data."
- 11:38 "Inbox status." and "Just keep it as is. Just make sure it's included. And then hold. Do the join or whatever down the road."
- 11:39 "I suppose from our end though. For my messages. It's more delivery status. Delivered. Undelivered. Unknown. And that will transfer across Facebook and SMS and the others." then "And .read", "null is ok".
- 11:50 "but again... normalizing"
- 11:51 "delivered , undelivered, read, unknown"
- 11:52 "Sent, status 32 Pending, or draft / outbox / queued unknown / Sent, status -1 None null -- same" then "yep" to build it.

## What was built (facts)
- `analysis/main` `message`: platform, kind, thread, direction, delivery, sender, recipients, body, date, date_sent, date_raw, attachments (path, mime, bytes, sha256), device, raw. Three indexes.
- `thread`: platform, conversation_key, is_group, counterparts, device.
- SMS delivery mapping: received with read 1 = read; received with read 0 = delivered; sent with status 0 = delivered; sent with status 64 or a failed box = undelivered; every other sent row = unknown (MMS rows carry no status, so sent MMS are unknown); null only when the source has no status.
- `fn::normalize_run(run, threads)` normalizes only the named threads.
- Rollouts applied: 20261203165554__message_old_fields_removed, 20261203165626__message_one_table_all_platforms, 20261203165715__mms_date_sent_seconds.
- Result: Katrina's thread, 4,011 messages (3,630 sent by Matt, 381 from Katrina), 145 pictures, from raw table run_7eeae8ce3097 (5,539 raw rows across the 24 threads Matt picked).
- Removed in the same change: message fields box, copies, counterpart, counterpart_label, discovered_at, holder, mms_records, sms_records, occurred_at, occurred_native, projection_run, raw_run, recipient_name, recipient_person, sender_name, sender_person, sent_at, sent_native, tz_offset_min, tz_source; function `fn::sbr_box`. Listed in [DEAD-PIVOTED.md](../DEAD-PIVOTED.md).

## Claude's choices (not Matt's words)
- Field names `date`, `date_sent`, `date_raw`.
- Attachments copied onto the message row (path, mime, bytes, sha256).
- Names read from the person record instead of stored on the message.
- Index on sender by date.
- Received-row mapping: read 1 = read, read 0 = delivered.
- MMS `date_sent` read as seconds (measured, not stated by Matt).

## Open (not decided; tracked in Stele TASK-21, not a ruling)
- The blocked / ignored / picked-up comparison against Katrina's phone copy ("down the road", Matt 11:38).
- How blocking candidates are stored for graph analysis. A Surreal adviser proposed an event plus evidence relation; Matt has not approved it.
- The 2026-12-02 Q11 B ruling (per-holder tables) against one table when a second holder's backup arrives.

## Consequences
- Normalize is run per named thread; other threads add no rows to `message` until Matt names them.
- Any later platform must map its status values onto the same four `delivery` values.
