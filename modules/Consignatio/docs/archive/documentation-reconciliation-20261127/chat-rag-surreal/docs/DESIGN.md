# chat-rag-surreal: AI-chat corpus in a SurrealDB multi-model RAG store

> _Byline: Claude Code · Sonnet 5.5 · 2026-11-04_

Status: scaffold on branch `chat-rag-surreal-langchain`, live-tested against the SurrealDB on ovh-files (see
"Verification"). This is the parallel, immediately useful path; it does not decide the open memory-architecture
question (Inite Brain fork versus a custom build on the SurrealDB Agent Memory pattern).

## Where it sits in the three-tier plan

| Tier | Role | This package |
|---|---|---|
| 1. Record of originals | Probata evidence store and the `si` Superindex catalog (PG `casebible.si`, source of truth for what exists where) | Never writes here. Each source file gets md5/sha1/sha256; with `SI_DSN` it looks the file up in `si.si_copy` and stores `si_copy_id` / `si_content_id` on the `source` row. Promotion = pull the original by that catalog hash. AI chats stay context, never evidence (ADR-0101): every chunk carries `context_only: true`. |
| 2. Working knowledge graph | SurrealDB 3.x | This is it for chats: documents, vectors, BM25 and entity edges in one database. |
| 3. Agent-state memory | SurrealDB | Out of scope. The `session` / `chunk` / `entity` tables are shaped so an Agent Memory or Inite Brain pack can read them or replace the extraction step later. |

## What was adapted from the blog (SurrealDB, "Multi-model RAG with LangChain", 2025-08-11)

| Blog | Here | Why it changed |
|---|---|---|
| WhatsApp/Instagram loaders, chunk by time gap | Loaders for Claude Code JSONL, Codex rollouts, claude.ai and ChatGPT exports; chunk = one turn (long turns split) | The corpus is AI sessions with explicit turns, not group chats. |
| `SurrealDBVectorStore` with Ollama embeddings | Same store class, table `chunk`; `RemoteEmbeddings` (OpenAI-compatible, env-selected) | No local models. Dimension comes from `EMBEDDING_DIMENSIONS`. |
| Keywords inferred per conversation by a local Ollama LLM | Entities and keywords per window of 6 turns by a remote LLM, closed `kind` list, JSON object output with one retry | Cheaper per turn; attribution to turn numbers; no free-text kinds. |
| `SurrealDBGraph.add_graph_documents`: conversation -> described_by -> keyword | Plain SurrealQL `UPSERT entity` + `RELATE chunk->mentions->entity`, `session->has_chunk->chunk` | `SurrealDBGraph` creates nodes with CREATE, which fails when a second chunk mentions an entity that exists. |
| Keyword vector store to match query keywords by similarity | Not built | Entities are reached through chunks the query already hit (shared-entity hop); see open question 3. |
| Vector search, or keyword-graph search, chosen separately | One query: HNSW kNN + BM25 fused with `search::rrf`, then a graph hop (shared entities, adjacent turns) | Blog's own conclusion: a simple keyword graph alone gives bad context; the hop adds neighbours rather than replacing the hits. |
| Score threshold on similarity | Not applied; RRF rank only | RRF scores are rank-based, not similarity. A threshold knob is an open question. |

## Reuse (nothing re-parsed that already had a parser)

- Claude Code JSONL, claude.ai export, ChatGPT export: the Probata atomic tools in
  `modules/Probata/probata/server/tools/parsers/ai_chat/` (ADR-0035), imported in place and called through their
  `parse()`; `PROBATA_ROOT` or auto-detection inside the monorepo. Only the per-turn model name (Claude Code) is
  added from a second read of the file.
- Codex rollouts: no parser existed, so `loaders._codex` is new (about 25 lines).
- Format sniffing for other exports (Gemini, Perplexity, markdown transcripts, Custom GPT): Container Studio's
  `ai_chat` detector classifies them; there is no message-level parser to wrap for them yet, so they raise
  `unsupported chat format` (open question 2).
- Lessons applied from the 2026-07-11 five-format study: roles come from the export, not from guessing; ChatGPT
  branch walking is the vendored parser's job.
- Not duplicated: the Weaviate raw-AI-chat route and the PG `working.chat_*` tables (ADR-0052/0057/0059) are being
  retired by the 2026-10-30 store roles (everything is SurrealDB); Weaviate and Neo4j are dead for new work.

## Placement

`modules/Consignatio/chat-rag-surreal/`. AI chats are Case Bible material and Consignatio already owns Intake,
Container Studio and the `ai_chat` detector. Alternative: a new folder under `modules/Probata/probata/` next to the
parsers it wraps. Chosen against it because Probata's package is the evidence side, and this store is context only.

