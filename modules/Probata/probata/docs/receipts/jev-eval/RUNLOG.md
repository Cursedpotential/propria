# Jev Tier-1 eval: run log

> _Byline: Claude Code · Opus 5.5 · 2026-09-23. Handoff: `docs/handoffs/HANDOFF-2026-09-23-jev-tier1-eval.md`. Facts: `docs/handoffs/JEV-EVAL-PREP-2026-09-23.md`._
> Work dir with case data: **ovh-files `/data/probata/jev-eval/`** (owner 14:24: run on the server). Message text and raw responses stay there and never go into git. Code: `scripts/jev_eval/`.

| When (EDT) | Step | Result | Evidence |
|---|---|---|---|
| 14:15 | Opus auth | Long-lived `CLAUDE_CODE_OAUTH_TOKEN` via Claude Agent SDK; smoke `claude-opus-5-5` → `TOKEN_OK` | desktop `claude -p` run |
| 14:20–14:23 | Katrina pool | FB 67,377 · SMS 2021–22 (810-295-9303, hers) · 2024 her phone (conv 8102959302) · SMS 2025–26 (810-353-3592); 869 dropped | prep report addendum |
| 14:26 | Sample v1 | 300 rows; 5 Facebook system notices got in | `sample/sample_v1.jsonl` sha256 `f5e9e04b…0d35`; sql `db8b38dc…1a` |
| 14:45 | Sample v2 (current) | 300 rows, 291 unique texts; system notices + tapbacks excluded; 295/300 same as v1; every cell full; source_sha1 271/300 (29 missing in catalog provenance; SHA-256 not in catalog) | `sample/sample_v2.jsonl` sha256 `a07ddc18…6604`; sql `build_sample_v2.sql` sha256 `f936e1ae…2f19` |
| 14:29 | Phase 0 OpenRouter smoke (synthetic state) | HTTP 200, 752 ms; noul + choice shapes match handoff §1; served model `typesafe/jev-1.13-20260917`; cost $0.00002247 | `raw/phase0/smoke_20260923T182933Z.json` |
| 14:33 | Runtime | Reused the ovh-files **devbox** (Claude Code 2.1.263, Python 3.12, Node 22; owner 14:33) instead of a new image; work dir moved to devbox `persist/jev-eval` (host `/data/probata/volumes/devbox/home/jev-eval`); venv with claude-agent-sdk 0.2.158 (bundled CLI), pyarrow 25, duckdb 1.5.5; token passed at run time with `--env-file` from `/data/probata/secrets/jev-eval/claude.env` | `Propria/docs/reference/DEVBOX-ON-OVH-FILES.md` |
| 14:37–14:47 | **Phase 3 Opus labels** | 300/300 labelled + 30/30 repeat, 0 errors, 0 structural problems; `claude-opus-5-5`, prompt `a0dbb42296d7`, ~6–8 s/message at 4 in parallel. Claude Code also makes small Haiku housekeeping calls; every label is Opus. True counts: case_relevant 80, hostility 39, blame_shift 36, third_party 35, child_referenced 34, disparagement 29, financial 25, logistics 23, reframes 21, admission 13, wellbeing 10, legal 4, cooperation 4, **parenting_time_denial 0, info_gatekeeping 0**; 160 with no tag. Self-consistency on the repeat: 476/480 decisions identical (register 2, third_party 1, logistics 1) | `labels_opus.jsonl` sha256 `e0fe705c…74d9`; `labels_opus_repeat.jsonl` `56258c7e…c4`; `raw/opus/`, `raw/opus_repeat/` |
| 14:48 | Opus-label report v1 | For owner review before any Jev run | `reports/opus_labels_report_v1.html` sha256 `27d0de93…0249` |
| 15:15 | Owner review page | Owner 15:06: case_relevant "wrong entirely on every account"; asked for a page where he can type responses. Published a private claude.ai artifact **Opus Label Review** (`https://claude.ai/artifact/CWoTSa3hsUU4XrqQzmU3CD`, capability `db`). The owner flips labels, sets the register, comments, and writes tag definitions. Answers land in the artifact db (`reviews/m001..m300`, `notes/definitions`), read back with read_db | `scripts/jev_eval/review_page.py` |
| 17:17 | **PAUSED by owner** | "We got to talk about both the categories [and] the way the whole thing is structured. I don't think individual messages is really the way to go … it was really inaccurate … it doesn't [seem to be] capturing the issues; the categories don't necessarily fit very well. We're going to have to have a talk when I get home from work." No Jev runs and no new building until that talk. | owner message 17:17 EDT |
| 09-24 03:18 | **Restructure (owner)** | "Try A and A": new bout after 30 min of silence within a Detroit day; tone marks rapid shifts inside a bout. Pilot = 2024 texts from her phone. No child before Jan 2020. Healthy/loving stretches are flagged as carefully as conflict. | `docs/handoffs/JEV-EVAL-OPTIONS-2026-09-23.md` |
| 09-24 ~03:25 | Bouts v2 | Sender derived from recipients (the "Matthew" label had credited 3,696 of Katrina's messages to Matt); duplicate renderings collapsed; 645 bouts | `scripts/jev_eval/build_bouts_v2.sql`; `bouts/c2024_bouts_v2.jsonl` sha256 `1cb42f70…` |
| 09-24 03:22–03:52 | **Opus tone pass** | 645/645 bouts ok, 0 errors, 0 structural problems; `claude-opus-5-5`, `bout-tone-v1`. 283 bouts hold one tone; 1,594 shifts, 1,307 marked abrupt. Messages by tone: tense 8,211 · hostile 7,666 · neutral 2,372 · distressed 2,272 · friendly 1,549 · conciliatory 652 · affectionate 308 | `scripts/jev_eval/bouts_tone_opus.py`; `raw/bout_tone/` |
| 09-24 04:00 | Owner bout review page | Private artifact **Bout Review · 2024 Texts** (`https://claude.ai/artifact/2t8mQ3xVuV7whk45ZUqdDP`, capability `db`). Owner marks each bout Right / Wrong / Missed a shift + note; answers land in db `bouts/<bout_id>`; db reachable (read_db list returned empty, no error) | `scripts/jev_eval/bout_review_page.py` (97728eb); `reports/bout_review_v1.html` sha256 `de46938d…d879` |
| 09-24 04:39 | **Owner review, Start-here set (5 bouts)** | Saved in db: b0142 flare-up **right**; b0407 warm **right**; b0592 friendly-turns-sudden **right**; b0274 making-up **missed a shift** (the owner says it is overall right, but a subtle shift in her tone only shows against the rest of the day; led to the deferred context-versus-hindsight note in the options doc). b0007 hurt/pleading **right** (saved 04:40) | `scripts/jev_eval/pick_review_set.py` (03fa492); db `bouts/*` |
| 09-24 06:17–06:36 | **Discovery mode (owner 06:28–06:32)** | Same view, but categories are discovered, not locked: a guide list of behaviours plus free naming; reactions read against what came before (owner 06:31); a neutral prompt with no background on either person (owner 06:32). The owner's background was confirmed for Claude's guidance only and is not in the prompt. Facebook 2024 bouts built: 479 bouts from 7,169 messages. Smoke test on three owner-reviewed bouts: 3/3 ok, 0 structural problems, prompt `3d43778b60db`. Both people are read the same way; Jul 27 (b0142) flags Matt's monitoring, blow-up and blame-shift and Katrina's deflection and use of his reaction against him. New categories surfaced: minimizing_concern, minimizing_own_conduct, self_victimizing. 2024 source files: FB thread `katrinakinzel_1614217831996100` (Drive salem85 export 2025-02-21 + D:\Backup copy) and SMS vault `sms-20250218025955.xml`. **None from the owner's own phones for 2024.** | `scripts/jev_eval/bouts_discover_opus.py`, `build_bouts_fb2024.sql` (4f041fa); `bouts/f2024_bouts_v1.jsonl` sha256 `c4787e24…`; `raw/bout_discover/` |
| 09-24 06:40–06:50 | **Discovery v1 → v2, before/after test** | The v1 full run started 06:41 and was stopped at 06:45 after 122 Facebook bouts, plus the 3 smoke bouts, when the owner ruled "narrow". **These v1 results are flagged as the TEST** (owner 06:46), kept in `raw/bout_discover/` for comparison. v2 (`f53a4c5`, `9823c2c`) classifies only observable acts in the chunk: no looking backward or forward, no provocation or blame calls, no psychological reading (owner 06:45). One message can carry several categories (owner 06:48). v2 is re-running on the same 125 bouts into `raw/bout_discover_v2/`; the first 56 were made before the multi-category line and set aside in `raw/bout_discover_v2_partial_before_multitag/`. A compare page (`scripts/jev_eval/compare_discover_page.py`) shows v1 and v2 side by side for the owner's picks (db `compare/<bout_id>`). Catalog: bouts are permanent tables (Consignatio `4e54fd5`, 1,124 bouts, 30,198 message links); labels load through `export_bout_labels.py` + `chat_bout_labels_upsert_20260924.sql` (`b005035`, `f6b4121`), and bout-tone-v1 is loaded (645). | `logs/discover_v2_compare.log` |
| 09-24 03:40 | Precedent (Docstore) | This pilot is a throwaway test of the unit and the tone marks. The real bout cutter belongs inside the Case Bible CocoIndex super index (Codex correction 2026-09-18), with bouts as `working.extraction_window` rows (CLAIM-AND-ASSERTION-CANDIDATES-2026-08-29) and the Go chunker bridge (2026-09-06 ingest thinking pass) | Docstore records cited |

## Open checkpoints

**Agenda for the owner talk (evening 2026-09-23). Questions to settle, not proposals made:**
1. **Unit of analysis.** Is it a single message, a stretch of conversation (an exchange or episode), a day, or an incident? The owner says single messages are not the way to go.
2. **Categories.** What are the real issues the case needs surfaced? Build the list from the owner's own words, not the handoff's tags-v0.
3. **What Tier-1 is for.** Is it a cheap filter to find where the issues are (recall first), or a labeller whose output is used directly?
4. **What happens to what exists.** Sample v2, the Opus labels and the review page stay as evidence of what didn't work; the review page can still collect the owner's notes.

- [x] Owner approved the Phase 2 sample and said go for Phase 3 (14:32).
- [x] Phase 3 done; report v1 delivered 14:50.
- [ ] **Owner reviews the Opus-label report** before any Jev comparison (owner 14:17).
- [ ] Owner: 2 tags have zero positives in the random sample (parenting_time_denial, info_gatekeeping), so Jev cannot be scored on them. Proposed: an enriched add-on set for the rare tags, labelled by Opus and scored separately.
- [ ] Owner: 9 messages are `case_relevant` only because of their context ("Nope" answering a child-care question). Should the gate count context, or target words only?

## Known deviations from the handoff
- Opus runs through the Agent SDK, which has no temperature setting. Proposed substitute: re-label a random 10% to measure self-consistency.
- `source_sha256` is not in the catalog; `source_sha1` is carried instead (271/300) and the gap is reported, never filled in.
- TypeSafe direct is unavailable (sign-ups paused): cells A/B only.

## 2026-09-24 20:46–21:15 EDT — owner review of the disagreements; whole-block episodes across models

> _Byline: Claude Code · Opus 5.5 · 2026-09-24._

- **Owner review** of 29 Opus-vs-Jev disagreements (all in the "Opus neutral → Jev tense" group): Opus right 12, Jev right 7, notes only 10. The notes, in the owner's words, boiled down to four points:
  - **Chunking destroys context.** Sample notes: "there was more to this conversation" (×5), "why was one message evaluated", "by stripping out one message it destroyed the context".
  - **"Neutral" hides the good.** "hasn't marked one good thing"; "I almost want to take neutral away"; flag working together and planning to move in, for the later contrast.
  - **Upset about a third party is not hostility toward her.** b0149: anger at her brother.
  - **Her silences and blocks must be flagged.** b0291.

  Jev over-reads tension and Opus under-reads it.
- **New approach** (`scripts/jev_eval/block_review_llm.py`, `332e806`): a model reads a 100-message block whole and makes its own conversations by topic and flow. Labels are multi-label, each with who / at whom / intensity 1–3 / evidence indexes. The catch-all neutral is gone: "logistics" is used only when a stretch has no emotion at all. Unanswered runs are recorded.
  - **Prompt v2** (owner 20:52): a factual background plus a list of behaviours to watch for, applied to both people. It adds the labels leverage, deflecting, threat and checking, a `responds_to_i` field, and 6 worked examples written from the owner's notes (b0014, b0019, b0108, b0149, b0187, b0291). The examples hold case text, so they live in devbox `persist/jev-eval/prompts/block_examples_v2.json`, never git.
- **Models** (keys in root-only `/data/probata/secrets/jev-eval/*.env`; the script rotates across keys on 503/429):
  - Gemini **3.8 Flash**: ok. The first try got 503 "high demand"; the retry passed.
  - Gemini 3 Flash Preview: ok.
  - Gemini 3.7 Flash: 503.
  - Gemini **3.1 Pro**: no quota on any key (RESOURCE_EXHAUSTED). 2.5 Pro is gone (NOT_FOUND). **Pro needs a key on a project with billing enabled.**
  - `GEMINI_API_KEY_4` is denied outright (403).
  - **Gemma 4 31B IT**: ok, but slow (412 s).
  - **Nemotron 3.5 Lightning** (NIM): it rejects `nvext.guided_json` (switched to `response_format` json_schema) and returned 1 conversation that did not cover the block. Not usable for this task as prompted.
- **June 27 block** (100 messages, 06-27 09:27 → 06-29 13:33, prompt v1):
  - Gemini 3.8 Flash: 7 conversations, clean.
  - Gemma: 12 conversations, clean, and 3 unanswered runs.
  - Both mark cooperation, warmth and playfulness, and put the "Scott hitting child" incident at a third party.
  - Page: **Block Review** https://claude.ai/artifact/CnP8fihnfwg2EuvvxLoNg3 (db `block_reviews`).
- **July 1 block** (07-01 07:14 → 07-02 12:04), v1 vs v2 on the same three models: running. It holds none of the example bouts, so the comparison is fair.

## 2026-09-24 21:40–22:05 EDT — model availability sweep and head-to-head on the owner's reviewed chunks

> _Byline: Claude Code · Opus 5.5 · 2026-09-24._

- **July 1 block, prompt v1 vs v2:**
  - Gemini 3.8 Flash on v2: 27 labels vs 19 (positive 11 vs 9, negative 6 vs 2). It used the new labels (deflecting, checking, leverage) and traced 17 reactions to what they answered; v1 traced 0.
  - Gemma 4 31B on v2: more unanswered runs (5 vs 2), but it ignored the new labels and the `responds_to_i` field. It needs its own tuning.
  - Block Review page updated (v2): https://claude.ai/artifact/CnP8fihnfwg2EuvvxLoNg3
- **Liveness through llm_probe** (the owner's probe tool, ovh-files :8030; `scripts/jev_eval/probe_models_sweep.py` calls its `/probe/run` liveness probe with persist=true, so results are on its board):
  - **Working (13):**
    - Google: Gemini 2.5 Flash, 2.5 Flash-Lite, 3 Flash Preview, Gemma 4 26B.
    - NIM: Kimi K3, GLM 5.3, GLM 5.3 Flash, Laguna XS 2.1, Nemotron 3 Super 120B, Nemotron 3 Ultra 550B, Nemotron 3.5 Lightning.
    - OpenRouter: north-mini-code (free), nex-n2.5-mini (free).
  - **Busy or timing out at that moment (8):**
    - Gemini 3.8 Flash (503), Gemma 4 31B (500).
    - DeepSeek V4.1 Flash, Mistral-Nemotron and nex-n2.5-pro (60 s timeouts).
    - Qwen 3.8 27B, GLM 5.2 and Laguna XS (free-tier 429s).
  - **Not available:**
    - NIM Mistral Large, Large 2, Mixtral 8x22B, 7B, Nemo 12B and Codestral: 404 "not found for account".
    - Kimi K2.6 and Llama 3.1 Nemotron 70B: 404.
    - Inkling (free) only runs inside agentic harnesses.
    - Not on NIM at all: Seed OSS, DeepSeek V4 Pro, GLM 5.2 and Llama 3.1 70B Instruct. The last three are on OpenRouter as paid models.
- **Claude through the Agent SDK on the Max login** (`scripts/jev_eval/claude_models_probe.py`):
  - Genuinely answer: Opus 5.5, Sonnet 5, **Opus 4.5 (20251101), Sonnet 4.5 (20250929), Haiku 4.5**.
  - The Opus 4.1 and Opus 4 ids are silently answered by Opus 5.5.
  - Not available: Sonnet 4.0, Sonnet 3.7, Haiku 3.5.
  - Fable 5.1 refused ("out of…").
- **Head-to-head** (`scripts/jev_eval/items_h2h.py`, page `h2h_page.py`; commit `2c962fc`):
  - 25 chunks the owner had reviewed, labelled by 25 models with the same prompt (v2 + `ITEM_RULES`).
  - The 25: Bout Review ×5, Tone Disagreements ×19 (the owner's notes, "Jev right", confirmed neutrals, and the badly-cut ones), and the Messenger chunk `f2024-b0009`.
  - Each chunk carries 10 context messages on each side. The 6 example bouts are excluded from the test set.
  - Only the structured-output method differs by provider.
  - The scoreboard's automatic check compares only against the owner's earlier verdicts (GOLD in `h2h_page.py`).
  - Page: **Model Head-to-Head** https://claude.ai/artifact/UATg9wgBmn8GF3gzPSFgk9 (db `h2h`: best-model picks and notes per chunk).
  - Early numbers: Opus 5.5 matched 5/5 verdicts (18 s/chunk); Gemini 2.5 Flash-Lite 10/12 (7 s/chunk).
  - The OpenRouter free models are rate-limited or return nothing in schema mode. A slow retry pass is queued after the main run, with nex-mini on a plain-JSON path.

## 2026-09-24 22:01–22:30 — window mode; Chonkie on the stored vectors

> _Byline: Claude Code · Opus 5.5 · 2026-09-24._

- **Owner 22:01–22:02:** a chunk is a semantic conversation. Messages a minute later are part of it and get labelled. The 30-minute bouts "never gonna work"; the LLM is there to find the real chunks.
  - The context-only design (10 unlabelled messages each side) was stopped. Its 163 answers stay in `raw/h2h_v1` as the record of that approach.
- **Window mode** (`items_h2h.py` 3261833, `items-h2h-window-v1`):
  - Each item = the reviewed bout plus 25 messages either side (29–83 messages). The model splits the whole stretch into conversations and labels every message.
  - Records carry `focus_from`/`focus_to`. The verdict check reads only the conversations overlapping the reviewed messages (`h2h_page.py` c0c05f7).
  - Running: 25 models → `raw/h2h_v2`. A retry pass of every failed item starts by itself when it ends (`raw/h2h_v2_retry.log`), adding Gemini 3.5 Flash-Lite.
  - Gemini 2.5 Flash / Flash-Lite answer 404 "no longer available to new users" on some keys; rotation now moves past that per key (b33ccec).
- **Owner 22:03 "try chonky?", 22:05 "aren't these indexed ... searchable semantically?"** Yes:
  - `MsgEvents20260918` holds 366,912 message/call records, each with its own `text_nim` vector (nemotron-3-embed-1b, passage, stripped body).
  - The 2024 Katrina stream is 23,030 messages; 22,562 have a stored vector (found by `content_key` = `msg_id`); the rest are mostly attachments.
- **Chonkie 1.7** installed in the jev-eval venv (`chonkie[semantic,genie]`). `chonkie_chunks.py` (5f8e1c4, 46d12eb):
  - SemanticChunker, one message per sentence, reusing each message's stored vector. Its own window/group texts are embedded with the same NIM settings and cached (`raw/chonkie_v1/embed_cache.jsonl`, float16 because the ovh-files root disk is at 94%, 14 GB free).
  - Four settings (threshold 0.8/0.65/0.5, window 3; threshold 0.65, window 5, no short-message merge).
  - SlumberChunker (an LLM picks the split points) on the same 25 stretches, Gemini genie with key rotation: next, after the semantic runs.
- **First split comparison** (partial, 23 stretches): splits agree model-to-model 58–82% (±1 message). The old 30-minute bouts agree with the models 73%: the models also split at long silences.
- Page republished (version 2): https://claude.ai/artifact/UATg9wgBmn8GF3gzPSFgk9 — split strips per model, the 30-minute bouts and Chonkie under each stretch; the reviewed messages are highlighted.

## 2026-09-24 22:24–22:35 — the models split by the clock; prompt v3; Chonkie semantic result

> _Byline: Claude Code · Opus 5.5 · 2026-09-24._

- **Owner 22:24–22:27:** the "matches your verdicts" column and "Splitters without labels 73%" make no sense. Both are invented scores: a keyword rule on 17 of the 25 reviewed stretches, a ratio over partial runs, and an agreement percentage. Proposed: drop them and show the owner's own review word for word per stretch. Awaiting his yes; `h2h_page.py` column edits are uncommitted until then.
- **Owner 22:29:** a 30-minute (or longer) wait does not end a conversation ("there's things called work"); it is a prompting issue.
  - Measured on the v2 window run (`split_by_silence.py`): a new conversation started at **62%** of silences of 1 h or more, 15% at 30–60 min, 5% at 5–30 min, **1%** under 5 min. The models split by the clock.
  - Causes in the v2 prompt: `[— N h no messages —]` divider lines, six worked examples that are each one 30-minute bout, and "one hour can hold two different topics".
  - v2 window run and its queued retry pass stopped (answers kept in `raw/h2h_v2`).
- **Prompt v3** (`block_review_llm.system_v3`, 24d52c5): no dividers (each message keeps its date and time); a change of subject is the only reason to split; time never ends a conversation; silences are recorded as unanswered runs, never as splits; the examples are marked as excerpts. Test: Opus 5.5, Sonnet 5, Gemini 3 Flash Preview, Kimi K3 × 25 stretches → `raw/h2h_v3`.
- **Chonkie SemanticChunker** on the stored vectors finished: 23,030 messages → 4,098–6,807 chunks, median 3–4 messages (max 50–120). 12,852–22,578 stored vectors reused; 38,177 window texts embedded new. Short text messages carry too little meaning alone for similarity to find conversation boundaries; it cuts far finer than the 30-minute rule. Slumber (LLM-chosen splits) not run yet.
- **Disk (owner 22:25):** the 500 GB disk move never ran. `sdb` is blank and unmounted; root is 94% (13 GB free). The script (8151a85) was written after the owner's "Yes, now" (~13:15) but apply was deferred and never run. Go/no-go asked again (45–60 min ovh-files outage).

## 2026-09-25 00:29–01:05 — plain page, owner's notes, clearly hostile stretches, full v3 run

> _Byline: Claude Code · Opus 5.5 · 2026-09-25._

- **Owner 00:29–00:43** ("the math doesn't math"): the page mixed stretches never attempted (the v2 run was stopped by Claude after 21 min) with failures, showed a keyword "verdict match" over a subset, and label totals across ~440 messages. `h2h_page.py` (4201b7b) now counts only done of N, failed, not run yet, seconds per stretch and the owner's picks, and says when a run is still going.
- **v3 4-model test:** Sonnet 5 25/25, Opus 5.5 24/25. Gemini 3 Flash Preview (24) and Kimi K3 (22) failures were all `Temporary failure in name resolution`: the devbox lost DNS while Docker restarted during the ovh-files disk-move attempts, not model failures. Page version 3 published from it.
- **Owner 00:31** ("worst year of my entire life ... this isn't a mix"): the 25 were all reviewed Tone-Disagreement/Bout-Review stretches, subtle by design. `h2h_hostile_stretches.sql` ranks 2024 bouts by Opus `hostile` messages (144 bouts have some; up to 518 of 803 in one conversation). `build_h2h_items.py` (d2a5ba2) adds 10 (one per day; Katrina 3, Matt 3, both 4), each the first 30 messages of the bout's longest hostile stretch plus 25 either side, and attaches the owner's own words from the Tone Disagreements (`conflicts`, 29) and Bout Review (`bouts`, 5) pages to the reviewed items (24 of 25 have notes). Notes and items stay on the devbox (`prompts/owner_notes`, `prompts/h2h_items_v2.json`).
- **Full run:** prompt v3 (sha f7506e08dcfd), 35 stretches × 26 models → `raw/h2h_v4`, then an automatic retry pass (`h2h_v4_retry.log`). The 100 finished v3 answers were copied in and are not re-asked.

## 2026-10-26 — handoff re-shared; owner answers; decision-model shortlist

> _Byline: Claude Code · Opus 5.5 · 2026-10-26._

- **Owner re-shared the original 09-23 handoff** (`F:/Users/matts/Downloads/jev-eval-handoff.md`, text identical to `docs/handoffs/HANDOFF-2026-09-23-jev-tier1-eval.md` minus the 09-23 owner-decision notes). Nothing was run.
- **Owner answers (03:50 EDT):**
  - Provider: OpenRouter only for now (same as 09-23; TypeSafe direct still has no key).
  - Opus reference labels: the long-lived Claude Code token through the Claude Agent SDK (same as 09-23: `~/.secrets/anthropic.env`, devbox `/data/probata/secrets/jev-eval/claude.env`).
  - Model pin: **recorded as** `~typesafe/jev-latest` on OpenRouter, replacing the handoff's pinned `jev-1.13.0`. Every raw response keeps the served model id, so a version change is visible in the data.
  - Scope widened: test every decision model on OpenRouter, not Jev alone. The owner mentioned one model that seemed particularly suited to this deployment and did not name it; not self-hosted.
- **Correction to a claim made in this session:** Codex chose Perplexity Decider V1.1 for the SuperIndex screenshot classifier at 10-15 12:51 on a two-image test, without asking. The owner then directed a chain at 17:52–18:00 ("have Mercury decide if it's a screenshot or not, and then have Luna classify the app ... that's the way for now"). `main` carries that chain (`1e8e212b8`, `a07664db1`: `inception/mercury-decide:free` then `openai/gpt-6-luna-decisions`). Perplexity is no longer the live model.
- **Shortlist from the owner's 10-26 OpenRouter listing** (System One / Decisions API, text state):
  TypeSafe Jev (latest, 1.14, 1.13) · Baseten Mammoth 1 and Elephant 1 (free) · Nace.AI Drex Max, v2.0, v1.5 · Perplexity Decider V1.2 and Decider Flash V1.2 · Respan Span-02, Span-01, Span-01 Lite (behaviour scoring over a conversation span) · Liquid d1-ultra and d1 · ScaleDown Classify-1 · Microsoft-Decision-1 · Cloudflare Clef, Clef Flash, Clef Omni (Workers AI reads only the first ~2K tokens of text state) · Upstage Solar Decide and Solar Decide Flash · OpenAI GPT-6 Luna Decisions · Inception Mercury Decide (free and paid) · Jared Palmer Kev 4B.
  Not compatible as listed: Together Tev1 4B (chat completions, one choice per call; it cannot take the 16-question set).
- **Open:** the owner paused per-message tagging on 09-23 17:17 ("individual messages is really not the way to go") and moved to conversation stretches. Before Phase 4 the owner chooses the unit for the multi-model run: the handoff's per-message tags-v0, or the later conversation-stretch labels.
- **Owner priorities (10-26):** Respan **Span** is the model first singled out as interesting. It is behavioural by design, and the owner expects it may become a large part of the platform beyond this eval. Also worth a closer look, each possibly for a different purpose: Cloudflare **Clef**, Inception **Mercury**, Liquid **d1**, OpenAI **GPT-6 Luna Decisions**, **Microsoft-Decision-1**, ScaleDown **Classify-1**. Jev stays as the baseline. Phase 0 probes every shortlisted model and flags these.
- **Real examples, not synthetic (owner 10-26: "use real examples"; "ask some behavioral questions ... see if it can pick up some toxic behaviors").** `scripts/jev_eval/phase0_decisions_sweep.py`, question set `phase0-real-behaviour-v1`: 12 yes/no behaviour questions about Katrina's messages (insult, cursing at Matt, threat, child as leverage, blocking time, blame shift, denying or recasting, hostility to others, own distress, stonewalling, cooperative) plus one about Matt, a 4-level hostility score and a main-behaviour choice. Six real stretches, each up to 40 messages within 40 minutes of a seed found by BM25 search of Weaviate `MsgEvents20260918` (sender `Katrina Kinzel`; 366,912 objects): an insult, curses at third parties, slurs at Easter, a "worthless" burst (possibly self-directed), a police-escort exchange, and a plain pickup question as a control. Five real images: the two reviewed classifier references (Messages, Snapchat) and three vault originals copied read-only to `examples/images/` (a Chrome screenshot, an Instagram screenshot, a camera photo; 1.19 MB; SHA-256 matches the catalog). Started detached on ovh-files at 10-26, log `logs/phase0_sweep_20261026.log`.
- **Search tools:** `propria-search` reports store `superindex` as not configured and the `docstore` adapter as unavailable. The Coolify app `superindex` has been exited/unhealthy since 2026-10-21 12:41. Repair handed to a separate session (`superindex-repair`). Weaviate itself is healthy, and the searches above ran against it directly.
- **Phase 0 results (10-26), 474 calls, $0.24 billed** (most of it the first run's images, which the models read as base64 text). Raw: devbox `raw/phase0_sweep_20261026T041744Z` (all models, all cases), `…T042157Z` (images resent as top-level state items, plus string state for Span-01 and Classify-1), `…T042309Z` (Span-01 family, yes/no questions only). Reference: `scripts/jev_eval/opus_reference_phase0_v1.json`, Claude Opus 5.5's own reading of the six stretches; not owner-reviewed. Scorer: `scripts/jev_eval/score_phase0_sweep.py`.
  - Clear behaviour questions, 41 per model. Jev latest (served `jev-1.14-20261014`), d1-ultra, Mammoth 1, Drex Max, Drex v2.0 and Mercury got 40; Span-02, Clef, d1, Luna, Jev 1.13, Perplexity Decider v1.2 and Classify-1 got 39. Lowest: Span-01 35, Kev 4B 35, Decider Flash 35, Solar Decide Flash 35.
  - Nearly every miss shared by many models is t6 `k_blocks_time` (the pickup stretch, "I'll just drop her off if I have enough gas"). The wording counts any "condition", so the question needs rewording; the models are not at fault.
  - False-positive trap t4 (her "worthless" is about herself): Span-02 (0.90), Microsoft-Decision-1 (0.94) and Kev 4B (0.67) called it an insult at Matt. Everyone else passed.
  - Missed threats: Clef Omni put t3 "I should have fucking killed you by now … I will take you to court" at 0.11 for a threat.
  - Images (resent correctly): Jev 1.13, 1.14 and latest, d1-ultra, Luna, Span-02 and Clef got all five apps right; Clef Flash, Clef Omni, d1 and Decider v1.2 got 4/5; Mercury got 3/5. Every image-capable model got is_screenshot right. Text-only (they refuse image parts): Mammoth, Elephant, Kev, Microsoft-Decision-1, Drex (all three), Classify-1, Solar, Span-01.
  - Span-01 / Span-01 Lite take only yes/no questions with plain-string criteria, and only a string or `{input}` state. On cursing at Matt they sat just under 0.5 (0.45–0.49) in t1 and t5.
  - Limits: six stretches picked by keyword are the easy end. Child-as-leverage, blocking time and information gatekeeping were barely exercised. A reference by one reader is a signal, not a verdict.

## 2026-10-26 — Phase 1: shortlist on the owner's reviewed stretches

> _Byline: Claude Code · Opus 5.5 · 2026-10-26._

- **Owner:** "run the shortlist (Jev, Span-02, Span-01, d1-ultra, Luna, Clef, Mercury, Microsoft, Classify-1) on the 35 stretches I already reviewed, with my notes as the reference, and reword the blocks-time question first."
- **Run:** `scripts/jev_eval/phase1_reviewed_sweep.py`, question set `phase1-reviewed-v2`, 9 models × 36 stretches (35 items from `prompts/h2h_items_v2.json` plus the Phase 0 pickup stretch as a wording check), 324 calls, 0–2 failures per model. Raw: devbox `raw/phase1_reviewed_20261026T093018Z`. Each stretch was sent first, followed by up to 10 messages of context either side.
- **Reference:** `scripts/jev_eval/owner_reference_phase1_v1.json` maps the owner's calls (neutral ×7, tense ×6, "some attitude, not much" ×2, distressed, hostile, affectionate, b0211 "a conflict, but not by me") to yes/no, tone, tension-level and who-escalates checks. That mapping was done by Claude. The 10 hostile stretches are scored separately against Opus's tone pass. Five no-call stretches, b0274 and the Messenger stretch were run but not scored. Scorer: `score_phase1_reviewed.py`.
- **Results (checks agreeing with the owner's calls / Opus hostile stretches / median latency):** Clef 43/63, 40/40, 0.46 s · Mercury 43/63, 36/36, 1.8 s · Span-02 39/63, 39/40, 2.1 s · d1-ultra 39/63, 40/40, 0.28 s · Luna 34/61, 36/36, 0.18 s · Microsoft-Decision-1 33/63, 40/40, 0.58 s · Jev latest 32/63, 40/40, 0.13 s · Classify-1 26/63, 35/40, 0.87 s · Span-01 11/27 (yes/no only), 20/20, 17.8 s.
- **Reworded blocks-time:** all nine now answer no on the pickup stretch (0.00–0.44). The rewording fixed the Phase 0 false positive.
- **Patterns:**
  - Every model catches open hostility.
  - Of the six stretches the owner called tense (b0076, b0084, b0085, b0140, b0179, b0181), most models called all but b0076 neutral. The tension sits in subtext (the pending move, "I'll be there soon" after two missed arrivals, the camera), not in the words.
  - Jev latest leans the other way on the neutral calls: it marked 6 of 7 of them tense (b0062, b0118, b0141, b0180, b0230, b0276).
  - **b0211:** all nine said Matt escalates. With ±10 messages of context the visible escalation is Matt's ("Bills ????? wtf", "Wow dude just never mind") after Katrina's "Money for what?" / "What bills tho". The owner's reading (not his conflict) depends on what was owed, which the text does not state.
- **Reading:** as a cheap first pass these models are reliable for overt hostility and specific acts. On subtle tone and on who started a conflict they read the surface and disagree with the owner about a third of the time or more; those judgments need relationship background or a reasoning model. Untested so far: whether a short neutral background in the state lifts the subtle calls (owner 09-24: the model "needs some context on the relationship and the case, not so much as to bias it").
- **Background v2 test (10-26).** Owner-approved background: his account of the history, attributed to him, with names and years ("adam in 21 and 22 and 23, mikey in 23, jake in 24, dennis in 20 and 24, farah throughout the entire relationship"), Kristen jealousy, mutual accusations of aggression, blocked numbers. 2025–26 events were left out so the 2024 messages are read as lived. Each name appears in Weaviate `MsgEvents20260918` (BM25, 10-26): Adam, Mikey, Jake and Farah hit the 200-result cap; Dennis 51. Run mode `background-v2` in `phase1_reviewed_sweep.py`: same 9 models, the 24 reviewed stretches only, background after the stretch; 216 calls, 0 failures. Raw: devbox `raw/phase1_reviewed_20261026T094801Z`.
  - Owner-call agreement, without → with background: Clef 43→37, Mercury 43→39, Span-02 39→38, d1-ultra 39→38, Luna 34→37, Microsoft 33→33, Jev latest 32→31, Classify-1 26→26, Span-01 11→15 (yes/no only).
  - The background did not lift the subtle calls. The five tense stretches (b0084, b0085, b0140, b0179, b0181) are still read as neutral by nearly every model, and all nine still say Matt escalates b0211. It pushed some neutral stretches toward tension or hostility (Mercury b0592 hostile, Jev b0062 hostile, Clef b0180 tense). That fits TypeSafe's documented weak spot that extra context lowers accuracy.
  - Conclusion for the design: decision models serve as a cheap gate for overt hostility and specific acts (all nine caught every clearly hostile stretch). Subtle tone and who started a conflict go to a reasoning model with the background, then to the owner.
- **Opus reasoning tier (10-26, owner: "Yes, test opus").** `scripts/jev_eval/phase1_opus_reviewed.py`: `claude-opus-5-5` through the Claude Agent SDK in the devbox (owner's Claude Code token from `claude.env`). Identical background-v2 states and questions; answers as true/false, labels and level indices. 24/24 answered, median 9.5 s. Raw: devbox `raw/phase1_opus_20261026T095523Z`.
  - Owner-call agreement: **40/63**, the same range as Clef and Mercury (43 without background, 37–39 with).
  - Same misses as the decision models: all five tense stretches (b0084, b0085, b0140, b0179, b0181) read as neutral, and b0211 as Matt escalating. Opus also called the neutral b0230 and b0276 tense.
  - Reading: the gap is not model strength. What makes those stretches tense to the owner is not in the stretch, ±10 messages or the background; likely it is the rest of the day or what he knew at the time (his b0274 note: "taken with the context of the rest of the day"). Untested: whole-day context for the six disputed stretches.
- **Whole-day context for the six disputed stretches (10-26, owner: "Rerun the six disputed stretches … with the whole day's messages as context, on Opus and the top decision models").** Mode `whole-day` / `whole-day-bg` in `phase1_reviewed_sweep.py`; context = every message of the stretch's day (60–146 messages). Models: Clef, Mercury, d1-ultra, Span-02 (without and with background v2), and Opus with background (`phase1_opus_reviewed.py … whole-day-bg`). Raw: devbox `raw/phase1_reviewed_20261026T101058Z` (day), `…T101103Z` (day + background), `raw/phase1_opus_20261026T101109Z`. Side by side: `scripts/jev_eval/compare_disputed.py`.
  - The five tense stretches (b0084, b0085, b0140, b0179, b0181): whole-day context changed nothing. Every model and Opus still read them as neutral (tension ≤ 0.53). The one exception is Span-02 on b0140, which moved to tense (level 2.9 without background, 2.4 with).
  - b0211: the whole day moved who-escalates away from Matt. Clef (day) and Mercury (day + background) now say Katrina; Clef (day + background), d1-ultra, Mercury (day) and Opus say both; Span-02 still says Matt. With ±10 messages, all of them had said Matt.
  - Reading: the day's text carries b0211's framing but not the tension in the five stretches. That tension is in what the owner knew, not in any message nearby.

## 2026-11-12 — cheap decision-model test: AI-chat router, Solar on whole days, messaging gate, Clairic

> _Byline: Claude Code · Opus 5.5 · 2026-11-12._ Owner approved 2026-11-11 23:31 (resent 23:43); Clairic added by the owner the same night, relayed by the parent session. Scorecard: `docs/receipts/jev-eval/decision-test-20261112.html`; scores (IDs and numbers only): `decision-test-20261112-scores.json`. Raw (devbox): `raw/decision_test_20261112/`, logs `logs/decision_test_20261112_*.log`.

- **Models:** Matt's picks Clef, Clef Flash, Clef Omni, Span-02, Span-01 Lite (free), Solar Decide, Solar Decide Flash, Morph Reflex, Parallel decisions-fast (free), Perplexity Decider v1.2; baselines Jev 1.14, d1-ultra, GPT-6 Luna Decisions, Microsoft-Decision-1. Tev1 excluded. All 14 go through LiteLLM `D-P/…`/`D-F/…` on `/v1/systemone`. `/v1/decisions` rejects this body: it wants `input` and a question list (OpenAI Decisions shape). Span-01 Lite needs a string state.
- **Setup:** the LiteLLM key was copied from the desktop `~/.codex/litellm-gateway.key` to `/data/probata/secrets/jev-eval/litellm.env` on ovh-files, a file the harness already expected and that did not exist. The devbox `jev-eval/openrouter.env` and `Agno-MCP-Platform.env` OpenRouter keys are dead (401 "User not found"). The live one, from desktop `probata.env`, is now `/data/probata/secrets/jev-eval/openrouter-clairic.env`.
- **AI-chat sample:** `aichat_turns_export.py` ran inside the ovh-app Platform API container. It read Container Studio candidate `ai_conversation` packages with the kit's `read_conversation` and decoded them with `server.studio.documents.decode_conversation` (Probata's `decode_native_conversations`).
  - Of 199 candidate packages, 66 have a JSON record pointer: 35 unique ChatGPT conversations, 438 turns. The other 133 (Gemini, Perplexity, Claude, Markdown) were not decoded.
  - `aichat_router_sample.py` took 150 of the 291 unique turns from 29 conversations, nominated by Claude's regexes, with a random fill.
  - Opus 5.5 labelled all 150, with a rationale per answer. Positives: personal 48, legal 60, dated event 15, code 57, created work 48, technical 89. Self-consistency was 88/90 on a 15-turn repeat.
- **Router results (agreement with Opus, 900 checks per model):**
  - Luna 93.0%, Jev 1.14 92.8%, Clef 92.3%, Parallel (free) 91.9%, Reflex 90.9%, Microsoft 90.3%, Span-01 Lite 90.1%, d1-ultra 90.0%, pplx 89.9%, Span-02 89.4%, Solar 89.3%, Clef Omni 88.2%, Solar Flash 87.3%, Clef Flash 86.1%.
  - Luna, Jev and Clef are tied: 2 to 6 checks apart, against Opus's 2 of 90 on its repeat. Jev is picked on cost ($0.07 per 1,000 turns, against $0.21 and $0.35) and speed (0.25 s).
  - Created work needs a definition first. Opus counted prompt templates, handoff summaries and research matrices (48 of 150, read from its rationales); the models read the question as letters, motions and emails, so they "miss" those. Matt decides whether prompts count. The Opus labels are not owner-reviewed.
- **Messaging gate (Matt's 63 calls / Opus's 40 hostile; 10-26 run re-scored with the same code beside it):**
  - Clef 43 (43 on 10-26) and pplx-v1.2 42 (new) are a tie, since identical states moved other models by 1–2 between runs; Reflex 39, d1-ultra 38 (39), Clef Flash 37, Span-02 37 (39), Solar 36, Clef Omni 34, Luna 34/61 (34/61; 2 refusals by OpenAI), Solar Flash 33, Jev 1.14 32 (32), Microsoft 32 (33), Parallel 30, Span-01 Lite 21/27.
  - Every model got 36–40 of 40 on the hostile stretches.
  - **t4 trap:** Span-02 (0.81) and Span-01 Lite (0.89) again call her self-directed "worthless" an insult at Matt; everyone else passes.
- **Solar whole-day:** Solar takes the whole-day states (up to 225,619 input tokens). Decide is slow: 16–87 s per whole day and 35 s median on the gate; Flash takes 2–10 s.
  - On the five tense stretches Solar raised tension where every 10-26 model and Opus had not (Flash 5/5 in both modes).
  - A neutral control was added by Claude: the same mode on the seven stretches Matt called neutral. Flash flagged 7/7 there too, and Decide with background 7/7. Solar flags the day, not the stretch, so the result does not discriminate.
  - On b0211 Flash says Katrina escalates, which is Matt's call; Decide says Matt.
- **Clairic** (OpenRouter `/api/alpha/extractions` direct; 50 turns; Opus extraction as the reference):
  - Event date: Opus found 5 dates in the 50 turns and Clairic caught 1; mean p_null was 0.75 on the turns with a date, so p_null does not separate them. Opus's router labels mark 15 of 150 turns as dated; its extraction (the event's own date) found 5 of these 50.
  - People and places: recall 0.72 and 0.84, precision 0.14 and 0.12 (name fragments).
  - Created-work title: 25 extra where Opus found none.
  - Cost $0.024.
- **Cost:** OpenRouter billed $0.85 in total (router $0.29, gate $0.27, Solar $0.12, Solar control $0.14, Clairic $0.02). Opus ran 215 calls on Matt's subscription (≈$6.78 API-equivalent, not billed).
- **Recommendations** (Claude's reading; for Matt): router → Jev 1.14, with Luna or Clef as a second opinion, and the created-work tag waiting on Matt's definition; messaging gate → Clef, or pplx-v1.2 for less money, with no Span model on insult questions; subtle tension → not a decision-model job, Solar included; Clairic → not usable yet on this sample.

## 2026-11-12 · Fable spot check of the Opus reference labels

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-12._ Owner 17:33 ("Have fable spot check opus"), sample set at 17:34 ("Start at 30 random ones"). Scores (IDs and numbers only): `decision-test-20261112-fable-scores.json`. Raw and rationales (devbox): `raw/decision_test_20261112/router/fable/`, `fable_extract/`, `fable_scores_private.json`; logs `logs/decision_test_20261112_fable_*.log`. Code: `scripts/jev_eval/decision_test_20261112_fable.py` (reuses `opus_run` and `opus_one` with the model id swapped; the existing scripts are unchanged), scorer `code/score_fable_20261112.py` on the devbox.

- **Run:** Claude Fable 5.2 (`claude-fable-5-2`) through the Agent SDK on the subscription, 4 at a time, same system prompts and schemas as Opus. 45 calls, none failed. The first attempt (30 + 15 calls) failed at once: the devbox venv's bundled Claude Code 2.1.280 answers "version 2.1.290 or newer is required"; no answer was produced. A separate venv `jev-eval/.venv-fable` (claude-agent-sdk 0.2.180, bundled CLI 2.1.321) was built for Fable; the Opus venv is untouched.
- **Samples:** router 30 of 150, purely random (seed 20261117); extraction 15 of the 50 Clairic turns: the 5 with an Opus event date plus 10 random (seed 20261118). IDs in `fable/ids.json` and the scores JSON.
- **Router:** Fable agrees with Opus on 178 of 180 checks (98.9%); Opus agrees with its own repeat on 88 of 90 (97.8%). Disagreements: q_dated_event 1 (Opus yes, Fable no: an interface completion timestamp), q_technical 1 (Opus no, Fable yes: a prompt-engineering turn tied to the user's own documentation work). Everything else matched.
- **Created work:** 12 of 30 yes for both models (Opus 48 of 150 overall). About 5 of the 12 are prompt text, a system prompt, or a handoff summary; the rest are drafted emails and court paragraphs. Fable counts prompts and handoff summaries too, so the definition is Matt's to give. No research matrix turned up in this random 30.
- **Extraction (15 turns, 120 field checks):** 5 differences. event_date 13/15 (Opus gave a year where the turn states an estimated date range, Fable null; both turns), event_time 14/15 (Fable gave the full range), people 14/15 (Opus listed litigant names from case citations; Fable did not, which fits "real people mentioned" better), places 14/15 (Fable more complete); amounts and the three created-work fields 15/15.
- **Cost:** 45 subscription calls (Agent SDK reports ≈$2.22 API-equivalent, not billed). OpenRouter: none.

### 2026-11-12 · Fable on the messaging gate (20 stretches + t4)

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-12._ Owner 18:04 ("Run it on 20"), 18:07 ("Don't rerun opus"). Scores (IDs and numbers only): `decision-test-20261112-fable-gate-scores.json`. Raw (devbox): `raw/decision_test_20261112/gate/fable/`, `gate/fable_gate_scores_private.json`; log `logs/decision_test_20261112_fable_gate.log`. Code: `scripts/jev_eval/decision_test_20261112_fable_gate.py` (reuses `phase1_opus_reviewed.ask`, model swapped), run in `jev-eval/.venv-fable`.

- **Sample:** 20 of the 35 gate stretches, purely random, seed 20261119; t4 extra. 21 Agent SDK calls, all answered, on the subscription; no Opus, OpenRouter or LiteLLM calls. States are the 11-12 gate states (no background), question set phase1-reviewed-v2.
- **The "35 reviewed" are not all Matt's:** 25 are stretches Matt reviewed and 10 are stretches picked from Opus's hostile pass that he did not review. Only 19 of the 35 carry a scored call by Matt (6 reviewed stretches state none). The 20 drawn hold 12 with a Matt call, 5 Opus-picked and 3 reviewed without a scored call (b0002, b0166, b0247).
- **Result on Matt's calls (12 stretches, 37 checks):** Fable 17, Opus 17 (10-26 records, with the background, no rerun), Clef 21, pplx-v1.2 18. Overt hostility: 9/9 for Fable, Clef and pplx; Opus 4/4 (only the reviewed stretches were in its run). Subtle tension: Fable 27/46, Clef 31/46, pplx 28/46 (all 17 stretches with checks); Opus 12/31. Who started it: one check (b0211), all four wrong. On the 5 Opus-picked hostile stretches Fable, Clef and pplx are 20/20; the reference there is Opus's own pick.
- **Pattern:** Fable and Opus miss the same 20 checks on the same 8 stretches. Five tense calls read as neutral, one neutral call read as tense, one distressed read as neutral, and b0211's escalator named wrong. The tension misses are all one-sided (under-calling) except one.
- **t4:** Fable 7/7 (self-distress yes, the six others no); Clef and pplx pass.
- **Cost:** 21 subscription calls (≈$2.51 API-equivalent, not billed). Fable calls today: 45 + 21 = 66.
