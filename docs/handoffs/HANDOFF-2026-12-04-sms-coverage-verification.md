# SMS coverage verification | 2026-12-04

Session: `01a23798-43c5-78d2-9253-319c9a9dbb6c`

## Objective and current ownership

Matt requested urgent 2022–2025 SMS coverage and coordination with the other chat. The verbatim request and readback are indexed in Engram `conv_pDUaKT186hAH-7FzufXRt`. The other Codex chat `01a22d7b-ddf9-7e92-aa5f-d2c962b8573b` owns import writes. This chat verified production and provided the recovery route. See [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21), including verification comment `d72735c9-5680-4618-9046-593bdc5f1d61`.

## Verified state

The December package `sms_20251206` (`pkg_22e8fb12aed03b2507ad13f5a36a05dc`) is in the `sms` Cell at revision 6. Its pinned 1,327,221,655-byte XML appears in `/v1/sms/sources`. A direct B2 listing confirmed `.PACK/manifest.json`, `package.yaml`, `threads.json`, `selected.json` and `attachments.json`.

Import `run_fe891c50908f` completed for 124 threads. It encountered 11,676 XML entries and linked 11,281 distinct raw rows. A paged API read of all three completed runs yielded 11,295 distinct raw SMS/MMS dated May 31 through December 4, 2025, Eastern time. The new run added 5,961 distinct rows, including 234 dated December 1–4. No retained 2022, 2023 or 2024 dates were found in those runs. This increment verified raw rows and package data.

## DEAD

No systems were retired in this work.

## PIVOTED

Upload batch `upl_ba942d82d8e099fad032e56b4132661e` failed when the catalog index step exhausted its memory retries. Its completed hash step had already saved the pinned Studio observation. The writer recovered placement through the existing Studio membership API using that observation. This is the observed route for this file.

## RULINGS

Preserve originals and their version identities. Keep source ownership separate when placing packages. The live Go worker was checked directly and only has Matt’s current phone line configured.

## UNCOMMITTED

No application or schema edits were made in this chat. Shared workspace edits belonging to other chats were left alone.

## BLOCKED ON OWNER

No owner input was requested in this verification lane. Completing older imports requires device-aware grouping. The writer’s audit found a January 29 backup with 610 December 5–31, 2025 entries and 157 January 2026 entries, so it needs a date-bounded import to honor the requested years. The historical source receipt establishes late December 2023 in the February 2025 backup and leaves the earlier part of 2023 unresolved. [Historical source receipt](../planning/intermediate-intelligence-20261113/TASKS.md#sms-container-owner-2026-11-15-2352-create-a-sms-container--adopt-that-one-xml--try-and-identify-the-device)

## Resume

Coordinate with the import writer on the remaining date gaps and per-device ingest settings. Verify each new run by original message date, distinct row identity and package receipt through the same live endpoints.
