# SMS Backup & Restore: one container per person (proposal)

> _Byline: Claude Code · Opus 5.5 · 2026-11-05. Owner 2026-11-05 22:17 EST (relayed): "all of the SMS Backup and Restore of an
> individual number from the same device can all go into a container ... the couple from Katrina from her device can go into a
> different container." 22:21 EST: "same device, same file type, same person: one container. I might have changed my number 4
> times, but as long as it came from my device, I'm the sender and it's SMS Backup & Restore, that's one container."
> Proposal only: nothing has been regrouped, rescanned or merged._

## How the phone was found (read-only, 2026-11-05 ~03:30Z)

- Source list: every `sms-*.xml` / `calls-*.xml` in `si.si_catalog_current`, bucket salem-data: 198 objects, 160 distinct files.
- Each file's own fields, read with the host rclone on ovh-files, at most 16 MB per SMS file (184 MB read in all):
  - **SMS file:** the FROM address (type 137) of a sent MMS is the phone's own number.
  - **Calls file:** no own number inside, so it goes with the SMS backup of the same stamp, or with the phone whose call log it shares (at least half of its records).
  - **Who owns each number:** the contact names saved in each phone (first 8 MB of one backup per phone).
- Folder names were not used to decide anything.

## Proposed containers (one per person)

