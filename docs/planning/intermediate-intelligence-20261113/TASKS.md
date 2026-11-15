# Task register

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ One row per phase. A state changes only with a receipt. "Built, not checked" is never written as done. The 2026-11-13/14 register is in Git history; its two still-open user issues are carried below.

| Phase | Task | State | Evidence |
|---|---|---|---|
| — | Re-evaluate and rebuild the plan (Matt 2026-11-15 13:56–14:46) | built, awaiting Matt's review | this folder; reviews A–G |
| B0 | Preflight baseline | not started. Container Studio's working tree is broken (GOTCHAS A-11), and its suite already fails 5–7 tests with 34 errors (A-12); both go in the baseline as they are | — |
| B1 | Live intake verification | A2 written 2026-11-15; blocked items in GAPS E16 | `A2-intake-followup.md` |
| B2 | Vocabulary decision (owner gate) | waiting for Matt | `VOCABULARY.md` |
| B3 | Brain contract changes | not started | — |
| B4 | Package metadata and tri-temporal labels | not started | — |
| B5 | Per-file metadata review backend | not started | — |
| B6 | Model review: segmentation and chunking | not started | — |
| B7 | Episodes and chunks into Brain documents, with preview gate | not started | — |
| B8 | Model reviews: router, NER, extraction, episode pass | not started; existing Jev and decision-test receipts are inputs, not choices | `modules/Probata/probata/docs/receipts/jev-eval/` |
| B9 | Multipass extraction, held | not started | — |
| B10 | Midpoint review backend | not started | — |
| B11 | Work-product views on the Brain | not started | — |
| B12 | Analysis stage | not started; design first | — |
| B13 | Evidence promotion, one path | not started | — |
| E1 | Engine refactor (separate task; Matt schedules it) | not scheduled | URGENT-TODO refactor queue |
| F0–F4 | Workbench cards | not started | — |
| on main | Phone detector, Container Studio search, calls-XML route, DuckDB-ELT locator mode (`9962bf9e3`, `92302914d`, `2e926fab4`, `c5824c81d`, `9921c8b84`) | landed; deployment not verified | review G §E–F |
| carried | The sidebar Search entry is disabled while `/search` exists (old T10) | open | Matt's screenshot, 2026-11-14 |
| carried | The ~40-second load of the `chatgpt` container (old T11) | not reproduced; cause open | timings in `LIVE-READBACK-20261114.md` |
