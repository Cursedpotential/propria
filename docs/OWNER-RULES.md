# Owner rules: product, data and storage

> ## ⛔ HARD RULE — DETECT, RECOMMEND, STOP. FILES STAY WHOLE AND STAY WHERE THEY ARE.
>
> _Matt's rule, restated plainly at his request (2026-11-17 06:06). This box goes in every agent file, note and docstring that touches detectors, containers or packages. His original words are in Engram and in `docs/planning/intermediate-intelligence-20261113/OWNER-ANSWERS-20261116.md`. Claude Code · Fable 5.2 · 2026-11-17._
>
> **Three words, one meaning each**
>
> | Word | Meaning |
> |---|---|
> | Candidate | What a detector recommends. It is not a package and not a container. |
> | Container | A working set that Matt created. |
> | Package | A candidate that Matt adopted into a container he created. One set of dependent files, kept whole. |
>
> **The order never changes**
>
> 1. A detector matches a pattern and suggests a candidate. Then it stops.
> 2. Matt looks at the candidate, fixes it if it is wrong, creates the container and puts the package in it.
> 3. Only then can the package be hashed, indexed, processed and moved.
>
> No step runs before the one above it. Only Matt does step 2. Before step 2 the file has not been touched and nothing is recorded about it except the suggestion.
>
> **A detector does exactly this, then stops**
>
> 1. Looks for a file-name pattern, a file type and a structural pattern (for example: this is an SMS Backup & Restore XML).
> 2. When the pattern matches, suggests a candidate package, and the larger candidate container it may belong to.
>
> **A detector never**
>
> - hashes a file;
> - indexes messages or reads through the records;
> - stores message text, parsed text or chunks;
> - splits a file or extracts anything from it;
> - renames, moves, copies or deletes a file;
> - creates a container or a package;
> - records an approval.
>
> **After Matt has created the container and put the package in it**
>
> - The file is hashed.
> - For a messaging or call file, every message and call is indexed by metadata only: who it is from, who it is to, its timestamp, the export's own message ID where it has one, and a hash of the record. Never the message text. This index is how a later backup of the same device is compared against it.
> - The package can be processed, and it can be moved to the container's home when Matt says move.
>
> **A package**
>
> - keeps its files, folders, ZIPs and folder structure together, exactly as they arrived;
> - keeps dependent files together: a file plus the folders that depend on it (an HTML export and its attachments folder, message JSON and its media, a Facebook thread folder and its media);
> - never shares a file with another package, and a file is never cut into several packages.
>
> **A container** holds the packages of one export or one collection.
>
> | Source | Container | Package |
> |---|---|---|
> | SMS Backup & Restore | The backups of one person's device | One whole XML. Never one per thread. |
> | Facebook | The export | Each thread folder with its media |
> | Google Takeout | The parts of one Takeout, stitched (no byte-joining) | Its files and folders, such as a product folder. Nothing is pulled out of a Takeout. |
> | AI chats | One container for every service | One complete export |
>
> **SMS XML packages**
>
> - The only folder that belongs with the XML is `attachments/`, right next to it. Processing creates it when it decodes the MMS attachments. There is no `.derived/` folder.
> - The viewer files (`sms.xsl`, `sms.js`, the CSS) are parse keys. They are not package members.
>
> **Moving and naming**
>
> - Files are never renamed. A template name goes only on the new folder made for a package or container.
> - A file moves only through the program's fixed route, after Matt approves that move. A model or agent never decides to cut, rename or move anything.
> - Until Matt says moves may start, nothing moves at all. Every file stays where it is in the bucket.
>
> **Splitting, extracting and normalizing happen only in processing**, after Matt has adopted the package.

Matt's current product and data rules, newest wins. Read before any store, catalog, container, storage or pipeline work.

## All data is captured, recorded and kept, always (owner, restated 2026-11-16 19:03)

Matt, 2026-11-16 19:03, verbatim: "ALL DATA IS CAPTURED AND RECORDED AND KEPT ALLWAYS! INCLUDIG FILE META AND MIME DATA IF ITS PDF OR XML I WANT THE EMBEDDED DATA AND !!% TIMES THROUGH THIS PROCESS IVE SPECIFICALLY SAID THAT ALL THE FUCKING SMS BACKUP AND RESTORE DATA EVERY GODDAMN FIELD IS EXTRACTED AND PUT IN THE DATA BASE!!! WE HHAVE A NORMQALIZED TABLE THAT IS THE BASICS TO MORE EASILY REASSEMBLE PLATFORM HOPPED CONVOS BUT ALL DATA ALWAYS !!!"

- **Every field of every SMS Backup & Restore record (sms, mms, parts, addresses, call log) is extracted into the database.** No field is dropped, and no field lives only inside an opaque `native` blob.
- **File metadata and MIME data are captured for every file:** filesystem dates, MIME type, sizes, hashes.
- **Embedded data is extracted:** PDF metadata and embedded content, XML attributes and embedded attachments, EXIF and similar (see also 2026-09-14 file-engine acceptance: "all filesystem dates, embedded EXIF").
- **The normalized table is the basics only.** It exists to make reassembling platform-hopped conversations easier. It is not a replacement for the full record.
- Applies to every lane and every review gap. A proposal that lists "fields to add" is wrong in kind: the rule is all fields.
- **Earlier statement of the same rule:** D-136, 2026-09-02 (`modules/Probata/probata/docs/DECISION_LOG.md:327`): "Ensure that every last bit of data is extracted. Don't modify the messages and the timestamps. Let me do what the fuck else I want. That's all it is." Matt says he has given this order many times; search the conversation logs (Engram, `docs/transcripts`, DECISION_LOG) before proposing any field subset.

## Messages go straight into analysis, not through the Brain (owner, 2026-11-16 13:43–16:34)

