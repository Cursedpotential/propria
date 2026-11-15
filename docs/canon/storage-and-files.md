# Storage and file conventions

> **DRAFT — awaiting Matt's approval; not in force.**
>
> _Byline: Claude Code · Opus · 2026-11-15 (canonical draft)_
>
> **In force today:** `docs/OWNER-RULES.md` (Intake boundary 2026-11-13; Catalog and index; Storage is B2), ADR-0101 §2 and §4 as amended, Container Studio `home.py`, `listing.py`, `unity.py` (git HEAD).

## 1. Standing rules

| Rule | Source |
|---|---|
| Primary storage is B2; servers hold nothing; every process streams, no staging copies in `/tmp` or on local disk | [owner 2026-11-11 11:26–11:31] |
| SurrealDB's own database files are the one server-disk exception, backed up to B2 | [owner 2026-11-11] |
| Unity Catalog `casevault.index.files` tracks every copy; no managed storage, everything external | [owner 2026-11-08/09; 2026-11-09 15:06–15:10] |
| Folders and prefixes never decide what counts; judge a file by content, hash and provenance | [owner 2026-11-05 11:41, hard rule] |
| Moves copy, verify, then delete the old copy; packages move whole, containers move whole | [owner 2026-10-31; 2026-11-09 12:44–12:47] |
| Nothing is locked or sealed; originals may be set read-only as a plain storage setting | [owner 2026-11-09] |
| Reference and legal documents go to the vault's reference or case-law section, embedded and searchable, with no intake | [owner 2026-11-14 14:56–15:13; corrected 2026-11-15 15:37] |
| AI-chat extractions are derived works; a related derivative goes in its container and package. There is no unconditional shared home: "It depends. On what it is." | [owner 2026-11-14 14:52, 15:14; 2026-11-15 15:37] |

## 2. B2 prefixes (bucket `salem-data`)

| Purpose | Prefix | Source |
|---|---|---|
| Container home | `vault/propria-containers/<ctr_id>/` | [owner 2026-11-13 14:32]; Matt 2026-11-14 16:30 (review G); `listing.HOME_ROOT` |
| Unity volume holding all containers | `casevault.placement.vault` at `s3://salem-data/vault` | Matt 2026-11-14 16:30 (review G); `unity.py` |
| Unity file index | `s3://salem-data/propria/unity/files` | [owner 2026-11-12 status] |
| Source material containers are built from (not homes) | `consignatio/casevault/`, the old vault | [owner 2026-11-11] |
| Brain file store | `propria-containers/.brain/context/<sha256>` | Brain `propria/STORAGE.md:7` (plan `IDENTITY.md`) |
| SurrealDB and archive backups | `db_backups/`, `cleanup-archive/<host>-<date>/` | [owner 2026-11-03] |

**OPEN: the prefixes disagree, and two records cite the same 2026-11-09 ruling for different paths.** The newer 11-13 and 11-14 records read as `vault/propria-containers/`, but Matt confirms:

| Claim | Where | Date |
|---|---|---|
| Three volumes; containers at `s3://salem-data/propria-containers`, vault at `s3://salem-data/propria-vault` | OWNER-RULES "Status, 2026-11-12", citing the ruling of 2026-11-09 18:06–18:12 | 11-09 ruling |
| Containers at `s3://salem-data/vault/propria-containers/<ctr_id>/` | `home.py` docstring, citing the ruling of 2026-11-09 17:54–18:12 (same window); `listing.HOME_ROOT` | 11-09 ruling |
| Containers at `vault/propria-containers/<ctr_id>/` | OWNER-RULES Intake boundary | 11-13 |
| One volume `casevault.placement.vault` at `s3://salem-data/vault` | Matt 2026-11-14 16:30 (review G); `unity.py` | 11-14 |
| Brain bytes under `propria-containers/.brain/` (no `vault/`) | Brain `STORAGE.md` | before 11-15 |
| "Case vault" layout of nine domains under `consignatio/casevault/` | `modules/Consignatio/LEVEL-2-ARCHITECTURE.md`, auto-memory `casevault-is-the-home-root` | 10-02 / 09-21 |

## 3. Inside a container home

| Path | Holds | Source |
|---|---|---|
| `.propria/` | All metadata: container spec and manifest, each package and its manifest | [owner 2026-11-14 14:31:07–14:31:41] |
| `.propria/container.yaml`, `manifest.json` (written last), `inventory.parquet` | Container record, manifest, published Parquet inventory | `home.py` |
| `.propria/packages/<package_id>/package.json` | Pointer to the package manifest | `home.py` line 137 (its docstring still says `package.yaml` + `manifest.json`: drift) |
| `.propria/placements/<plan_id>/publication.json` | Move receipt | `placement.py` |
| `<package folder>/` | Every package gets its own folder, even a single directory; "just an identifier pointer file in the subs" | [owner 2026-11-14 14:32, 14:39, 16:02] |
| package folder content | original ZIP, its uncompressed folder, attachments folder (dependent or context-only items) | [owner 2026-11-14 15:47] |

## 4. JSON-first copies

| Rule | Source |
|---|---|
| Every extracted or derived record gets a JSON copy in the Case Vault on B2, is ingested into SurrealDB and exposed through SurrealFS; the catalog keeps them in sync | [owner 2026-11-14 16:23–16:24] |
| Format: JSONL | [owner 2026-11-14 16:25] |
| Real created files (PDF and such) go to the case vault in their proper place; AI-derived text goes to the SurrealDB document store | [owner 2026-11-14 15:47] |

`docs/planning/json-first-durability-20261114.md` (untracked) is **not** canon: it leans to one JSON object per file against "jsonl", uses the retired `propria_platform` and `analysis` namespaces, and names folders with pre-target terms (`assertion/`, `event_candidate/`, `evidence_relation/`). [Claude·new] Folder names under a container follow `vocabulary.md` kinds once Matt approves them.

## 5. Names

| Thing | Rule | Source |
|---|---|---|
| Package name | Matt types or edits it; a preview may show "unresolved"; nothing derived without his approval | [owner 2026-11-14 15:07; 2026-11-15 06:52] |
| Name examples Matt gave | `chatgpt_export_date`, `chatgpt_chrome_exports`, `matt_smsxml_date`, `katrina_smsxml_date`; `AI_Chats` container | [owner 2026-11-14 14:40–14:44]. Examples, not an enforced pattern |
| Name suggestions | Version two: suggest names from discovered metadata; Matt edits and approves | [owner 2026-11-14 15:08; 2026-11-15 10:38] |
| Original filenames | Kept; distinct export occurrences kept apart by package folders | [owner 2026-11-13 23:21] |
| AI chats | One container, folders by service then account, one package per export | [owner 2026-11-13 23:21] |
| Stable IDs | Internal IDs (`ctr_…`, `pkg_…`) never change on rename | [owner 2026-11-13 23:21] |
