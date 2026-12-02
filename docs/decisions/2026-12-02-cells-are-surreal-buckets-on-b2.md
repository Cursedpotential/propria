# ADR: A cell is a SurrealDB bucket, backed by B2

Date: 2026-12-02. Status: accepted (Matt, 2026-12-02 15:06-15:12). Supersedes the attachment wording of [2026-12-02-sms-raw-copy-run-tables.md](2026-12-02-sms-raw-copy-run-tables.md) ("moved into the package folder in B2 with the existing client; no Surreal bucket") and of `modules/Probata/probata/docs/contracts/sms-raw-copy.md` (attachments written with the worker's B2 client).

## Decision
- Attachments and files go through SurrealDB's native B2-backed buckets (put/get), over a direct connection. There is no separate B2 client for them.
- A cell is a bucket. Container Studio defines the bucket at the moment a cell is created, so each cell gets one bucket automatically.
- The cell's bucket tracks every file in the cell: originals, repaired copies, attachments and derived works.
- Every byte stays on B2. Only the database itself sits on the server disk.
- Direction (Matt pointed to SurrealDB 4.0 features, 15:12): one global bucket on B2 `salem-data` (`SURREAL_GLOBAL_BUCKET`); each cell is `DEFINE BUCKET <cell> BACKEND "global://vault/propria-containers/<cell_id>"`; explicit bucket PERMISSIONS (`$action`, `$file`); presigned links stay denied unless Matt decides otherwise. The `/bucket` HTTP route is available for file access.
- The schema lives in source control and rolls out with SurrealKit. Agents read the official Surreal docs themselves.

## Why (Matt, 2026-12-02, EST)
- 15:06: "I WOULD SAY THAT A DIRECT CONNECTION AND THEN A SIMPLE SURREAL COMMAND IS PRETTY FUCKING SIMPLE EH??"
- 15:07: "ARE YOU PROPERLY USING SURREAL AS THE DOCUMENT STORE???" / "SO A CELL SHOULD BE A BUCKET HUH??" / "YES" (to: Container Studio defines the bucket at the moment a cell is created, so each cell gets one bucket automatically).
- 15:10: "AS LONG AS ITS B2 BACKED AND NOT ALL LOCAL DISK"

## Effect
The "no Surreal bucket" and "worker's B2 client" statements in the SMS raw-copy contract no longer hold. The bucket names and exact DDL are the design in `docs/planning/surreal-storage-design-20261202.md` and Stele TASK-20 / TASK-72; this ADR does not set them.
