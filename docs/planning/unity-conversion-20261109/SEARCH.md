# Search: what it is, where it stops, and the pieces

> _Byline: Claude Code · Fable 5.2 · 2026-11-10. Find-1..9 are built (each piece marked DONE below); the 2026-11-16 scopes section is the current state. Written on his direction of 2026-11-10 02:38. Every ruling below is quoted from the record; the pieces and their order are Claude's and are his to change._

## Where search sits

Matt, 2026-11-10 02:36 (in the C2 chat): "Use search to find files. To create. Containers. Which contain packages which are files or directories. Once the containers are created, they can be worked. Eventually they can also be consolidated and moved as a sorting process."

Matt, 2026-11-10 02:38: "The search needs to be finished and defined. Before we move on to. Utilizing the search in. Container studio or intake or anything else. We have to start at the beginning of the workflow and work our way down. And we need to do it in smaller fucking pieces and functions."

So search is the first step. Container Studio, intake and the platform do not use it, and are not worked on, until it is finished.

## What search is (Matt's rulings; nothing new)

| Point | Matt's words | When |
|---|---|---|
| Why it exists | "I just want all of the files searchable and indexed. I don't really fucking care how. I want all of my B-2 files and my local files and stuff, if possible, if there's already a record of it fucking searchable. So that when I go through intake I can easily find the files I'm fucking looking for, make containers and make and fucking add packages" | 11-09 10:54 |
| It is a function over one store | "Search as a function. And I guess let's go with surreal." | 11-09 10:47 |
| Before intake: vectors | "No full text or semantic on pre-intake. … I just want search over the vectors. Easy vector search." | 11-09 13:02 |
| Before intake: file names | "FILENAME SEARCH IS GOOD" | 11-09 13:02 |
| Nothing is normalized before intake | "my intention was never to have all the normalized messages until after intake. When I wanted them like indexed or searchable, I just figured we would search the fucking vectors." | 11-09 11:14 |
| Derived works | "I still want them indexed. Just the pre-intake search doesn't find them." | 11-09 12:58 |
| The stored vectors are reused | "And two was already supposed to be done. 47 times I've said that." (two = reuse the existing vectors) — **superseded 11-10 04:29–04:37**: "so we reembed", on Google Colab, "whatever open model we want or free model" (an Ollama model). Model not chosen; whether the 447,730 existing vectors are kept is not stated. Find-1/Find-2 build on the existing vectors until that is decided. | 11-09 13:04; 11-10 04:29–04:37 |
| The Superindex | "Superindex is retiring." | 11-10 02:18 |
| After intake (not this work) | "Full-text and semantic search at the platform level, once intake is done, is appropriate." It is the same thing as the index of containers and packages. | 11-09 13:00, 13:01 |

## Where search stops (boundaries already on record)

