_Byline: Claude Code · Sonnet · 2026-11-15 (Engram history slice E, read-only)_

# E. Classification, decision models, sentiment/mood and behavioural analysis: history and current state

Owner request (Matt Salem, 2026-11-15): "Look up the conversation in regards to classification and decision models and sentiment and mood analysis. Behavioral analysis." Follow-up (14:48): "Reconcile the best way to handle all of that. Where it fits in, how to fit it in, what module needs to be aware of it." (answered in section F, every item there is a proposal).

## How this was gathered, and what was not found

- 16 Engram searches were run (limit 8-12; some with `project="Propria"`). Terms included: decision models classification router, Jev TypeSafe Tier-1, sentiment mood analysis messaging, behavior labels episode symmetric, block review segmentation by subject, love bombing / parental blocking / DARVO / triangulation, LIWC pattern dictionary, narcissistic abuse grouping view, SetFit zero-shot router Matt labels, decision-test 2026-11-12, forensic pattern detection uncertain needs_review, neutral hides the good, hindsight/tri-temporal.
- **Engram does NOT hold the 2026-09-23/24 Jev and block-review sessions, the 2026-11-11 22:18-22:24 "split system" session, or the 2026-11-12 13:37/15:29 narcissistic-abuse rulings.** The newest rulings on these topics live only in repo files (paths below). I did not find an Engram conversation for the 2026-11-12 decision test. Engram does hold: the 2026-10-17 LIWC-style dictionary review, the 2026-08-30 prompt-refinement session, the 2026-10-16/17 classification (filing) convention, the 2026-11-09/10 decision records (tri-temporal, "no walk"), and the 2026-11-15 intermediate-intelligence handoff (`conv_X-QQmtKiywxvEYoU5v0vB`).
- I read repo files fully where named: `SPLIT-EXTRACTION-DESIGN.md`, `CHAT-CONTEXT.md`, `AI-CHAT-PACK-v0.2-DRAFT.md`, `HANDOFF-2026-09-23-jev-tier1-eval.md`, `receipts/jev-eval/RUNLOG.md` (09-24 through 11-12 sections), `receipts/2026-11-12-brain-ai-chat-pack-v02.md`, `REEVALUATION-20261115.md` (section 4-5), `OWNER-RULES.md` time rule, `decision-register.md` D-22. I only skimmed `MERGED_behavior_seed.md` (grep for polarity and neutral) and did not open the scorecard HTML or the scores JSONs beyond their key lists.
- SD-064 (20-row behaviour table) and SD-065 (restrictions) are cited but not in the repository; the pack doc says so. D-22 in `docs/planning/custody-analysis-20261007/sources/decision-register.md:489` is the nearest readable source.
- I did not read in full the Engram conversations `conv_wji4ArnW2KVBLXUZyt-24` (2026-08-30), `conv_KNyVtgMK_yxg2AAzuDvHi` (LIWC) beyond the search chunks that quote them (which are verbatim assistant review text, not full reads). Marked UNSURE where I rely on chunks only.

---

## A. OWNER RULINGS AND CORRECTIONS

Format: date/time, quote, source. "Verbatim" means the owner's words as recorded in that source; many were recorded as paraphrase by Claude and are marked.

### A1. Classification and routing

- **2026-11-11 22:18** "we need a split system." Source: `docs/planning/unity-conversion-20261109/SPLIT-EXTRACTION-DESIGN.md` §0 (tiers 0-3; each stage runs on all that reaches it and passes on only what is relevant).
- **2026-11-11 22:22** Brain placement "probably a" (the Brain receives Tier 1-2 output; it does not re-extract raw text). Same file §0. Topic router "starts zero-shot, and Matt corrects its output"; corrections later train a SetFit router (§0, §8). The SetFit/GLiNER/LangExtract/ColBERT tool choices are Claude's proposals (§10 lists them as "Choices Claude made that Matt did not state").
- **2026-11-11 11:09** "can't make comparisons without a baseline so everything is extracted. we just leave coding, programming and non-historical non-personal history behind". Exclusion only at conversation level; mixed or uncertain conversations are extracted. Source: `CHAT-CONTEXT.md`; restated in pack doc §1.
- **2026-11-11 11:07** "it needs to extract all personal recollections and events". Source: `CHAT-CONTEXT.md`.
- **2026-11-11 10:21** purpose: AI chats carry "my recollection of events which we need to find evidence of in the message corpus". Chats are leads; nothing is evidence until promoted. `CHAT-CONTEXT.md`.
- **2026-11-15 14:17 (answering REEVALUATION plan)** "the Brain contract changes, then chunking the canonical turns into Brain documents, then running the router and LangExtract alongside the Brain's own ai_chat indexer so their candidates can be compared before review. -- This would be the direction I would want to go. Plus we have like some model reviews to do. Somewhere in that process also it's multipass process." Source: `docs/planning/intermediate-intelligence-20261113/REEVALUATION-20261115.md` §4 (option B).
- **2026-11-15 14:21** per-file metadata review before extraction (phase 2b). REEVALUATION §5 table.
- **2026-11-15 14:30 / 14:32** "All of the reviews surfaces. After it bakes it through intake, after it settles into where it's at, all of the review surfaces should have a check box that allows me to either select it as relevant evidence or irrelevant remove. I don't know. We'll figure that out." Engram `conv_X-QQmtKiywxvEYoU5v0vB` seq 33-34.
- **2026-10-16/17 (a different "classification")**: Engram filing convention. "everything that is architecture related? Needs to be. Tag as propria. Actual processing and casework. Is custody case." Engram `conv_YpcMrCPvDxf07nbSPrHiy`. Not a pipeline classifier; noted so the word is not confused.
- **Standing:** "Detector output is candidates only" and "The detectors suggest. THEM I select them." (2026-11-11 16:29-22:55, `CHAT-CONTEXT.md`) applies to package detectors, not to the topic router, but is the same candidate/approve pattern.

