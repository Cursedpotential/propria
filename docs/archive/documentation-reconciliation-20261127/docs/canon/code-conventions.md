# Code conventions that affect alignment

> **DRAFT — awaiting Matt's approval; not in force.**
>
> _Byline: Claude Code · Opus · 2026-11-15 (canonical draft)_
>
> **In force today:** `docs/OWNER-RULES.md` (modular and streaming rule, 2026-11-15 15:44), root `AGENTS.md` §2 (docstring rule), Probata `docs/CONVENTIONS.md` (Python and TypeScript style). Only rules that keep names and data aligned across layers are here; general style stays where it is.

## 1. Owner rules

| Rule | Source |
|---|---|
| Everything modular and swappable; formats and schemas added or edited as data; detectors, templates, parsers and extractors share one set of schemas (see `format-registry.md`) | [owner 2026-11-15 15:44] |
| Memory safe and streaming everywhere. Go, Rust, Java or another memory-safe language first. Python only where it streams and its memory use is checked | [owner 2026-11-15 15:44; 2026-11-14 00:11] |
| No staging copies on server disk; where a tool cannot stream, add a streaming processor | [owner 2026-11-11] |
| Every tool, Activity, workflow, API route and MCP tool has a docstring; registries and catalogs are generated from docstrings | [owner 2026-10-02] |
| Full names, no redaction or stand-ins; initials (kk, ms) allowed in Git | [owner 2026-11-01, 2026-11-02] |
| Deterministic facts (sender, direction, timestamps, counts) computed in code, never by a model | [owner, Jev handoff rule 6] |
| Model calls go through the LiteLLM proxy | [owner 2026-10-31] |
| No new walk code, names or stores | [owner 2026-11-15 14:26] |

## 2. Field naming [Claude·new unless marked]

| Rule | Example |
|---|---|
| `snake_case` for every stored field, in every language; Go and TS map to it with struct tags or schema | `occurred_at`, not `occurredAt` in stored JSON |
| Clocks end in `_at` and use only the three names in `time.md` | `occurred_at`, `discovered_at`, `recorded_at` |
| IDs end in `_id` and carry the level name from `identity.md` | `container_id`, `package_id`, `generation_id` |
| References to another record end in `_ref` and pin a revision | `record_ref` [Claude·plan] |
| `status` and `state` are always qualified | `review_state`, `run_state`, `membership_state` [Claude·plan] |
| People are named persons with raw identifiers; never `self`, `me`, `owner`, `counterpart`, `other_party` | named persons and "never me, them, other, receiver" [owner ADR-0101 §8]; `self`, `owner`, `counterpart`, `other_party` [Claude·plan, from reviews A and C] |
| Use the target term from `vocabulary.md` in new code; never a retired word (unit, accept, seal, kit, mark, walk) | [owner 2026-11-09; 2026-11-15] |

## 3. Enums

| Rule | Source |
|---|---|
| Every enum used in more than one layer is defined once (registry or canon file) and read, not retyped | [Claude·new] |
| Enum values are lower `snake_case` strings | [Claude·new] |
| Unknown is an explicit value (`unknown`, `unresolved: <raw id>`), never null standing for a guess and never a default filled in | [owner ADR-0101 §8; Claude·plan for clocks] |
| Adding a value is a data change plus a crosswalk row; the crosswalk test fails on an unmapped value | [Claude·plan] |

## 4. Memory-safety check for Python [Claude·new]

A Python step is accepted only when it reads input as a stream (iterators, chunked reads, `ijson`-style parsing), has a stated peak-memory bound, and that bound is measured once on the largest real package on the devbox. The measurement is recorded with the code.
