# Task prompts: backend

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; renumbered the same day._ One brief per phase in `PHASES.backend.md`. The model named is the cheapest that does the job **[owner rule: explicit model per agent]**. Matt can change it.

**Common block. Paste it at the top of every brief.**

```
Repo: E:/AI_Workspace/Projects/Propria (branch main, shared checkout). Read root AGENTS.md, docs/OWNER-RULES.md, and the
module AGENTS.md of every file you touch. Read docs/planning/intermediate-intelligence-20261113/ VOCABULARY.md,
IDENTITY.md, RELATIONSHIPS.md and the GOTCHAS.md entries named below BEFORE writing code.
Before writing code, confirm this brief against the code. If what you find contradicts it, stop and report instead of proceeding.
Execution: edit source locally; run every install, build, test, browser check and data job ONLY in the existing VPS
devbox (copy the exact files there first; report host, devbox and file hashes). Never run project commands on the
workstation. No new containers, databases or helper services. No mocks: verify on the real service and real package,
then purge any test rows.
Owner rules that bind this work: Brain is the extraction engine and knowledge store; claims/events never become evidence;
AI chats are never evidence; no walks (hindsight = a discovered_at query filter); tri-temporal labels and graph labels
must be accurate; unknown stays unknown, never filled with ingest time.
Do not remove, move or retire any file, workflow, pack, route or table unless Matt has said yes. The old engine
workflows are covered by his 16:59 ruling (REEVALUATION-20261115.md section 5d; E1-ENGINE-DESIGN.md section 4a): each is
removed, kept as a labelled Brain failover, or registered as a tool or removed. Follow section 4a; there is no "park".
Before removing code, copy it into docs/archive/ARCHIVED-CODE-SNIPPETS.md and check that no run of that workflow type is open.
E1 comes first (Matt 2026-11-15 15:40 "Yes, E1 first"): B4-B13 are steps built inside the single E1 workflow,
using its three pauses (P1 file metadata, per file; P2 chunks, with the speaker and dates on each, per file; P3 held Brain
candidates, before commit). For the MVP each decision is an authenticated Platform API call that only Matt may send;
the /proposals page and the review cards come later.
Git: git pull --ff-only; run git diff -- <file> and stage only your own hunks, by explicit path (never git add -A);
commit to main; push. Report the commit hash.
Follow-ups arrive via SendMessage from the parent session by name.
Report: PASS/FAIL against the exit criterion, with the evidence (queries, counts, readbacks); what you could not check.
```

## B0. Preflight (model: sonnet)

```
Run PHASES.backend.md B0. Record results in docs/planning/intermediate-intelligence-20261113/TASKS.md under "B0 baseline".
Correct the SurrealDB address drift (8471-8473 / 3.3.4 → 8479 / 4.0.1) in current (non-receipt) docs, starting with
modules/Probata/probata/modules/forks/inite-brain/propria/RUNTIME.md. Gotchas: B-2. Exit: PHASES.backend.md B0.
```

## B1. Live intake verification (model: sonnet)

```
Read docs/reviews/2026-11-15-vocabulary-alignment/A-intake.md and A2-intake-followup.md. For every item in A2's
"Not checked / blocked" list, answer it from live read-only queries (SurrealDB 4.0.1 at 100.91.190.107:8479) or
schema reads, or record it in GAPS.md (E16) with an owner. Append answers to A2. No writes to any store.
Gotchas: A-7, A-8, A-9. Exit: PHASES.backend.md B1.
```

## B2. Vocabulary decision (model: opus; owner gate)

```
Prepare Matt's review of VOCABULARY.md: one table of every [Claude] row with options and a default. After Matt rules,
write modules/Probata/probata/modules/forks/inite-brain/propria/vocabulary-crosswalk.json (current name → target name for
packs, engine edge kinds, Python records, Container Studio and Legal-desktop) and a Brain unit test that fails on any
unmapped predicate or edge kind. Map the intermediate_context pack; do not retire it unless Matt says yes.
No runtime behaviour change in this phase. Gotchas: S-10, B-1, B-3. Exit: PHASES.backend.md B2.
```

