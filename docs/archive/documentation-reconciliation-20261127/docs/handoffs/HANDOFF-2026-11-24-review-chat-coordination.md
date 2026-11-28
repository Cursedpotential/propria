# Review chat coordination — 24 November 2026

Written by the Claude review chat (Fable 5.2) as its usage ran out. Matt was leaving for court at 08:34 EST.

## DEAD

Superindex, as-live walks, Agno, AgentOS, platform Weaviate, Neo4j ([registry](../DEAD-PIVOTED.md)). Also dead as of this session: a per-chunk domain segmenter or domain field in the package path; routing code of ours for Brain packs; publishing into Analysis from held (uncommitted) Brain candidates; the 7-step package bar; `nvidia/nemotron-3-embed-1b` (NVIDIA retired it 2026-11-23 09:00Z, every call returns 410).

## PIVOTED

- AI chats: read in memory in order → Chonkie neural chunker → Matt approves the chunks (do the breaks make sense; nothing else) → each chunk to the Brain, the Brain's own router picks the domain pack → Matt reviews → the Brain commits → one output filter types the committed result into Analysis.
- The Brain's own logic (same-person matching including the judge, fact merging, corroboration, conflict detection, the resolver's outcomes) stays ON. It is made safe by the fork's existing hold-for-review: any merge, supersede or reject outcome is held for Matt, who chooses keep both, replace, append or add. Minimal changes to the Brain; no rewriting its functions.
- Packs: two atomic, self-contained domain packs (Personal history, Legal) replace the always-on `ai_chat` catch-all and the unfed `intermediate_context` pack. No Development pack.
- Messages: no logic. Write to raw (every field), normalize, copy into Analysis.

## RULINGS (Matt, 2026-11-23 and 11-24; verbatim text is in docs/OWNER-RULES.md and the chats' transcripts)

- The original Intermediate Work Products handoff and graph plan are the plan. Code is built to them, never the reverse. Extraction and analysis only; the legal side builds nothing now.
- PRIMARY (11-24 08:31): "Don't fucking patch. Fix the fucking code. Don't hard code. Modularize. Use variables." Every shared value has one definition that callers read.
- Embedding model is `nvidia/nemotron-3.5-embed-1b`. It reads vectors made with Nemotron 3. No re-embed; do not re-test; do not ask.
- Review choices: Keep, Modify to keep, Not now, Drop. Keep means relevant and accurate; default is keep; the only thing filtered is junk; one approve publishes the rest.
- Events told twice stay two; merging is manual for now (same event / related / undo); something less manual comes later.
- The graph is part of analysis. The goal is setting what he was told beside what the messages and GPS show.
- Approving a package is the move: a folder named after the package, `.propria` inside it, the original beside it, never renamed. One "AI Chats" container.
- The investigator / therapist / attorney picture was a metaphor for understanding only. It is not a process and must not become one.
- When directing other chats: confirm what he meant first, then send one structured work order. Do not relay sentence by sentence.
- Temporary approval while in court (11-24 07:44–07:46): "Test the entire process, just make sure it's all reversible. Don't delete anything." "Run an actual fucking conversation." Scoped by the review chat to marked TEST spaces; nothing on his real data, his `context` Brain tenant or analysis/main; no deletes of any kind, including purging test data.

## UNCOMMITTED

- Shared checkout `E:\AI_Workspace\Projects\Propria`: other sessions' uncommitted Container Studio preview edits (unclaimed since 11-23) and it is behind origin/main. Not touched by this chat.
- Branch `fix/embed-nemotron-35-1b` (worktree `_worktrees/embed35-20261124`): commit 6e390ee85 is a literal swap in 14 places and is the wrong approach, to be replaced. A devbox worker task (68fa2a35) was writing `registry/embedding.yaml` and a Python reader there and may have left uncommitted files.
- `~/.ssh/config`: ovh-files hosts now use `ovh-files-devbox-2026-11-21`; backup `config.bak-20261124`. ovh-app and ion-control still accept only the old key.

## BLOCKED ON OWNER

1. Rotate the Brain's `forget_hmac` secret (printed into the backend chat's own transcript; went nowhere else).
2. State of the live Brain: it was redeployed at 25e8ace5d with test tenant `linktest_20261124`; confirm his `context` tenant is being served and revert if not.
3. The fresh start for the chatgpt and SMS-M_SALEM containers (dry-run list, then his one yes).
4. Pack predicate lists (Personal history, Legal) before any install in his tenant.
5. New typed tables in analysis/main (one yes).
6. Extraction speed: about 10 minutes per small document; log shows three self-consistency passes being aborted. One pass or three, and which model.
7. Whether "possibly the same event" should be flagged, or events stay purely manual.
8. The removal list for the AI-chat path (uncut).

## State, evidenced

