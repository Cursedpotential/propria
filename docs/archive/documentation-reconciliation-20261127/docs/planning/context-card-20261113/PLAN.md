# Plan: the Workbench Context card shows Matt's AI chats

> _Byline: Claude Code · Opus 5.5 · 2026-11-13. Plan only; nothing is built yet. Matt asked at 10:54 EST: "Pick an unfinished card and create a plan."_

## What the Context card is (Matt, 2026-11-13 11:5x–12:08 EST)

- **The processing station.** Containers are made and packages adopted. Here a package is processed, previewed, checked, corrected, and its workflows verified.
- **What it derives fills the other cards:** Timeline, Derived knowledge and Knowledge base.
- **Packages get processed, not files.** A package may be just one file. A run, a trigger, a status and a stamp all belong to a package.
- **A run is started by an agent or a Process button.**
- **The order is ETL first:**
  1. extract and normalize;
  2. chunk;
  3. ingest;
  4. then extract through the Brain, which only takes small chunks.

### Rulings of 12:15–12:34 EST (not yet worked into the phases below)

- **LangChain in front,** for its document loaders: "make the Go engine into a LangChain agent."
- **Neural chunking:** "I want to stick with neural." Semantic chunks let the Brain's domain packs point at the type of content being processed.
- **AI chats still process as a batch.**
- **Validate first:** check the plan against the Brain's official documentation, the past extractor tests (LangExtract and others) and the decision-model tests, and consult the advisor, the other sessions and Codex before the phases are final.

**Status:** research and consults are running. The phases below predate these rulings and will be rewritten when they report.

## Goal

Open the Context card on the `chatgpt` container (`ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`), pick its ZIP package, start processing, and see each stage's output, so you can check and correct it:
- the normalized conversations and turns, with title, date and turn count;
- the chunks, linked to their turns;
- the ingest state (stored and embedded, so it is searchable);
- the Brain's extractions (recollections and events), each linked to its chunk, turn, package and container;
- the package's state at each stage: waiting, done, failed.

**Created works** come later (phase 6). The pipeline for them does not exist yet.

## Where it stands (2026-11-13)

| Piece | State | How known |
|---|---|---|
| Context card, container selected | Shows "Not wired yet"; tabs are static labels | Code: `web/src/app/unit-workspace/workspace-summary.tsx:386-415`, `:62-66`, `:230` |
| `chatgpt` container | Exists, created by Matt. It holds 4 per-conversation packages from a mis-approval. Swap proposal `prop_7489948e28cbe7244b0fcb3f5dbd3cfa` (ZIP as one package, at the container root) waits for Matt | Live DB counts (04:25Z) and the fork's report (10:41) |
| ChatGPT decoder and turns route | Built: `GET /api/documents/packages/{id}/turns?record_pointer=…` | Code (Studio `documents_api.py`, `package_turns.py`) |
| AI-chat pilot (select, read, chunk, extract, stamp) | Built as a hand-run driver on ovh-files. Gate A passed (24 tests). Never run on real data. It breaks on the one-package-per-ZIP shape: it calls turns without `record_pointer` and gets 422 | Code, URGENT-TODO |
| Brain | Up: `/ready` and `/health` return 200 | Checked live, 11:5x EST |
| `brain-extract` route | Live on Nemotron Ultra | Checked 2026-11-12 |
| Temporal wrap (Step 12) | Not built | Code: no workflow or Activity |
| Stamp | Writes `brain_processed_at` straight into SurrealDB, marked as an MVP shortcut | Code |
| A read API for the card, keyed by container | Does not exist. Today's readers want catalog `unit_id`/`generation`, which containers don't carry | Code |
| Created-works extraction | Not built (`packageprocess/routes.go:110`) | Code |

## Phases

### 0. Decided by Matt (12:08 EST)
- **0a. The ZIP swap:** Matt approves `prop_7489948e…` himself. The container then holds the ZIP as one package.
- **0b. The trigger:** an agent or a Process button, per package.
- **0c. The first run:** one package, the ChatGPT ZIP.

### 1. Extract and normalize (the ETL)
- Decode the package with the existing decoders: the Studio turns route, called for every conversation member with its `record_pointer`.
- Write the normalized conversations and turns into SurrealDB, inside the container, with provenance: package, record pointer and turn id.
- This fixes the pilot's 422 on one-package-per-ZIP.
- **Done when:** the package's conversations and turns are stored, the count matches the ZIP, and the card can preview them.

### 2. Chunk
- Chonkie chunks of the normalized turns: under the Brain's 12,000-character limit, a header per turn (`[#n · date · role]`), thinking left out.
- Each chunk is stored and linked to its turns.
- **Done when:** every chunk of the package is stored and readable back to its turns.

### 3. Ingest
- Embed the chunks (`nemotron-3.5-embed-1b`, `input_type="passage"`) into SurrealDB `propria.index`, so the package is searchable.
- **Done when:** a search by meaning finds the package's chunks with working provenance.

### 4. Extract through the Brain, then stamp
- Send the stored chunks to the Brain (`brain-extract`, `mode:'sync'`), at most 8 calls at a time.
- Store the recollections and events with provenance back to chunk, turn, package and container.
- Stamp the package through a Container Studio route, not a direct database write.
- **Matt reviews** the extractions on the card, approves or corrects them, and adjusts the pack if needed (plan Step 13). Checks: no assistant turn credited to Matt, and every extraction points back to its chunk and turn.
- **Done when:** Matt has reviewed the package's extractions.

### 5. Wire the trigger (Step 12)
- A Temporal workflow with one Activity per stage (normalize, chunk, ingest, Brain, stamp), started from the Process button or by an agent.
- Each stage's state shows on the Context card and in Activity & Workflow.
- **Done when:** a run starts from the button, every stage shows its state, and a failed stage can be rerun alone.

### 4. Read API for the card
New Platform API routes, keyed by container and package:
- **conversations:** title, date, turn count, processing state;
- **turns** of one conversation: reuses the existing turns route;
- **facts** for one conversation: from the Brain, with provenance.

**Done when:** each route answers for the `chatgpt` container with real data, checked live.

### 5. Card UI
- **Compact card:** conversation count, how many are processed, how many facts.
- **Expanded card:** a conversation list, then a reader. The tabs work: Conversations (live now), Created works ("not built" until phase 6), References.
- The facts panel links each fact to its turn.
- Follow the approved Workspace design (`docs/design/workspace-system/`).
- **Done when:** the live card on workbench shows the `chatgpt` conversations and the phase 2 facts.

### 6. Created works (later)
- Needs Matt's definition of a "created work". Not part of this card's first version.

## Who builds what (recommended)

- **Container Studio fork session:** the stamp route (phase 3) and the ZIP swap (0a), because it owns Studio.
- **One new session:** phases 1–5, in order, in its own worktree, deploying from main.
- **Codex:** the expanded Sources card is already briefed to it, but delivery is unconfirmed. Keep it off this card so two builders don't touch the same files.

## Risks

- Extraction quality on real chats is unproven until phase 2.
- The Brain is shared by every tenant. Keep concurrency at or below its 8-call limit.
- SurrealDB 4 is new (cutover 09:52Z on 11-13). Use bounded reads only, never open-ended range scans on `chunk`.

## Claude's choices in this plan (veto any)
- Picking the Context card over the others.
- The phase order, and leaving created works for later.
- The "Process" button as the recommended trigger.
- Splitting the work between the fork session and one new session.
