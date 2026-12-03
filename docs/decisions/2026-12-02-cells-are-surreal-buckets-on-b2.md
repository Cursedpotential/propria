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

## Cell route rulings (15:41-16:22)
Context: the Cell route plan posted to Codex on Stele TASK-20 (reply 8f8c7667) did not match the Container Studio contracts in 7 places. Matt, 2026-12-02 EST:

1. 15:41: "ITS NECVER BEEN THE ID   VERY SPECIFDICALKLY NPT THE FUCKING ID". Meaning: a cell's B2 folder is never the cell id. It is the stored home folder `<Label>__<ctr_id[:12]>`, read back via `where_it_is()`, never recomputed. The cell's Surreal bucket backend is `global://vault/propria-containers/<home_folder>`. The TASK-20 plan's `<cell_id>` prefix is wrong. Legacy id-named folders are the bug already listed in URGENT-TODO ("Container folders in B2 are named by ID").
2. 15:43: "ADD DESCRIPTION". Create Cell keeps `description`; it becomes a field on the cell head.
3. 15:43: "3 I GUESS THE PLAN??? IDK". Apply names saved occurrence ids; the route checks each stored source version equals what the screen showed and refuses on mismatch. No client-authored version pins.
4-7. 15:43: "THE SEEM OK". Apply adds `request_key` and `expected_membership_revision`. The receipt adds `membership_revision`, `plan_digest`, `receipt_id` and a per-member bucket file pointer. One Apply runs adopt then place (a placement failure keeps the adoption; retry on the same `request_key`). Routes say "cell"; ids stay `ctr_...`.
8. 16:22: "DONT FOR GET CELL DESCRIPTIONS" / "AND PACKAGE FOR THAT MATTER AT LEAST BUILD THE FIELD AND API AND WE WILL DESIGN HOW TO FILL IT Later". Cells and packages each get a `description` field, plus API support to set and read it. How the field gets filled is to be designed later.

## Effect
The "no Surreal bucket" and "worker's B2 client" statements in the SMS raw-copy contract no longer hold. The bucket names and exact DDL are the design in `docs/planning/surreal-storage-design-20261202.md` and Stele TASK-20 / TASK-72; this ADR does not set them.

## Live 2026-12-02 15:49 (built and verified, Stele TASK-299)
Matt, 2026-12-02 EST: 15:40 "surreal-analysis - YES GOI" (go: restart surreal-analysis with the global B2 bucket). 15:47 "THE B2 KEY AS A VAR?" 15:48 "WHY WOULD THEY BWE REMPVED??? OTHERR P[ARTS OF THE FUCKING APP USAES IT".