- Deployed 11-23 16:44 EST from main e27ff5e4d: proffer-worker, proffer-starter, propria-platform-api; healthy; pollers on proffer-desktop-v1 (backend chat's readback).
- analysis/main: tables for claim and event only; zero rows.
- Publish step writes two link kinds (said_by, describes); five more are defined and unwritten. Real entity, fact and edge IDs exist only after the Brain's commit (`commitRef` on candidate rows).
- Brain: people match by exact name or listed alias only; the same-as judge is off live; all 37 `ai_chat` predicates are append_only, so no contradiction is ever recorded as a conflict.
- Graph card (UI chat, 3fb8a4a6c and later) reads Analysis; not deployed; no data to show.
- Hardcoded shared values, file counts not yet split into live and dead: bucket name 261; 100.91.190.107 in 257; 100.72.169.40 in 93; NIM URL 58; chat model names about 50; embedding model over 40 code lines.

## Who has what

- First Codex chat (branch codex/analysis-coverage-20261123): single-source fix for hardcoded values, embedding model first; then the patch sweep; then Analysis tables, links, the output filter, manual event merge.
- Second Codex chat `[Propria-0c24]`: the two packs; messages raw → normalize → copy on the real SMS backup read in place, into test tables.
- App planning handoff (Claude): told to pause at a safe point and write its return list. Was running the linking test in `linktest_20261124`.
- Frontend excellence UI workbench (Claude): told to commit, write a note and pause.
- Both Codex chats share A2A http://127.0.0.1:8971 under the name agent-pid3108; address messages by chat.

## Resumption

1. Read the backend chat's return list and confirm the Brain serves `context`.
2. Review the first Codex chat's single-source work per value before any merge; nothing deploys without Matt.
3. Check each delivered piece against the handoff's eight queries (Graph_Semantics.md) and sixteen checks (Implementation_Checklist.md), on a real conversation.

## Addendum 2026-11-24 10:07 EST (review chat out of usage; resets ~12:00)

**DEAD (new):** Weaviate and Xplorer (Matt 08:46: "weiviate is dead  Debt xplorer is dead"). Coolify apps stopped 08:47, volumes kept, verified `exited`, no container: `data-weaviate-native-v1` (`v43tfq25o7i561n4lnc124p2`), `intake-engine` (`dbae59tufgs5zqvb7ym9fozk`). No live-caller check was done before stopping; if something breaks, fix the caller, do not restart them.

**RULINGS (new, on main `90b2dfb49`, `docs/agents-md-restructure/propria-hard-rules.md`):** PRIMARY no patching / no hardcoding / one source; dead means removed in the same turn. `docs/DEAD-PIVOTED.md` updated.

**IN PROGRESS, NOT VERIFIED:**
- First Codex chat (A2A `http://127.0.0.1:8971`, tag "FOR THE FIRST CODEX CHAT"): single-source config, patch sweep, remove Weaviate + Xplorer code (task `01a20dcf-cfe4-7ce4-8de5-cf3723cfb551`). At 08:53 main still had 787 files naming Weaviate and the folder `modules/Consignatio/Intake/xplorer-copilot-buildkit`. Count again on main before calling it removed.
- Second Codex chat (tag `[Propria-0c24]`, task `01a20dd7-4b97-7586-94b8-cc9b89aa7789`): define `brain-extract` in the repo LiteLLM config as OpenRouter free function-capable models with fallbacks (Matt 08:44), fix the cause of the >600 s extraction (caller timeout `server/temporal/package_brain_activities.py:173`), run real conversations 69370f92 then 69407b13 end to end in TEST tenant `linktest_20261124`, receipt under `docs/receipts/`. Submitted, not acknowledged.
- Backend Claude chat: PAUSED; its list is `docs/handoffs/HANDOFF-2026-11-24-backend-brain-linktest-pause.md` (`e9a945477`). Its claim that the live Brain serves both tenants by key and his `context` tenant was never switched is not independently checked.

**UNCOMMITTED / LINGERING:** branch `fix/embed-nemotron-35-1b` + worktree `_worktrees/embed35-20261124` (drop once the first Codex chat has taken `registry/embedding.yaml`, `server/core/embedding_model.py`, `server/core/retrieval_ai.py`; commit `6e390ee85` is a patch, never merge). Shared checkout still holds other sessions' Container Studio preview changes (UI chat: land web + backend halves together after one devbox build). Engram entry for this handoff NOT written.

**BLOCKED ON OWNER:** unchanged list above, plus: delete (not just stop) the Weaviate and Xplorer apps and volumes.

**RESUME:** 1) read both Codex reports and check main yourself (file counts, receipt, live route); 2) drop the embed branch/worktree; 3) verify against the handoff's eight queries and sixteen checks on the test data; 4) give Matt one short return list; 5) write the Engram entry.