## B3. Brain contract changes (model: opus)

```
In modules/Probata/probata/modules/forks/inite-brain/:
(1) character spans on submitted candidates and committed facts, code points and UTF-16
(src/documents/dto/submit-candidates.dto.ts, external-candidates.service.ts, candidate-commit path; EvidenceRef span);
(2) objectMeta qualifiers on submitted facts (speaker_role, hedge, knowledge_basis, stance, discovered_at);
(3) a hold-for-review mode so commitIfSettled (external-candidates.controller.ts:46) waits for a review decision;
(4) Matt's corrections stored keyed to source span + target identity and reapplied after DocumentReindexService;
(5) knowledge_fact.validFrom nullable (new migration; never edit an old one);
(6) entity enum: person, location, device; map place→location; reject source_passage only after B2's mapping.
Then on the hosted Brain: enable DOCUMENT_INGEST_ENABLED, mint an indexer:write key into the secrets store (never print
it), and wrap the paused job workers as Temporal Activities. Deploy through Coolify from main. Run the synthetic round
trip in the exit criterion, then purge. Gotchas: S-3, S-6, S-9, S-11, A-1, A-2, A-3. Exit: PHASES.backend.md B3.
```

## B4. Package metadata and tri-temporal labels (model: opus)

```
First re-run the chatgpt package and record the canonical row count and digest over the PRE-LABEL field set; it must
match the 2026-11-14 receipt (225 rows). Then: Container Studio packages
(modules/Consignatio/ContainerStudio/src/propria_containerkit/) carry the ADR-0101 package fields from VOCABULARY.md §3;
canonical records carry occurred_at (nullable, offset, precision, tz_source), proposed discovered_at, recorded_at,
named sender/recipients with raw ids or "unresolved: <raw id>", communication party. Resolve SBV "self" through the
package device_holder; read the device timezone instead of UTC/America/Detroit; stop using knowledge_time as a horizon
(server/contracts/records.py, working.horizon_visible). These are steps in the E1 workflow.
Record in IDENTITY.md where package metadata lives (after Matt answers GAPS Q4). Verify on chatgpt and one second-party
SMS package; record per-year completeness counts. Gotchas: S-5, S-7, S-8, A-9. Exit: PHASES.backend.md B4.
```

## B5. Per-file metadata review backend (model: sonnet)

```
Add the metadata routes from SPLIT.md to the Platform API (server/api/); actor and matter from host identity; decisions
as attributed revisions with expected_revision (reuse the message data editor's revision pattern, Engram
conv_GRzCzTMBMHEj0ReRLRUF4; not its rejected schema). Wire the decisions to the E1 P1 file-metadata pause
(with a GetVersion marker) that waits for release; each decision is an authenticated Platform API call only Matt may send. Verify on the chatgpt package. Gotchas: S-4. Exit: PHASES.backend.md B5.
```

## B6. Model review: segmentation and chunking (model: sonnet harness; Matt's labels plus opus reference)

```
Measure the conversation segmenter (by subject, not time gaps; starting point scripts/jev_eval/block_review_llm.py
prompt v2) and the Chonkie neural chunker settings on held-out stretches; keep Matt's labels marked apart from
Opus/Fable labels; write a receipt in docs/receipts/ with model, prompt, misses. Gotchas: S-10. Exit: PHASES.backend.md B6.
```

## B7. Episodes and chunks into Brain documents (model: sonnet)

```
Steps of the E1 workflow (Python Activities on the Python worker, server/temporal/): segment with the B6 model,
then Chonkie neural chunks of 16,000 characters or fewer with turn headers [#n · date · role · speaker]. One Brain document per chunk in
tenant context with meta per IDENTITY.md; one Brain document per created work. Store the normalized→canonical offset map.
Verify coverage of all 153 text turns and 20 exact span round trips. Gotchas: A-3, A-4. Exit: PHASES.backend.md B7.
```

## B8. Model reviews: router, NER, extraction, episode pass (model: sonnet harness)

