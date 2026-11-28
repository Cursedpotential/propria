# HANDOFF — review chat, afternoon: one tree, plain move, messages path (2026-11-24)

> _Byline: Claude Code · Fable 5.2 · 2026-11-24 17:00 EST_
STATUS: PARTIAL
BUILD_STATUS: UNKNOWN (two deploys building at hand-off; nothing merged after 13:10 has run a test suite, by owner order)

Continues `HANDOFF-2026-11-24-review-chat-coordination.md` (morning). Read §0 first.

## 0. DEAD / PIVOTED / RULINGS / UNCOMMITTED / BLOCKED ON OWNER

### DEAD

- **Weaviate.** Coolify app `data-weaviate-native-v1` (`v43tfq25o7i561n4lnc124p2`) stopped, volume kept. Code removed from `modules/Consignatio` (6 text lines left). Still named in 148 live code files on the Probata side. memsearch runs on Milvus and is excluded: it is a tool, not the platform.
- **Xplorer.** Coolify app `intake-engine` (`dbae59tufgs5zqvb7ym9fozk`) stopped. Build kit deleted from main (`e838ddf7b`, 1,289 files) and from disk (1.1 GB). One leftover: the Intake "live selection" panel (`modules/Consignatio/Intake/src/app/App.tsx:10`).
- **Superindex app and its Temporal leftovers.** Intake Superindex app, worker, compose and 16 tests deleted (`bb8d1b0c5`, `70efea60a`). Temporal schedule `superindex-cycle` and namespace `superindex-proof-20261004` deleted.
- **The staged package move** (plan → copy → read-back double hash → verification receipt → publication re-check → relocate → delete source). Deleted in `dcf34aae4`: `container_placement_transfer.py` (443 lines) and six test files.
- **The 409 "approve adding it to the container, which moves it, then process it"** (`server/studio/processing_input.py`). Removed in `dcf34aae4`.
- **`retain_source` / "keep the source"** (Codex, `f4a07adc7`, 16:06). Removed in `69aa44b32`. Do not re-add.
- **Typed-in counts in tests that break builds** (`profferworker` 202 Activities; 22 Python steps). Both removed (`0fe034d48`, `d02c67d1d`).
- **Kasm Phase A prep branch** (`letta/kasm-phase-a-prep-20261116`): deleted on Matt's word; the devbox stays as it is.
- **Every workflow that was in flight at 16:18.** Five runs terminated in Temporal `default`, including his ChatGPT run `package-process-efc6de69…` and SMS approval `container-studio-proposal-prop_b61a5ce54b6e6e7eb061ea30658cce04`.
- **Branches and worktrees as a way of working.** Also: my alias-seeding idea for the Brain (replaced by the shared identity registry), the domain segmenter (`domains.py`, `ai_chat_domains.json`, never landed), `nvidia/nemotron-3-embed-1b`.
- Standing list still applies: Superindex, as-live walks, Agno, AgentOS, Neo4j.

### PIVOTED