- **It finds files and says where each one is.** It does not read, parse or normalize what is inside them, and it returns no parsed text (11-09 11:14, 13:02).
- **It changes nothing.** It does not create a container or a package, move a file or run a detector. Membership belongs to Container Studio and registration and placement to Unity (root `AGENTS.md`, Product ownership, owner 11-09 12:40).
- **No type of source is shut out.** Type is a label and a filter, never an exclusion (root `AGENTS.md`, owner 2026-10-31).
- **A folder or path never hides or down-ranks a file.** `_quarantine`, `_backup` and the like count the same as anything else (owner 2026-11-05 11:41).
- **Every copy is kept and shown.** Duplicates are linked, not dropped (`SYSTEM-BOUNDARIES.md`, Intake's workflow and eligibility).
- **Being found is not evidence.** Case search never includes Docstore or development material (`SYSTEM-BOUNDARIES.md`, owner 2026-10-11).
- **It reads the vectors in SurrealDB and the file list in Unity.** It does not call the Superindex service, PostgreSQL `si`, Weaviate or the vault mount. This line is Claude's, drawn from "Superindex is retiring", "search as a function" over one store, and Weaviate being retired for the platform.

## Where it stands today (checked live, 2026-11-10 about 03:45 EST)

- **Vectors:** 447,730 are in SurrealDB `propria.index.chunk`, each with its file locations. No search uses them yet.
- **What they cover:** 5,797 files. The B2 listing (`si.si_bucket_objects_current`) has 2,454,452 files, 738,773 of them unique by SHA-1, 5.66 TB. Across every source, `si.si_copy` lists 5,020,594 copies and `si.si_content` 1,212,844 unique contents; those two were counted, not broken down.
- **The search route that is live** (`GET /api/intake/discovery/search` on the Platform API, code in `modules/Probata/probata/modules/workbench/api/app/`):
  - File-name search works. It reads a PostgreSQL copy of the listing made in September (`si.si_intake_catalog_fs_20260917`, 1,567,456 rows).
  - Its other two modes ("contents" and "hybrid") call the old Superindex service, which answers from Weaviate. A live search for "snapchat" returned nothing.
- **Unity:** it holds the ten volumes and no list of files.

## The pieces, in order

One function each. Each is checked live before the next one starts. Nothing downstream starts until Find-7 is done.

| # | Piece | Its one job | Done when (live) | Needs from Matt |
|---|---|---|---|---|
| Find-1 | Words to a vector | Turn the words typed into a vector with the same model as the stored ones (`nvidia/nemotron-3-embed-1b`, 2,048 numbers). | One live call returns 2,048 numbers. | Nothing |
| Find-2 | Vector search | Given a vector, return the nearest stored ones from `propria.index.chunk`, each as file locations and a score. No text. | A live search returns file locations. | Nothing |

**Find-1 DONE (2026-11-10 ~08:50 EST, verified live).** No new code: the function already existed — `server/core/llm.py` `embed()` through the LiteLLM proxy, which serves the model as `embedding/nvidia/nvidia/nemotron-3-embed-1b`. One live call returned 2,048 numbers. Found while checking: `input_type="query"` and no `input_type` produce *different* vectors (asymmetric model); against the stored set, no-`input_type` queries score closer (0.54–0.64 vs 0.77+), so the stored side was most likely embedded without it — use none until the re-embed decides both sides.

**Find-3 DONE (2026-11-10 ~09:57 EST, verified live).** Matt approved the PLAN-v2 §4 shape at 09:45. The one files table exists: Delta table at `s3://salem-data/propria/unity/files`, registered in Unity as `casevault.index.files` (EXTERNAL DELTA, new schema `casevault.index`), loaded from `si.si_bucket_objects_current` with nothing re-scanned — 2,454,452 rows in, 2,454,452 read back through the location Unity returned. One writer per table (the load job). Claude's calls inside the approved shape: `hash` is two columns (`sha1`, `md5` — r2 rows carry only md5); `media_type` derived from the file extension; `modtime`/`last_seen` stored as strings for now; `file_id` = sha256 of `provider:bucket/key`; `original_location` = `current_location` at load. Local files are still not in it (no listing identified; open item below stands).

**Find-2 DONE (2026-11-10 ~08:55 EST, verified live).** Search as a function, literally: `DEFINE FUNCTION fn::vector_search($embedding, $limit)` in SurrealDB `propria.index` — KNN over `chunk_hnsw` (K 100, EF 100), returns locators (path, filename, sha1, source) and cosine distance, no text. Since 2026-11-12 it also returns `id` and `files` (rename-stable catalog keys from `propria.index.chunk_file`), and the Workbench shows the file's current path (`docs/receipts/2026-11-12-vector-index-reshape.md`). Live: "Katrina Kinzel Facebook messenger conversation" → FB inbox JSONs, a Google Voice text export and the FB export for 18102689630 in 394 ms warm (3.6–4.5 s cold). Callable by any client of the database; the route (Find-6) will call it through one Python function.
| Find-3 | The file list in Unity | One table that lists every file, loaded from the listings that already exist. Nothing is re-scanned. | The table reads back through Unity with the same counts as its source. | The table's shape (open since 11-09) |
| Find-4 | File-name search | Match names and paths in that list. | A live search for a name returns its files from the Unity list. | Nothing |

**Find-4 DONE (2026-11-10 ~10:50 EST, verified live).** One function, `name_search(pattern, limit)`: asks Unity for `casevault.index.files`' location, scans the Delta table there (deltalake + pyarrow, read-only, on ovh-files), matches the pattern case-insensitively against `key` (path + filename), returns provider/bucket/key/size/sha1/media_type and the total count. Live: `sms-20250617122400.xml` → all 8 copies across r2 quarantine/raw/sorted (every copy shown, none hidden by its folder), 5.1 s; `katrinakinzel` → 36,692 matches, 3.7 s. Scan is a full pass over the 2,454,452 keys — fine at this size; an index can come later if the route needs it faster.
| Find-5 | One search function | Take the words and the kind (vectors, file names or both), call Find-2 and Find-4, return one list in one shape. | One live call returns both kinds. | Nothing |

**Find-5 DONE (2026-11-10 ~11:02 EST, verified live).** The function now lives in the API code: `modules/Probata/probata/modules/workbench/api/app/service/search_core.py`, `search(words, kind, limit)` — the vectors side embeds through LiteLLM (no `input_type`) and calls `fn::vector_search`; the names side scans `casevault.index.files` at the location Unity returns; both sides return one row shape `{match, score, path, filename, sha1, size, media_type, source}`, run concurrently for "both". Config is the new `search_*` block in `app/config/settings.py` (secrets in files, re-read per call; the surreal-case login is `propria_admin` — the leftover `fct` root login was removed live on 2026-11-10 (Matt: "fct … period")). Live: `search("Messages with Katrina", "both", 6)` → 12 rows, both kinds, 4.1 s (6 vector rows d≈0.66, 6 name rows from the Katrina phone-records folders). Written by a Sonnet subagent on Claude's brief; live-verified twice (subagent, then orchestrator's one-call both-kinds run). Vector rows carry no size/media_type (locators don't store them). The route (Find-6) wires this behind `GET /api/intake/discovery/search` and sets the settings on the deployed app, which also needs `deltalake==0.22.3` + `pyarrow` added to its requirements.
| Find-6 | The route | `GET /api/intake/discovery/search` calls Find-5. The path through the Superindex service and Weaviate is removed. | The live route answers with no read of the Superindex service, PostgreSQL `si` or Weaviate. | Nothing |

**Find-6 DONE (2026-11-10 ~12:27 EST, verified live on the deployed app).** The route takes `kind` (vectors/names/both; the old `mode` values are mapped) and calls `search_core.search` only — the Superindex/Weaviate bridge (`search_index`, `_upstream`, `/neighbors`, `INTAKE_DISCOVERY_INDEX_URL`) is removed from discovery, and retrieval's old graph resolve answers 410. Live through the Workbench door: `?q=Messages+with+Katrina&kind=both` → 8 rows, both kinds; legacy `mode=filename_substring` → 200 in 4.6 s. Deploy notes: the image installs `modules/Probata/probata/requirements.txt` (deltalake added there, pyarrow stays 26.0.1); `deploy/exec.yaml` carries the `SEARCH_*` env, mounts `/data/probata/secrets/search/{litellm-key,surreal-case-pass}`, reuses `casebible-b2.json` for the names side, and defaults `LITELLM_BASE_URL`/`LITELLM_API_KEY_FILE` to the tailnet door — both were EMPTY in the live container before this, so the Workbench's model features were unconfigured until now. Legacy surfaces that still read PG `si` (`/tree`, unit lookups) are outside Find-6 and unchanged. API suite on the desktop: 1,093 passed; the one failure is the env-missing `casebible_index` module, pre-existing.
| Find-7 | The Search card | Show the results and open a file from one. | A search on the live page opens a file. | Nothing |

**Find-7 DONE (2026-11-10 ~18:35 EST, verified on the live page).** The Search workspace is live at `/search` (sidebar entry): names and meaning lanes side by side with their own counts, errors and Load more; the coverage note; meaning rows collapsed per file; a copies-by-hash inspector (`GET /api/intake/discovery/copies`); and Open file through the existing source reader on the live `b2-salem-data` root. Live check in the real browser: searched "Messages with Katrina" (both lanes answered), selected a meaning row (URL keeps q/sel/lane), clicked Open file — the page looked up the missing size through the copies route (59,340,052 bytes), the reader preview answered 200, and the content URL streamed bytes (206, text/html). The opened bytes are scrambled because that copy sits in `scrambled-20261002` — the reader faithfully serves what is stored. Not in this piece: r2 copies have no reader (plain note shown), the found-files tray waits for Container Studio's receiving side, the embedded Studio door and the grep lane (Find-9) come later. UI built by a Sonnet subagent on the orchestrator's brief; routing/nav wired and verified by the orchestrator.

**Find-7 shape decided (Matt, 2026-11-10 11:50, refined 12:05): Option D on base B, in both places.** A dedicated Search workspace (B's two lanes + copies inspector, URL-kept position) with the collect-and-send-to-Studio tray (waits until Container Studio can take a list of locations), AND the same search function embedded in Container Studio / the old Sources tab "for its ease" (Matt 12:05: "It can be. Both."). Scoped ugrep (Find-9) is an option within it. Not built yet; Find-6 comes first.
| Find-8 | Vectors for the rest | Files with no vector get one: usable files only, each unique content once. Size, cost and time are stated first. | Counts match what was approved. | How to run it (his open item on renting a GPU) |
| Find-9 | Grep mode (Matt, 11-10 09:48: "run that as another search mode"; 09:51: "ugrep") | Content grep over a **bounded scope only** — a named folder, container or file list — run on ovh-files next to the data with **ugrep** (Matt's pick: archive/compressed search built in via -z, fuzzy search, PDFs/docx through its --filter converters) streaming from B2. Refuses an unscoped run: the corpus is 5.66 TB and grep reads every byte it searches. DuckDB is the variant for structured files (CSV/JSON/Parquet). | A live ugrep over one named folder returns matching files and lines. | Nothing |

**Find-9 DONE (2026-11-10 ~18:55 EST, verified live).** ugrep 7.5.0 installed on ovh-files (zlib/zstd/7z/tar/zip via -z, pcre2jit). The tool is `modules/Probata/probata/scripts/find9_bounded_grep.py`: lists the named scope first and REFUSES before reading anything when the scope is empty or exceeds the caps (500 files / 512 MiB default, stated in the refusal); files stream `rclone cat` → ugrep, nothing lands on disk. Live: empty scope → refused rc 2; scope `db_backups/surrealdb/fct-archive-20261109/` (3 files, 11.3 MiB) for "Katrina" → 3 matching lines with file and line number (the court record `Matthew S. Salem v Katrina Kinzel, 2025-53985-DC` among them) in 5.0 s. Not wired into the route or the Search page yet — that is the grep lane the Find-7 options doc left for later, scoped by folder.

Find-8 does not hold up Find-1 to Find-7. Until it is done, vector search reaches 5,797 files and file-name search reaches all of them.

## Open, not decided

- **The shape of the file list table.** PLAN-v2 §4 proposes one row per file with: file id, bucket, key, B2 version, size, hash, media type, current and original location, read-only, last seen.
- **Local files.** His words are "my local files and stuff, if possible, if there's already a record of it". Which existing listings count has not been set out.
- **"The vectors carry no text."** PLAN-v2 §4 marks this as Claude's reading of the 11-09 13:31 direction. The vectors were loaded that way.
- ~~**Where the words get turned into a vector.** No existing function for it has been located yet.~~ Answered 11-10: `server.core.llm.embed()` via LiteLLM (see Find-1 above).
- **Speed.** The nearest-neighbour query on the index takes 0.13 to 1.4 seconds. A full count takes 1 to 3 ms since the `chunk_count` index (2026-11-12; it took 346.5 s before). Since 2026-11-12 the vector side also resolves each hit's current path through the catalog, which reads the whole `casevault.index.files` Delta table each time. A `kind=vectors` call now takes 6.4 to 9.5 s end to end. The fix belongs to the catalog writer: sort the table by `original_location` and `sha1`, or add a lookup table (`docs/receipts/2026-11-12-vector-index-reshape.md`). The suggested HNSW cache change still needs a restart of the SurrealDB that Docstore and Container Studio share.
- **Image vectors.** 28,733 rows for 39 images were not moved.

## The shared search module and its four scopes (2026-11-16)

Matt, 2026-11-16 09:24–09:40: one search module on the Unity index, four scopes named by stage, "Everybody can call it", and "I want one built and one shared". Find-1..9 above is that module; it was extended in place, not rebuilt (Claude Code · Opus 5.5 · 2026-11-16):

| Scope | What it filters to | State |
|---|---|---|
| `file_system` (default) | every file in `casevault.index.files` | live as before |
| `platform` | files container placement registered: the newest `cs_audit` `placement_publication` record per container in Container Studio's store (SurrealDB `container_studio`/`workspace`), written by `PlacementStore.publish` at the end of `ContainerPlacementWorkflow`; each receipt member's source key, container destination and sha1 match catalog rows | built; one publication exists (chatgpt container `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`, 2026-11-13, 1 file), and its files come back (devbox, 2026-11-16) |
| `analysis` | files Matt approved into analysis | **STUB**: 501, no analysis-approval record exists yet |
| `evidence` | files promoted to evidence | **STUB**: 501, the evidence database does not exist |

- **Callers:** Workbench `GET /api/intake/discovery/search` (identity door); every module and agent `GET /v1/search`, `/v1/search/copies`, `/v1/search/status` on the Platform API (tailnet, no identity). Container Studio's `WorkbenchSearchClient` uses `/v1/search`. MCP: `modules/tool-runner/register_unity_search.py` registers `unity-search*` tools in ContextForge's Search server (written, not applied).
- **Platform vectors:** only the placed files' stored chunks are ranked, exactly (cosine over the chunks whose `propria.index.chunk_file` row has a member's sha1 or B2 key), not the approximate top 100 of the whole index. The chatgpt zip has no stored vectors, so it has no vector rows.
- **Speed (measured on the devbox 2026-11-16):** `fn::vector_search` costs about 2 s per hit (5 → 10.1 s, 20 → 38.6 s, 100 → 202 s), so the existing route's `kind=vectors&limit=100` times out at 120 s (502, also on the deployed route). Not changed here: the fix is in the SurrealDB function or its `chunk_file` lookup, a live-store change for the owner.

## Where this converges (Matt, 2026-11-10 16:27)

Once containers, packages, files and the project's documents all live as documents in the one model — SurrealFS's `file` table with its built-in hybrid search (`fn::sfs_hybrid_search`: full-text + vector, permission-filtered, in the schema itself) — the search processes stop being divided: "searching the file system will be searching the container store. And vice versa." Refined (16:29): the big pre-intake index — the Superindex replacement, the Unity file list plus the vectors — stays; it is how files are found to build containers. But **once a container is created**, its contents are on the model and every search feature arrives free, together: full-text, semantic, hybrid, the same for the filesystem view and the container store. Platform search becomes easy at container creation, not at some later indexing step. The Find-1..9 pieces are the working bridge until that lands (Doc-1..7 brings Container Studio onto the model; the queued refactor brings Docstore onto it).

## Not part of this

Container Studio, containers, packages, detectors, the Brain work step, search after intake, and consolidating or moving files.