- Commit 08f116241: `deploy/surreal-analysis.yaml` sets `SURREAL_GLOBAL_BUCKET` = `s3+${B2_S3_ENDPOINT}/${SOURCE_BUCKET}?region=${B2_REGION}` (composed from existing project shared variables, no new variable), `SURREAL_GLOBAL_BUCKET_ENFORCED=true`, and `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`. The Coolify app (`nosb3vihzf4rmqlkpasidifo`) env rows are links: `{{project.B2_KEY_ID}}`, `{{project.B2_APPLICATION_KEY}}`, `{{project.B2_S3_ENDPOINT}}`, `{{project.SOURCE_BUCKET}}`, `{{project.B2_REGION}}`.
- Why the AWS rows were missing: commit 09dab86db (13:21, after Matt's 13:09 "just move the file" ruling) removed surreal-analysis's AWS_* links when attachments moved to the worker B2 client. The project shared variables `B2_KEY_ID` / `B2_APPLICATION_KEY` were never removed. Matt's 15:06 ruling reversed that move.
- Deployed: container `surreal-analysis-nosb3vihzf4rmqlkpasidifo-20261202T204831`, healthy.
- Live proof on `analysis/raw`: a throwaway bucket with BACKEND `global://vault/propria-containers/matt_sms_boost__ctr_56ebca1a` listed the Boost cell's `.CELL/` files, and `file::head` returned `.CELL/container.yaml` (1315 bytes) from B2. A `file:/data/zz` bucket was refused ("Bucket is unavailable"), so no bucket can use local disk. Both test buckets were removed.
- Applied, flagged for Matt's veto: `SURREAL_GLOBAL_BUCKET_ENFORCED=true` is the design's recommendation (its Q2). Matt did not answer Q2 separately; it is applied under his 15:10 words "AS LONG AS ITS B2 BACKED AND NOT ALL LOCAL DISK".

## SMS cells and package naming (16:13-16:17)
Matt, 2026-12-02 EST, on SMS cells and packages:
- 16:13: "THEN PULKL IT OUT START FRESH" (about the half-done `boost_sms` package in cell `matt_sms_boost__ctr_56ebca1a`: adopted at membership revision 2, file never placed, version unpinned because `copy_quality.yaml` is missing).
- 16:14: "NEW CELL FOR KATRINA STUUFF" / "AND MINE SHOULD JUST BE MATT_SMS" / "AS ALL THE XML EXPORTS GO IN THAT CELL"
- 16:15: "THE PACKAGE WOULD BE MATT_SMS_BOOST"
- 16:16: "ADD DATE TO PACKAAGE ... JUST REMEMEBVED THERE WILL BE MORE" / "YES BOOST TOO"
- 16:17: "REMOVE THE CARRIER" / "YEP" (confirming the layout below).
- 16:17: "AND KATRINAS WOULD BE KATRINA_SMS_DATE"
- 16:18: "SURE BUT THERES A  MUCH SMALLER ABOUT OF STUFF WE CABN PRIOLLY PUT ALL HER SHIT IN ONE CELL"
- 16:18: "SO JJUST KATRINA_DATA"
- 16:19: "THAT ALSO MEANS WE DONT NEED "MATT" AT THE BEGINNING OF ECVERY CELL LOL" / "ITS JUST GONNA BE HER AND I BUT YES" (yes: the packages drop the prefix too).

Settled layout:
- Cell `sms` (Matt's; no `matt_` prefix, since only Katrina's and his exist) holds all of Matt's SMS XML exports, one package per export, named `sms_<YYYYMMDD>` from the export's file-name date. No carrier in the name.
  - `sms_20251021`: sms-20251021220238.xml (802 MB).
  - `sms_20251102`: sms-20251102230302.xml (987 MB; contains Katrina's thread +18103533592).
  - Both exports are from Matt's phone (+18103535467).
- A new, separate cell `katrina_data` holds all of Katrina's material, not SMS only (Matt 16:18). Her SMS exports are packages named `katrina_sms_<YYYYMMDD>` inside it. Only Katrina's names carry a name prefix.
- The existing cell labelled `matt_sms_boost` is misnamed: that label was meant as a package name. Matt's cell will be `sms`. Its half-done package is to be pulled out and started fresh. Not yet executed; this section records the decision only.
- Correction: an earlier statement in this session called sms-20251102230302.xml "Katrina's backup". It is Matt's backup containing Katrina's thread.

## Attachment folder layout (2026-12-02 18:53-18:55 EST)
Matt, 2026-12-02 EST, his words verbatim:
- 18:53 "yea the whole export gets an attachemnts folder"
- 18:53 "with thread foolders in it"
- 18:55 "package folder / * original file / * repaired file if needed / * attachemtns" then "sorry you had it right now..."

Layout: a package folder holds the original file, the repaired file if one was needed, and one `attachments/` folder for the whole export, with one folder per thread: `<package folder>/attachments/<thread>/<file>`. No run id in the path.

Status: ruling only. The code still writes `<package folder>/attachments/<run_id>/<index>_<name>` (`Prepare` in `modules/Probata/probata/modules/engine/smsraw/smsraw.go`; `putAttachment` in `modules/Probata/probata/modules/forks/sbv/internal/surreal_sink.go`). Not changed yet.

## Cell folder naming and the home route (2026-12-03 12:56-14:12 EST)
Matt, 2026-12-03 EST, his words verbatim. Stele: TASK-21 / TASK-299. Extends the 2026-12-02 cell route rulings above (a cell's folder is its stored home folder `<Label>__<ctr_id[:12]>`, never the bare id).

- 12:56 "SO LIKE WE HAD THAT LONG ASS CHAT ABOOUT PROPER CELL AND PACHAGE STRUCTURER AND YOU STILL FUCKED IT HUH"
- 12:58 "RIGTHT THIS SECOND MANUALLY FIX THE FUCKING FODLER STRUCTUYRE"
- 13:33 "that dumb patch the db and next dont fuck up the copde"
- 13:39 "fix the fucking code"
- 14:12 "Yes, chatgpt"

### Done by hand (12:58, Matt's order)
- The `sms` cell is at `vault/propria-containers/sms__ctr_d9feba22`. Only `.CELL/` and the two packages remain at its top level. `repaired/`, `.propria/`, `20251102230302/` and `boost_sms/` were removed.
- 26 Studio records were patched and 5 plan digests recomputed to match (13:33 "that dumb patch the db").

### Code (13:39, Matt's order: "fix the fucking code")
- `POST /v1/cells/{cell_id}/home` names a legacy cell's home folder and moves the cell into it, using Studio's own move. Commits 0dfbdc617 and 7e4849a2a.
- Run on live on the `chatgpt` cell at Matt's word (14:12, "Yes, chatgpt"). Result: the cell is now `chatgpt__ctr_b13dad3e`. The old folder holds 0 files, the package reports placed, and `.CELL` names the new folder.
- Open, not a ruling (on Stele TASK-21): `.propria/placements` receipts of the chatgpt cell were hidden with the old metadata and were not carried to the new folder.

### Claude's choices (not Matt's words)
- The route path `/v1/cells/{id}/home`, the `home_named` audit record and the `name-home:` request key.
