# Superindex rebuild plan

> _Byline: Claude Code · Opus 5.5 · 2026-11-01. Proposal; nothing here has started. All counts read live on ovh-files on 2026-11-01._

## What exists

| Item | Count | State |
|---|---|---|
| Catalog, current listing | 2,454,452 objects, 5.66 TB, 738,773 distinct SHA-1 | Kept; listed 2026-10-28 |
| Documents indexed | 6,051 | Parquet survives on `/data/consignatio/volumes/superindex` |
| Chunks | 482,261 rows, 447,730 distinct | Parquet survives, indexed 09-22 to 10-15 |
| Vectors, `text_nim` (2048-d) | 447,730, about 4 GB | Parquet survives, all status `ok` |
| Publish ledger | 135,873 chunks | Rows the ledger says reached Weaviate; those objects were cleared 10-30 |
| Message collections | 0 | Not in these Parquet files; all surviving chunks are `document` kind or unlabelled |

- The index never covered the whole drive: about 6,000 of 2.45 million objects.
- 363,515 chunk rows (75%) come from `consignatio/_quarantine/scrambled-20261002`.

## Step 1: restore search from the surviving files (no re-embedding, no B2 reads)

| Option | What | Trade-off |
|---|---|---|
| **A (default)** | Republish the 135,873 ledger chunks to Weaviate with the existing publish stage. Move the ledger aside first, because it would otherwise skip them | Fastest, no new code beyond limiting to that set. About 1.1 GB of raw vectors in Weaviate's 4 GiB cap. Keeps Superindex on a store that is retiring |
| B | Republish all 447,730 | About 3.7 GB of raw vectors, so the cap must rise. Mostly the scrambled quarantine |
| C | Load into SurrealDB instead | Matches the store direction, but needs new write and read code and has no proof at this size |

Milvus is possible but shares the host and store with agent memory, and case search is kept separate from development material.

## Step 2: index all of B2 (owner, 2026-11-01: "all of b2 except source files and real junk")

Scope is bucket `salem-data`, the only B2 bucket in the catalog: 835,760 objects, 2.55 TB. The R2 buckets are out.

**Left out, as read so far:** source code, compiled and build files, dependency folders (`node_modules`, `.git`, `.venv` and similar), `cleanup-archive/`, `db_backups/` and `consignatio/_system/`. Quarantine folders stay in, because their labels aren't trusted. Reading "source files" as source code is an assumption for the owner to confirm; it does not mean `casevault/SourceCorpus`.

**What's left:** 390,346 unique objects, 2.38 TB.

| Type | Unique files | Size | Handling |
|---|---|---|---|
| Text documents | About 113,000 | 114 GB, of which XML message exports 86 GB | Extract, chunk, embed |
| Archives | About 29,000 | 1.73 TB (zip 1.7 TB) | Contents unknown; list members first |
| Images | About 205,000 | 221 GB | OCR and embed |
| Video and audio | About 18,600 | 153 GB | Not built: needs transcription |
| Other and databases | About 23,000 | 195 GB | Sort after the pilot |

**Rough size for text documents alone (upper bound, from measured chunks per MB):**

| Set | Chunks | Raw vectors | Embedding at the measured 61,000 chunks an hour |
|---|---|---|---|
| Text documents other than XML exports | About 24 million | About 200 GB | About 16 days |

- `/data` on ovh-files has 117 GB free, and the host has 22 GB of memory, so this doesn't fit as a normal in-memory vector index.
- SMS XML size says little about text, because attachments are embedded in the file. A 2.83 GB export holds 3,291 messages. `raw_duck.msg_events_20260918` holds about 105,500 distinct messages from 37 SMS exports, so the 86 GB of XML is a small part of the text and doesn't scale by size.
- A filename date is the backup date, not the message date. Message dates come from `raw_duck.msg_events_20260918` where the file is covered, because sampling 8 windows of a file understated its range.
- Carved XML files stay out of the first chunk. They stay in the catalog unless a readable byte-identical copy exists; the ones checked match a named export's header but differ in size, so they aren't byte-identical.

**Pilot first:** run the relevance and entity passes on a bounded slice with an SMS XML, a zip and mixed documents, writing Parquet only and embedding nothing. It measures how much the rules remove, overlap between backups, zip contents, entity counts and rates.

**Thinning rules (owner, 2026-11-01; applied before any model decision):**

1. Anything before February 2018 doesn't need indexing.
2. Strictly work-related material doesn't need indexing.
3. Only material about the entities the owner selects gets indexed.

