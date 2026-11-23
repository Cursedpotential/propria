# HANDOFF — backend: fresh start, approve-is-the-move, AI-chat run path (2026-11-23)

> _Byline: Claude Code · Opus 5.5 · 2026-11-23 18:20 EST (backend chat, session 874cc2e7)_
STATUS: PARTIAL
BUILD_STATUS: UNKNOWN (main deployed and healthy; three builder branches not yet verified or merged)

## DEAD

- Python SMS readers: `server/tools/parsers/messaging/sms_xml.py` (moved to `to_be_deleted/sms-xml-python-20261123/`), the hand-written `engine/sourcepreview/scanner.go` (deleted), and the Intake readers in `context/imports.py`, `message_sources.py` and `streaming.py`. The last three are on an unmerged branch; see UNCOMMITTED.
- The ghcr `sbv-forensic` image pin. tool-runtime now builds SBV from `modules/forks/sbv`.
- The proposal-row failure note (`workflow.execute_error`). Withdrawn before it shipped; failures are read from Temporal.
- Keycloak as sign-in (from 11-22; Logto is paused). Trial servers. Superindex (read its stores only).

## PIVOTED

- **SMS is SBV everywhere:** summary, preview and parsing. DuckDB SMS templates stay in the repo, unwired, as an on-demand read tool and fallback.
- **Status and failures come from Temporal**, never from extra status rows. New route: `GET /api/studio/api/proposals/{id}/run`.
- **Container folders are Name + ID** (`<label>__<ctr_id[:12]>`), stored once at creation.
- **Approving a package IS the move.** The folder carries the package's name, holds `.propria/`, and has the original file or directory beside it under its original name. The branch is building this.
- **AI chats:**
  - No P1.
  - Chunks get their domain from the existing segmenter `server/analysis/ai_context_segments.py`; the 8 taxonomy values map to Matt's 3: personal_history, legal, development.
  - P2 is the one stop, and the P2 approve is the commit (decision below).
  - Personal history and legal chunks go to the Brain under `ai_chat`. Development, unrelated and other chunks are kept and not extracted.
- **Messages into Analysis** (Facebook, iMessage, Google Voice, the normalized table) moved to a second Codex chat. Backend keeps the fresh start, containers and packages, and SMS-M_SALEM up to thread pick.
- **All Workbench UI** belongs to the "Frontend excellence UI workbench" session.

## RULINGS (owner, today; all recorded verbatim in `docs/OWNER-RULES.md`)

- 03:26: keep the format IDs google_voice_html, google_chat_json, imessage_html, imessage_txt, chatgpt_official_json, claude_official_export.
- 08:22–08:26: SBV is the memory-safe streaming SMS engine and the preview engine. Python SMS is never used. The initial preview reads one page, never the whole file.
- 08:36: Name + ID container folders. Build SBV in Coolify.
- 09:00: "shouldn't all of that be handled [by] temporal?"
- 10:03 and 10:24: an upload button that goes straight to B2, with no detection or candidate step; Matt places the upload into a container. Landing: `salem-data/uploads/<date>/<batch>/`.
- 10:32–10:34: one of everything. Python only, if at all, for embedded items, never for text.
- 16:09: "sbv... UNLESS we run into issues duckdb is a fall back so do9nt wire it but dont get rid of the tempplate" and "duck as an ondemand read tool".
- 17:00: AI-chat duplicates can go. Package by platform: a full export is one package, and a platform's loose md/json files form one package.
- 17:03–17:05: approving a package is the move. "Yes, package name".
- 17:09–17:12: start fresh, "Full redo" of the chatgpt and SMS-M_SALEM containers.
- 17:17: messages get four confirmations: device, whose device, threads, dates.
- 17:18–17:19: AI chats need no metadata step; they are chunked semantically and go to the proper domain.
- 17:30–17:45: review choices are keep (relevant AND accurate), modify to keep, not now, drop (unrelated junk).
- 17:47: domain is decided per chunk.
- 17:59: "Call it personal history. Legal and development. Those are the three."
- 17:53–17:54: the scrambled folder is the accurate junk marker. Hidden versions are not a quality signal. The old index's quality data goes into the catalog, by another agent.