### A2. Decision models and evaluation

Which models were tested, and results (all from `docs/receipts/jev-eval/RUNLOG.md` unless noted):

- **2026-09-23 09:30** "Opus needs to do the classification and any reasoning work and validating the results." Reference labels by `claude-opus-5-5`; cheaper models only gather facts. Source: handoff preamble. (Reference labels are "reference, not ground truth", handoff Phase 3.)
- **2026-09-23 09:41** OpenRouter only for Jev (no TypeSafe key). **2026-09-23 14:15** Opus via Claude Code subscription token through the Agent SDK; checkpoint to review Opus labels before Jev runs.
- **2026-09-23 17:17** owner paused per-message tagging: "individual messages is really not the way to go" (RUNLOG 10-26 "Open"). The 09-23 handoff's per-message `tags-v0` set is therefore historical.
- **2026-09-24 20:46-21:15 owner review of 29 Opus-vs-Jev disagreements** (Opus right 12, Jev right 7, notes only 10). Owner notes (RUNLOG): "there was more to this conversation" (x5), "why was one message evaluated", "by stripping out one message it destroyed the context", "hasn't marked one good thing", "I almost want to take neutral away", b0149 anger at her brother, b0291 silences and blocks. Verdict recorded: "Jev over-reads tension and Opus under-reads it."
- **2026-09-24 21:40-22:35** models on block review (prompt v2, six worked examples from the owner's notes): Gemini 3.8 Flash clean (after one 503); Gemini 3 Flash Preview ok; Gemini 3.7 Flash 503; Gemini 3.1 Pro no quota; Gemma 4 31B ok but slow (412 s); Nemotron 3.5 Lightning rejected `guided_json` and returned 1 conversation not covering the block (unusable as prompted). v3 4-model test: Sonnet 5 25/25, Opus 5.5 24/25; Gemini and Kimi K3 failures were DNS, not model quality.
- **2026-09-25 00:29-00:43** owner: "the math doesn't math" (page mixed unattempted and failed items); "worst year of my entire life ... this isn't a mix" (the 25 reviewed stretches were all subtle by design, so clearly hostile stretches were added). Led to counting only done/failed/not-run.
- **2026-10-26 owner priorities**: Respan Span first singled out ("behavioural by design ... may become a large part of the platform"); also Cloudflare Clef, Inception Mercury, Liquid d1, GPT-6 Luna Decisions, Microsoft-Decision-1, ScaleDown Classify-1; Jev stays baseline. Scope widened to all decision models on OpenRouter. Owner 10-26 reference request: "run the shortlist ... on the 35 stretches I already reviewed, with my notes as the reference, and reword the blocks-time question first."
- **2026-10-26 Phase 1 results (agreement with Matt's calls / Opus-hostile)**: Clef 43/63, 40/40; Mercury 43/63, 36/36; Span-02 39/63; d1-ultra 39/63; Luna 34/61; Microsoft-Decision-1 33/63; Jev latest 32/63 (leaned tense on 6 of 7 neutral calls); Classify-1 26/63; Span-01 11/27 yes/no only, 17.8 s. Opus with background 40/63. Whole-day context changed nothing for the five tense stretches (b0084, b0085, b0140, b0179, b0181). Background v2 did not lift subtle calls. b0211 (who started the conflict): all nine said Matt; with whole day, some moved to Katrina or both. RUNLOG conclusion: "decision models serve as a cheap gate for overt hostility and specific acts ... Subtle tone and who started a conflict go to a reasoning model with the background, then to the owner." The RUNLOG's "what makes those stretches tense is likely what the owner knew" is Claude's reading.
- **2026-11-11 23:31 (resent 23:43) owner approved** the 11-12 cheap decision-model test; Clairic added the same night. Matt's picks: Clef, Clef Flash, Clef Omni, Span-02, Span-01 Lite, Solar Decide, Solar Decide Flash, Morph Reflex, Parallel decisions-fast, Perplexity Decider v1.2; baselines Jev 1.14, d1-ultra, Luna, Microsoft. RUNLOG 2026-11-12.
- **2026-11-12 results**: AI-chat router, 900 checks per model against Opus: Luna 93.0%, Jev 1.14 92.8%, Clef 92.3%, Parallel (free) 91.9% ... Clef Flash 86.1%. Opus's own repeat: 88/90. Created work: Opus counted prompt templates, handoff summaries and research matrices (48 of 150); models read it as letters, motions, emails; "Matt decides whether prompts count." Gate (Matt's 63 calls): Clef 43, pplx-v1.2 42, Reflex 39, d1-ultra 38 ... Jev 1.14 32; every model 36-40/40 on hostile stretches; t4 trap ("worthless" self-directed): Span-02 and Span-01 Lite wrongly call it an insult. Solar flags the day, not the stretch (7/7 on neutral control). Clairic: event date caught 1 of Opus's 5; people/places precision 0.14/0.12. Cost: OpenRouter $0.85; Opus 215 subscription calls.
- **2026-11-12 17:33 / 17:34** "Have fable spot check opus" ("Start at 30 random ones"). 18:04 "Run it on 20"; 18:07 "Don't rerun opus". Results: Fable agrees with Opus on 178/180 router checks (98.9%); extraction 5 differences in 120 field checks; messaging gate on Matt's 12 calls: Fable 17/37, Opus 17, Clef 21, pplx 18; Fable and Opus miss the same 20 checks (under-calling tension). Finding: only 19 of the "35 reviewed" stretches carry a scored call by Matt (25 reviewed, 10 Opus-picked not reviewed by Matt).
- **RUNLOG "Recommendations (Claude's reading; for Matt)"**: router -> Jev 1.14 with Luna or Clef second opinion; created-work tag waits on Matt's definition; messaging gate -> Clef or pplx-v1.2; subtle tension -> not a decision-model job, Solar included; Clairic not usable yet. **Not a Matt decision.** I found no Matt statement choosing a router model.
- **Matt's verdicts so far on models** are only: priorities (10-26), approval of the 11-12 test, the Fable spot-check order. No stated final pick. UNSURE: whether Matt reviewed the 11-12 scorecard (`decision-test-20261112.html`).
- **2026-11-15 14:17** "Plus we have like some model reviews to do. Somewhere in that process also it's multipass process." Plan phase 3a: "Pick the model for each task by measuring, before any full run ... Each task has a named model with its miss rate on held-out samples. Matt has seen the misses. Nothing is chosen on aggregate agreement alone." (REEVALUATION §5, a plan row, not an owner quote.)
- **Model routing facts**: Primary LLM `nvidia/nemotron-3-ultra-550b-a55b` (global AGENTS.md, owner 2026-11-05); never glm-5.1 (owner 2026-09-25). Owner 2026-11-10 04:35-04:37: embedding on Google Colab with an open/free model (Engram `conv_PYclv8zPlfu5CeiqIwxEr`); model not chosen.
- **2026-10-31 model calls**: "The Workbench's model features (copilot, classification, sentiment, repairs, tools) call models through the LiteLLM proxy on the server." (`docs/OWNER-RULES.md:28`, as quoted in OWNER-STATEMENTS.) The only place "sentiment" is named as a platform model feature.
- **2026-11-11 (22:35-23:10)** "every usable decision, free and low-cost model goes into LiteLLM, added live through its admin API." `CHAT-CONTEXT.md`.

### A3. Sentiment and mood

- No owner statement found that defines "mood". The only sources: `OWNER-RULES.md:28` (sentiment as a Workbench model feature through LiteLLM, 2026-10-31); SPLIT-EXTRACTION-DESIGN §1 "**Sentiment over time, for timelines and graphs.**" (Claude's list of what has to come out; Tier 1 "quick sentiment pass", views are queries, no LLM at view time: §0 "No LLM for the views"); the 09-24 notes below.
- **2026-09-24 owner notes (RUNLOG, 'Owner review')**: '"Neutral" hides the good' ("hasn't marked one good thing"; "I almost want to take neutral away"; "flag working together and planning to move in, for the later contrast"). "Upset about a third party is not hostility toward her" (b0149). "Her silences and blocks must be flagged" (b0291). Implemented in prompt v2: no catch-all neutral, "logistics" only for no-emotion stretches; cooperation, warmth, planning and repair are labels.
- **Standing instruction (ChatGPT memory export, 2025-12-09)**: "For forensic pattern detection, default to 'uncertain' with needs_review: true and an empty evidence array. Mark a pattern present only when supported by evidence, and absent only when explicitly contradicted." Engram `conv_juX24nPjGSpQGu6uNpYrS` / `conv_C4sod-NzXFUQsRRS8RcNO`. Echoed in the forensic-interviewer schema (14 micro-layer categories, default `present=uncertain`, Engram `conv_ilvCDZCnoMNlUS-GIxkN5`).
- Measured: the decision models read overt hostility well and subtle tension badly (A2). No owner decision on how mood is represented or stored.

### A4. Behavioural analysis

- **2026-11-11 11:01** theme list "narcissistic abuse, love bombing, deceitfulness, parental blocking, conflict" are "labels applied ON TOP of that complete set, as episode-level hypotheses per D-22/SD-065 (never a label on a person, same definitions applied to every party, cooperation and repair retrieved too)." `CHAT-CONTEXT.md` (this is Claude's recording of the owner's 11:01/11:07 direction; the exact 11:01 sentence is not preserved verbatim in the file).
- **D-22 (RESOLVED, `decision-register.md:489-518`)**: 19 operational hypotheses; "Do not infer diagnosis, narcissistic personality disorder, intent, credibility, deception, parental-alienation syndrome, abuse, contempt, or statutory violation from pattern matching." Seed: "patterns are hypotheses, the source ontology has a single-party perspective, detectors must run symmetrically, and uncertain cases should not be labeled." (deployment-unverified)
- **2026-09-24** "Every label applies to both people"; block labels are multi-label with who / at whom / intensity 1-3 / evidence indexes; `responds_to_i`; unanswered runs. SPLIT-EXTRACTION-DESIGN §1, §4 ("history: block review v2").
- **2026-11-12 13:37 "Install as recommended"**: ai_chat pack v0.2.0 approved and installed: 20 new predicates incl. `ep_love_bombing`, `ep_deceit`, `ep_parental_blocking`, `ep_conflict`, `ep_darvo_like`, `ep_reality_destabilization`, `ep_commitment_withdrawal_cycle`, `ep_communication_restriction`, `ep_cooperation`, `ep_repair`, `ep_triangulation`, `ep_threat` (12 `ep_*`), plus `recollects`, `event_occurred`, `participated_in`, `event_before`, `event_after`, `recalls_uncertainly`, `related_to`, `interacted_with`. Rulings: `ep_triangulation` and `ep_threat` kept; entity types add person/organization/event/document/account; pilot agent key gets `brain:read_pii`. Guidance text (approved as written): "Behaviour labels are hypotheses about one episode, never about a person ... Apply every definition identically to every party, including the speaker. For every negative pattern, also look for cooperation and repair ... Quote the span that triggered each label and give the strongest benign reading next to it. Every label starts in review state `hypothesis`." Pack doc §3, §5.
- **Grouping view "narcissistic abuse"**: 2026-11-12 13:37 a "grouping view" answer (not a predicate; an inert `memoryModel.attentionHints` entry cue `narcissis` preferring `ep_darvo_like`, `ep_reality_destabilization`, `ep_commitment_withdrawal_cycle`, `ep_love_bombing`). **2026-11-12 15:29 reopened (newest):** "This needs further discussions and brainstorming and testing." Pack doc §2.3 and §5.1: "Do not turn it on, and do not build on it, until the discussion and tests are done." `FOVEA_ATTENTION_HINTS` is unset (off) on the live Brain.
- **2026-11-15 14:26-14:28 time rule (OWNER-RULES.md:64-70)**: "We have a Tri temporal system that will allow us to run agents. With or without hindsight, based on a query filter, that's fucking it." "The only thing that needs to happen is proper Tri temporal fucking labeling. Accurately. And fucking proper graph labels." "Horizon Delta I. Believe is the the correct mode that we are looking for." No walks. Hindsight flag only pulls flagged items together later.
- **2026-11-09 18:32-19:21** the Brain covers the as-lived logic; "There is no 'as-lived against hindsight walk' structure. It exists only as a query. The model is tri-temporal, classified by when a thing was discovered." Engram `conv_PYclv8zPlfu5CeiqIwxEr` seq 17 (recorded by Claude Code).
- **2026-10-17 pattern dictionary** (LIWC-style; Engram `conv_KNyVtgMK_yxg2AAzuDvHi`): lineage of three project files. Claude review cautions (not Matt's): keyword matching is a retrieval aid not a finding; apply every category to both parties; categories embed conclusions, so name them hypotheses; pronoun/certainty statistics need a baseline; file `conversational_analysis_dict.md` is corrupted by repetition, use one clean copy.
- **2026-08-30 Matt's operating principle** "everything in the corpus is context pointing at evidence to be retrieved, not evidence itself"; synthesis rule "every mention emits its own record; the fortieth telling is as important as the first" (variance between tellings is signal). Engram `conv_wji4ArnW2KVBLXUZyt-24`.
- **2026-07-26 three analytical artifacts** (Extraction 03, Engram `conv_iROLrNUIbpd9Ju4wZeXAc`): antecedent reconstruction, cycle detection, documentation-gap detection ("her record has the reaction; the full record has the provocation she left out"). The assistant recommended finishing those three and cutting the rest; whether Matt accepted that is UNSURE (not found).
- **Case-prompt wording**: Engram `conv_uU2CfLvbvGuh4UY_kLnvS` assistant draft: describe "conduct patterns and evidence, not a diagnosis" and not "narcissist" without an actual clinical diagnosis (AI draft in a ChatGPT work product).
- **Evidence indexes / counter-readings**: guidance requires the quoted span plus the strongest benign reading; block labels carry evidence indexes. Record shape: episode, which party did what, quoted span, counter-reading, review state `hypothesis` (pack doc §2.3).
- **Intensity**: 1-3 scale exists in block review labels (SPLIT §4). No owner ruling on intensity thresholds.

### A5. Segmentation (conversations by subject, not time gaps)

- **2026-09-24 22:29** "the 30-minute rule breaks context and a wait never ends a conversation." Recorded as [history] in SPLIT-EXTRACTION-DESIGN §1 (secondhand; not verbatim in RUNLOG).
- **2026-09-24 chunking notes**: "there was more to this conversation", "by stripping out one message it destroyed the context". Approach: a model reads a ~100-message block whole and makes its own conversations by topic and flow (`scripts/jev_eval/block_review_llm.py` 332e806, prompt v2). Results: Gemini 3.8 Flash 7 conversations clean; Gemma 12 conversations plus 3 unanswered runs; Lightning unusable. Chonkie semantic result and window mode explored 09-24 22:01-22:35 (not read).
- **Standing (AGENTS.md)**: AI-chat sequence "scan and tag, then split, then chunk using Chonkie. Neural chunking is task-specific where justified, not the general default" (owner correction verified 2026-10-21; 2026-10-08 root AGENTS).
- **2026-11-15 plan phase 2**: chunks of 16K characters or less, turn headers `[#n · date · role]`. Plan, not owner quote.

---

## B. CURRENT STATE

### Built, installed or evaluated

| Item | State | Path / id |
|---|---|---|
| Brain ai_chat pack v0.2.0 | INSTALLED on live Brain tenant `context` (201, 20 predicates seeded, checksum ee1e0dafc230...); 37 `ai_chat__*` predicates; read back | `modules/Probata/probata/modules/forks/inite-brain/packs/ai-chat.pack.json`; receipt `docs/receipts/2026-11-12-brain-ai-chat-pack-v02.md` |
| Pack eval | 3/6 pass (2/5 scored): fail `user_attributed_assertion`, `symmetric_conflict` (no `ep_conflict`), `repair_after_conflict` (no `ep_repair`/`ep_cooperation`) | receipt §4; model behind `brain-extract` is Nemotron 3 Ultra |
| Runtime negative check | assistant text "Lee was being manipulative" became fact `ai_chat__attributes_to` on person Lee: FAIL against "an assistant's characterisation of someone never becomes a behaviour label"; owner decision pending (tighten card / scorer check / adapter) | receipt §6 |
| Episode labels extracted in practice | NONE. "This layer has extracted no assertion, recollection, event, conflict or behaviour label from real data." | REEVALUATION line 17; Q2 row: "No; ai_chat eval 3 of 6" |
| Grouping view | inert placeholder only; reader flag off | `pack-mapping.json` `packNative.groupingViews`; `FOVEA_ATTENTION_HINTS` unset |
| Key `agent_key_pii` | minted, no caller reads it yet | receipt §7 |
| Entity-type fix | deployed (commit c23e18c7e); `PERSON_ENTITY_TYPES` in `fact-resolver.service.ts` (red zone) still customer/staff only | receipt §5 |
| Jev eval harness | built on devbox; scorecards and scores: `decision-test-20261112.html`, `-scores.json`, `-fable-scores.json`, `-fable-gate-scores.json`; code `scripts/jev_eval/*` (block_review_llm.py, phase1_*_sweep, decision_test_20261112*.py); raw on devbox `raw/decision_test_20261112/` | `modules/Probata/probata/docs/receipts/jev-eval/` |
| Block reviewer (segmentation + multi-label behaviour) | prototype from 2026-09-24-25; best on Gemini 3.8 Flash; not a platform Activity | `scripts/jev_eval/block_review_llm.py` |
| Opus reference labels | 150 router turns, 24 gate stretches etc.; not owner-reviewed (router) | RUNLOG |
| LIWC/pattern seed | 153 categories reconciled; deployment-unverified; one-party source ontology | `.../forensic-db-reconciliation/behavior-seed/MERGED_behavior_seed.md` |
| Created-work extractor | exists | `server/analysis/ai_content.py` |

### Only planned

- Split extraction tiers 0-3 (SPLIT-EXTRACTION-DESIGN: "Status: nothing here is built").
- Topic router in production, SetFit retraining from Matt's corrections, GLiNER, LangExtract-as-Activity (REEVALUATION option B), Brain changes 1-4 (spans, qualifiers, hold-for-review commit, corrections survive re-extraction), midpoint review, phase 2b per-file metadata review, multipass extraction and episode-level pass, analysis-stage behaviour patterns (phase 6 "designed after phase 4").
- Brain extractor prerequisites for option B: `DOCUMENT_INGEST_ENABLED` off, no `indexer:write` key, `WORKER_LOOP_ENABLED=0`, throttles 10/min (REEVALUATION §4).
- Sentiment/mood storage and views: not designed.

---

## C. OPEN QUESTIONS Matt has not decided

1. **Narcissistic abuse**: how it is represented (grouping view, saved query, none). Reopened 2026-11-12 15:29. Needs discussion, brainstorming, testing.
2. **Created work definition**: do prompt templates, system prompts and handoff summaries count? (RUNLOG 11-12; the router tag waits.)
3. **Router and gate model picks**: Claude's recommendations stand unreviewed. The plan's phase 3a wants per-task measured misses on held-out samples.
4. **Gemini 3.8 Flash for the block reviewer**: Google key with billing allowed, or stay on NIM and OpenRouter via LiteLLM? (SPLIT §9 item 3.)
5. **First test target**: which AI-chat conversation and which message thread (SPLIT §9 item 2).
6. **Front door**: agent as front door with Temporal running batch (7a+7b) or agent orchestrating (7c). Partly overtaken: the 2026-11-15 notes name "langchaingo front door" and "one SBV-derived Go engine" (parent's follow-up), but I found no owner quote deciding it. UNSURE.
7. **Brain candidate path**: our extractions enter as candidates vs Brain fed only text (SPLIT §9 item 4). Answered 2026-11-15 14:17 in favour of running both and comparing; whether Brain should accept pre-extracted facts without its own LLM pass is a code check still open.
8. **Assistant characterisation stored on a person** (`attributes_to`): tighten card, scorer check, or adapter handling.
9. **Mood/sentiment vocabulary and storage**: not defined by Matt.
10. **Relevance checkbox semantics** (relevant evidence / irrelevant remove) and its relation to the Evidence-candidate mark: "We'll figure that out" (14:32).
11. **Whether the 447,730 existing vectors are kept** when re-embedding on Colab (2026-11-10 04:35; embedding model not chosen).
12. **Whether to turn on `FOVEA_ATTENTION_HINTS`** (needs owner decision and redeploy; currently told not to).
13. **Intensity scale** (1-3 vs other) and what intensity means across labels: only a prototype convention.
14. **SD-064/SD-065 check**: pack installed without reading them; still unread.
15. **Deletion of the 10 eval `extraction_pattern` rows** (receipt §8): owner's call.

---

## D. CONFLICTS BETWEEN RECORDS (newest wins noted)

1. **Narcissistic abuse as grouping view vs open.** Receipt `2026-11-12-brain-ai-chat-pack-v02.md` §1 describes a "Grouping view (ruling 1)"; pack doc §5.1 (corrected 2026-11-12 15:30) says reopened 15:29. **Newest: pack doc, reopened.** The receipt text was not updated (doc drift).
2. **Per-message classification (Jev, 2026-09-23 handoff, tags-v0) vs conversation-stretch analysis (2026-09-23 17:17 pause, 2026-09-24 notes).** **Newest: conversation by subject.** SPLIT §4 states Tier 1 routes and pre-labels, not decide on single messages.
3. **"Opus does classification/reasoning/validation" (2026-09-23) vs split tiers where Opus is Tier 3 for reference labels (SPLIT §2) and Fable spot-checks Opus (2026-11-12).** Compatible but the instruction mentions only Opus; Fable agreed 98.9% with it on the router.
4. **Brain does not re-extract raw text (2026-11-11 22:22) vs run Brain's own ai_chat indexer alongside router + LangExtract and compare (2026-11-15 14:17).** **Newest: compare both.**
5. **Walks.** Engram `conv_dErAdxOa7IYLPjbhcdpLp` (2026-10-18) and `conv_xssJlRjuVdQGKp5FK2658` describe an "as-lived agent walk" and "walk/analysis-mode controls"; 2026-11-09 18:32 "no as-lived walk structure"; 2026-11-15 14:26 "no walks". **Newest: no walks, query filter, horizon delta.** About 50 older docs still say walk (Engram `conv_X-QQmtKiywxvEYoU5v0vB` seq 32).
6. **Pack scorer vs guidance.** Fixture `assistant_not_recollection` passes vacuously (empty `expect`); runtime shows the guidance violated via `attributes_to`.
7. **Brain extraction quality.** 10 of 22 pack fixtures passed on Lightning (2026-11-11, SPLIT §5) vs 3/6 on Nemotron Ultra (2026-11-12); different model and fixture sets, not a contradiction.
8. **Reviewed stretches "35" are not all Matt's** (25 reviewed, 10 Opus-picked); earlier text called them reviewed. Corrected in RUNLOG 11-12.
9. **Router model.** Claude's 11-12 recommendation (Jev 1.14 on cost) vs 2026-11-11 22:22 start zero-shot then SetFit trained on Matt's corrections vs 2026-11-15 plan "nothing chosen on aggregate agreement alone". **Newest: per-task measured misses.**
10. **Pattern dictionary one-sidedness**: 2026-10-17 lexicon written from one side's narrative vs 2026-11-11 symmetric rule. **Newest: symmetric.**
11. **Model choice cost.** 2026-10-26 "Jev latest" served `jev-1.14-20261014`; handoff pinned `jev-1.13.0`. Recorded; both exist in data.

---

## F. WHERE EACH PIECE FITS: PROPOSALS (reply to Matt's 14:48 "Reconcile the best way to handle all of that")

Every item in this section is a proposal by Claude (Sonnet), not an owner ruling. Stage vocabulary as given: S0 detect, S1 package, S2 parse, S2b per-file metadata review, S3 chunk to Brain documents, S4 extraction (Brain ai_chat pack plus LangExtract/GLiNER as Brain external indexers run as Temporal Activities on the Python worker), S5 midpoint review on Workbench cards (tick-to-approve, relevance checkbox on every review surface), S6 analysis, S7 evidence (primary sources only, never AI chats), S8 legal work products.

Rules applied to every row (owner rules): no walks (hindsight = query filter over tri-temporal labels; mode = horizon delta); labels attach to episodes, never persons, and apply symmetrically; deterministic facts (sender, direction, timestamps, counts, reply gaps, night activity, who started an exchange) computed in code, never by a model; model choice per task by measured misses, never aggregate agreement; everything stays context until Matt promotes.

### F1. Topic router / classifier (personal, legal, events/logistics, technical, created work, dated event)

1. **Stage:** S3, at the S2 to S3 boundary: it decides which conversations/chunks go on, with coding excluded at conversation level (11-09 rule). Matt sees its marks at S5 and can override. Not a stage of its own.
2. **How it fits:** a Python Activity (Tier 1 model call through LiteLLM) invoked by the Go engine's package-processing workflow, writing a routing label onto each chunk and the Brain document `meta` (the Brain allows 16 meta keys or fewer; use two). NOT a Brain predicate: routing is process metadata, not knowledge. Code detection (fences, stack traces, paths) is Tier 0 in Go. Matt's corrections go to a stored label table that feeds the SetFit retrain (SPLIT §8).
3. **Modules that must know:** Go engine `packageprocess` (calls it, honours "keep all if uncertain"); Python server/temporal worker (Activity); Workbench web cards (show label, override, relevance checkbox); Container Studio (conversation exclusions are recorded against the package, never move or reshape it); DuckDB templates (counts of kept/dropped by reason, so nothing is silently dropped); Brain fork only through `meta`.
4. **Earlier stages must supply:** conversation boundaries and whole turns with role labels; turn headers on chunks; speaker naming per ADR-0101 (so a "user" turn is attributable to Matt and an assistant turn never is); the package already adopted by Matt into a container (nothing processes a candidate).

### F2. Decision models and their evaluation

1. **Stage:** not a pipeline stage. It is the model-review gate before S4 (REEVALUATION phase 3a) and a standing re-measure whenever a model or prompt changes.
2. **How it fits:** an evaluation harness (the existing `scripts/jev_eval/*` family) producing receipts with per-task miss lists on held-out samples; reference labels split into Opus/Fable machine references and Matt's own calls, kept labelled as such (only 19 of the 35 "reviewed" stretches carry a scored Matt call). Brain pack fixtures are the in-product regression test for the `ep_*` predicates. Model per task recorded in LiteLLM routes (`brain-extract` stays its own route).
3. **Modules that must know:** Python worker (reads the named model per task from config, not hard-coded); Brain fork (fixtures, `brain-extract` route); LiteLLM config; Workbench model-review page (shows misses to Matt); docs/receipts. Go engine only calls the Activities.
4. **Earlier stages must supply:** Matt-reviewed reference labels (not only Opus), held-out samples kept apart from prompt examples, and a created-work definition from Matt. The prior finding that single-message labels destroy context means evaluation units must be conversation stretches or episodes, not single messages.

### F3. Sentiment / mood over time

1. **Stage:** S4 (label creation, messaging stretches) and S6 (queries over the stored labels). Plot/timeline use is a view at S5/S6, not a model call (SPLIT §0: no LLM for the views).
2. **How it fits:** (a) deterministic series (message counts, reply gaps, night activity, unanswered runs, blocks) as DuckDB/Go computed facts; (b) per-conversation stretch labels from the Tier 2 block reviewer (tone, tension level, warmth, cooperation, repair, with intensity and evidence indexes); (c) a Workbench Timeline/graph card reading stored labels. Whether (b) is a new Brain predicate family or a table beside the pack is OPEN for Matt; the pack has no mood predicate today. Measured: decision models are reliable only for overt hostility and specific acts; subtle tension needs a reasoning model with background and then Matt (RUNLOG 10-26).
3. **Modules that must know:** Go engine (deterministic metrics); Python worker (block reviewer Activity); DuckDB templates (series and baselines per party, symmetric); Workbench Timeline card; Brain pack only if Matt decides labels live there.
4. **Earlier stages must supply:** named speakers and direction (device holder per ADR-0101), accurate event/statement/discovered timestamps (tri-temporal, S2b-approved), conversation segmentation, and a per-party baseline so mood is compared with that person's own neutral-context messages (the 10-17 caution).

### F4. Conversation segmentation by subject

1. **Stage:** S3 for messaging (before chunking): boundaries are found first, then chunks are cut inside them. For AI-chat exports the conversation boundary already exists from S2 (package/conversation structure); segmentation then only applies inside very long conversations.
2. **How it fits:** an Activity wrapping the block reviewer (a model reads about 100 messages whole and names conversations by topic and flow; no time-gap rule); output is a segment record with message index ranges and the unanswered runs, stored with provenance (message to chunk to package to container). Neural chunking, task-specific, comes after. Not a Brain predicate.
3. **Modules that must know:** Go engine `packageprocess` (orders segment before chunk and carries ranges); Python worker (model Activity); Brain document `meta` (turn range); Workbench conversation viewer (show segments, let Matt correct); Container Studio detectors (a detector's candidate conversation is not a segment); DuckDB (segment tables).
4. **Earlier stages must supply:** stable message ids and ordered, named-sender messages across platforms (SBV decoder), correct timestamps and time zones, block size within context limits. A silence is itself a flagged event, not a boundary (09-24 owner notes), so S2 must keep blocks and unanswered runs.

### F5. Behavioural episode labels and pattern hypotheses (`ep_*`)

1. **Stage:** S4, pass 4 (episode-level pass on whole episodes after NER/dates, LangExtract and the Brain's own extractor), held as candidates; reviewed at S5 with the counter-reading shown; cross-episode patterns (cycles, repeated commitment/withdrawal) only at S6 after Matt approves items into analysis. Never S7: AI-chat behaviour labels stay context.
2. **How it fits:** Brain pack predicates, guidance and fixtures (already installed, v0.2.0). Next steps (proposals): add held-out fixtures for symmetric conflict and repair, add a runtime negative-check list (assistant characterisation, person-level trait), and make the scorer able to express "must not appear". LangExtract/GLiNER run as Brain external indexers (Python Activities) writing candidates in the same pack vocabulary, so candidates from both extractors can be compared (14:17 direction). Deterministic facts are inputs to the labels, not outputs of the model.
3. **Modules that must know:** Brain fork (packs, fixtures, hold-for-review commit, corrections survive re-extraction, spans); Python server/temporal worker (indexer Activities); Go engine (episode boundaries from F4 passed to S4); Workbench cards (Claims & Knowledge shows each hypothesis with quoted span, counter-reading, party symmetry and review state; relevance checkbox); Legal-desktop (consumes only Matt-approved items, framed as hypotheses, never as diagnoses; D-22 forbidden inferences); DuckDB (a symmetry query: label counts per party per label, so a one-sided result is visible); Container Studio only provides provenance.
4. **Earlier stages must supply:** named speakers per party (labels must be able to name who did what to whom), tri-temporal labels (event time, statement time, discovered time), episode boundaries, chunk turn headers `[#n · date · role]`, role separation so assistant turns can never be credited to a person, and S2b-approved metadata. Without named speakers the symmetric requirement cannot be checked.

### F6. Grouping views (e.g. "narcissistic abuse")

1. **Stage:** S6 at the earliest, as a saved view/query over stored `ep_*` labels (and cooperation/repair retrieved with them). Not S4: the extractor never sees the term.
2. **How it fits:** a query over stored labels (SurrealDB/DuckDB), not a predicate, not a Brain extraction instruction. The existing `memoryModel.attentionHints` entry is an answer-side retrieval cue only and is disabled. How it is represented stays open until the "further discussions and brainstorming and testing" Matt asked for on 15:29. If built, it must show contrary and cooperative episodes alongside, apply to both parties, and never attach to a person.
3. **Modules that must know:** Brain fork (hint metadata, flag stays off), Workbench Graph/Claims cards (a view definition, if Matt approves), Legal-desktop (must not import the label as a finding or diagnosis; D-22 forbids inferring NPD or abuse from pattern matching), DuckDB templates.
4. **Earlier stages must supply:** the F5 label set with spans and counter-readings, symmetric coverage over both parties, tri-temporal stamps (so a horizon-delta query can ask "what was knowable at date X"), and Matt's approval into analysis (S5).

### F7. Cross-cutting: what the earlier stages must supply for everything above

- **S0 to S2:** named speakers (device holder, senders, `unresolved: <raw id>` per ADR-0101), stable message ids and conversation structure, original timestamps with zone, source type (first-party, second-party, AI chat kept distinct).
- **S2b:** Matt-approved dates (source dates, file creation, proposed discovered date) carried onto every Brain document and fact: the tri-temporal labels that make hindsight a query filter instead of a walk. Corrections saved as Matt's beside the proposed value.
- **S3:** chunks with turn headers, conversation and segment ranges in `meta`, chunk-to-turn coordinate map after the Brain normalises text (REEVALUATION B prerequisites).
- **S5:** a relevance checkbox on every review surface; a held-candidate commit path so Matt's corrections survive re-extraction (Brain change 4).
- **Go engine:** one SBV-derived engine with langchaingo front door starts the Activities (per the parent follow-up; I found no owner quote deciding the front door, so treat as proposal).

### F8. Items I made up in this section (end-of-turn list for Matt to disqualify)

- Putting the router at the S2-S3 boundary and storing it only in chunk/`meta`, not as a Brain predicate.
- Treating segmentation before chunking as an S3 Activity; treating the silence as a flagged event rather than a boundary.
- The symmetry DuckDB query and the "must not appear" scorer extension.
- Mood as deterministic series plus stretch labels, with the storage home (Brain predicate vs table) left open.
- Phasing grouping views to S6 as a query.
- All module lists in F1-F6.

_Source paths for follow-up: `E:/AI_Workspace/Projects/Propria/docs/planning/unity-conversion-20261109/{SPLIT-EXTRACTION-DESIGN,CHAT-CONTEXT}.md`; `.../modules/Probata/probata/docs/receipts/jev-eval/RUNLOG.md`; `.../modules/Probata/probata/modules/forks/inite-brain/propria/AI-CHAT-PACK-v0.2-DRAFT.md`; `docs/receipts/2026-11-12-brain-ai-chat-pack-v02.md`; `docs/planning/intermediate-intelligence-20261113/REEVALUATION-20261115.md`; `docs/OWNER-RULES.md` (time rule); Engram `conv_X-QQmtKiywxvEYoU5v0vB`, `conv_PYclv8zPlfu5CeiqIwxEr`, `conv_KNyVtgMK_yxg2AAzuDvHi`, `conv_wji4ArnW2KVBLXUZyt-24`, `conv_YpcMrCPvDxf07nbSPrHiy`._