**Pass order (owner, 2026-11-01):**

1. Relevance by date and work: rules 1 and 2 remove what doesn't qualify.
2. Entity pass (NER) over what's left: writes names, numbers and addresses with the files and messages they appear in. No vectors and no search index.
3. Owner review: the owner picks the relevant entities and merges aliases.
4. Index only what mentions a selected entity.

Pass 2 starts on a decent chunk rather than everything (owner, 2026-11-01), because the entities from that chunk will likely narrow the candidates. The rest is then matched against the owner's selected names and numbers, with the full entity pass only on a sample of non-matches to catch anyone missing from the list. The chunk is one good Facebook export, one good Google Takeout, three SMS XMLs (one from 2022, one from 2024, and a small one from late 2024 or early 2025 off Katrina's phone) and the contact lists (owner, 2026-11-01), which should set most of the rules. Results are labelled by whose device they came from.

Images get indexed too (owner, 2026-11-01), including attachments embedded in SMS XML. The existing image stage is off by default, doesn't handle HEIC, and publishes to Weaviate, which is retiring.

**Classification rules:** the owner's rules for messages, documents and images are kept in one place, the catalog skill's `references/classification.md` in the `propria-plugins` repository (`case-bible/skills/cb-catalog`).

**Containers and packages (owner, 2026-11-01):** an export is a flagged container and each kept thread a flagged package, so they can go through import into the Intake catalog. A container moves as one whole, and packages are analyzed from within it. The Intake catalog reuses the Superindex's indexes and vectors to save room. Flags exist for the Facebook export; the import and the reuse are not built.

**Faces (wanted, not built):** the options are a face step that stores vectors only on the thinned images (default), or running Immich or PhotoPrism. Immich and PhotoPrism have old volumes on ovh-files (1.9 GB and 13 GB) but no containers.

The three XMLs, chosen by the owner 2026-11-01: `sms-20221104024709.xml`, `sms-20250218025955.xml` and `sms-2024-11-24.xml`. The Facebook export and Google Takeout are not confirmed yet.

**Stores (owner, 2026-11-02):** the catalog in `raw_duck` in `casebible` on `casebible-pg` is the Superindex. It is separate and sits before the platform, so its tables live there. The case index moves to SurrealDB, and small tables like aliases are projected there.

**Naming (owner, 2026-11-01):** anything that's part of the Superindex gets the `si_` prefix so it isn't deleted by accident. The prefix drops when a table reaches SurrealDB. These tables get copied, merged or joined into the Intake catalog when ready.

Keeping the results of pass 2 means an entity added later needs no second read of B2. The extractor is not chosen; Probata's entity extraction code is the first place to look.

How these are read until the owner corrects them:

- "Doesn't need indexing" means the catalog entry stays and no text or vectors are stored. Originals are untouched.
- Rule 1 uses the date of the content, not the upload or listing date. Message exports are filtered per message, because a recent backup can hold older messages. Files with no usable date stay in.
- Rule 2 leaves out only what is clearly work and nothing else. Mixed or unclear files stay in.
- A decision model handles what the rules can't settle from metadata, using a small sample of each file, and every decision is recorded with its reason so it can be overruled. The receipts `superindex-cheap-decisions-*-20261015` are to be read first as possible earlier work.

The size estimates above are from before these rules. Their effect is unmeasured.

**Store options after the pilot:**

| Option | What | Trade-off |
|---|---|---|
| **A (default)** | Keyword search on everything, with vectors on a chosen part | Fits current hardware; the rest has no meaning-based search |
| B | Vectors on everything, with more disk and memory | Complete, but adds hardware cost and weeks of embedding |
| C | Compressed or smaller vectors | Far less storage, but lower recall, and smaller vectors mean re-embedding |

## Step 3: messages

Message search needs its own rebuild, from the originals through the message parsers, not from these files. Separate plan.

## Decisions for the owner

1. Store for step 1: A (default), B or C.
2. 10-29 rule: legacy processing output must not appear as search results. Restoring this index conflicts unless these hits count as reference and are labelled with their 10-15 date (default).
3. The cloud branch's 10-31 rule says to leave Superindex's Weaviate data and code alone until the owner handles it. Choosing A or B is that handling; the cloud agent needs telling.
4. Keep the 15-minute cycle off until the cloud plan's rescan-loop issue is settled (default).

## Proof for step 1

Object count in Weaviate matches the set; a known query returns hits through `/chunks/search` and through the `propria-search` plugin; each hit's `vault_key` opens its original.
