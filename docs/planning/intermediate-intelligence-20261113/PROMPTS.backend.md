# Task prompts: backend

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ One brief per phase in `PHASES.backend.md`. The model named is the cheapest that does the job **[owner rule: explicit model per agent]**. Matt can change it.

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
Git: git pull --ff-only; stage explicit paths only (never git add -A); commit to main; push. Report the commit hash.
Follow-ups arrive via SendMessage from the parent session by name.
Report: PASS/FAIL against the exit criterion, with the evidence (queries, counts, readbacks); what you could not check.
```

## B0. Preflight (model: sonnet)

```
Run PHASES.backend.md B0. Record results in docs/planning/intermediate-intelligence-20261113/TASKS.md under "B0 baseline".
Correct the SurrealDB address drift (8471-8473 / 3.3.4 → 8479 / 4.0.1) in
modules/Probata/probata/modules/forks/inite-brain/propria/RUNTIME.md and any current (non-receipt) doc that repeats it.
Gotchas: B-2. Exit (verbatim): see PHASES.backend.md B0.
```

## B1. Live intake verification (model: sonnet)

```
Read docs/reviews/2026-11-15-vocabulary-alignment/A-intake.md and A2-intake-followup.md. For every item still in A2's
"Not checked / blocked" list, answer it from live read-only queries (SurrealDB 4.0.1 at 100.91.190.107:8479,
read-only credentials) or schema reads, or record it in GAPS.md with an owner. Append the answers to A2.
No writes to any store. Gotchas: A-7, A-8, A-9. Exit (verbatim): PHASES.backend.md B1.
```

## B2. Vocabulary decision (model: opus; owner gate)

```
Prepare Matt's review of VOCABULARY.md: one table of every [Claude] row with options and a default. After Matt rules,
write modules/Probata/probata/modules/forks/inite-brain/propria/vocabulary-crosswalk.json (current name → target name,
for packs, engine edge kinds, Python records, Container Studio and Legal-desktop) and a Brain unit test that fails on
any unmapped predicate or edge kind. Retire packs/intermediate-context.pack.json (move to the module's to_be_deleted/).
Do not change runtime behaviour in this phase. Gotchas: S-10, B-1, B-3. Exit: PHASES.backend.md B2.
```

## B3. Brain contract changes (model: opus)

```
In modules/Probata/probata/modules/forks/inite-brain/:
(1) accept and store character spans on submitted candidates and committed facts, both code points and UTF-16
(src/documents/dto/submit-candidates.dto.ts, external-candidates.service.ts, candidate-commit path; EvidenceRef span);
(2) accept objectMeta qualifiers on submitted facts (speaker_role, hedge, knowledge_basis, stance);
(3) a hold-for-review mode so commitIfSettled (external-candidates.controller.ts:46) does not commit until a review
decision arrives;
(4) Matt's corrections stored keyed to source span + target identity and reapplied after DocumentReindexService;
(5) knowledge_fact.validFrom nullable (new migration; never edit an old one);
(6) entity enum: person, location, device; stop accepting source_passage; map place→location.
Then on the hosted Brain: enable DOCUMENT_INGEST_ENABLED, mint an indexer:write key into the secrets store (never
print it), and wrap the paused job workers as Temporal Activities (do not just switch WORKER_LOOP_ENABLED on).
Deploy through Coolify from main. Run the synthetic round trip in the exit criterion, then purge.
Gotchas: S-3, S-6, S-9, S-11, A-1, A-2, A-3. Exit: PHASES.backend.md B3.
```

## B4. Engine refactor: one path (model: opus)

```
First write a short refactor plan (docs/planning/engine-refactor-20261115/PLAN.md) and get Matt's OK. Then, in
modules/Probata/probata/modules/engine/: fold the older proffer ingest workflows and PackageProcessWorkflow into one
path (keep Temporal GetVersion markers so existing histories replay); route imessage_html, imessage_txt,
google_voice_html, google_chat_json to their SBV adapters (packageprocess/routes.go:106-109, adapters/sbv/sbv.go);
one format-ID registry shared with Container Studio; add a langchaingo agent endpoint that starts the package workflow
and reads status (langchaingo loaders only for CSV/HTML/Markdown/Notion/PDF/text). Remove approvedwalkflow only if
Matt confirms. Re-run the chatgpt package: 225 canonical rows with the same digest.
Gotchas: A-6, A-7, A-8, A-10. Exit: PHASES.backend.md B4.
```

## B5. Package metadata and tri-temporal labels (model: opus)

```
Container Studio packages (modules/Consignatio/ContainerStudio/src/propria_containerkit/) carry the ADR-0101 package
fields from VOCABULARY.md §3; canonical records carry occurred_at (nullable, offset, precision, tz_source),
discovered_at (proposed), recorded_at, named sender/recipients with raw ids or "unresolved: <raw id>", communication
party. Resolve SBV "self" through the package device_holder; remove the hard-coded America/Detroit; stop using
knowledge_time as a horizon (server/contracts/records.py, working.horizon_visible). Record in IDENTITY.md where package
metadata lives (decide once). Verify on chatgpt and one second-party SMS package; record per-year completeness counts.
Gotchas: S-5, S-7, S-8, A-9. Exit: PHASES.backend.md B5.
```

## B6. Per-file metadata review backend (model: sonnet)

```
Add the metadata routes from SPLIT.md to the Platform API (server/api/), actor and matter from host identity, decisions
as attributed revisions with expected_revision (reuse the message data editor's revision pattern, see Engram
conv_GRzCzTMBMHEj0ReRLRUF4; not its rejected schema). Add a Temporal signal gate in the package workflow that waits for
release. Verify on the chatgpt package. Gotchas: S-4. Exit: PHASES.backend.md B6.
```

## B7. Episodes and chunks into Brain documents (model: sonnet)

```
Segment each conversation by subject (starting point: scripts/jev_eval/block_review_llm.py prompt v2; model from B8),
then Chonkie neural chunks of 16,000 characters or fewer with turn headers [#n · date · role · speaker]. One Brain document per chunk in
tenant context with meta per IDENTITY.md; also one Brain document per created work. Store the normalized→canonical
offset map. Verify coverage of all 153 text turns and 20 exact span round trips.
Gotchas: A-3, A-4. Exit: PHASES.backend.md B7.
```

## B8. Model reviews (model: sonnet for the harness; reference labels by Matt plus opus)

```
For router, NER (GLiNER candidates), LangExtract extraction, brain-extract and the ep_* episode pass: measure misses on
held-out samples (scripts/jev_eval/ family; references in modules/Probata/probata/docs/receipts/jev-eval/), keep
Matt's labels marked apart from Opus/Fable labels, never use recipes.py examples as evidence. Write one receipt per task
in docs/receipts/ with model, prompt, examples, misses. Re-probe every LiteLLM route first (NIM retires models).
Gotchas: S-10. Exit: PHASES.backend.md B8.
```

## B9. Multipass extraction, held (model: opus)

```
Temporal Activities on the Python worker (server/temporal/): pass 1 router + deterministic facts (code, not models);
pass 2 GLiNER NER and dates; pass 3 LangExtract as a Brain external indexer submitting ai_chat-vocabulary candidates
with spans and objectMeta, and the Brain's own ai_chat extractor on the same documents; pass 4 ep_* episode pass.
Everything held. Rate-limit the Activity queue to the Brain's throttles. Expose GET candidates (SPLIT.md).
Gotchas: S-3, S-9, S-10, A-5. Exit: PHASES.backend.md B9.
```

## B10. Midpoint review backend (model: sonnet)

```
Candidate decisions route (SPLIT.md): tick, correct, reject; relevance relevant/irrelevant/unmarked; marks
known_original/evidence_candidate(never AI chats)/hindsight; Conflicts queue per event; commit approved items through
the Brain with Matt's corrections stored per Brain change 4. Run ACCEPTANCE.md A1, A3, A6 on the real package.
Gotchas: S-4, S-11. Exit: PHASES.backend.md B10.
```

## B11. Work-product views on the Brain (model: sonnet)

```
Replace server/analysis/intermediate/views.py bundle-by-type grouping with the eight specifications in WORK-PRODUCTS.md,
reading Brain facts/edges plus full records; kind label and source link on every row; discovered_at horizon filter.
Run each work product's acceptance example and ACCEPTANCE.md A9. Gotchas: B-4. Exit: PHASES.backend.md B11.
```

## B12. Analysis stage (model: opus; design first, Matt approves)

```
Write a short design for: support links (RELATIONSHIPS.md), event identity, patterns across episodes with comparison
and contrary sets, mood series, order/obligation extraction (WP4), the testimony record, and the Legal-desktop name
mapping (assertion_id → approved_span_id; epistemic default unassessed). After Matt approves, build it and run
ACCEPTANCE.md A2, A4, A5, A7. Gotchas: S-1, S-2. Exit: PHASES.backend.md B12.
```

## B13. Evidence promotion: one path (model: sonnet)

```
After Matt picks the single path (SurrealDB evidence namespace): promotion of a primary source with its original hash;
refuse AI-chat items (ACCEPTANCE.md A8); retire or redirect server/case_management promote_evidence (PostgreSQL) and
reconcile Legal-desktop LegalSourcePackage. Exit: PHASES.backend.md B13.
```