## UNCOMMITTED / UNMERGED

- **Builder branches (worktrees under `.claude/worktrees/`), none merged:**
  - `worktree-agent-a6b810d07f22b7dfc`: approve-is-the-move, the package-named folder with `.propria`, the Process gate, and the "AI Chats" container with service/account folders. Still running.
  - `worktree-agent-a51bb5a85674b2678`: AI-chat run path (no P1, segmenter domains, P2 domain/exclude corrections, P2-approve-as-commit, per-chunk Brain routing). Still running.
  - `worktree-agent-a60ff8410596676ae` (commit e41a3ca6c): `device` on the SBV summary, whose phone. Not verified by the parent yet. Holder is read from `people.json` via env `SMS_PEOPLE_FILE`, which is not set in deploy.
  - `worktree-agent-a3b6075653686ddd4` (HEAD ce4dc026f): upload backend (direct-to-B2 multipart, a hash workflow, a prefix-scoped Unity refresh, placement into the chosen container). Parked; not verified.
  - `worktree-agent-a95b1f5fa809ee23c` (700556f77, eb3dfa43e): Intake Python SMS readers removed. Its Intake suite errors at collection in both trees, so parent verification is incomplete.
  - `worktree-agent-a90c2f4657a357545`: already pushed (88ad0e8a1). Only its locked worktree folder remains; remove it.
- **Shared checkout `E:\AI_Workspace\Projects\Propria`:** the unknown-owner Container Studio and Workbench preview diff is still uncommitted (documents.py, preview.py, candidate-preview.tsx and the rest). The UI session is deciding the web half. `git pull` there stalls whenever origin touches those files.
- **`docs/receipts/2026-11-23-ai-chat-duplicates.tsv`:** untracked, a 2,058-row list built from a stale index. Do not use it to delete.

## Verified-live state (read back 2026-11-23 ~18:17 EST)

| Thing | State |
|---|---|
| main HEAD | 9d2a3c9f9 |
| proffer-worker `d24bb9eoo47qtw9eq1xc6u64` | e27ff5e4d, healthy. Pollers on `proffer-desktop-v1`. `PROFFER_AGENT_SUBJECT=tailscale-device:tag:docker`. Brain stages on; agent and review keys mounted |
| proffer-starter `r1084s1lsm80fsv4ol9ocij0` | e27ff5e4d, healthy |
| propria-platform-api `rz41wqhpjfh1rj796ixvjhfs` | 623d5f541, healthy. UI after that (55b3b666b → 9d2a3c9f9) not deployed |
| probata-tool-runtime `e1mshujml6bv8ldtoe8n7je0` | e27ff5e4d. SBV built from source; sbv, facade and brain(disabled) RUNNING; viewer :8085 answers 200. Coolify `git_commit_sha` changed from a stale pin to HEAD |
| B2 CORS on salem-data | rule `propria-workbench-upload` live at bucket revision 4: origin https://workbench.tilapia-skilift.ts.net, s3_put, ETag exposed. Applied with the master key from `~/.secrets/backblaze.env`, held in memory only |
| Run `package-process-efc6de69…f0433962a21b` | open at P2 (plan package_chunk_plan:620fbd8c…, 63 chunks, 4 conversations). To be ended by the redo; do NOT approve |
| Run `package-process-2137f485…` | open at P1 for 6+ days; to be ended by the redo |
| Proposal `prop_b61a5ce5…` (SMS-M_SALEM) | approval workflow parked on a 24 h timer after 5 failed execute attempts. Do not re-approve; redo |
| Unity `casevault.index.files` | 3,694,329 rows, STALE. Of the 456 kept and 2,058 duplicate keys from it, only 249 and 148 still have a current version |

## Findings / work done today (merged to main, each re-verified by the parent on the devbox against an origin/main baseline)

