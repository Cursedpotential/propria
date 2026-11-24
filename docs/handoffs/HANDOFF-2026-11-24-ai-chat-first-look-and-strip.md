# HANDOFF — AI-chat first look, simplified AI-chat path, strip-out (2026-11-24)

> _Byline: Claude Code · Opus 5.5 · 2026-11-24 07:35 EST (backend chat, session 874cc2e7). Follows `HANDOFF-2026-11-23-backend-redo-and-ai-chat-path.md`; where they disagree, this one wins._
STATUS: PARTIAL
BUILD_STATUS: UNKNOWN (main deployed and healthy as of 11-23; no new deploy since; open branches are not verified)

## DEAD (since the 11-23 handoff)

- **A per-chunk domain step of ours:** the segmenter in the package path, a chunk domain field, the domain picker, and any routing code we write. Matt 07:12–07:15: Chonkie's neural chunker breaks by domain, the domains are not named, he only checks the breaks ("BINGO").
- **Per-message rows for AI chats** (`context_record` rows from the DuckDB ELT). Matt 06:57–07:01: "that was never the fucking rule". DuckDB stays as an on-demand read tool only.
- **Brain packs built by this chat.** They move to the second Codex chat ([Propria-0c24], A2A http://127.0.0.1:8971). Matt 07:16: "atomic modules ... Have somebody create that independently".

## PIVOTED

The AI-chat path is now:
1. read the export in memory, in conversation order;
2. Chonkie neural chunker;
3. Matt approves the chunks (the breaks only);
4. one Brain document per chunk, with the Brain's own router picking the pack (`indexers: "auto"`);
5. held candidates;
6. keep / modify to keep / not now / drop;
7. publish to Analysis.

A "record" means the handoff's R01–R12 families ("A record answers 'what is this individual thing?'"), made by extraction. The code's `context_record` is parsed source text, not a record.

## RULINGS (owner; most recorded verbatim in `docs/OWNER-RULES.md`, commits 2a2f7a2ad and 2ddac2976)

- **11-23 ~22:30:** agents may start a run, but nothing writes records until Matt's first approval, and the run stops there. Root cause found:
  - Codex run a3f6fb14 (`codex-context-20261113`, 11-14 10:23 UTC) unpacked the ChatGPT zip and wrote the DuckDB ELT generation (225 rows, `extracted/` and `derived/` in B2) in 19 s with no stop.
  - Agent runs on 11-23 made the chunk plan and likely the 813 intermediate revisions.
  - Matt started only 2 of the 7 runs on that package.
- **11-24 06:57–07:01:** AI chats write no per-message rows; chunking divides the text for the domain packs.
- **11-24 07:12–07:15:** the Chonkie neural chunker breaks by domain; chunks are not named; Matt checks only that the breaks make sense.
- **11-24 07:16:** packs are atomic modules, built by someone independent.
- **11-24 07:17:** "Strip all the extra shit out of there now."
- **11-24 07:19 (relayed by the review chat):** priority is seeing his personal history extracted and typed. The thin vertical path comes first.
- **11-24 ~07:21:** "Use the open run now" for the first look; the full redo comes afterwards.

## UNCOMMITTED / UNMERGED

Builder branches, none merged, all in `.claude/worktrees/`:
- `agent-a6b810d07f22b7dfc` (approve-is-the-move, AI Chats container). Stopped by the usage limit at "final full run". Resume with SendMessage.
- `agent-a51bb5a85674b2678` (AI-chat run path). Stopped by the usage limit. Its brief is OBSOLETE in part: it was building the segmenter domain step and per-chunk domain routing, which are now DEAD. Before it resumes, redirect it to: skip P1 for AI chats, P2 approve as the commit (decided 11-23), `indexers: "auto"`, and no domain field.
- `agent-a60ff8410596676ae` (e89ce7589): SBV summary `device`, whose phone.
- `agent-a95b1f5fa809ee23c` (265b2e0e3): Intake Python SMS readers removed.
- `agent-a3b6075653686ddd4` (ee5271f54): upload backend; merge conflicts with main resolved to 60 workflows / 202 Activities.

These three are finished. Their parent verification script (`~/work/verify_b8.sh` on the devbox) failed with exit 127 before running, so they are not yet verified or merged. Lanes `~/work/vb8-*` hold the shipped trees.

Also:
- Shared checkout: the unknown-owner Container Studio and Workbench preview diff is still uncommitted.
- `docs/receipts/2026-11-23-ai-chat-duplicates.tsv` is untracked and stale; do not delete from it.

## Verified-live state

| Thing | State |
|---|---|
| main | 63f99c85c (others push often; re-fetch) |
| proffer-worker / starter | e27ff5e4d, healthy (verified 11-23 17:00) |
| platform-api | 623d5f541, healthy (verified 11-23 18:17) |
| tool-runtime | e27ff5e4d, SBV from source |
| Run `package-process-efc6de69…f0433962a21b` | open, at **P2 chunk review** (07:34 EST), waiting for Matt's Approve. 63 chunks, 4 conversations. A background watcher polls until P3 |
| Brain | ai_chat 0.3.0 installed (alwaysRun, the only routable pack). Hold-for-review on. 13 other packs declare no indexer, so the router can't pick them. DOCUMENT_MULTI_INDEXER_ENABLED=1 was set on the Brain app on 11-23 (live value not re-read today) |
| Unity file index | refreshed against B2 by the copy-quality session (local_504476bb…), v6, 3,203,975 rows, with copy-quality marks. A follow-up session (local_3024bd30…) is wiring selections to skip bad copies |

## Findings / work done since the 11-23 handoff

- **Diagnosed the unapproved ChatGPT records** (table above; `docs/OWNER-RULES.md` entry 2a2f7a2ad).
- **Confirmed the Brain router** (`modules/forks/inite-brain/src/indexers/indexer-router.service.ts`):
  - It routes per document in three layers: L0 explicit/vertical/alwaysRun, L1 keywords in the head, L2 cosine between the head and the pack description, threshold 0.3, max 8.
  - Packs without an `indexer.relevance` are never routed.
  - Only `ai_chat` has one, and it has `alwaysRun: true`.
- **Full-redo dry run** (read-only):
  - The ChatGPT original is still at `archive/vault/v1/chats/chatgpt/_TO_SORT/export_2025-12-20_hash.zip`, same sha1 as the container copy, so no move-back is needed.
  - The Brain holds nothing from these packages.
  - Existing routes can stop runs (the Matt-only clear), reject the SMS proposal, and unqueue.
  - NO route exists to delete containers, packages or memberships, the 225 rows, the 813 intermediate revisions and 4 publications, the B2 container folders, or the unstarted placement plans.
  - Matt: a redo workflow is needed, AND these should never have been written (see RULINGS).

## Removal map (read-only Explore report, 07:35, at origin/main 2ddac2976; not yet cut)

- **Cut now (nothing schedules them):** `server/ai_chat_pilot/*` (12 files, 1,477 lines, no caller but its own test); `plan_intermediate_context_activity` (`temporal/worker.py:91`, no Go scheduler); the stale chunk-plan registration (`worker.py:94`). Check for open histories first.
- **Routing:** `package_brain_activities.py:62,326,360-366` changes to send `"auto"` and accept any non-failed run. ai_chat stays alwaysRun, so it still runs. The Brain's general pass (union of all packs) runs on every chunk and DUPLICATES candidates in P3; turning it off needs a fork change. `DOCUMENT_MULTI_INDEXER_ENABLED=1` confirmed live.
- **Old AI Proffer path:** AI_CONTENT, AI_CONTEXT and PORTABLE_AI on the Python worker, plus their Go workflows. `ai_context_segments.py` helpers used by the document lane move out first.
- **In-memory export reader:** replaces the per-message rows. The chunk plan, brain_handoff, held_batch, S5 and the P2 text route all read those rows today. Anchors become B2 version/sha256, conversation ID, native message ID and code-point offsets. S3c drops chunks without a source time, so the reader must carry turn times. The chunk plan CREATE (`package_chunk_plan_activities.py:426`) writes before P2 approval, against the 11-23 ruling.
- **Workflow (GetVersion):** ai_chat skips P1, the commit pause, the publish and context products. The messaging lane keeps all of them.
- **Last:**
  - `routes.go:98-99` and `formats.yaml:54-56,74-76` together (`registry.go:136-149` refuses to start if they disagree). DuckDB stays for messages_transcript and Facebook, which conflicts with "DuckDB not wired into processing": RULING NEEDED.
  - Then `analysis/intermediate/*` (2,647 lines), its routes and UI client.
- **Keep:** `context_chunks/generation.py`, `store.py` and `service.py` (old Proffer Weaviate path, a separate cut); `native_human_chunks` (messaging).
- **Review store (task D):** Matt's P3 lives in `intake.package_review_decision` (POST `/api/review/runs/{id}/candidate-decision`, `routes.py:334`), and S5 reads from it, so it is the one store. Nothing calls the fork's reviewed commit, so kept items stay held in the Brain. "Not now" has no explicit value (unticked only), which needs a durable park route. `merge_small` (4,000-char minimum) overrides the model's cuts: ask Matt.

## UNRESOLVED

- **First look:** waits on Matt pressing Approve on Check chunks. Then the Brain steps, P3 held items, his review, and S5 publish to the claim and event tables. Not verified live end to end; any failure is reported with its exact error.
- **Removal list (task E):** a read-only Explore agent is mapping removals, line counts and live callers, plus the two-review-store trace (D) and the routing flag and general pass (B). Its report goes to Matt before any cut. Cuts go to `to_be_deleted/`, one commit each.
- **Redo workflow:** not built. Matt wants it, and wants the writes prevented in the first place.
- **Verify and merge the three finished branches** (device, readers, upload). Re-run the verification; it died at exit 127.
- **Pass 1 typed shapes:** wait on Codex (8971).

## Pending owner decisions

- **Domain packs** (Personal history; Legal for custody and litigation): Codex builds them; their predicate lists come to Matt before install.
- **The 8→3 domain mapping and our own domain step:** moot. Dropped per 07:15.
- **P2 approve as the commit for AI chats:** decided by the parent 11-23 on the newest-statement rule; logged for Matt to veto.

## Next steps (work in order)

1. Watch run efc6de69…a21b. After Matt's Approve, report each step: Brain documents sent, held count, and the P3 link. On failure, give the exact error plus the smallest fix.
2. Matt reviews the held items, and the keeps publish to Analysis. Read back the Claims and Timeline rows.
3. Send Matt the removal table from the Explore agent, then cut one removal per commit.
4. Redirect and resume the AI-chat builder to the simplified path, and resume the approve-is-the-move builder.
5. Re-verify and merge the device, readers and upload branches.
6. Build the redo workflow (dry run, Matt's click), plus the "no writes before first approval" change in the package run.

## Owner working-style contract

- Answer first, plain words, bullets, white space. One step at a time; Matt said "we've drifted too far" (07:07).
- Stop when interrupted. Don't write while Matt is deciding. Verify relayed owner words in the transcript before acting.
- Verify live before claiming anything. Never hard-delete; B2 keeps hidden versions. Stage explicit paths only. Remove worktrees after merge. Builds and tests run on the devbox.
- End each turn with "Not your words (veto any)" when anything was added.
