**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# AGENTS.md — Probata (Source Processing & Evidence Records)

**Indicia Probata** (`probata`) is the source-processing and eventual evidence-record product under **propria**.

Read the root [AGENTS.md](../../../AGENTS.md) "Required Reading" and "The current workflow". Where this file disagrees with them, they win.

## Current Intake Authority: Context First, No Gate (owner 2026-10-08)

All sources enter context and become available for search before analysis or optional review. Current intake has **no hashing, custody, evidence admission, approval, or promotion gate**. First-party human messages, second-party human messages, and AI chats remain distinct source types with distinct parser/output shapes.

Keep complete AI conversations and created works, then publish semantic topic chunks for search; do not turn AI chats into individual-message search results or `working.message` rows. AI chats remain context permanently.

The Go engine orchestrates ingestion through Temporal Activities on a server. AI-chat processing scans and tags, then splits, then chunks using Chonkie; neural chunking is task-specific where justified, not the general default.

## THE GOAL — Six Steps (D-159)

1. **Open** a file or folder, through an index.
2. **Verify** whether it is relevant.
3. **Make sure it has a hash**, so it can be trusted later.
4. **Pick a parser or extractor** and get it into context and the analysis platforms.
5. **Preview** the result to make sure the machine did it right.
6. **Fill in gaps** and missing context.

**Context-processing amendment (owner 2026-10-08):** the goals above do not make custody, hashing or approval a prerequisite for current context ingestion. Evidence admission is a separate later phase.

## ATOMICITY — Every Unit Must Be Assignable to a Temporal Activity

**Write every unit of work so it can be handed to one Temporal Activity, and never conflate multiple processes into one unit.**

1. **One unit does one thing.** A parser parses and does nothing else. A chunker chunks. A hasher hashes.
2. **Hashing is its own Activity family** — never folded into parsing, chunking, or normalization.
3. **The Activity is the normal caller.** Design signatures for bounded inputs, bounded outputs, no ambient state, no hidden I/O, deterministic, safely retryable.
4. **Three call shapes, one unit:** (a) called directly in-process; (b) invoked as a Temporal Activity; (c) wrapped as an n8n node executed as an Activity.
5. **Pass references, never payloads.** Source bytes move by locator (`upload://`, `r2://`, sealed `file://`), never through Temporal history.
6. **No orchestration inside a unit.** Sequencing, fan-out, retries belong to the workflow and n8n — never buried inside a parser.
7. **New capability = new Activity**, registered in the stage graph.

## Stack

- **SurrealDB**: data, vectors, graph, evidence
- **PostgreSQL 18**: process journaling
- **Temporal**: durability
- **n8n**: visual business/agent flow
- **LiteLLM**: model calls (`default` = `nvidia/nemotron-3-ultra-550b-a55b`)
- **Chonkie**: chunking
- **DuckDB**: bulk scans
- **Agno / AgentOS**: retired (owner 2026-10-31)
- **Weaviate / Neo4j**: dead

## Build / Test (VPS devbox only)

| Command | Purpose |
|---------|---------|
| `cd modules/engine && go build ./...` | Build Go engine |
| `cd modules/workbench/web && npm run build` | Workbench web |
| `uv run pytest -q` | Python suite |
| `cd modules/engine && go test ./...` | Engine tests |
| `uv run ruff check server tests` | Ruff lint |
| `uv run mypy server` | Type check |

**fts5 build tag mandatory** for `modules/forks/sbv`: `go test -tags fts5 ./...`

## Querying SurrealDB

Use `scripts/docstore/sq.py` for Docstore store (`surreal-docs`, namespace `probata`, database `docs`). Other stores not reachable with `sq.py` — see `surrealdb` plugin.

## Further Reading

- `docs/PROJECT_CANON.md` — vision, locked decisions, roadmap
- `docs/REPO_STRUCTURE.md` — where every kind of file goes
- `docs/CONVENTIONS.md` — coding style, tool contract, docstring standards
- `docs/COORDINATION.md` — multi-chat lane ownership + live TODO ledger
- `docs/DECISION_LOG.md` — running append-only decision log
- `docs/adr/` — Architecture Decision Records

## Commit Attribution

AI commits carry: `Co-Authored-By: <agent name and model> <noreply@anthropic.com>`

## Folder Notes

Folder notes live in each folder's `AGENTS.md` (section "Notes"). After reading applicable `AGENTS.md` files, read an exact target's `.agent-memory/<filename>.md` when present.

---

_Byline: Restructured 2026-11-17. Original 34,598 bytes → ~2,200 bytes. Detailed deployment, geo lane, and historical content moved to `docs/` and folder-level AGENTS.md._