_Recorded by Claude Code · Opus 5.5 · 2026-11-16 from `docs/planning/intermediate-intelligence-20261113/ANALYSIS-DISCUSSION.md` (Matt's words relayed by Micah). Stage-1 decisions M1–M3 and M5 there._

- **Messages (SMS/MMS XML) land in the analysis tables; the Brain is for Matt's AI chats.** Matt, 13:43: "the normalized messages are going to go straight into analysis because there's patterns that we have to find the same with like the Geo data that'll go straight into analysis". 13:46: "we're just going to normalize messages straight into the analysis side the geodata is already in the analysis tables and all of that bypasses the brain system anyways the brain system is supposed to mimic my experience". 15:54: "I don't want to make the brain all noisy … I know we're going to dump it directly into the analysis tables just so it doesn't have to physically move".
  - Still open (Matt): "maybe we can use the brain to filter out the noise I don't know" (15:54, before his 16:30 answer below), and "we may decide down the road to send certain message threads through the brain system we might set up a second brain I don't know yet" (13:49).
- **Matt picks the conversations that go to analysis, in the SBV preview.** Matt, 16:33: "the xmls are full phone dumps and I don't need to put everything in it there's personal things work things there is junk there so we're going to have to do an intermediary step to filter noise but that doesn't necessarily go through the brain it's just that while it's an sbv being previewed I need to be able to select the individual conversations to export to analysis but like for the most part it'll be whole conversations and just excluding certain conversations that won't be relevant".
- **Selections carry forward by conversation partner.** Matt, 16:34: "conversation partners that have been identified as relevant should be automatically selected the next round hopefully as we go there will be less and less human involvement".
- **The noise filter is Matt's relevance decision.** Matt, 16:30: "The noise filter is me deciding what is actually relevant and leaving the rest behind when we move into analysis". Micah's reading: neither a model nor a rule set decides it.
- **Court documents we create are never evidence.** Matt, 15:29: "In a court document that we create in the chat would never be evidence anyways it might be a document that I use it might be a brief or a motion but it's not evidence we have to make sure that we use evidence very carefully that word".
- The detailed design of message analysis (lead-up windows, cycles, mismatch search, apology pairing) is stage 2 (Matt, 13:52, 14:18).

## Cumulative SMS backups: keep the one complete file, remove the pure duplicates

_Matt's rule (2026-11-16 02:08–02:14, 15:58, 16:29–16:31; confirmed 2026-11-17 06:07–06:08), restated plainly at his request. His original words are in Engram and in `docs/planning/intermediate-intelligence-20261113/ANALYSIS-DISCUSSION.md`. Claude Code · Fable 5.2 · 2026-11-17._

**The situation.** Matt's own phone made a full backup every day or two. Each backup repeats everything in the one before it and adds the new messages. So there are many files: one holds everything, and the rest are duplicates of part of it.

**The rule.**

1. Once Matt has created the container and put the backup in it, every message and call in the backup is indexed by metadata only: who from, who to, timestamp, the export's own message ID where it has one, and a hash of the record's original bytes. Never the message text.
2. Two records are the same message when their metadata matches and their record hashes match.
3. An older backup is a pure duplicate only when every single record in it is found, by hash, in a newer backup from the same device.
4. A pure duplicate is proposed to Matt for removal. If an older backup holds even one record the newer one lacks, it stays.
5. No message is ever lost. Keep the most complete original, and keep any file that holds something unique.
6. Only one copy of each message is normalized per side of a conversation, however many backup files hold it.

**Limits.**

- This applies only between backups of the same device. The same message seen from another person's device is a different record, lives in a different container, and is never treated as a duplicate.
- Only Matt's own device has these repeating backups. Katrina Kinzel's material exists as single copies and is always kept.
- A removed file keeps its catalog record and metadata, marked superseded. B2 keeps the old version until Matt deletes it.
- Removal is a proposal that Matt approves, then a verified move. Code never deletes on its own, and nothing moves until Matt says moves may start.

## AI chats: one container, service/account folders, one package per export

_Owner ruling, 2026-11-13 23:21 EST. Recorded by Codex. Engram:
`conv__x6_T-HIfBqUvDXzeweEU`. This is the target assembly rule, not a deployment receipt._

**All AI-chat services belong in one working container. Within it, organize exports
by service, then account. Each complete export is one package.** This includes
ChatGPT and the other AI-chat services; a service, account or individual export
does not require another working container.

Keep the original export file whole, together with any dependent companion files
that belong to that export. A ZIP is the original package file; its conversations
and archive members are not additional adopted members. Conversation decoding and
splitting happen during later processing. Keep the real-file detectors, signatures
and account signals for discovery and assembly.

Service/account folders organize packages inside the same container. Preserve the
account identity from source evidence or the owner's selection; unresolved accounts
remain explicitly unresolved for review. Preserve distinct export occurrences and
original filenames; a package folder can keep an export's companions together and
avoid collisions with another export having the same filenames.

The proposed readable collection name is `AI Chats`, with a home such as
`vault/propria-containers/ai-chats/`. These literal names and the existing ChatGPT
container's reuse/rename/home migration remain part of the assembly review. Keep its
stable internal ID if it becomes the collection container; do not create a duplicate
as a side effect of changing a label. No source relocation is recorded by this rule.

This supersedes older AI-chat directions to create a working container per platform
or account, or to make each internal conversation a package. Detector-generated
candidate groupings remain discovery findings; they are not automatically created
working containers. The container/package/processing boundaries below still apply.

## Intake is the boundary: discovery first, container document store after intake

_Clarified at Matt's direction, 2026-11-13 14:27–14:32 EST. Codex · GPT-6 · 2026-11-13. This section makes the existing rules explicit; it is an architecture contract, not a claim of deployed behavior._

**Before intake, find source files. After intake, process packages in containers and expose their documents and derived works together through SurrealFS. Do not apply the post-intake document-store model to the pre-intake corpus.**

| Boundary | Before intake: source discovery | After intake: container document store |
|---|---|---|
| Membership | Catalog entries, search hits and detector candidates are not adopted container members. | Matt creates a working container and adopts packages through Container Studio. Processing operates on those packages. |
| Original files | B2 source objects remain at their source locations; local-source discovery does not authorize copying originals onto a server. Unity catalogs file occurrences and locations. | Once the container exists, its member packages can start consolidating into the new container-vault prefix `vault/propria-containers/<ctr_id>/`, still in B2, to sort and clean up storage. This can happen while assembling the container, before processing or closing it. Membership references current locations until placement completes. |
| Parsing and retained text | No normalization of the corpus, retained parsed text, readable extracted chunks or summaries in the pre-intake index or in a parallel B2 extraction store. Detector metadata, statistics and fingerprints for package assembly remain permitted. | Normalize, extract and chunk the selected package. Retain results as container/package-linked data, with exact source version and processing generation. |
| Search | Shared vectors and locators in `propria.index`, plus filename/path discovery. No pre-intake full-text search; exclude derived works from this scope. A legacy table named `chunk` does not authorize retaining its text. | Hybrid full-text and semantic search over containers, packages, documents and derived works. Reuse the shared vector index with membership/scope links; intake does not require copying or re-embedding existing vectors. |
| Document-store view | An indexed file is not thereby a processed document in a container. A mount or filesystem listing does not change its intake status. | The container is a top-level SurrealDB document; packages are their own records read back nested through it. SurrealFS exposes the same container contents at `/containers/<ctr_id>/<package>/…`. Originals, extracted chunks and derived works are accessible in that one logical view. |

**Logical document store and physical bytes are separate responsibilities.** SurrealDB holds the native records, relationships, membership links, normalized data and searchable representations. B2 holds file content under the existing placement rules, including derived file payloads under `vault/propria-containers/<ctr_id>/`. Post-intake chunk text may have a B2-backed payload, but it must remain registered, linked and readable through its container/package document store and SurrealFS. A loose B2 chunk file is not a substitute for that document record; a locator-only database is not the full post-intake document store. This clarification does not order a migration of existing native records to B2.

**SurrealFS is the unified access view, not permission to process everything before intake and not a requirement to mount live database files on B2.** File content streams from/to B2 without server-disk staging copies. The database engine's own files and indexes are the explicit server-disk exception already recorded below, with backups in B2; that exception does not authorize server-local originals or extracted-file copies. Physical mounts, engine versions and runtime compliance require their own live verification.

**Required boundary:** discover files → create a working container and adopt packages. From there, two operations are available independently: **consolidate member packages into the new B2 container vault to sort and clean storage**, and **process adopted packages into linked normalized/derived records**. Consolidation need not wait for processing or closing; processing need not wait for consolidation. The container/SurrealFS view exposes members from creation and adds results as they are produced. Creation, adoption or a storage move alone does not mean processing completed. Context → analysis → evidence is a separate downstream stage distinction; consolidation is neither analysis nor evidence promotion.

**Consolidation is a B2 placement change, not a new storage provider.** The container vault uses the distinct `vault/propria-containers/<ctr_id>/` prefix in the same B2 storage. Preserve whole packages and source identity, verify destination copies and update location references through the existing placement workflow. This architecture clarification authorizes no particular source deletion or bulk cleanup operation. It supersedes any wording below that could be read as requiring files to wait until container closing before they can move.

This boundary governs the broad “SurrealDB holds chunks and derived works” and “everything is visible through SurrealFS” statements below: retained processed content belongs to the post-intake container scope. Existing vectors can support discovery without carrying parsed source text into that scope.

## Recorded owner rules and dated status

- **Modular, swappable, one shared schema set, memory-safe and streaming (owner, 2026-11-15 15:44; 2026-11-14 00:11).**
  - "Everything should be modular. Things should be swappable. Formats should be swappable or editable. Schema should be easily swappable or added. Detectors and templates and extractors and parsers should all share the same schemas and templates and things. Everything needs to be memory safe. Everything needs to stream as much as possible. Needs to be Go or Rust, Java or something. If it is Python, it needs to make sure that it's… double check to be memory safe."
  - Earlier, 2026-11-14 00:11: "My preference would be memory safe with JavaScript or Rust or Go. But if it's Python and it's going to be a smaller file and there's no risk of memory issues, still stream it."
  - Meaning:
    - One registry of formats and schemas, which detectors, templates, parsers and extractors all read.
    - A new format or schema is added or edited as data, not hard-coded.
    - Every step streams.
    - Go, Rust or another memory-safe language comes first. Python is allowed only where it streams and its memory use is checked.

- **One engine: Go wraps the Python steps (owner, 2026-11-16 09:32–09:33, relayed verbatim by the E1 session):** "I WANT ONE ENGINE." "Go is supposed to work in concert and wrap the Python processes to keep it memory safe. That was supposed to be how it went."
  - Meaning (E1 session's application): the one engine is the Go Proffer worker; every workflow and Activity is registered there. A Python step is a Go Activity that runs Python as a memory-capped child process per call (sibling: `engine/nativeextraction.PythonProducer`). No Python Temporal worker for new work; the platform Python worker in `proffer-worker` is legacy, to be retired. The Brain stays its own TypeScript service, called by the engine.
- **The engine is an agent that runs the whole process (owner, 2026-11-16 10:34–10:35, relayed verbatim by the E1 session):** "I never said no. Loops. That was your rule." "I want that agent to run the whole process. Remember the Go engine was basically supposed to be merged with a langchain agent, so that the whole SBV intake process workflow melded and formed into a langchain agent instead."
  - Meaning (E1 session's application): the Go engine is a langchaingo agent. It loops over containers, then packages in order, then files, and calls every tool, in any language, as an Activity. Matt's pause decisions (P1–P3) still come only from Matt. The earlier "no batch orchestration" line in E1 was an agent's rule, not his; E1-ENGINE-DESIGN.md is updated (`28ba0ab1d`).
- **One feature per capability; no overlapping functionality (owner, 2026-11-16 10:44–10:45, relayed verbatim):** "Incorporate our logic and processes. We need to keep stuff separate. That's fine, but we don't need to have overlapping functionality. Basically, most of that functionality can be built [as] features." "Fully reconcile that."
  - Reconciled with the toolbox rule (2026-10-02, "a collection of tools so that no matter what comes up, we have a tool for it"): different tools for different needs stay; the same capability built twice in our own code does not. Each capability is one engine feature, which may use several libraries as its engines. Worked example: `REPAIR-TOOLS-INVENTORY.md` "Overlaps, reconciled" (`bd2c3780c`).
- **Agents start flows; three things stop at Matt (owner, 2026-11-16 11:13–11:14, relayed verbatim):** "You should be able to start a flow. Just container creation, package membership and final commit to stores stops at me." "Program the mechanics."
  - Meaning (E1 session's application): agents start flows under their own authenticated Keycloak identity (no header assertion). Run output stays held as a draft until Matt's authenticated decision publishes it (the final commit). Container creation, package membership and renames happen only through an approved Container Studio proposal or Matt's own session. Enforced in code; no UI in this step.

- **Time and hindsight: tri-temporal labels and a query filter, nothing else (owner, 2026-11-15 14:26–14:27).**
  - There are no "walks", no "as-lived walk" process and no walk steps. Matt removed the idea because it keeps confusing agents.
  - "We have a Tri temporal system that will allow us to run agents. With or without hindsight, based on a query filter, that's fucking it."
  - "The only thing that needs to happen is proper Tri temporal fucking labeling. Accurately. And fucking proper graph labels."
  - **The mode is horizon delta [owner 2026-11-15 14:28]**: "Horizon Delta I. Believe is the the correct mode that we are looking for." It is the query-time comparison described in `modules/Probata/probata/AGENTS.md` ("The horizon-delta analysis agent"): what was knowable at a point in time against what is known now, with the difference as the result. It runs over the time labels and nothing else.
  - The hindsight flag lets an agent, a filter or a DuckDB query later pull together everything Matt marked as a thing for down the road.
  - Build no walk workflow, walk memory, walk mode or walk-shaped store. Older documents that describe one are superseded. Full statement: `modules/Probata/probata/docs/AS-LIVED-HINDSIGHT-USE-CASE.md`.
  - **AI chats are dated by the chats, not by the file (owner, 2026-11-16 22:15–22:19 EST).** Matt's words, verbatim from the main session's log (`874cc2e7-…jsonl`, voice dictation as sent; **[Claude]** "munitions" is probably the dictation of "metadata"):
    - 22:15: "One thing that's going to be important here, hopefully you're you've extracted like the days and times and everything. Of the individual chats. But it might be relevant for. Trying to place. Events in time on a on a spectrum, you know. And evaluate what I knew and when and things. To not even look at the file date for these types of things. For the AI chats, especially the export. The whole export. But to look at the individual chats might be a little more important."
    - 22:16: "The munitions still be recorded, as you know. The provenance state or whatever, you know when it got created that should still be there. But when it comes to creating an individual events. It needs to extract the date that's alongside it also."
    - 22:16, a separate message after it: "And even then, that may or may not. Add new relevance. May have been talking about it on Friday, May 4th 2024, but referencing something that happened in 2023."
    - 22:19: "Remember, her messages don't. We're in another chat working out all of this shit, so. Just get things detected. Get the information recorded as far as dates and stuff so that. That's provisionally ready and just fucking stop the workflow there." The main session added that discovery was progressive over about nine months and that the hindsight horizon is settled later, in another chat.
  - Meaning (task datesfix's application, built 2026-11-16, not deployed):
    - The file's own date stays recorded as provenance (`file_created_at`: when the file or copy was written) and is never proposed as when anything in an AI chat happened or became known.
    - The P1 proposal of an AI-chat file carries `content_dates`, read from the parsed records: each conversation's create and update times and its first and last message times, each marked with its source. `discovered_at` is proposed provisionally from the chats' own first and last message times.
    - A message without its own time stays undated; it is never given its conversation's time.
    - An event or claim keeps its own time apart from the time of the message that mentions it. The design already says so: a claim's `occurred_at` is when it was said; for a recollection, `told_at` against `refers_to_time` (`VOCABULARY.md` §2; `WORK-PRODUCTS.md` row 8 and the P3 list). Code: `modules/Probata/probata/modules/engine/packageprocess/content_dates.go`.

- **Containers and packages (owner, 2026-11-09 12:48-12:50; supersedes ADR-0101 §1 "one export as arrived"):** a container holds all of its packages (container → packages → files). It is often one export, but it can be a collection, such as surveillance videos or phone-call audio. Packages exist to keep dependent files together (an HTML export and its attachments folder, message JSON and its media), to label and classify files, to sort out what is relevant, and to reassemble packages that were torn apart in the past.
- **Move to the case vault (owner, 2026-10-31; 2026-11-09 12:44-12:47):** the owner can select a package or container and move it to its home in the case vault. Each file is copied, the copy is verified, and only then is the old copy deleted; a failed verify stops the move and keeps the old copy, with a visible error. Packages move as whole packages and containers as whole containers, never a lone file split off from its package. Nothing is permanently locked: a container is workable from creation, and the move only cleans up and consolidates storage; it is not a lock, a seal, an approval gate or a processing prerequisite. Originals selected as canonical may be set read-only as a plain storage setting, with no hard-coded code that refuses moves. This supersedes ADR-0101 §5 (immutable archives) and the refusal parts of §3.
- **Retired terms (owner, 2026-11-09 12:15, 12:43):** "unit", "accept", "seal", "kit" and "mark" are no longer used. The thing called "kit" is Container Studio (`propria_containerkit` is only its Python package name). Code identifiers that use these words (`IntakeUnitWorkflow`, `ContainerAcceptWorkflow`, `context_unit_catalog`, `si_intake_mark`, `unit_id`) keep their names for now. The owner has not named replacement terms.
- **Stores (owner, 2026-10-31; vectors 2026-11-09):** Weaviate is retired for the platform and Neo4j is dead; don't route new work to them. The vector home is SurrealDB (owner, 2026-11-09 10:47: "let's go with surreal"; native HNSW, no 2,000-dimension cap), so vectors, graph, full-text and derived works live in one store; vectors do not go to PostgreSQL. One shared SurrealDB index serves discovery and containers (owner, 2026-11-09 12:40), so vectors need no move or copy when a container enters the platform. The Superindex's stores (PostgreSQL `si_*`, Parquet `si_datasets`, Weaviate collections) are now SurrealDB; its CocoIndex pipeline has to change and its :8765 service is rebuilt (owner, 2026-11-09 12:13). Embeddings are being redone (owner, 2026-11-10 04:29-04:37: "so we reembed"; latest ruling: on Google Colab with "whatever open model we want or free model", an Ollama model — the model is not chosen, and whether the 447,730 existing Nemotron vectors are kept is not stated). This supersedes, for that work, the 2026-11-09 13:04 reuse rule; outside it, still never pay to re-embed what a kept index already covers. Evidence is SurrealDB-only and currently empty. Only if Surreal can't run an advanced graph algorithm, Kuzu may be added alongside to compute it, with results written back to Surreal. That is a possibility, not a plan.
- **SurrealDB layout (owner, 2026-11-09 14:49-14:54; `brain` namespace 2026-11-11 11:07; supersedes the 2026-10-26 "exactly two namespaces, `intake` and `analysis`"):** one namespace for the platform, `propria`, and a separate `evidence` namespace that stays empty until the owner flags something. Inside `propria`: database `index` holds only the search vectors and locators for all files (the list of every file is in Unity, not SurrealDB), so platform data never mixes with files that are not part of the platform; database `platform` holds containers, packages, membership, working data and derived works. The Brain keeps its own system and tenant databases in a clean namespace of its own, `brain` (placeholder name until the Brain is renamed); it takes its namespace, system database and tenant prefix from settings. Geo data stays in `analysis.geo` as a holding spot until it is verified and tagged with its container and package, then moves into `propria` once. `fct` has nothing to do with the platform (owner, 2026-11-09 19:15): it is archived at `b2:salem-data/db_backups/surrealdb/fct-archive-20261109/`, its root login and namespace are gone from surreal-case (cleanup completed 2026-11-10), and the engine's `surrealsink` defaults and both proffer deploy files point at `propria.platform`. Docstore (`probata.docs`) and agent memory stay outside the platform namespace. The database names are Claude's proposal. Live inventory: `docs/receipts/2026-11-09-surrealdb-layout.md`; how `fct` and the engine were tied together, and the cleanup record: [docs/decisions/2026-11-12-agents-md-history.md](docs/decisions/2026-11-12-agents-md-history.md).
- **Catalog and index: Unity Catalog (owner, 2026-11-08/09; supersedes the 2026-11-04 catalog lines; Engram decision records of 2026-11-09).** All existing catalogs and searching move to Unity ("That's the whole fucking point. Consolidation."). Unity is the layer on top (catalog, directing, lineage); the stores underneath stay independent. Unity is infrastructure, with no placement inside, under or outside the platform.
  - **Authority (owner, 2026-11-09 12:40):** Unity governs registration and placement; Container Studio governs membership decisions and revisions; SurrealDB/SurrealFS holds linked working and derived data.
  - **One implementation (owner, 2026-11-09 11:49, 12:40):** Container Studio is the original and the one implementation of container creation, assembly, membership and lifecycle, with modular detectors. The existing Go/Temporal workflows become its execution and orchestration engine, not a second Intake process. Extraction stays with `PackageProcessWorkflow`. Container Studio assigns one stable ID to each container at creation; check that the existing `ctr_` scheme is deterministic and stable across rescans before adopting it.
  - **Search is a function** over the single index: one chunk-and-vector store, no fan-out to several stores, no separate index per search need (2026-11-09 10:47). This resolves the Superindex / Case Bible text index overlap.
  - **Second catalog for platform code: `platform_bldr` (owner, 2026-11-16 09:41–09:43, relayed by the E1 session).** Matt asked whether Unity can catalog functions, modules and plugins, "not files", and named the catalog "platform_bldr". Created beside `casevault` the same day (Unity id `e56f62dc-9a41-48bf-9645-5522250671d0`, no managed storage, empty). Purpose, as the E1 session applied it: the platform's functions, modules, plugins, workflows, tools and models, never case files. **Loaded 2026-11-16** (bldrindex builder): schema `platform_bldr.code` with three external Delta tables on B2 under `s3://salem-data/propria/unity/platform_bldr/`: `entries` (one row per module, file, function, class, method, Temporal workflow or Activity with its task queue, API route, MCP tool, plugin, skill, command, agent, compose service, Coolify app, database table/view/function, migration and registry; `path:line`, first docstring line, commit), `calls` (call sites to indexed names; Temporal targets resolved by registered name, other calls lexical name matches) and `runs` (commits and completeness counts per run). One writer, `modules/Consignatio/casebible/tools/platform_bldr_index_20261116.py`, run on ovh-files by `platform_bldr_refresh_20261116.sh` from the current `main` of `propria` and `propria-plugins`; it reuses smart-explore's tree-sitter walker and `generate_wiki_inventory.py`. Refresh is a manual run, like the sibling `unity_files_refresh_b2.py`; a schedule would be a Temporal schedule on the Go engine, not decided. The table shapes are the builder's choice, open to Matt.
  - **Hard rule: pull the index first (owner, 2026-11-16 09:44):** "And before working on any function or. Schedule or code or. Feature you pull the fucking index first." ("Schedule" is likely "schema", by voice.) The index is `platform_bldr` (tables in the line above). Pull it with `platform_bldr_query.py "<topic>"` (also `--callers NAME`, `--kind`), run on ovh-files as the docstring of that tool shows, or through the Platform API search with `scope=code` once that is deployed. The first line of every answer names the indexed commit and its age; if the index is older than the code you are touching, say so and also search the code.
  - **Search module and its scopes (owner, 2026-11-16 09:14–09:24):** the platform keeps a search module (search application and platform) built on the Unity index: "We still have an index, but it's through Unity." It is platform-wide: "Everybody can call it" (09:25), so every agent and surface calls the one search module. The Superindex was a different system and is dead (09:18: "Kill the Super index. It needs to just go."). Its scopes are named by stage: File system search (09:24: "Yes, file system search": every file, bulk and unsorted), Platform search (packages adopted into containers, context), Analysis search and Evidence search. Each is the same Unity catalog filtered to the files at that stage. The module is the Find-1..9 search function, shared, not a second one (Matt 09:40: "I want one built and one shared"): `search_core.search(..., scope=...)`, served at the Platform API's `GET /v1/search` (state per scope: `docs/planning/unity-conversion-20261109/SEARCH.md`, 2026-11-16 section).
  - **Two search scopes over the one index (owner, 2026-11-09 12:58-13:02):** pre-intake discovery is vector search plus filename/path search over all B2 and local files, with no full-text search, and it leaves out derived works. The reason: nothing is normalized before intake, because that would mean normalizing a couple of terabytes of data (owner, 2026-11-09 11:14, 19:24). Normalizing happens only on what is in a container. Platform search after intake is hybrid: full-text plus semantic, and whatever other search features are ultimately available (owner, 2026-11-09 19:23), over containers, packages, files and derived works; it is also how a container is found to act on. Derived works are always indexed.
  - **The Superindex is the index of everything Matt has** (B2 and local files, including existing records), and intake search searches it, so files can be found to build containers and add packages (2026-11-09 11:02). Today it does not meet that: about 0.3% coverage, a frozen 2026-10-15 snapshot, no local files.
  - **Standardize first, then Unity:** the current index (PostgreSQL plus Parquet, "basically hacked together") moves to one standardized store, SurrealDB per the vector-home decision, then into Unity (2026-11-09 10:51). Unity tables are Delta Lake; the one existing Parquet table stays an external table (10:52). The index table shape (D-U2) is open.
  - **Volumes (2026-11-09 10:55-11:04):** the external volume is the whole B2 drive; more external volumes for local files and cloud services are an option. Creating a container creates its folder `propria-containers/<ctr_id>/` inside the one external containers volume (no managed volumes; see Status below), holding its manifest, metadata, sidecars and derived data from the start; the container view shows everything in it from the beginning. Member files stay where they are while it is assembled and move into the container's folder when Matt closes and consolidates it (sooner if needed). Closing does not seal it; things can still be added or removed. Derived works stored in SurrealDB/SurrealFS belong to the container's volume. Only usable, relevant data from the old B2 vault is consolidated, not the whole vault.
  - **Status, 2026-11-12: Unity is the catalog.** The file index is the Delta table `casevault.index.files` at `s3://salem-data/propria/unity/files` (one writer: `modules/Consignatio/casebible/tools/unity_files_refresh_b2.py`, run on ovh-files); files moved out of the Git repo are in `casevault.placement.repo_archive_manifest` (`unity_repo_archive_manifest.py`). Volumes `archive` and `vault` were added after the list below. Unity Catalog OSS 0.7.0 runs on ovh-files as Coolify app `unity-catalog` (`qf6nxovmoarcrxaytbxykhk5`, built from `main`, state bind-mounted under `/data/unity-catalog`), API `http://100.91.190.107:8078/api/2.1/unity-catalog`, tailnet only. **No managed storage; everything is external (owner, 2026-11-09 15:06-15:10, restated 17:54).** Catalog `casevault` has no storage root. **Three volumes (owner, 2026-11-09 18:06-18:12), all in schema `casevault.placement`:** (1) `containers` at `s3://salem-data/propria-containers`: all containers, each its own folder `propria-containers/<ctr_id>/` with `.propria/` inside, told apart by that folder and Container Studio's records, not by a Unity volume of its own; (2) `vault` at `s3://salem-data/propria-vault`: the case vault's folder structure with its helper files and indexes, copied from `consignatio/casevault` without the data; (3) everything else in the bucket. Unity refuses a volume on the bucket root, so the third volume is eight registrations, one per existing root folder (`b2_consignatio`, `b2_superindex`, `b2_db_backups`, `b2_propria`, `b2_cleanup_archive`, `b2_server_archives`, `b2_server_staging`, `b2_validation`), treated as one (owner, 18:12). The two new prefixes are the new intake prefixes. **Delta on B2:** B2 rejects the conditional write most Delta clients use (501 on `If-None-Match`), but Delta tables work there with **one writer per table** (two writers at once silently lose a commit). Delta Kernel Java 4.4.1 and Delta Spark 4.4.1 on Spark 4.2.0 both wrote, appended and read back on B2; Spark is acceptable as a dependency (owner, 2026-11-09 20:27) and is the route with the least custom code. Python `deltalake` works only pinned at 0.22.3 with unsafe rename. Test record: `docs/receipts/2026-11-09-delta-on-b2-test.md`; full original text: [docs/decisions/2026-11-12-agents-md-history.md](docs/decisions/2026-11-12-agents-md-history.md). Authorization is off, so the tailnet is the only access control. The old trial install is not a source for anything. The Superindex is retired; do not write to `si`. Open ruling: the index table shape.
- **Storage is B2; servers hold nothing; everything streams (owner, 2026-11-11 11:26-11:31).** Primary storage is B2 and is mounted on the servers as object storage; nothing stays on a server's own disk. Container Studio keeps container data in B2, and derived works stored through SurrealDB/SurrealFS share that same B2 storage space. Every process streams: no staging copies in `/tmp` or on local disks (an export staged in tmpfs filled ovh-files `/tmp` on 2026-11-11); where a tool cannot stream, add a streaming processor rather than a local copy. Containers are document stores in SurrealDB with nested packages, exposed through both the database and SurrealFS (owner, 11:24): one store, each container a top-level document, packages their own records read back nested through it (shape C, owner 13:11), everything created or extracted stored in the store directly and linked to its package and container, SurrealFS overlaying the containers as `/containers/<ctr_id>/<package>/…`, file bytes in B2 under `propria-containers/<ctr_id>/` (confirmed 13:32), and Unity indexing the B2 volumes. The old vault and `consignatio/casevault` are source material containers are built from, not homes. Container Studio discovers, packages and catalogs; processing looks in containers for packages to work (11:16, 11:22). The live SurrealDB database files cannot run on the FUSE mount; they stay on server disk and are backed up to B2, while all file content lives in B2. ovh-files data disk cleanup done 2026-11-11 (88% → 58%; `docs/receipts/2026-11-11-ovh-files-cleanup.md`): moved folders are symlinks into `/mnt/b2/cleanup-20261111/`. _Claude Code · Opus 5.5 · 2026-11-11_
- **Data boundary (owner, 2026-11-04; catalog and vectors updated 2026-11-08/09):**
  - **SurrealDB** holds the actual data (native records, normalized messages, attachments, chunks, vectors, corrections, extracted results) and the derived works (SurrealFS). Every data record carries its container, package, source version and processing generation IDs so it traces to its catalog record.
  - **PostgreSQL** holds process journaling only: processing runs, status, and move and verification receipts.
  - **Parquet** is a published copy, never the catalog: each container's `.propria/inventory.parquet` and dated catalog snapshots in B2 for DuckDB and rebuilds. Today's existing Parquet files are reference until the catalog cleanup sorts them.
  - **Unity** (`casevault.index.files`) tracks every copy, including after intake. The Superindex (`si`) is retired (2026-11-11).
  - Originals stay in B2 with their manifests in the container's `.propria/` folder. Plan: `docs/planning/container-studio-20261104/PLAN.html`.
- **Stage order (owner, 2026-10-31; approval steps 2026-11-11 13:47):** three stages, each step an owner approval. Ingest puts everything into **context** with no gate. The owner approves items into **analysis**, where agents cross-reference, the knowledge graph is built, and timelines and all analysis work happen. The owner approves again to promote into **evidence**, a separate database that is empty until then. AI chats are never evidence. The Brain is the extraction engine for this pipeline (owner 2026-11-11 13:17: it replaces the hand-rolled parsers and knowledge-ingest); its output fills Claims & Knowledge, the Context and Knowledge workbenches, the Timeline and the Graph tab, and its processing and Container Studio's are exposed as OpenAPI-described agent endpoints registered in ContextForge.
- **Model calls (owner, 2026-10-31; Agent Chat choice 2026-11-13):** Agno is retired. The Workbench's model features (copilot, classification, sentiment, repairs, tools) call models through the LiteLLM proxy on the server (OpenAI-compatible). The owner selected TanStack AI and Ant Design X for Agent Chat, with WebMCP page actions, on 2026-11-13 in chat `01a1d764-0e25-7de1-92e6-1b57078cbaf9`; Vercel was planned, not deployed. The chat uses the same proxy. This records the selection; deployment and live acceptance are separate. DuckDB is 2.0 everywhere.
- **One Probata backend (owner, 2026-10-31):** the Workbench is Probata. The Probata Platform API (`modules/Probata/probata/server/`) is the one backend: the Workbench API routes and the Intake (superindex) routes fold into it, giving one Python app and one URL behind the Workbench screen. No relay layer, no service token between them. This supersedes the 2026-09-12 isolation line above for Intake, the Workbench and Probata. Python Activities may still run in a separate worker process from the same codebase.

- Module-local contracts govern product responsibilities. One Git repository does not merge runtime, credential, storage or evidence authority.
- The evidence platform owns accepted evidence.
- Advocatio consumes versioned `LegalSourcePackage` references and retains private strategies and working drafts under its existing contracts.
- Neither a search result nor a draft is an evidence-promotion decision.

_Byline: Claude Code · Sonnet · 2026-11-12 (moved verbatim from root AGENTS.md section Product ownership)_

## Owner corrections, 2026-11-16 23:49 to 2026-11-17 07:10 (reflect, session 874cc2e7)

> _Byline: Claude Code · Fable 5.2 · 2026-11-17. Matt's words are quoted; the rest is application. The code does not yet follow these: see the audit findings (grouping.py:145-160, workspace.py:1118-1150, sms_sets.py:76-88, container_move.py:331-332, cli.py:207-216, forks/sbv/internal/parser.go:35-100)._

- **Packages and package-like things stay whole; nothing in the corpus moves without Matt's explicit instruction (2026-11-17 07:10):** "All packages and. Package like things stay fucking whole. As a matter of fact, you don't fucking move anything without my explicit fucking instruction. Nothing in the corpus gets fucking moved. That's the fucking point of the packages. ... The whole fucking point of the fucking thing the last fucking week is to stop you from destroying my fucking file structures. ... Stop destroying my fucking files."
- **Container, then package (2026-11-16 23:49):** "The container gets fucking created, then the package gets fucking added to it. That's the fucking route. ... You don't change the fucking order. That's why you do things programmatically." Detector output is a candidate, never called or stored as a container or package.
- **A Takeout is not pulled apart (2026-11-16 23:55):** a file ripped out of a Drive Takeout is "antithetical" to a Takeout, "the dead ass opposite".
- **Code never alters his originals (2026-11-17 04:07):** our code created or changed files in his file system; "Make sure it stops fucking doing that." Resource files (`sms.js`, css, `.xsl`): "That's a resource file / It has a different home" and "the parse key and extract key for any other process" (2026-11-16 11:20, 11:22). The `-drive-comments.html` files are undecided (he is looking into them); agents do not inspect or classify them.
- **SBV is the parser and viewer for all human messaging** (13 owner statements, 2026-11-14 to 11-16; "It's the viewing application for every human fucking communication that we have on the fucking system", 2026-11-17 03:56). "SBV DEMOTED 2026-08-02" was an agent's commit: "I never fucking said this." (03:54). The SMS field key is SyncTech's official field page plus the export's `sms.xsl` plus the existing parsers he supplied (`devadvance/sms-backup-reader-2`, `sbr`); nothing hand-rolled.

- **No detectors inside a Takeout; nothing extracted from a Takeout (owner 2026-11-18 08:50, verbatim):** "We will likely break the individual services in the individual packages within one container. Each take out being a single container. Or maybe each accounts? Take outs being a container. With. Each service from each. Account being separate packages. With that being said, you don't run detectors inside of a takeout. Just stop there. Don't extract shit out of my fucking takeouts. That's the rule. Leave it there." The container/package shape is his "likely", not final. Code that breaks it today: `modules/Consignatio/ContainerStudio/src/propria_containerkit/grouping.py:145-164` (SMS and phone passes claim files before the Takeout pass). _Recorded by Claude Code · Fable 5.2 · 2026-11-18._

- **A provisional Takeout is locked from every other detector (owner 2026-11-18 08:52, verbatim):** "Once it's provisionally detected as a takeout. It's locked from potential extraction of other. Services or other detectors. I don't even need to detect it before it's got a lock on it. It's eligible to be re scanned if I decide that it's not a package, not a takeout. But while it's provisionally a takeout. Nothing else scans it." Application (Claude's reading): the lock starts at the provisional Takeout detection, before Matt confirms anything; it lifts only when Matt decides it is not a Takeout, and then the files may be rescanned. _Recorded by Claude Code · Fable 5.2 · 2026-11-18._

- **The one move: package into its container, by an approved workflow switch (owner 2026-11-18 08:54, verbatim):** "Once we decide that, it's. Going to be a container that it is a package. We've created the container in the container root. We've created the metadata folders in the container root. We I decide that it is a package from being a candidate or even is manually select it. And then at that time. With a keypress or with. The aid. Explicit step. It will then be moved. From where it is? Into its package route. Inside the container route. Inside its newly created subfolder with its. Metadata .propriA folder. That is not unsupervised, it is not silent. It is not done by an agent, it is done by a switch which is pre programmed into the workflow which has to be done with approval." Order (Claude's restatement): container root and its metadata folders exist → Matt makes the candidate a package (or selects it by hand) → Matt's explicit step triggers the workflow's programmed move → the package moves whole from where it is into its own new subfolder inside the container root, with its `.propria` metadata folder. No agent, script or other code path moves case files. _Recorded by Claude Code · Fable 5.2 · 2026-11-18._

- **The approval page can be the switch (owner 2026-11-18 08:55, verbatim):** "The approval page can still flip that switch. Can be the switch. But that triggers a. Programmatic workflow step. Not an agent manually running steps." _Recorded by Claude Code · Fable 5.2 · 2026-11-18._

## Owner rulings, 2026-11-16 19:12 to 2026-11-17 05:24 (reflect, session ef369fee)

_Matt's words verbatim; "Application" lines are Claude's reading. Recorded by Claude Code · Opus 5.5 · 2026-11-18 from the session transcript. Design detail: `docs/planning/intermediate-intelligence-20261113/surreal-graph-design-20261116/README.md`._

- **Messaging raw store: only the threads he chose, every field (19:36, verbatim):** "And the raw data is all of the fucking data. Every last … fucking piece of fucking data gets fucking extracted. Service centers fucking. Call … logs fucking inbox status fucking every last bit right down to the unix timestamp." Then: "Only the conversation threads I chose."
- **Raw, then provenance, then normalized (19:35, verbatim):** "we'll just enter the shit raw as is. That will be the processing of it into you know, as being ready is making sure that all of the associations in the Providence are correct. And that can be A different table entirely. They can go on the normalized table or something."
- **A provenance table (19:38, verbatim):** "We should likely have like a provenance table. Where we just. This file is. This person with this alias at this time, with this sender with all of that shit. And then we can project everything into the normalized fucking tables and into the graphs."
- **Unknown numbers stay numbers (19:41, verbatim):** "Placeholder people for unknown numbers. === I mean or you just use the number." Replaces the 2026-10-02 placeholder-person design.
- **One identity table (19:42, verbatim):** "We'll have a table with all of my numbers, and. Her numbers and her aliases and my aliases and that's just that."
- **Reference data is its own permanent category (21:30, verbatim):** "All reference data. You know, things that aren't going to change. Things that aren't necessarily conversations or or fogging evidence or even context, but actual reference fucking data. That is what it is and will remain what it is. I would consider fucking aliases fucking reference data."
- **Reference data is copied wherever it is needed (21:56, verbatim):** "If it needs to be. Copied into the analysis database in order for it to be used there. Then so be it. And then it can be copied into the fucking evidence database, and it can be copied in whatever fucking database that fucking needs to."
- **AI chats are lawyer and therapist transcripts (19:52–19:55, verbatim):** "I was talking to my lawyer and my therapist and those are the transcripts and. We are processing those transcripts. What are those compared to? Human to human? SMS messages with the fucking defendant." "after I found out, I was telling the chats what the fuck happened." "That's why they're not fucking evidence. They create the intermediary fucking work products. They create the claims. They create the fucking list of things that we need to find evidence for." Application: AI chats give the to-prove list, never "when he knew"; the forensic step checks each claim against the corpus.
- **Analysis lives beside geo; the Brain is an extractor (21:53, verbatim):** "you were supposed to build the analysis databases in the analysis database next to the fucking Geo. stuff. That was that was the contract. … The brain is not the analysis function. Brain is basically a. Fancy extractor? For what I learned, how I lived it, what I experienced, what I'm telling the therapists … We haven't designed the analysis functions yet."
- **The Brain takes everything; he decides the noise (21:54–21:55, verbatim):** "The brain takes in everything. I go through. I see what it learned. I decide what's noise and then we move stuff into the fucking analysis tables." "By everything I mean all of the knowledge. That I have given the AIS, OK, my experiences, what I think, my thoughts, the timelines, it gets all of that."
- **From AI chats, only the derivative works go to analysis (2026-11-17 05:24, verbatim):** "The only thing that really goes into analysis. AI chats is the derivative works, the things that we're creating in the. Intermediate fucking creations plan. It's the works. That make it. To the next step. I don't need the fucking chats. The knowledge within them, that's fucking it."
- **Three combinable timelines (19:57, verbatim):** "Both believed. Because that's what I was told, as well as literal. Because it's my own uh, as well as the GPS ones that ended up being hers so that all of those three can be fucking combined."
- **Created works are never removed (19:58, verbatim):** "Why the fuck would they be fucking removed? They get fucking extracted. They get fucking moved into fucking reference. They all have their own place, their own home, but for the legal side."
- **Actual names, not party labels; flag only her devices (2026-11-17 00:00–00:02, verbatim):** "My preference would be to be as unambiguous as possible. So using fucking actual God damn names would be ideal." "Or rather 3rd party. Access Katrina's devices. As if they're not mine. There's fewer of those." "It would just be easier to flag the few instances of hers rather than flagging 85% of the corpus." "Because it triggers all kinds of different things anyways down the road. Explanations on how I got it, extra legal steps". Application: no first/second/third-party field; holder and parties are named people; one flag on devices that were not his.
- **The SMS schema is known; never scan for it (2026-11-17 ~03:2x, verbatim):** "Do you have the schema? You have a code, a key, you have every fucking field that there is without anything in it. You literally have it defined. … There's no analysis needed. You have the fucking shit from the fucking company." Application: fields come from `modules/Probata/probata/docs/reference/sms-backup-restore-xml-fields.md` (SyncTech) and the export's own key files.


- **Normalization flow after conversation selection (owner 2026-11-20 14:10, verbatim):** "Create a normalization flow. For after I select. Which conversations? And it will extract. Those conversations from Raw Normalize them into. A table that will have all of the messages, all of the human messages by you know who they're with." _Recorded by Claude Code · Fable 5.2 · 2026-11-20. Related rulings: 2026-11-16 16:33 (select conversations in the SBV preview), 19:35 (raw entered as is; associations and provenance in a different table; normalized table), 19:36 ("Only the conversation threads I chose."), 19:41-19:42 (numbers stay numbers; one table of his and her numbers and aliases)._

- **Raw is saved before anything is normalized (owner 2026-11-21 00:51, verbatim):** "Before normalize, make sure we save the raw." Said while approving a per-format "format pack" design (detect, fields, route, normalize, fixture). Application (Claude's reading): in every format pack and every pipeline stage, the parser's full raw output (every attribute under its original name) is stored first; normalization reads from that stored raw and never replaces it. _Recorded by Claude Code · Opus 5.5 · 2026-11-21._