Ships as a one-shot job (`docker-compose.yml`, profile `job`, read-only bind mount for the corpus), not a service:
it needs no port, no state of its own and runs only when new chat files arrive. The desktop never runs it in
production; the live test below ran from the desktop against the tailnet as the owner asked for the trial only.

## Schema (SurrealQL, generated for `EMBEDDING_DIMENSIONS`; source of truth `src/chat_rag/schema.py`)

`chat-rag print-schema` prints the exact statements. Shape:

```sql
DEFINE ANALYZER chat_text TOKENIZERS class FILTERS lowercase, ascii, snowball(english);
-- source (one file by sha256) <- session (one conversation) -[has_chunk]-> chunk -[mentions]-> entity
DEFINE TABLE source  SCHEMAFULL;  -- path, platform, sha256, md5, sha1, size, si_copy_id, si_content_id, run_tag
DEFINE TABLE session SCHEMAFULL;  -- session_id, platform, title, cwd, source, started_at, ended_at, turns, run_tag
DEFINE TABLE chunk   SCHEMAFULL;  -- text, metadata{source_path, session_id, seq, part, ts, role, model,
                                  --   content_hash, si_copy_id, context_only, run_tag}, vector
DEFINE INDEX chunk_vector_idx ON chunk FIELDS vector HNSW DIMENSION {dim} DIST COSINE TYPE F32;
DEFINE INDEX chunk_text_bm25  ON chunk FIELDS text FULLTEXT ANALYZER chat_text BM25;
DEFINE TABLE entity SCHEMAFULL;   -- name, kind (person|org|project|tool|file|place|topic|decision), run_tag
DEFINE TABLE has_chunk TYPE RELATION IN session OUT chunk ENFORCED;
DEFINE TABLE mentions  TYPE RELATION IN chunk OUT entity ENFORCED;
```

Chunk ids are `sha1(session|seq|part|content_hash)`, so re-ingest upserts. Edges are replaced per session.

## Database target

Existing SurrealDB 3.3.4 on ovh-files (`100.91.190.107`, ports 8471/8472/8473 all report `surrealdb-3.3.4`; a row written
through one port was read back through all three, so they front one engine).
New namespace `chatrag_test`, database `chat_corpus`, owner user `chatrag_rw` on that namespace only. Intake's
`consignatio/intake`, `fct/case` and `probata/docs` were not touched. The production namespace name is an open
decision.

## Known constraints

- `langchain-surrealdb` 0.2.1 pins `surrealdb~=1.0.8` (Python SDK 1.x). It connects to the 3.3.4 server and the
  statements used here run; the SDK is not the 3.x line the ContainerStudio tests use (`surrealdb==3.0.0b10`).
- The vector store upserts one record per round trip over the websocket; fine for thousands of chunks, slow for
  millions (open question 4).
- Reasoning models spend most of `LLM_MAX_TOKENS` thinking. Graph extraction is the slow step.

## Verification (2026-11-04, from the desktop, against the live server)

Verified live: schema applied (38 statements, idempotent re-run); Codex rollout (12 turns, 15 chunks) and a
Claude-Code-format file through the wrapped Probata parser (2 turns) ingested; embeddings from NIM
`nvidia/nemotron-3-embed-1b` at 2048-d; entity extraction by `nvidia/nemotron-3.5-lightning-30b-a3b` (6 entities,
13 mentions edges); `query` returned vector+BM25 fused hits plus adjacent-turn graph neighbours and `--answer`
produced an answer; `purge-test-data` removed every row and edge (all six tables counted 0 afterwards).

Not verified: the Claude Code live ingest of a real session log (the desktop hook that blocks scripted reads of
session logs refused the direct runs, so that parser was exercised on a small Claude-Code-format file written for
the test, which proves the import and field mapping only); claude.ai and ChatGPT export parsing; the `si` catalog
lookup (`SI_DSN` unset, so `si_copy_id` stayed null); the shared-entity graph hop returning a hit (the query ran
without error, but the test sessions shared no entities between chunks it did not already return); the Dockerfile
and compose (no Docker on the desktop); scale.

## Open questions

1. Production namespace/database name and whether the owner wants a separate instance (the test namespace
   `chatrag_test` stays until told otherwise).
2. Loaders for the remaining export formats (Gemini JSON/markdown, Perplexity, Custom GPT, dated markdown):
   wrap the vendored chatminer parsers the same way, or move to Container Studio's package model.
3. Entity linking across chunks that name the same thing differently (the blog embeds keywords; Rome's `same_as`
   aliasing is the other pattern). Not built.
4. Bulk write speed: batch inserts through `INSERT` instead of per-record upserts once volume is known.
5. Whether `LLM_EXTRA_BODY` thinking-off is acceptable for long windows (the owner's notes record junk output for
   long prompts on another model); the retry already drops it.