- **Arrow pool fix (975142207).** The proposal execute step aborted on its 1 GB data cap because pyarrow's mimalloc reserved 1.4 GB VmData against 117 MB RSS. Python steps now get `ARROW_DEFAULT_MEMORY_POOL=system`. Also `PROFFER_AGENT_SUBJECT` in the worker compose.
- **Temporal-backed status (7ffa57097):** `started_at` on /api/review/pending, queue `recent_runs` with status and error, and `GET /api/studio/api/proposals/{id}/run`.
- **Chunk text (4ed5d3d4c):** `GET /api/review/runs/{wf}/chunk-plan/text` and a 0-based turn `position`. Offsets are code points within the first and last turns.
- **Placement (076ae0375 via 88ad0e8a1):**
  - plan list and `placement-status?verify=none|head`;
  - Name+ID homes;
  - ContainerPlacementWorkflow stages copy → verify → publish → relocate (record points to the new home) → delete_source (fresh HEAD, then a key hide).
- **SBV SMS engine (5179caa0e):** a constant-memory summary (counts, people, dates) via a metadata-only parse, a first-page preview of at most 50, and the Python fallback retired.
- **SBV source build in tool-runtime (d5986c7d3) and lazy SQLAlchemy in pages.py (c070f773f).**

## UNRESOLVED

- **Fresh-start dry run.** A read-only agent is inventorying open workflows, records, processed output, B2 objects and the one zip move. Its report is pending; Matt gives one yes.
- **Pass 1 typed extraction and the review-decisions API.** These wait on Codex (agent-pid3108, http://127.0.0.1:8971) confirming the held-candidate shapes. Requested twice, no reply yet.
- **AI-chat duplicate hide is on hold** until the index is refreshed by the copy-quality session (local_504476bb…) and the list is rebuilt.
- **Domain packs.** Whether Legal needs its own pack beyond `ai_chat` is Matt's call, once he has the pack's predicate list.
- **The four-field message confirmation shape** for the UI. It is under the SMS task; not designed.
- **The RAGFlow adapter** serving dataset/document/chunk REST shapes over a P2 run, for the UI's donor port. It comes after the AI-chat path branch lands.
- **Approve with NO_EDITS fails on a block with no name**, per the UI session. Not verified.
- **Entity-list read for Brain output.** It depends on the Codex tables.
- **Upload Unity refresh** rewrites the whole Delta table, about 3 GB per batch (not timed). Parked.

## Pending owner decisions

- **Full-redo yes.** WHAT: approve the dry-run list. WHY: it ends the old runs and clears both containers for the fresh walk. Recommendation: yes, once the list is shown.
- **P2 approve as the commit for AI chats.** Decided by the parent on the newest-statement rule (17:19 plus 11-16 11:13); logged in URGENT-TODO for Matt to veto.
- **The 8→3 domain mapping:** legal_* → Legal; personal_history, katrina_relationship, psych_discussion → Personal history; development → Development; unrelated and other are not case material. Matt to veto.
- **A Legal or custody pack:** later, with the predicate list.

## Next steps (work in order)

1. Read the dry-run report and send Matt the one list. On his yes, run the redo through the existing routes. The clear route is Matt-only; give him the button. Read back zero open runs and zero records.
2. Verify and merge the approve-is-the-move and AI-chat-path branches on the devbox against a baseline, worker and API on one commit. Deploy them with the UI on main. Hand Codex (8971) each deployment ID for its independent readback.
3. Matt's fresh walk: create the "AI Chats" container → add a package (it moves) → process → chunk check → Brain → held items.
4. Agree the shapes with Codex, then build pass 1 and the four-choice review API.
5. SMS-M_SALEM, up to Matt's thread pick.

## Owner working-style contract

- Structured replies with bullets and white space, answer first, plain words.
- Confirm before design changes, and never fold a prior choice into a new question.
- Verify live before claiming anything. Never hard-delete; B2 keeps hidden versions.
- Stage explicit paths only. Remove worktrees after merge. Builds and tests run on the devbox only.
- End each turn with "Not your words (veto any)".
