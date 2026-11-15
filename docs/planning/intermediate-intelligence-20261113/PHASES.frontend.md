# Build phases: frontend (Workbench cards)

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ The UI rules are Matt's:
> - nine-card workspace, real data only, no placeholders **[2026-10-30]**;
> - compact cards are read-only and show the common items; editing happens in the expanded view **[2026-10-26; 2026-11-05 research]**;
> - one control per kind of choice, controls next to what they control, no explanatory text **[global rules]**;
> - tick to approve, which may narrow and never widen **[2026-11-13]**;
> - a relevance checkbox on every post-intake review surface **[2026-11-15 14:32]**.
>
> Builds run on the devbox. Acceptance is the live Workbench in the VPS browser on the `chatgpt` package.

## F0. Preflight

- **Exit:**
  - Read `modules/Probata/probata/modules/workbench/web/AGENTS.md` and `docs/DONORS.md`.
  - Record the current card ownership.
  - The baseline build and lint results are recorded, with existing failures listed.

## F1. Metadata card: per-file review

**After B5.**

- **Exit:** in the live app:
  - Matt opens one file of the `chatgpt` package.
  - He sees each field with its proposed value and where it came from.
  - He ticks some fields and corrects one.
  - After a reload, his values persist.
- **Compact card:** shows only fields that are missing, conflicting or unapproved.
- **A stale second tab:** gets a visible conflict, not an overwrite.

## F2. Context card stages and RAGFlow Chunks card

**After B7.**

- **Exit:** the Context card shows each stage's real state for the package. The chunk view lists the chunks with turn range and episode, and opens the source turn. Matt previews the split and chunk boundaries, corrects one, and releases the gate **[owner 2026-11-14 11:22]**; the correction persists after a reload.

## F3. Claims & Knowledge review

**After B9 and B10.**

- **Exit:** in the live app, for one conversation:
  - candidates from both extractors sit side by side, with kind label, speaker, quote and counter-reading;
  - Matt ticks, corrects, and sets the relevance flag and the other flags;
  - the Conflicts queue opens two accounts of one event side by side;
  - after a re-extraction, his decisions are still there (ACCEPTANCE A6).

## F4. Work-product views

**After B11.**

- **Exit:**
  - The Timeline, People, Graph and Claims cards render the WP1–WP3 and WP5 specifications from the view routes.
  - Each row opens its exact source.
  - The hindsight filter control changes the results.
  - No row shows "verified" or "evidence" unless it is a promoted primary source.
