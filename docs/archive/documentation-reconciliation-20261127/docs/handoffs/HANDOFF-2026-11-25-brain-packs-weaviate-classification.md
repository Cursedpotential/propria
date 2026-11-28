# HANDOFF — Brain domain packs, Weaviate removal, two-pass classification (2026-11-25)

> _Byline: Claude Code · Opus 5.5 (session began on Fable 5.2) · 2026-11-25 13:50 EST_
STATUS: PARTIAL
BUILD_STATUS: UNKNOWN — Python compiled and imported, Go built for the changed packages; no full test suite ran (the devbox runs those). Live services are up and healthy.

Covers the review chat from 2026-11-24 17:00 to 2026-11-25 13:50 EST. Earlier part of 11-24: `HANDOFF-2026-11-24-review-chat-afternoon.md`. Codex's SMS work has its own notes: `HANDOFF-2026-11-24-sms-fresh-run-attachment-blocker.md`.

## 0. Read first

**DEAD (removed this session)**
- Weaviate in Probata: code, engine stages, deploy files, settings, client library (commits 2f1fc2c42, 8cea44f6e, ca58508bc, db5acfb80, 351fb00b0, 79f6acb69); 37 Coolify settings deleted (35 API, 2 worker). The stopped Coolify app `data-weaviate-native-v1` and its volume still exist (deleting the volume deletes data: Matt's word needed).
- The old Superindex cycle workflow and its schedule command (they wrote Weaviate).
- Brain packs uninstalled live: ai_chat 0.3.0, chat_memory, relationship, legal, mail_memory, file_memory, web_memory.
- Pack files deleted: intermediate_context (with brain_adapter.py, its flag and tests), ai-psych-processing, PACK-ADAPTATIONS.md, AI-CHAT-PACK-v0.2-DRAFT.md.
- All closed Temporal runs (66, every type) and all old run output in propria/platform (Matt 17:28–19:12: "CLEAR THEM", "WE START FRESH", "There should be no old rows").
- The 30-second batch-write hang: caused by a WHERE lookup that slowed with every stored record (fixed 934b5bdb0, lookup by record ID).

**PIVOTED**
- One AI-chat pack → two domain packs: `ai_personal_history` 0.2.0 (includes psychological and emotional) and `ai_legal_strategy` 0.1.1. Development and "other" chat are not sent anywhere. Callers send `indexers: "auto"` so the Brain's own router picks the pack (`brain_handoff.py:29-36`).
- Search reader's embedding model: per-service settings defaulting to retired nemotron-3-embed-1b → the one registry `registry/embedding.yaml` (e937f1a6f).
- Per-message record_sha256 → one hash per file for evidence; an optional fast non-crypto dedupe key filled later (Codex's job; not built).
- Fixed P1 form stub → per-format detection for SMS (b75dbd43f) plus a "Detect again" button (b138e0142).

**RULINGS (Matt, verbatim where quoted)**
- 22:56–22:57: manufactured conflict is a hindsight finding; "It's only conflict in the beginning. First pass, it's conflict." First pass = plain word; later pass = the kind, with its own date. Supersedes any first-pass motive labels.
- 23:02: positives are classified too (love-bombing cycle); they must fit the graph.
- 23:05: start with MentalManip and the gaslighting set for emotional abuse; he will try for access to the gated counselling set.
- 23:36: `sebdg/go_emotions` for first-pass tone.
- 23:38: "judge the group rather than a single one ... it's able to utilize those examples to pull from."
- 23:48: sworn field not needed now; hashing waits for evidence; define `call`; same-second collisions ignored; record a person's role, "maybe not the same graph".
- 23:52: "we will have other graphs too"; people graph separate from message graph — "i like it".
- 23:57: add the six first-pass definitions (affection or reassurance, refusal, demand or condition on access, denial or changed account, promise, logistics).
- 00:19: clean the Brain packs; remove unused, duplicate and garbage; type them; fit the graph plan and the Gemini plan.
- 00:20: "having just an AI chat domain is not gonna do it" (feed by domain).
- 00:22: "the chonkie neural chunker" does the domain split.
- 00:30–00:31: he did NOT say messages go through the Brain; "Leave the pack." The 11-22 rule (AI chats only to the Brain) stands.
- 00:29/00:47: raw tables through the existing workflow, not the Brain; "That doesn't mean to skip the whole workflow. It just means don't add more." Selected threads only (OWNER-RULES.md:271). He settled this with Codex directly.
- 00:33–00:35: device row should be added; one hash for the file, not per record; a dedupe key "fast and not resource heavy", not SHA-256, not required at ingest.
- 00:48–00:49: messages were settled; do not bring them back into the AI-chat discussion.
- 00:51: delete only our duplicates and garbage; keep built-ins unless totally off base.
- 00:54: wire the reference datasets into the domain packs.
- 00:56: tool-building examples should inform the chunker "if possible".
- 00:57: psychological belongs in personal history.
- 00:58: chats are development, personal history, legal and other; keep personal history and legal only.
- 01:58: "Why wouldn't you fix it when you found it?" (dead Weaviate setting). Fix, don't report.
- 09:02: "Yes, all of it" (deploy, clear settings, swap packs).

**UNCOMMITTED**
- `docs/planning/intermediate-intelligence-20261113/manual-example-20261124/` (untracked; not mine, not Codex's as far as known; four conversations' record and view files). Owner unknown; left untouched.

**BLOCKED ON OWNER**
1. Delete the stopped Weaviate app's data volume (and the stopped Superindex / old Workbench apps)?
2. Build the chunk-check pre-mark for development/other chunks — needs a place to store a machine suggestion beside his own marks (design in BRAIN-PACKS-BY-DOMAIN.md §7).
3. Stop the Brain's general pass reading every chunk: needs `general:false` on the Brain ingest API (a published-API change).
4. Rebuild the identity migration to the specialist's shape (REVIEW-2026-11-24-entity-table-shape.md) — asked, not answered.
5. PLAN.md sign-off, including CLASSIFICATION-AND-DATASETS.md and BRAIN-PACKS-BY-DOMAIN.md.
6. Gated dataset `Amod/mental_health_counseling_conversations` (Matt asking for access).

## Verified-live state (do not re-derive)

| Thing | State (checked 2026-11-25 09:20–09:30 EST) |
|---|---|
| main | e937f1a6f (pushed) |
| propria-platform-api `rz41wqhpjfh1rj796ixvjhfs` | container 20261125T141804, healthy; 0 Weaviate settings inside |
| _Correction 2026-11-25 14:10 EST (Claude Code · Opus 5.5)_ | "0 Weaviate settings" counted only names containing "weaviate". The API still carries the dead Superindex search settings (`CONTEXT_RETRIEVAL_INTAKE_URL`, `INTAKE_DISCOVERY_INDEX_URL` = `100.91.190.107:8765`; `CONTEXT_RETRIEVAL_INTAKE_COLLECTION`/`_VECTOR` whose values name `INTAKE_WEAVIATE_COLLECTION`/`INTAKE_WEAVIATE_TEXT_VECTOR`; `CONTEXT_RETRIEVAL_CASEBIBLE_COLLECTION`). Port 8765 was the Superindex app, stopped 2026-11-16. See URGENT-TODO "Dead Superindex callers". |
| proffer-worker `d24bb9eoo47qtw9eq1xc6u64` | container 20261125T141752, healthy; 0 Weaviate settings inside |
| proffer-starter `r1084s1lsm80fsv4ol9ocij0` | container 20261125T140406, healthy |
| Workbench | 200 |
| Brain tenant `brain/brain_tenant_context` | active: ai_personal_history 0.2.0 (25 predicates, checksum 2129deca…), ai_legal_strategy 0.1.1 (9, 57c07720…); removed: ai_chat, chat_memory, relationship, legal, mail_memory, file_memory, web_memory. No held candidates; 2 indexer runs succeeded; 70 job_run pending (not investigated) |
| Brain settings | DOCUMENT_MULTI_INDEXER_ENABLED=1, CANDIDATE_HOLD_FOR_REVIEW=1, DOCUMENT_INGEST_ENABLED=1 |
| SMS run `package-process-7e4b603a…` | running, stage awaiting_metadata, pause P1, record_count 9841; survived three deploys |
| Other open run | container-studio-proposal-prop_0ada7d25… (not mine) |
| analysis/main sms_backup_sms / sms_backup_mms | 0 rows (selected threads not yet published) |

## Findings / work done

1. **SMS parse made to work end to end (17:00–19:40).** Four faults, each hidden behind the last: attachments went to a SurrealFS table that never existed (fixed by Codex: beside-source sink, 264452374); the B2 download dropped near 2,300 records (resuming reader, 204fb4bdf); the code replaced real errors with a fixed sentence (0b9e28f76); the per-record WHERE lookup grew from 2.8 s to 17.6 s per 100 rows and crossed the client's 30 s wait near 4,000 (lookup by record ID, 934b5bdb0: 17 ms per 100). Verify step crashed on a missing optional field (356e0bfa3). Result: 9,841 records, 394 attachments (650 MB) beside the XML, verified.
2. **Package status survives a reload.** Runs carry a memo naming their package; `GET /api/intake/packages/{id}/process` returns the newest run (4a2be91f2); Sources rows show it (20a0d0c87). Revision counter removed from the screen (0265881b5).
3. **P1 form detects from the file** (Codex, b75dbd43f): backup date, message date range, Eastern time zone from all 9,841 records, 108 conversation groups, export tool, platform. The backup spans two numbers: 5467 (3,853 MMS, June 1–30) and 2840 (4,189 MMS, July 8–Nov 3); one switch, no overlap. Device ID and holder left for Matt. "Detect again" button deployed (b138e0142); not yet pressed.
4. **Two-pass classification recorded** in `docs/planning/build-plan-20261124/CLASSIFICATION-AND-DATASETS.md`: the handoff already defines observation → annotation → association → pattern hypothesis → evidence relation, with definition kinds descriptive_category (first pass) and broader_hypothesis (later pass). Those tables exist in analysis/main with 0 rows and no writer.
5. **Datasets checked on Hugging Face.** Usable: go_emotions (sebdg copy), ESConv, DailyDialog, Switchboard, LegalBench, CounselChat, WildChat, MentalManip (2,915 agreed dialogues; Persuasion or Seduction is the largest technique at 607), gaslighting pair. Wrong IDs in the Gemini list: social_chem_101 and both Diplomacy IDs. No coercive-control corpus exists under any searched name.
6. **Reviews written:** identity table shape (keep the person–identifies–identifier shape; cut 23 typed person fields and 6 guard events; fix fn::sbr_label and the phone normaliser), REVIEW-2026-11-24-entity-table-shape.md; Gemini schema vs ours (about half is ours under other names; real gaps: no vectors or hybrid search in analysis, no screenshot→message link, no stored windows or examples), REVIEW-2026-11-24-gemini-schema-vs-ours.md. Call table defined (c1cd38ec5); six later-pass definitions moved to broader_hypothesis; six first-pass definitions added to the pack and staged seed (ebfb36df0, 17626a249).
7. **Brain packs rebuilt** (ed152afa4, 1382507f5, 7533d5f78): two domain packs with dataset rows as few-shot examples and eval fixtures; every predicate mapped to an analysis/main table in `propria/pack-mapping.json`, checked by `test/propria-packs.unit-spec.ts`; six edited built-ins restored to upstream; fintech/hr/insurance/medical/real_estate/crm kept (built into the Brain's code and tests; medical may matter for health of the parties). Messaging pack written and parked. Write-up: `docs/planning/build-plan-20261124/BRAIN-PACKS-BY-DOMAIN.md`.
8. **NVIDIA repos evaluated:** nemo-retriever-mcp (instruction file for a retriever server, documents only) and auto-ontology (maps business database schemas for text-to-SQL): neither useful.

## UNRESOLVED (mandatory)

- **No AI chat has gone through the new packs.** Router threshold 0.3 is the Brain default, unmeasured. The router may send a chunk to both packs.
- **Nothing stores chunks for search.** Weaviate is gone; no SurrealDB writer exists for AI-chat chunks, document passages or human conversation chunks. Workbench AI-chat search has no working source; the remaining retrieval legs call the dead Superindex.
- **Chunk-check pre-mark not built** (no field for a machine suggestion; the Brain handoff ignores relevance marks, skipping only leave_behind conversations).
- **Brain general pass reads every chunk** with every installed pack (`document-ingest.service.ts:104`, `extractor.service.ts:113,174-180`).
- **Publisher maps only claims and events** from the Brain into analysis.
- **SMS selected-threads publish** path: Codex's link fix deployed (16c6be998); the waiting run is at P1. Not yet exercised.
- **Identity:** applied person key is still the full name; migration ee0a2f8fb not applied; fn::sbr_label labels a retired number as its old holder.
- `requirements.txt` needs regenerating on the devbox (orphaned Weaviate pins). `pystep --check` and the Windows-path test suites need the devbox.
- Staged seed T04 still says `source_pack_id: ai_chat`; `server/analysis/intermediate/*` (our own extraction path) left in place; PLAN.md lines 25 and 160 stale.
- 70 pending job_run rows in the Brain tenant, not investigated.
- `docs/planning/intermediate-intelligence-20261113/manual-example-20261124/` untracked, owner unknown.

## Pending owner decisions

- **Delete stopped apps and the Weaviate volume** — WHAT: delete `data-weaviate-native-v1` (and its volume), `superindex`, old `workbench`. WHY: dead means removed. Option: keep the volume until a B2 copy exists. Recommendation: copy the volume to B2 under cleanup-archive, then delete.
- **Chunk pre-mark storage** — WHAT: allow a machine-proposed relevance beside Matt's marks. WHY: development/other chat should not reach the Brain. Options: new proposal field; or skip the pre-mark and rely on routing. Recommendation: proposal field, shown at his chunk check.
- **`general:false` on Brain ingest** — WHAT: let a caller turn off the general pass. WHY: otherwise routing cannot keep development chunks out. Recommendation: add it in the fork.
- **Identity rebuild** to the specialist's shape — asked 2026-11-24 23:3x, unanswered.

## Next steps (work in order)

1. Run one real AI chat package through processing to the chunk check and the Brain; read which pack each chunk reached (`routed_packs`, `no_pack_count` in the S3c answer) and what candidates came back.
2. Matt presses "Detect again" on the SMS package; verify the detected fields on the live form; then his confirm and thread selection; verify rows in sms_backup_sms / sms_backup_mms and `/api/timeline/messages`.
3. Get Matt's answers on the four pending decisions above.
4. Devbox: regenerate requirements.txt, run pystep --check and the affected suites.
5. Engram entry for this handoff (`Propria | 2026-11-25 | brain packs, Weaviate removal, classification`), verbatim owner messages.

## Owner working-style contract

- Structured replies: bullets, labeled blocks, white space, answer-first; concise.
- Fix what is found in the same turn; dead means removed; no patches, no hardcoding, no extra gates or steps.
- Do not reintroduce settled topics (messages) into a different discussion; do not relay his words to builders word for word — write the order.
- Verify live before claiming done; end each turn with a list of what was added that he did not say.
