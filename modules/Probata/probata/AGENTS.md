**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# AGENTS.md — Probata (Source Processing & Evidence Records)

## Progressive discovery

Start with the [root guide](../../../AGENTS.md) and [shared specification index](../../../docs/specifications/00_START_HERE.md). Read PRP-002, PRP-003 and PRP-005 acceptance only when relevant to the task. Use [local docs index](docs/INDEX.md), then the closest engine/server/Workbench/SQL AGENTS.md and exact applicable schema or registry. Descend into narrower AGENTS.md files and exact executable contracts when touching those paths. Do not load unrelated module trees, legacy designs or archive snapshots as instructions. Current approved owner decisions and scoped contracts govern; historical names or plans below are not independent authority.


**Indicia Probata** (`probata`) is the source-processing and eventual evidence-record product under **propria**.


## Context first, source-specific adoption and review

External discovery is separate from adopted processing. Context-first does not impose a custody, evidence-admission or mandatory per-record cryptographic hash gate. Preserve explicit source adoption and source-specific owner review. Human messaging uses selected whole native threads without mandatory Brain. AI chats have no metadata step; P2 approved chunks and P3 held native Brain candidates follow PRP-002/003; retained context is not automatically evidence.

Keep complete AI conversations and created works, then publish semantic topic chunks for search; do not turn AI chats into individual-message search results or `working.message` rows. AI chats remain context permanently.

The Go engine orchestrates ingestion through Temporal Activities on a server. AI-chat processing scans and tags, then splits, then chunks using Chonkie; Chonkie's neural chunker is the owner's chosen chunker for AI chats (owner, 2026-11-29).

## THE GOAL — Six Steps (D-159)

1. **Open** a file or folder, through an index.
2. **Verify** whether it is relevant.
3. **Preserve exact source identity and provenance**; original-file/attachment integrity checks are distinct from optional efficient record fingerprints.
4. **Pick a parser or extractor** and get it into context and the analysis platforms.
5. **Preview** the result to make sure the machine did it right.
6. **Fill in gaps** and missing context.

**Context-processing boundary:** no formal custody/evidence gate or mandatory record SHA. Preserve the later explicit adoption and source-specific review decisions. Evidence remains a separate later phase.

## ATOMICITY — Every Unit Must Be Assignable to a Temporal Activity

**Write every unit of work so it can be handed to one Temporal Activity, and never conflate multiple processes into one unit.**

1. **One unit does one thing.** A parser parses and does nothing else. A chunker chunks. A hasher hashes.
2. Keep original-file/attachment integrity verification distinct from record identity. If useful, compute a lightweight versioned record fingerprint once at the efficient existing ingest/database boundary; do not require a separate full record SHA pass.
3. **The Activity is the normal caller.** Design signatures for bounded inputs, bounded outputs, no ambient state, no hidden I/O, deterministic, safely retryable.
4. **Three call shapes, one unit:** (a) called directly in-process; (b) invoked as a Temporal Activity; (c) wrapped as an n8n node executed as an Activity.
5. **Pass references, never payloads.** Source bytes move by approved provider/version locator, never through Temporal history.
6. **No orchestration inside a unit.** Sequencing, fan-out, retries belong to the workflow — never buried inside a parser; reconcile any n8n role against current callers.
7. **New capability = new Activity**, registered in the stage graph.

## Stack

- **SurrealDB**: Platform index, shared Reference, Brain context and Analysis; Evidence layer design deferred
- **PostgreSQL**: operational processing state, checkpoints and receipts
- **Temporal**: durability
- **n8n**: verify current runtime role; no assumption from historical integration
- **LiteLLM**: shared configured model routes; no hardcoded model defaults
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

- [Shared specification index](../../../docs/specifications/00_START_HERE.md) — current shared architecture; `docs/PROJECT_CANON.md` is historical audit input, not competing authority
- `docs/REPO_STRUCTURE.md` — where every kind of file goes
- `docs/CONVENTIONS.md` — coding style, tool contract, docstring standards
- `docs/COORDINATION.md` — multi-chat lane ownership + live TODO ledger
- [Current architecture decisions](../../../docs/decisions/README.md) — scoped governing direction and task routing.

## Commit Attribution

AI commits carry: `Co-Authored-By: <agent name and model> <noreply@anthropic.com>`

## Folder Notes

Folder notes live in each folder's `AGENTS.md` (section "Notes"). After reading applicable `AGENTS.md` files, read an exact target's `.agent-memory/<filename>.md` when present.

---

_Byline: Restructured 2026-11-17. Original 34,598 bytes → ~2,200 bytes. Detailed deployment, geo lane, and historical content moved to `docs/` and folder-level AGENTS.md._
