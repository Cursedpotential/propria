# ADR: A cell is a SurrealDB bucket, backed by B2

Date: 2026-12-02. Status: accepted (Matt, 2026-12-02 15:06-15:12). Supersedes the attachment wording of [2026-12-02-sms-raw-copy-run-tables.md](2026-12-02-sms-raw-copy-run-tables.md) ("moved into the package folder in B2 with the existing client; no Surreal bucket") and of `modules/Probata/probata/docs/contracts/sms-raw-copy.md` (attachments written with the worker's B2 client).

## Decision
- Attachments and files go through SurrealDB's native B2-backed buckets (put/get), over a direct connection. There is no separate B2 client for them.
- A cell is a bucket. Container Studio defines the bucket at the moment a cell is created, so each cell gets one bucket automatically.
- The cell's bucket tracks every file in the cell: originals, repaired copies, attachments and derived works.
- Every byte stays on B2. Only the database itself sits on the server disk.
- Direction (Matt pointed to SurrealDB 4.0 features, 15:12): one global bucket on B2 `salem-data` (`SURREAL_GLOBAL_BUCKET`); each cell is `DEFINE BUCKET <cell> BACKEND "global://vault/propria-containers/<home_folder>"`, where `<home_folder>` is the cell's stored label-based home folder `<Label>__<ctr_id[:12]>` (e.g. `matt_sms_boost__ctr_56ebca1a`), set by `membership.create()` / `naming.home_folder_name`, read back via `where_it_is()` and never recomputed. It is never the cell id (Matt, 15:41, below); explicit bucket PERMISSIONS (`$action`, `$file`); presigned links stay denied unless Matt decides otherwise. The `/bucket` HTTP route is available for file access.
- The schema lives in source control and rolls out with SurrealKit. Agents read the official Surreal docs themselves.

## Why (Matt, 2026-12-02, EST)
- 15:06: "I WOULD SAY THAT A DIRECT CONNECTION AND THEN A SIMPLE SURREAL COMMAND IS PRETTY FUCKING SIMPLE EH??"
- 15:07: "ARE YOU PROPERLY USING SURREAL AS THE DOCUMENT STORE???" / "SO A CELL SHOULD BE A BUCKET HUH??" / "YES" (to: Container Studio defines the bucket at the moment a cell is created, so each cell gets one bucket automatically).
- 15:10: "AS LONG AS ITS B2 BACKED AND NOT ALL LOCAL DISK"

## Cell route rulings (15:41-15:43)
Context: the Cell route plan posted to Codex on Stele TASK-20 (reply 8f8c7667) did not match the Container Studio contracts in 7 places. Matt, 2026-12-02 EST:

1. 15:41: "ITS NECVER BEEN THE ID   VERY SPECIFDICALKLY NPT THE FUCKING ID". Meaning: a cell's B2 folder is never the cell id. It is the stored home folder `<Label>__<ctr_id[:12]>`, read back via `where_it_is()`, never recomputed. The cell's Surreal bucket backend is `global://vault/propria-containers/<home_folder>`. The TASK-20 plan's `<cell_id>` prefix is wrong. Legacy id-named folders are the bug already listed in URGENT-TODO ("Container folders in B2 are named by ID").
2. 15:43: "ADD DESCRIPTION". Create Cell keeps `description`; it becomes a field on the cell head.
3. 15:43: "3 I GUESS THE PLAN??? IDK". Apply names saved occurrence ids; the route checks each stored source version equals what the screen showed and refuses on mismatch. No client-authored version pins.
4-7. 15:43: "THE SEEM OK". Apply adds `request_key` and `expected_membership_revision`. The receipt adds `membership_revision`, `plan_digest`, `receipt_id` and a per-member bucket file pointer. One Apply runs adopt then place (a placement failure keeps the adoption; retry on the same `request_key`). Routes say "cell"; ids stay `ctr_...`.

## Effect
The "no Surreal bucket" and "worker's B2 client" statements in the SMS raw-copy contract no longer hold. The bucket names and exact DDL are the design in `docs/planning/surreal-storage-design-20261202.md` and Stele TASK-20 / TASK-72; this ADR does not set them.
