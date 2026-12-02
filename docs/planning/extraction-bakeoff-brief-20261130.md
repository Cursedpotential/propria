# Extraction bake-off brief (2026-11-30)

> _Byline: Claude Code · Opus 5.5 · 2026-11-30. Owner discussion 03:58–04:04 EST._

STATUS: BAKE-OFF CANCELLED (owner, 04:05): "No bake offs. If it works it works if it doesn't I have a list of things. I've been stacking these things for a year and a half." Pick a stack, build it on real data, and swap in the next item from the owner's list if it fails. The candidates below are the owner's list.

## Goal

Find the simplest stack that turns real AI-chat and message text into our typed objects. Each object must keep its **exact source span**. The stack should replace the Brain fork.

The typed objects are assertion, event candidate, observation, recollection, thought, question and evidence lead.

## Owner direction (verbatim where quoted)

- "So fuck the brain? We split and extract using those loaders into our own surreal memory." This is a proposal, not yet a decision.
- Dify, LangGraph and LangChain are "the 3 heavy industry hitters".
- Licences don't matter: "Personal single person project."
- Candidates named by the owner: LangExtract, Granite, NeMo extraction, spaCy plus a decision model, and Microsoft Presidio. He also showed the Dify Go SDK.
- **Presidio is for detection only. Never use its anonymizer.** Owner rule: no redaction, real names. **Exception (owner, 04:05):** at brief preparation, the anonymizer can be switched on to produce court-ready documents. The stored data is never redacted. Redaction applies only to that output, and the owner decides when.

## Candidates

1. **spaCy plus Presidio (detection):** people, phones, emails, dates and custom recognizers. The custom recognizers cover the 810 numbers and the device IDs, and they feed `registry.entity_alias`.
2. **LangExtract:** typed extraction with character offsets into the source.
3. **LangChain Python `with_structured_output`:** typed extraction. The model returns a quote, and our code resolves it to a span.
4. **Dify workflow:** structured output, called through `dify-go-sdk` or plain HTTP.
5. **Models behind 2–4:** Granite, Nemotron (Super, Nano, Ultra) and NeMo extraction for documents. All go through LiteLLM.

## Test set

- The 63 real chunks of package `pkg_b0acbecdf0d6dcf6ec5f3edd` (AI chat), taken from the existing Brain run.
- A sample of real SMS from `sms-20251102230302.xml`, as parsed by SBV.

Run on the devbox only. Write nothing to production stores. Delete the run outputs afterwards.

## Score

- Accuracy of the typed objects.
- Exact source-span match rate: the quote must be found at the reported offset.
- Entity and phone recall against the known numbers.
- Cost and speed per 100 chunks.
- Moving parts added.
- How each candidate fits as a Temporal step under the Go worker, with the owner's review hold.

## Deliverable

`docs/planning/extraction-bakeoff-20261130.md`. It holds a scores table, a recommended pipeline, and what of the Brain fork it deletes.

## Build rule (owner, 04:06): 'Keep it modular and interchangeable'

Each stage (detect, extract, model, store) sits behind one interface. The active tool for each stage is picked by a Coolify shared variable, so a failing tool is swapped by changing config, not code. First picks: detect = spaCy+Presidio; extract = LangExtract; model = Nemotron via LiteLLM; store = SurrealDB; runner = Temporal with owner review hold.
- **Convert stage (owner, 04:07): 'We will need docling.'** Docling turns PDFs, Office files, HTML and images (with OCR) into structured text with page and position anchors before detect/extract. It is interchangeable with NeMo extraction. Model slot: if Granite does poorly, swap in the next model by config (owner, 04:07).

## Prior decision-model test (found 04:10; jev_eval, 2026-10-26 and 2026-11-12)

Records: docs/receipts/jev-eval/RUNLOG.md (2026-11-12 section), scorecard decision-test-20261112.html; summary in docs/archive/documentation-reconciliation-20261127/docs/reviews/2026-11-15-vocabulary-alignment/E-classification-behavior-history.md (A2, F2). No owner ruling picked a final model.

- Router (AI chat, 900 checks vs Opus): Luna 93.0%, Jev 1.14 92.8%, Clef 92.3%, Parallel (free) 91.9%.
- Messaging gate (Matt's 63 calls): Clef 43, Perplexity v1.2 42, Reflex 39, d1-ultra 38, Jev 32.
- Failures: Span-01/02 call self-directed 'worthless' an insult; Solar flags whole days.
- Clairic extraction: not usable (1/5 dates).
- Subtle tension: not a decision-model job; reasoning model with background, then owner.
- Owner rules: evaluate conversation stretches, not single messages; no catch-all neutral; every usable decision model goes into LiteLLM.

Use: a 'decide' stage (route and gate) sits beside extract, picked by shared variable. First picks: router Jev 1.14 or Luna; gate Clef.
- **LiquidAI d1.2** (owner, 04:12; openrouter liquid/d1.2, released 2026-11-16, after the test): decision model for classification and routing; text and image in; 66K context; $0.02 in / $0 out per 1M. Its predecessor d1-ultra scored 38/63 on the gate. Candidate for the decide slot; add to LiteLLM.
- **Decide-stage rules (owner, 04:13):** 'It can be neutral but we need more examples and do not just give a single message.' Neutral is an allowed label (this relaxes the earlier 'no catch-all neutral'). Prompts carry more worked examples. Input is always a conversation stretch, never a single message.
- **'Needs more context' label (owner, 04:13):** the decide model may answer that a stretch needs more context. Those stretches widen (more surrounding messages, or background) and go to a reasoning model, then to the owner. They are never forced into a label.
- **Muse Ember** (owner, 04:27; Google AI summary, unverified): takes text, images, video, audio and PDF; 1M-token context; strong on data extraction and sequential tool calls; about 220 tokens/s; Artificial Analysis Intelligence Index 36; weak on deep knowledge recall. Owner: 'matches Haiku and it's almost free right now.' Candidate for the extract model slot (behind LangExtract) and for long-stretch context. Add to LiteLLM.
  - Muse Ember price (owner, 04:27): $0.10 in / $0.50 out per 1M tokens.

## DuckDB extensions by stage (Matt 2026-12-02)

Matt, 2026-12-02 16:50 EST, verbatim: "then add to each one of these styages takes". Meaning: put each DuckDB extension into the Stele task for its pipeline stage, so it is deployed when that stage is built, not before. The stage map is from his SVG review the same day.

| Stage | Extensions | Job |
|---|---|---|
| Convert and preview | pdf, panduck, zipfs, magic (also webbed, markdown, charset, read_lines) | read XML/PDF/DOCX/ZIP in place, detect real format, reopen exact source lines |
| AI chats in | agent_data | read Claude, Codex, Cursor logs as rows |
| Decide | decide, jev (also dc, decision_tune) | bounded labels with confidence; cheap classification escalating to a reasoning model only when needed |
| Extract | ai | typed extraction through LiteLLM, in SQL |
| Validate | json_schema | check typed objects against the contract |
| People and aliases | rapidfuzz, splink_udfs | rank alias matches; Matt makes the final call |
| Chronology | behavioral, cpt | event sequences and time windows for Event Reconciliation Records |
| Checks | duck_diff, dq (also dryrun) | compare reruns/snapshots, keep scans bounded |

Already decided, not part of this list: `webbed` is installed. The B2 reader (httpfs vs duckdb_opendalfs) is being timed separately for the SMS thread list.

Stele homes (recorded 2026-12-02): Convert and preview, TASK-20; AI chats in and Extract, TASK-22; Decide, TASK-37; Validate and Chronology, TASK-23; People and aliases, TASK-17; Checks, its own task.