- 23 worktrees and 47 local branches → **one tree, `main`**. Ten branches landed 12:41–12:50; the rest verified as contained and dropped.
- Package move: five stages → **copy inside B2, confirm same size, remove the old name, record the location** (`container_move.py::move_file`). Destination exists at the same size → skip the copy and continue. Destination exists at a different size → stop and show both paths and sizes; nothing is overwritten.
- Adopted but never-moved package → **the system moves it, then processes** (was: refused).
- AI chats: metadata step and separate commit stop → **one stop; the chunk approval is the commit** (`f7a48e958`, behind marker `package-process-ai-chat-p2-only-v1`).
- Brain extraction route `brain-extract`: NIM → **`openrouter/nvidia/nemotron-3-ultra-550b-a55b:free` first, NIM as fallback** (`df3715c62`, changed through the gateway's admin API and synced). Brain timeout 400 s, one retry (`48b17cd21`).
- Identity: PostgreSQL registry → **SurrealDB `reference/case`, one stable person ID** with numbers, account IDs and every screen name pointing at it, each with dates. Brain is one consumer.
- My role: relaying Matt's sentences → **planner**: each order is step, input, output, done-check, written from the plan.

### RULINGS (Matt, 2026-11-24, verbatim where quoted)

- 12:34: Xplorer "dead". "Memsurge is not. A part of the platform. It is a tool. Leave it alone."
- 12:35: "no moe fucking worktrees no more fucking branches".
- 12:41: "Yes, land them" (the landing queue).
- 12:43: "stop ignoring shuit / leaving 'other sessions' work and ignoring them is why we are here / its me and fucking you".
- 13:08: "You should probably leave Geo alone." 13:09: "Just drop chasm... The dev box works as is for now."
- 13:10–13:11: "Keep shit fucking simple. No extra fucking blockers. No extra fucking gates. No extra fucking protective loops. Just fucking make it fucking work so I can read fucking messages and figure out what the fuck the lies were."
- 13:20: "You need to agree on a way to work" (with Codex).
- 13:24: "Don't oversimplify. We still need the raw tables... every single source should still have all of its raw fucking data extracted." Then: "Do not oversimplify, just. Do not fucking complicate."
- 15:47: "Yes, apply" (Messenger raw tables), to me. **Codex reports he told it directly not to apply them. Not applied.**
- 15:48: "You're supposed to be the planner... I just need you to not add shit."
- 15:51–15:53: wants a normalized entity ID; "YES" to one stable person ID with numbers, account IDs and every screen name pointing at it, each with its dates.
- 15:55: "Before anymore work goes out, I wanna see an exact plan. Each section, each builder, each phase. How it relates to the intermediate... deliverables and the analysis work that it's all typed."
- 15:59: "I already said AI chats don't need to go through the fucking metadata bullshit."
- 16:05: "Yes, fix it" (remove the placement block).
- 16:10: "I feel like things are done outside of fucking temporal."
- 16:13–16:14: "B2 has its own fucking safeguards... Move the motherfucking file." "Don't do 78 other things before moving the file."
- 16:16: "No dev box tests. Get rid of the old code. Cleanly... No fucking patches. No fucking tests. Write new fucking code. Our test is running a fucking file and seeing it fucking work."
- 16:17: "Kill everything in flight... None of it works." "Get rid of all of it. It's fresh."
- 16:19: "Clear. Clear. Clear... Get rid of it." (he had said to clear old runs three times today).
- 16:21: "Make the fucking messages fucking work."
- 16:27: a move removes the old name through B2's own mechanism; nothing extra.
- 16:47: Provenance card "seems dumb and unnecesary".
- 16:49–16:50: on "keep the source": "tf". On a different-size file at the destination: "that seems like a concern and not something to just pass by silently".

### UNCOMMITTED

- Shared checkout `E:\AI_Workspace\Projects\Propria`: clean at `5f8dae59a` at 16:59.
- **A new worktree and branch exist against the rule:** `.claude/worktrees/copyq-exclude` on `claude/copyq-exclude`, made by another Claude session (copy-quality work, commits `9c780bae0`, `95c07536d`, merged 16:38). Land or drop it and remove it.
- Remote branches: `main` and `wip/georaw-20261114` (Matt: leave geo alone).
- Leftover folders on disk, not tracked by git, not inspected: `.claude/worktrees/cranky-swanson-787821` (337 MB), `_worktrees/sbv-s5-image-20261123` (20 MB), `_worktrees/geo-next-local` (3.9 MB), `_worktrees/rules-push6`, `.claude/worktrees/brain-testtenant`, and empty shells held open by Windows.
- Outside the repo: memory notes added today (dead-means-removed-now, weaviate-and-xplorer-are-dead, memsearch-is-a-tool-leave-it-alone, no-more-worktrees-no-more-branches, a-move-is-just-a-move).

### BLOCKED ON OWNER

1. **Sign-off on the build plan** `docs/planning/build-plan-20261124/PLAN.md` (proposed 16:00). No order goes out from it until he says so.
2. **Messenger raw tables in `analysis/main`:** yes to me at 15:47, no to Codex directly. Which stands.
3. **One click as the live test:** "Process it again" on the ChatGPT package (`pkg_b0acbecdf0d6dcf6ec5f3edd`), once both deploys are up.
4. Identity: after he sees the dry-run counts, one yes to apply the schema delta and load.
5. Rotate the Brain `forget_hmac` secret; the memsearch Milvus token was printed in a subagent's output (looks like the Milvus default).
6. Keep or drop: test copy `propria_test_analysis_20261124_45f58531`, Brain test tenant `linktest_20261124`.
7. The ten "Not decided" items in the plan, chiefly how messages are analysed beyond being readable.

## 1. Verified-live state (do not re-derive)

| Thing | State |
|---|---|
| `main` | `5f8dae59a` (16:57, Codex: "fix(sbv): keep Intake write batches under the query deadline") |
| Deploys in progress, started 16:57 from `98c9838da` | propria-platform-api `rz41wqhpjfh1rj796ixvjhfs` deployment `oe1nyznsufdjjmlev1mkb6xl`; proffer-worker `d24bb9eoo47qtw9eq1xc6u64` deployment `bkstqwlj04aeiyq9exuoxkxa`. **Result not read.** Whether the worker build picked up `5f8dae59a` is UNKNOWN |
| Previous deploys | API from `dcf34aae4` finished 16:38; someone (Codex, unconfirmed) redeployed the API at 16:43; worker from `d02c67d1d` up healthy 16:44 with 43 steps |
| Temporal `default` | 0 running after 16:18. Two paused schedules left: `agent-processing-queue`, `casebible-inventory-refresh-daily-v1`. Runs `e255f711…` (16:47) and `f9ff06a8…` (16:50) were started and cleared by Codex's work, not by Matt |
| Messages view | `https://workbench.tilapia-skilift.ts.net/workspace?view=messages` 200; `/api/timeline/messages` returns `{"items":[]}` (read by me at 16:00) |
| Stores | `analysis/main` 72 tables, `reference/case` 13 tables, zero case rows (receipt `docs/receipts/2026-11-23-typed-analysis-apply.md`) |
| SMS package `pkg_2a06134c3309f5f6e02d4290` | File already in its home: `vault/propria-containers/ctr_d9feba22c8f10210714f39ab3ffd2dd3/20251102230302/sms-20251102230302.xml`, 987,064,739 bytes (builder's read-only check) |
| ChatGPT package | 1 file, 495,086 bytes, still under `chats/chatgpt/_TO_SORT/`; not moved |
| Codex A2A | `http://127.0.0.1:8971`, `agent-pid3108`. Mine: `agent-pid31968`, `http://127.0.0.1:3529`. Matt also directs Codex in its own chat; his word there overrides mine |
| Devbox route | `ssh ovh-files-ts`, then `sudo docker exec -u kasm-user $(sudo docker ps -q --filter name=devbox-pd3x) …`; container cannot reach GitHub |

## 2. Findings / work done

1. **Why his SMS approval sat stuck since 11-23.** Not the move: the file had already moved. The approval's execute step crashed five times with a pyo3 `MemoryError` in the SurrealDB 3.0.0b10 client (7–22 MB buffer refused, step cap 1 GiB) while saving the plan, then the workflow fell onto a 24-hour timer. A later approval was stored in the Studio and refused by the workflow. Cause of the crash is **not fixed**.
2. **Approvals are stored outside Temporal first, then sent** (`server/studio/approvals.py:131-176`: "Send one stored decision to the proposal's workflow"). A refused Update leaves the Studio and the workflow disagreeing. Same client pattern in `server/review/temporal_client.py`, not read. Not fixed; belongs in the plan.
3. **The SMS parse fails at its batch write.** `sbv_extract_context_activity`: "SBV source parsing or artifact publication failed" on two runs. Codex cut the batch from 500 to 100 records (`5f8dae59a`). I asked for the cap to be a named setting and for the real failing call and limit; no answer yet.
4. **Messenger thread with Katrina Kinzel has no transcript in any package:** three candidates hold 654, 302 and 2 attachments and zero transcript files (Codex). The transcript must be found in B2 or re-exported.
5. **Typed coverage** (`ANALYSIS-TYPED-COVERAGE-20261123.md`): of 43 required forms, 6 land typed, 4 lose their type, 7 are held with nowhere to land, 26 are never extracted. The tables exist; the producers and filter routes do not.
6. **Brain real run** (receipt `docs/receipts/2026-11-24-brain-real-conversation-linktest.md`): two real conversations committed in the test tenant (446 entities, 563 facts, 332 edges). 10 of 30 model calls empty at the 16,000-token cap; conversation 1 lost 321 facts to the dead embedding name; 5 of 15 chunks empty; Matt appears only as `user`. Caller still has `httpx.Timeout(600.0)` at `server/temporal/package_brain_activities.py:173`.
7. **Identity builder** committed the forward migration (`ee0a2f8fb`) and the replay-safe importer (`e4fc7e159`). Its report and dry-run receipt (`docs/receipts/2026-11-24-identity-migration-dry-run.md`) had **not arrived** at hand-off. Nothing applied, nothing loaded.
8. **Build check of merged main** at `cfebea28c` (13:10): Go build and vet pass, Workbench and SBV build pass; failures found were all fixed later (`0fe034d48`, `769c0304f`, `6ba7b3f87`). Intake backend tests unverified on the devbox (no `mem://` engine, no botocore).

## 3. UNRESOLVED (mandatory)

- **No message is readable yet.** Blocked on: SMS parse batch write; SMS package needs a fresh approval and thread pick (its old run was terminated); Messenger transcript missing; Messenger raw tables not applied; identity not loaded.
- **Deploys `oe1nyznsufdjjmlev1mkb6xl` and `bkstqwlj04aeiyq9exuoxkxa` not read.** The 16:57 code (`69aa44b32`, different-size stop) is live only if they finished.
- **The new move has never run on a real file.** No tests exist for it, by owner order. First real run is his click on the ChatGPT package. Known risk: the move looks the file's version up in the Unity catalog; no row → one 409.
- **SurrealDB client memory crash** in the approval's plan-save step: cause unnamed.
- **Store-first approvals** (finding 2): unfixed.
- **Codex has not confirmed** the working agreement I sent at 13:20, the 16:43 API redeploy, or what it holds uncommitted.
- **Weaviate on the Probata side** (148 files), single-source for bucket/hosts/ports/store names, the 600 s caller timeout, the Intake live-selection panel, the Provenance card removal (`modules/Consignatio/docs/URGENT-TODO.md`).
- **Engram entry** for this handoff: see end of file for whether it was written.

## 4. Pending owner decisions

- **Plan sign-off.** WHAT: approve, change or strike phases in `PLAN.md`. WHY: he ordered no more work before it. My additions are listed at its end.
- **Messenger tables.** WHAT: apply or hold. WHY: step 1.5 of the plan needs them; two opposite instructions exist.
- **Messages analysis.** WHAT: how messages are analysed beyond readable (he parked it 11-23 16:38). WHY: phases 3–5 draw typed items from AI chats only until this is decided.
- **OpenRouter free providers** receive his conversations for extraction; they may keep or train on them.

## 5. Next steps (work in order)

1. Read both deployments; confirm API and worker are healthy and on `69aa44b32` or later. If the worker missed `5f8dae59a`, deploy the worker once more.
2. Tell Matt it is up; he clicks "Process it again" on the ChatGPT package. Check on the live site that the file moved and the red box is gone. That is the test.
3. Get Codex's answers (batch cap as a named setting; real cause at 500; uncommitted work; 16:43 deploy). Then the SMS package: fresh approval, parse, his thread pick, rows in the Messages view.
4. Read the identity builder's report and dry-run receipt; give Matt the counts and his and Katrina Kinzel's identifiers; one yes to apply and load.
5. Remove the `copyq-exclude` worktree and branch once its work is confirmed on main.
6. After his sign-off, issue orders from `PLAN.md`, one per builder, as step / input / output / done-check.

## 6. Do not repeat

- Landing a branch without reading it against his rules (the placement gate went live that way).
- Passing a builder's design choice to him as a footnote instead of catching it (overwrite on different size; keep-the-source).
- Stating a cause before reading the code (I blamed the hash step; it streams in 1 MB pieces).
- Relaying his sentences to builders; reporting something as "still there" instead of removing it; asking before clearing what he already said to clear.
- Adding steps, checks or options he did not ask for.

## 7. Owner working-style contract

- Answer first, short, structured; hyperfocus flow formatting; end with the list of what I added.
- No patching, no hardcoded shared values, no gates, no branches, no worktrees. A move is just a move. Dead means removed in the same turn.
- The test is his real file, live. Verify on the live site before saying it works.
- Full names, no redaction. Never print secrets.

## Engram

Index `conv_xDeRsFVKtAJY1ebJvcjcB`, title `Propria | 2026-11-24 | review chat afternoon: one tree, plain move, messages path`. Thirteen owner messages verbatim with times, one labelled summary. Readback of the stored text was not done.
