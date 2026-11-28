# Task prompts: frontend

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ Paste the common block from `PROMPTS.backend.md` first. Then add:

```
Frontend scope: modules/Probata/probata/modules/workbench/web/. Read its AGENTS.md (active design authority) and
docs/DONORS.md first. Write the whole-screen plan against Matt's UI rules (one selector per kind of choice, controls
next to what they control, nothing that looks functional and isn't, no explanatory text; compact cards read-only;
editing in expanded views; tick to approve) and check the existing screen against it before changing it.
Types come from the backend's generated OpenAPI, never hand-written. Acceptance is the live Workbench in the VPS
browser on the chatgpt package, with a named screenshot or output.
```

## F0. Preflight (model: sonnet)

```
Run PHASES.frontend.md F0. Record card ownership and baseline build/lint results in TASKS.md.
```

## F1. Metadata card review (model: sonnet; after B5 is deployed)

```
Expanded Metadata card: each field from VOCABULARY.md §2-3 with proposed value, its source, tick to approve, correct;
compact card shows only missing, conflicting or unapproved fields; stale-tab conflict is visible.
Gotchas: S-4. Exit (verbatim): PHASES.frontend.md F1.
```

## F2. Context stages and chunks (model: sonnet; after B7)

```
Context card shows real stage states; RAGFlow Chunks card lists chunks with turn range and episode and opens the
source turn. Exit: PHASES.frontend.md F2.
```

## F3. Claims & Knowledge review (model: opus; after B9 and B10)

```
Expanded Claims & Knowledge: both extractors' candidates side by side with kind label, speaker, quote, counter-reading;
tick/correct/reject; relevance flag; other flags; Conflicts queue side by side. Verify ACCEPTANCE.md A6 in the browser.
Gotchas: S-3, S-9. Exit: PHASES.frontend.md F3.
```

## F4. Work-product views (model: sonnet; after B11)

```
Timeline, People, Graph and Claims cards render WP1-WP3 and WP5 from the view routes; each row opens its exact source;
hindsight filter control; no "verified"/"evidence" label unless the row is a promoted primary source.
Exit: PHASES.frontend.md F4.
```
