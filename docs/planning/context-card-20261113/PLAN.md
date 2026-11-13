# Plan: the Workbench Context card shows Matt's AI chats

> _Byline: Claude Code · Opus 5.5 · 2026-11-13. Plan only; nothing is built yet. Matt asked at 10:54 EST: "Pick an unfinished card and create a plan."_

## Goal

Open the Context card on the `chatgpt` container (`ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`) and see:
- every conversation in the ChatGPT export ZIP, with title, date and turn count;
- each conversation's turns, readable in the card;
- what the Brain extracted from it (recollections and events), each linked to its turn, chunk, package and container;
- the processing state per conversation: waiting, processed or failed.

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

### 0. Matt's calls (before any build)
- **0a. The ZIP swap.** Approve `prop_7489948e…`, so the container holds the ZIP as one package and the 4 per-conversation packages go.
- **0b. What starts processing.** Recommended: (A) a "Process" button on the card for a chosen package. It only queues work; Matt presses it. (B) A nightly batch over every adopted AI-chat package. (C) Both.
- **0c. First run size.** Recommended: one conversation, then the whole ZIP once Matt has reviewed it (plan Step 13).

### 1. Pilot reads one package with many conversations
- `server/ai_chat_pilot`: loop over the package's conversation members and pass `record_pointer`. Put the pointer into chunk ids and source URLs.
- **Done when:** the pilot lists the ZIP's conversations, with the right count, from the live turns route.

### 2. Pilot run on one conversation (Step 13)
- Chonkie chunks (under 12,000 characters, a header per turn), then the Brain (`mode:'sync'`), then the stamp.
- **Matt reviews** the extracted recollections and events with their provenance. He approves or adjusts the pack.
- **Done when:** Matt has seen and judged that output. Checks: no assistant turn credited to Matt; every fact points back to its turn.

### 3. Real trigger and stamp (Step 12)
- A Temporal workflow `AIChatBrainBatchWorkflow` with one Activity per pilot step, replacing the hand-run driver.
- The stamp goes through a Container Studio route, not a direct database write.
- Whatever Matt picks in 0b starts it.
- **Done when:** a run starts from the trigger, shows in Activity & Workflow, and stamps the package.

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