```
For router, GLiNER, LangExtract, brain-extract and the ep_* episode pass: measure misses on held-out samples
(scripts/jev_eval/ family; references in modules/Probata/probata/docs/receipts/jev-eval/), keep Matt's labels marked
apart, never use recipes.py examples as evidence. Re-probe every LiteLLM route first. One receipt per task in
docs/receipts/. Gotchas: S-10. Exit: PHASES.backend.md B8.
```

## B9. Multipass extraction, held (model: opus)

```
Steps of the E1 workflow (Activities on the Python worker), ending at its P3 pause (held Brain candidates, before commit): pass 1 router + deterministic facts (code);
pass 2 GLiNER as a Brain external indexer (NER and dates); pass 3 LangExtract as a Brain external indexer submitting
ai_chat-vocabulary candidates with spans and objectMeta, and the Brain's own ai_chat extractor on the same documents;
pass 4 ep_* episode pass. Everything held. Rate-limit to the Brain's throttles. Expose GET candidates (SPLIT.md).
Gotchas: S-3, S-9, S-10, A-5. Exit: PHASES.backend.md B9.
```

## B10. Midpoint review backend (model: sonnet)

```
Decisions route (SPLIT.md): tick, correct, reject; relevance flag relevant/irrelevant/unmarked; flags known_original,
evidence_candidate (never AI chats), hindsight; Conflicts queue per event; commit approved items through the Brain with
Matt's corrections stored per Brain change 4. Run ACCEPTANCE.md A1, A3, A6. Gotchas: S-4, S-11. Exit: PHASES.backend.md B10.
```

## B11. Work-product views on the Brain (model: sonnet)

```
New view routes implementing WORK-PRODUCTS.md from Brain facts/edges plus full records; kind label and source link on
every row; discovered_at horizon filter. Leave the existing views.py in place until Matt decides (GAPS Q11). Run each
work product's acceptance example and ACCEPTANCE.md A9. Gotchas: B-4. Exit: PHASES.backend.md B11.
```

## B12. Analysis stage (model: opus; design first, Matt approves)

```
Write a short design for: support links (RELATIONSHIPS.md), event identity, patterns across episodes with comparison and
contrary sets, mood series, order/obligation extraction (WP4), the testimony record, and the Legal-desktop name mapping
(assertion_id → approved_span_id; epistemic default unassessed). After Matt approves, build it and run ACCEPTANCE.md
A2, A4, A5, A7. Gotchas: S-1, S-2. Exit: PHASES.backend.md B12.
```

## B13. Evidence promotion: one path (model: sonnet)

```
After Matt picks the single path (SurrealDB evidence namespace): promote a primary source with its original hash;
refuse AI-chat items (ACCEPTANCE.md A8). Leave server/case_management promote_evidence and Legal-desktop
LegalSourcePackage untouched until Matt says what happens to them. Exit: PHASES.backend.md B13.
```

## E1. One engine workflow (model: opus; runs after B1, before B4) **[owner 2026-11-15 15:40 "Yes, E1 first"]**

```
Start from docs/planning/intermediate-intelligence-20261113/E1-ENGINE-DESIGN.md; Matt must sign it off before any
engine code changes. Then in modules/Probata/probata/modules/engine/: one SBV-derived Temporal workflow with a
langchaingo front door; Chonkie chunking as a step in it; human review as Temporal signal/update waits at P1 file
metadata, P2 chunks and P3 held Brain candidates; PackageProcessWorkflow and the other fold rows folded in
(with GetVersion markers so existing histories replay), and the old workflows handled by E1 section 4a (remove, Brain
failover, or tool or remove); route imessage_html, imessage_txt, google_voice_html,
google_chat_json to their SBV adapters (packageprocess/routes.go:106-109); one format-ID registry shared with Container
Studio; langchaingo loaders per the Context7 parity matrix only, unverified (CSV/HTML/Markdown/Notion/PDF/text).
Remove nothing (old workflows, approvedwalkflow, SendToSurrealWorkflow, walk code) without Matt's yes.
Re-run chatgpt on the VPS devbox: same 225-row count and pre-label digest; show each pause waiting and resuming on a
signal. Gotchas: A-6, A-7, A-8, A-10. Exit: PHASES.backend.md E1.
```
