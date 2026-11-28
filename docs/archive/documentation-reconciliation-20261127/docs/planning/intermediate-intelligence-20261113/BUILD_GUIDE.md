# Build guide: intermediate intelligence

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._

## The one-paragraph version

Matt adopts a package into a container. One SBV-derived Temporal workflow, with a langchaingo front door, then runs it through the steps below. That workflow is built first, in phase E1 **[owner 2026-11-15 15:40 "Yes, E1 first"]**. Every step streams and reads formats and schemas from one shared registry **[owner 15:44]**.

1. **Parse** with the SBV adapters and DuckDB templates. Every record gets accurate tri-temporal labels and named people.
2. **Pause** for Matt to approve each file's metadata.
3. **Segment** by subject and **chunk** into Brain documents.
4. **Extract in several passes, tier by tier** **[owner 2026-11-15 15:45]**: Tier 0 rules; Tier 1 router and GLiNER; Tier 2 LangExtract as a Brain external indexer, with the Brain's own ai_chat extractor beside it for comparison; Tier 3 the episode-level pass. The candidates are **held**.
5. **Pause** for Matt's midpoint review on the Workbench cards: tick to approve, relevance flag, the other flags, conflicts.
6. **Commit** the approved items into the Brain. The Brain is the extraction engine and the knowledge store **[owner 2026-11-09/10/11/15]**.

The eight living work products are views over Brain facts plus full typed records. Claims and events can move on to analysis, but never become evidence. Only Matt's promotion of a primary source makes evidence. AI chats are never evidence.

## Application type

A service-and-UI layer inside the existing Propria platform. No new infrastructure.

## Architecture

```
 Container Studio (adopt package)          Workbench cards (React)            langchaingo agent (front door)
          │                                   ▲  REST (OpenAPI)                     │ starts workflows / reads Brain
          ▼                                   │                                     ▼
 ┌───────────────────────── One Go engine (Temporal workflows, SBV library) ──────────────────────────┐
 │ S0/S1 detect+package ─► S2 parse (SBV, DuckDB, langchaingo loaders) ─► labels: 3 clocks + people     │
 │      ─► S2b WAIT: Matt approves per-file metadata (signal)                                           │
 │      ─► S3 episodes + chunks (Chonkie, Python Activity) ─► preview ─► Brain docs (tenant `context`)  │
 │      ─► S4 multipass Activities ─────────────┐                                                       │
 │      ─► S5 WAIT: Matt reviews held candidates (signal) ─► commit                                     │
 └──────────────────────────────────────────────┼───────────────────────────────────────────────────────┘
                                                │ Activities on the Python worker
             router · GLiNER · LangExtract (external indexer)        Brain ai_chat extractor
                                                ▼                         ▼
                         ┌──────── INITE Brain (SurrealDB ns `brain`) ────────┐      LiteLLM (models per task)
                         │ documents · chunks · candidates (HELD) · facts ·    │
                         │ edges · conflicts · supersession · temporal reads   │
                         └───────────────┬─────────────────────────────────────┘
                                         │ meta.record_ref
             SurrealDB ns `propria` db `platform`: full records (+ JSONL copies in the case vault)
             B2: originals and Brain files          SurrealDB `evidence`: promoted primary sources only (S7)
                                         │
                         Eight living work products (S5/S6 views)  ─►  Legal-desktop (S8)
```

## Why this shape

- It follows Matt's rulings: the Brain holds the logic, Temporal wraps everything, there is one engine, and langchaingo is the front door.
- It keeps the 2026-11-14 work that was verified: the canonical records and the 61 exact created works.
- It fixes the defects reviews A–F found: two vocabularies, wrong clocks, `self` speakers, auto-commit, and views that grouped records by type.

## Read next

1. `REEVALUATION-20261115.md`: every decision and correction, with dates.
2. `VOCABULARY.md`, `IDENTITY.md`, `RELATIONSHIPS.md`: the one set of names, IDs and links.
3. `STACK.md`, then `SPLIT.md`.
4. `GOTCHAS.md`: read it before writing code.
5. `PHASES.backend.md` and `PHASES.frontend.md`, then `PROMPTS.backend.md` and `PROMPTS.frontend.md`.
6. `WORK-PRODUCTS.md`, `CAPABILITY-MAP.md`, `ACCEPTANCE.md`.
7. `TOOL-CATALOG.md`, `INTEGRATION-DELTA.md`.