| Container | Owner numbers found (each backup's own sent-MMS sender) | vault-v1 files | Only outside vault-v1 |
|---|---|---|---|
| Matt Salem, SMS Backup & Restore | +18102594380 (June 2026 on), +18103535467 (2025 to May 2026), +18102959302 (2022) | 119 (26.4 GB) | 29 (35.5 GB) |
| Katrina Kinzel, SMS Backup & Restore | +18102689630 (Nov 2024, Feb 2025) | 3 (1.8 GB) | 2 (0.0 GB) |
| Owner not determined (staging) | none found | 2 (0.0 GB) | 5 (0.1 GB) |

Inside each container: one package per counterpart number, calls joined; the person's own numbers are not counterparts. A
counterpart with two numbers stays two packages (Katrina Kinzel is 8103533592 and 8102959303 in Matt's backups).

Built in 57245638e (`sms_sets.py`, `providers/sms_backup/people.json`): `GET /api/sms/sets` lists the grouping read-only;
`POST /api/sms/sets/propose {"person": ...}` builds one container in a background job (`GET /api/sms/sets/jobs/{id}`).

## Per phone

| Container (phone) | Whose | vault-v1 files | Only outside vault-v1 |
|---|---|---|---|
| +18102594380 | Matt Salem, current phone, June 2026 on (contacts Jennifer Symons, Jesse Baker) | 14 (3.2 GB) | 0 (0.0 GB) |
| +18103535467 | Matt Salem, 2025 to May 2026 (contacts Jesse Baker, Ryan Hall, "Katrina" 8103533592) | 102 (20.8 GB) | 26 (30.7 GB) |
| +18102959302 | Matt Salem, 2022 (contact "Katrina Kinzel" 8102959303) | 3 (2.4 GB) | 3 (4.8 GB) |
| +18102689630 | Katrina Kinzel, her phone, Nov 2024 and Feb 2025 (contacts "Matthew" 8102959302, "Matthew Salem" 8102522779, "Mom") | 3 (1.8 GB) | 2 (0.0 GB) |
| unassigned | Not determined | 2 (0.0 GB) | 5 (0.1 GB) |

Outside vault-v1 means `casevault/SourceCorpus/...`, `casevault/Recovered/...` and `intake/_quarantine/superseded-sms-backups/...`. Those copies count (owner rule 2026-11-05: folders never decide what counts), but Container Studio scans vault-v1, so bringing them in is part of the quarantine reintroduction plan the owner signs off.

## Built (rz41 udkrjj2b, 57245638e)

| Container | Built | Backups | Packages | Notes |
|---|---|---|---|---|
| Matt Salem, `ctr_af53523912acd51ccbfcb8a6` | 2026-11-06 ~04:45Z | 106 (8 folders), 914 engine-derived files | 263 conversations, 207 call-only numbers | 13 backups are cut off partway (`sms_backup_stream_stopped`: records before the cut are kept). Merged into it on 2026-11-09: `ctr_1278ed6f0c9d40b3804a1ad5` and `ctr_3be472f478cb10c49af0959c`, whose IDs now open it |
| Katrina Kinzel, `ctr_beb06b3c0421b5bc9d82a265` | 2026-11-06 ~04:42Z | 2 | 320 | Largest: "Matthew" +18102959302, 23,122 records |
| Owner not determined | waits for the next rz41 deploy (c7e32a19b, 8f66cbf91) | 16 in the live census | | Their owner proof is in sister backups outside vault-v1, which the live container cannot read |

The live census found 16 not determined, not 2: in vault-v1 alone, 14 files have no sent MMS, no matching backup run and
no shared call records. The bucket-wide survey placed them through sister backups outside vault-v1.

## Questions for the owner

1. Answered 22:21 EST: one container per person, across all of that person's numbers.
2. The files only outside vault-v1 (36 files, 35.6 GB, mostly the SMS quarantine) belong to their person: 29 to Matt Salem, 2 to Katrina Kinzel, 5 not determined (orchestrator 23:22 EST, owner rule: folders never decide what counts). They join those containers under the quarantine reintroduction plan the owner signs off (counts, sizes, source to destination).
3. The undetermined files (4 hash-suffixed copies that do not parse as plain XML, a 698-byte test fixture, two small 2025 call logs with no SMS backup of the same stamp) go to one staging container, "Owner not determined", with an `unknown_owner` finding (orchestrator 23:22 EST).

## +18102594380: Matt Salem, current phone, June 2026 on

**In vault-v1** (14)

| File | MB | Where (first copy) | Copies | How assigned |
|---|---|---|---|---|
| `calls-20260609151046.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20260609173028.xml |
| `calls-20260609173028.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260610052418.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20260609151046.xml |
| `calls-20260709205641.xml` | 1 | vault/v1/sms  | 1 | same stamp as an sms backup of that phone |
| `calls-20260715155044.xml` | 1 | vault/v1/sms  | 1 | call records shared with calls-20260609151046.xml |
| `calls-20260716184949.xml` | 1 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20260609151046.xml |
| `calls-20260716185120.xml` | 1 | vault/v1/sms  | 1 | call records shared with calls-20260609151046.xml |
| `calls-20260811085605.xml` | 1 | vault/v1/sms  | 1 | same stamp as an sms backup of that phone |
| `calls-20260907164857.xml` | 1 | vault/v1/sms  | 1 | same stamp as an sms backup of that phone |
| `calls-20260911233643.xml` | 1 | vault/v1/sms  | 1 | call records shared with calls-20260609151046.xml |
| `sms-20260609173028.xml` | 584 | vault/v1/sms  | 1 | sent MMS FROM address |
| `sms-20260709205641.xml` | 667 | vault/v1/sms  | 2 | sent MMS FROM address |
| `sms-20260811085605.xml` | 941 | vault/v1/sms  | 1 | sent MMS FROM address |
| `sms-20260907164857.xml` | 1,046 | vault/v1/sms  | 2 | sent MMS FROM address |

## +18103535467: Matt Salem, 2025 to May 2026

**In vault-v1** (102)

| File | MB | Where (first copy) | Copies | How assigned |
|---|---|---|---|---|
| `calls-20250614222456.xml` | 0 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 2 | call records shared with calls-20250615033115.xml |
| `calls-20250615033115.xml` | 0 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 2 | same stamp as an sms backup of that phone |
| `calls-20250616004942.xml` | 0 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 2 | call records shared with calls-20250614222456.xml |
| `calls-20250616032108.xml` | 0 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 2 | call records shared with calls-20250614222456.xml |
| `calls-20250616074802.xml` | 0 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 2 | call records shared with calls-20250614222456.xml |
| `calls-20250616100705.xml` | 0 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 2 | call records shared with calls-20250614222456.xml |
| `calls-20250616141926.xml` | 0 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 2 | same stamp as an sms backup of that phone |
| `calls-20250617115238.xml` | 0 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 2 | call records shared with calls-20250614222456.xml |
| `calls-20250617120719.xml` | 0 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 2 | call records shared with calls-20250614222456.xml |
| `calls-20250617122400.xml` | 0 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 2 | same stamp as an sms backup of that phone |
| `calls-20251021220238.xml` | 0 | vault/v1/Court & Legal Project/Communication Data | 1 | same stamp as an sms backup of that phone |
| `calls-20251023002238.xml` | 0 | vault/v1/Projects/TheBigOne/TraceIQ/Junkyard/Source_A_Root_Folder/TO_BE_DELETED/04_Utilities/Data_Converters/XML_Converter | 2 | same stamp as an sms backup of that phone |
| `calls-20251023002238.xml` | 0 | vault/v1/ZIP archives/TraceIQ-main/04_Utilities/Data_Converters/XML_Converter | 1 | same stamp as an sms backup of that phone |
| `calls-20251023002238.xml` | 0 | vault/v1 | 1 | same stamp as an sms backup of that phone |
| `calls-20251024002251.xml` | 0 | vault/v1/Projects/TheBigOne/TraceIQ/Junkyard/Source_A_Root_Folder/TO_BE_DELETED/04_Utilities/Data_Converters/XML_Converter | 2 | same stamp as an sms backup of that phone |
| `calls-20251024002251.xml` | 0 | vault/v1/Court & Legal Project/Communication Data | 1 | same stamp as an sms backup of that phone |
| `calls-20251024002251.xml` | 0 | vault/v1/ZIP archives/TraceIQ-main/04_Utilities/Data_Converters/XML_Converter | 1 | same stamp as an sms backup of that phone |
| `calls-20251025163316.xml` | 0 | vault/v1/Projects/TheBigOne/TraceIQ/Junkyard/Source_A_Root_Folder/TO_BE_DELETED/04_Utilities/Data_Converters/XML_Converter | 2 | call records shared with calls-20251023002238.xml |
| `calls-20251025163316.xml` | 0 | vault/v1/Court & Legal Project/Communication Data | 1 | call records shared with calls-20251023002238.xml |
| `calls-20251025163316.xml` | 0 | vault/v1/ZIP archives/TraceIQ-main/04_Utilities/Data_Converters/XML_Converter | 1 | call records shared with calls-20251023002238.xml |
| `calls-20251025190230.xml` | 0 | vault/v1/Projects/TheBigOne/TraceIQ/Junkyard/Source_A_Root_Folder/TO_BE_DELETED/04_Utilities/Data_Converters/XML_Converter | 2 | same stamp as an sms backup of that phone |
| `calls-20251025190230.xml` | 0 | vault/v1/ZIP archives/TraceIQ-main/04_Utilities/Data_Converters/XML_Converter | 1 | same stamp as an sms backup of that phone |
| `calls-20251025190230.xml` | 0 | vault/v1 | 1 | same stamp as an sms backup of that phone |
| `calls-20251102230302.xml` | 0 | vault/v1/Court & Legal Project/Communication Data | 1 | same stamp as an sms backup of that phone |
| `calls-20251107221923.xml` | 0 | vault/v1 | 1 | same stamp as an sms backup of that phone |
| `calls-20251108002222.xml` | 0 | vault/v1/Court & Legal Project/Communication Data | 1 | same stamp as an sms backup of that phone |
| `calls-20251109022643.xml` | 0 | vault/v1/Court & Legal Project/Communication Data | 1 | same stamp as an sms backup of that phone |
| `calls-20251110002243.xml` | 0 | vault/v1 | 1 | same stamp as an sms backup of that phone |
| `calls-20251111021737.xml` | 0 | vault/v1/Court & Legal Project/Communication Data | 1 | same stamp as an sms backup of that phone |
| `calls-20251112002237.xml` | 0 | vault/v1/Court & Legal Project/Communication Data | 1 | same stamp as an sms backup of that phone |
| `calls-20251113002238.xml` | 0 | vault/v1 | 1 | same stamp as an sms backup of that phone |
| `calls-20251114003446.xml` | 0 | vault/v1 | 1 | same stamp as an sms backup of that phone |
| `calls-20251115033009.xml` | 0 | vault/v1 | 1 | same stamp as an sms backup of that phone |
| `calls-20251116033314.xml` | 0 | vault/v1/Court & Legal Project/Communication Data | 1 | same stamp as an sms backup of that phone |
| `calls-20251117003110.xml` | 0 | vault/v1 | 1 | same stamp as an sms backup of that phone |
| `calls-20251121161401.xml` | 0 | vault/v1 | 1 | same stamp as an sms backup of that phone |
| `calls-20251122002301.xml` | 0 | vault/v1 | 1 | same stamp as an sms backup of that phone |
| `calls-20251123004747.xml` | 0 | vault/v1 | 1 | same stamp as an sms backup of that phone |
| `calls-20251124172740.xml` | 0 | vault/v1/Court & Legal Project/Communication Data | 1 | same stamp as an sms backup of that phone |
| `calls-20251126065531.xml` | 0 | vault/v1/Court & Legal Project/Communication Data | 2 | same stamp as an sms backup of that phone |
| `calls-20251129001151.xml` | 0 | vault/v1 | 1 | call records shared with calls-20251023002238.xml |
| `calls-20251203231638.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20251204002238.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20251205003517.xml` | 0 | vault/v1 | 1 | call records shared with calls-20251023002238.xml |
| `calls-20251206203434.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260101091123.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260103085358.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260105063120.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260106173142.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260107080510.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260109012758.xml` | 0 | vault/v1 | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260110021338.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260114174544.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260120180722.xml` | 0 | vault/v1 | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260129121900.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260310152137.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260312053802.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260524020958.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260524134346.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260529100503.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260529201939.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260531043653.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | same stamp as an sms backup of that phone |
| `calls-20260601045856.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260602200741.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260604015524.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260606075804.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260607220223.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260814064153.xml` | 0 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260814075010.xml` | 0 | vault/v1 | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260815020803.xml` | 0 | vault/v1 | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260817184817.xml` | 0 | vault/v1 | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260831101648.xml` | 0 | vault/v1 | 1 | call records shared with calls-20251023002238.xml |
| `calls-20260912155315.xml` | 0 | vault/v1 | 1 | call records shared with calls-20251023002238.xml |
| `sms-20250703043427.xml` | 265 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20251021220238.xml` | 803 | vault/v1/Court & Legal Project/Communication Data | 1 | sent MMS FROM address |
| `sms-20251023002238.xml` | 804 | vault/v1/Court & Legal Project/Communication Data | 1 | sent MMS FROM address |
| `sms-20251025190230.xml` | 812 | vault/v1/Court & Legal Project/Communication Data | 1 | sent MMS FROM address |
| `sms-20251102230302.xml` | 987 | vault/v1/Court & Legal Project/Archive | 1 | sent MMS FROM address |
| `sms-20251109022643.xml` | 1,050 | vault/v1/Court & Legal Project/Archive | 1 | sent MMS FROM address |
| `sms-20251112002237.xml` | 1,090 | vault/v1/Court & Legal Project/Archive | 1 | sent MMS FROM address |
| `sms-20251113002238.xml` | 1,096 | vault/v1/Court & Legal Project/Archive | 1 | sent MMS FROM address |
| `sms-20251114003446.xml` | 1,108 | vault/v1/Court & Legal Project/Archive | 1 | sent MMS FROM address |
| `sms-20251115033009.xml` | 1,258 | vault/v1/Court & Legal Project/Archive | 1 | sent MMS FROM address |
| `sms-20251116033314.xml` | 1,258 | vault/v1/Court & Legal Project/Archive | 1 | sent MMS FROM address |
| `sms-20251117003110.xml` | 1,259 | vault/v1/Court & Legal Project/Communication Data | 1 | sent MMS FROM address |
| `sms-20251121161401.xml` | 1,259 | vault/v1/Court & Legal Project/Communication Data | 1 | sent MMS FROM address |
| `sms-20251126065531.xml` | 1,259 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | sent MMS FROM address |
| `sms-20251206203434.xml` | 1,327 | vault/v1/moved/Evidence/SMS Backup and Restore | 1 | sent MMS FROM address |
| `sms-20260101091123.xml` | 960 | vault/v1 | 1 | sent MMS FROM address |
| `sms-20260103085358.xml` | 1,334 | vault/v1 | 1 | sent MMS FROM address |
| `sms-20260105063120.xml` | 1 | vault/v1 | 1 | same stamp as a calls backup of that phone |
| `sms-20260106173142.xml` | 430 | vault/v1 | 1 | sent MMS FROM address |
| `sms-20260107080510.xml` | 9 | vault/v1 | 1 | sent MMS FROM address |
| `sms-20260110021338.xml` | 110 | vault/v1 | 1 | sent MMS FROM address |
| `sms-20260114174544.xml` | 1 | vault/v1 | 1 | same stamp as a calls backup of that phone |
| `sms-20260310152137.xml` | 310 | vault/v1 | 1 | sent MMS FROM address |
| `sms-20260312053802.xml` | 517 | vault/v1 | 1 | sent MMS FROM address |
| `sms-20260524020958.xml` | 4 | vault/v1 | 1 | sent MMS FROM address |
| `sms-20260524134346.xml` | 1,339 | vault/v1 | 2 | sent MMS FROM address |
| `sms-20260529100503.xml` | 1 | vault/v1 | 1 | same stamp as a calls backup of that phone |
| `sms-20260529201939.xml` | 17 | vault/v1 | 1 | sent MMS FROM address |
| `sms-20260531043653.xml` | 112 | vault/v1 | 1 | sent MMS FROM address |

**Only outside vault-v1** (26)

| File | MB | Where (first copy) | Copies | How assigned |
|---|---|---|---|---|
| `calls-20250616002313.xml` | 0 | casevault/SourceCorpus/_Incoming/Messages with Katrina/SMS backup | 1 | call records shared with calls-20250614222456.xml |
| `sms-20250615033115.xml` | 525 | casevault/SourceCorpus/_Incoming/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20250615033115.xml` | 525 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20250615033115_DUPLICATE.xml` | 525 | casevault/SourceCorpus/_Incoming/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20250616141926.xml` | 1,981 | casevault/SourceCorpus/_Incoming/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20250616141926.xml` | 1,981 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20250616141926_DUPLICATE.xml` | 1,981 | casevault/SourceCorpus/_Incoming/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20250617122400.xml` | 2,752 | casevault/SourceCorpus/_Incoming/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20250617122400.xml` | 2,752 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20250617122400_DUPLICATE.xml` | 2,752 | casevault/SourceCorpus/_Incoming/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20250625003512.xml` | 61 | casevault/SourceCorpus/_Incoming/Messages with Katrina/SMS backup | 2 | sent MMS FROM address |
| `sms-20250703043427.xml` | 265 | casevault/SourceCorpus/_Incoming/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20250703043427.xml` | 265 | casevault/SourceCorpus/telephony/sms-backup-restore/8103535467 | 1 | sent MMS FROM address |
| `sms-20250703043427_DUPLICATE.xml` | 265 | casevault/SourceCorpus/_Incoming/Messages with Katrina/SMS backup | 1 | sent MMS FROM address |
| `sms-20251024002251.xml` | 811 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/Court & Legal Project/Communication Data | 1 | sent MMS FROM address |
| `sms-20251107221923.xml` | 1,050 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/Court & Legal Project/Archive | 1 | sent MMS FROM address |
| `sms-20251108002222.xml` | 1,050 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/Court & Legal Project/Archive | 1 | sent MMS FROM address |
| `sms-20251110002243.xml` | 1,057 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/Court & Legal Project/Archive | 1 | sent MMS FROM address |
| `sms-20251111021737.xml` | 1,073 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/Court & Legal Project/Archive | 1 | sent MMS FROM address |
| `sms-20251122002301.xml` | 1,259 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/Court & Legal Project/Communication Data | 1 | sent MMS FROM address |
| `sms-20251123004747.xml` | 1,259 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/Court & Legal Project/Communication Data | 1 | sent MMS FROM address |
| `sms-20251124172740.xml` | 1,259 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/Court & Legal Project/Communication Data | 1 | sent MMS FROM address |
| `sms-20251126065531.xml` | 1,259 | casevault/SourceCorpus/telephony/sms-backup-restore | 1 | sent MMS FROM address |
| `sms-20251203231638.xml` | 1,327 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/moved/Evidence/SMS Backup and Restore | 1 | sent MMS FROM address |
| `sms-20251204002238.xml` | 1,327 | intake/_quarantine/superseded-sms-backups/v1/vault/v1/moved/Evidence/SMS Backup and Restore | 1 | sent MMS FROM address |
| `sms-20260129121900.xml` | 1,339 | intake/_quarantine/superseded-sms-backups/v1/vault/v1 | 1 | sent MMS FROM address |

## +18102959302: Matt Salem, 2022

**In vault-v1** (3)

| File | MB | Where (first copy) | Copies | How assigned |
|---|---|---|---|---|
| `calls-20221104021809.xml` | 1 | vault/v1/Evidence/Call data/SMS | 3 | same stamp as an sms backup of that phone |
| `calls-20221104024324.xml` | 1 | vault/v1/Evidence/Call data/SMS | 4 | call records shared with calls-20221104021809.xml |
| `sms-20221104024709.xml` | 2,414 | vault/v1/Evidence/Call data/SMS | 2 | probable: same date and backup run as sms-20221104021809 (8102959302); Katrina Kinzel 8102959303 in every MMS |

**Only outside vault-v1** (3)

| File | MB | Where (first copy) | Copies | How assigned |
|---|---|---|---|---|
| `sms-20221104021809.xml` | 4 | casevault/SourceCorpus/_Incoming | 3 | sent MMS FROM address |
| `sms-20221104024709.xml` | 2,414 | casevault/SourceCorpus/_Incoming | 1 | probable: same date and backup run as sms-20221104021809 (8102959302); Katrina Kinzel 8102959303 in every MMS |
| `sms-20221104024709_DUPLICATE.xml` | 2,414 | casevault/SourceCorpus/_Incoming | 1 | probable: same date and backup run as sms-20221104021809 (8102959302); Katrina Kinzel 8102959303 in every MMS |

## +18102689630: Katrina Kinzel, her phone, Nov 2024 and Feb 2025

**In vault-v1** (3)

| File | MB | Where (first copy) | Copies | How assigned |
|---|---|---|---|---|
| `calls-20241124083648.xml` | 1 | vault/v1/Evidence/Phone Records/Messages with Katrina | 4 | same stamp as an sms backup of that phone (probable) |
| `calls-20250218025955.xml` | 0 | vault/v1/Takeout/salemnma/Drive | 2 | same stamp as an sms backup of that phone |
| `sms-20250218025955.xml` | 1,775 | vault/v1/Evidence/Call data/SMS Backup & Restore Data | 2 | sent MMS FROM address |

**Only outside vault-v1** (2)

| File | MB | Where (first copy) | Copies | How assigned |
|---|---|---|---|---|
| `calls-20250218025955-82d718a5a9b9242a.xml` | 0 | casevault/SourceCorpus/_Incoming/Context_Files/$Folder10000024E | 1 | same stamp as an sms backup of that phone |
| `sms-20241124083648.xml` | 1 | casevault/SourceCorpus/_Incoming/Context_Files/Strategy_Core | 1 | probable: the one number in every MMS (no sent MMS in the first 16 MB) |

## Unassigned: Not determined

**In vault-v1** (2)

| File | MB | Where (first copy) | Copies | How assigned |
|---|---|---|---|---|
| `calls-20250625003455.xml` | 0 | vault/v1/Evidence/Phone Records/Messages with Katrina/SMS backup | 3 | not determined: no sent MMS, no matching stamp |
| `calls-20250703043408.xml` | 0 | vault/v1 | 3 | not determined: no sent MMS, no matching stamp |

**Only outside vault-v1** (5)

| File | MB | Where (first copy) | Copies | How assigned |
|---|---|---|---|---|
| `calls-01381541821ec781.xml` | 0 | casevault/SourceCorpus/_Incoming/Context_Files/$Folder10000024E | 1 | not determined: not well-formed (invalid token): line 1, column 0 |
| `calls-20250614222456-01381541821ec781.xml` | 0 | casevault/SourceCorpus/_Incoming/Context_Files/$Folder10000024E | 3 | not determined: not well-formed (invalid token): line 1, column 0 |
| `calls-20250703043408-23da038f7f300498.xml` | 0 | casevault/SourceCorpus/_Incoming/Context_Files/$Folder10000024E | 1 | not determined: not well-formed (invalid token): line 1, column 0 |
| `sms-20250625003512-82d718a5a9b9242a.xml` | 61 | casevault/SourceCorpus/_Incoming/Context_Files/$Folder10000024E | 1 | not determined: no sent MMS, no matching stamp |
| `sms-backup.xml` | 0 | _system/source-preservation/r2/nexus/proffer/test-fixtures/probata-test-20260912 | 1 | not determined: no sent MMS, no matching stamp |

