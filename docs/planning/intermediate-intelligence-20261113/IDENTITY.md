# Identity and tenancy: one mapping

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; corrected the same day._ Verified once against the files named in the last column. Every other file in this build plan uses this table. If code disagrees, the code is the bug.

| Level | What it is | Verified value or rule | Source checked |
|---|---|---|---|
| **matter** | The one case | Salem v. Kinzel, 2025-53985-DC; one case identity on every surface **[owner 2026-10-05]**. `matter_ref` comes from the host identity, never from the client | root `AGENTS.md`; `server/api/intermediate_routes.py` |
| **Brain tenant** | The Brain's `companyId` | **`context`**, one tenant for all case context **[owner 2026-11-11 13:47–13:51]**. Database `brain_tenant_context` in namespace `brain`. **Not** the matter and **not** the container | `modules/forks/inite-brain/propria/RUNTIME.md:42` |
| **Brain file store** | Where the Brain keeps bytes | `b2:salem-data/propria-containers/.brain/context/<sha256>` | `propria/STORAGE.md:7` |
| **container** | Matt's working group | A SurrealDB document with a SurrealFS file view over its B2 storage **[owner 2026-11-14 13:49–13:53, OpenCode e24f]**. Unity holds the member files only; it cannot hold packages (review G §B7). Live: `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`, label `chatgpt`. Matt asked to rename it `AI_Chats` **[2026-11-14 14:42]**; not applied. Carried in Brain document `meta.container_id` | `LIVE-READBACK-20261114.md`; review G |
| **package** | The processing unit | One dependent group of files. **One ZIP is one package [owner 2026-11-13 02:39–02:41]**. Every package gets its own folder; Matt types or edits its name (see conflict K2 in `RECONCILIATION.md`). Live: `pkg_b0acbecdf0d6dcf6ec5f3edd`, membership revision 5. Carried in `meta.package_id` | `LIVE-READBACK-20261114.md`; review G §A3 |
| **source occurrence / version / generation** | The exact bytes and the parse run | Generation `875974539a31a897…` (full value in the receipt). Carried in `meta.generation_id` | same |
| **conversation** | An entry inside the package | 4 conversations, 217 messages. Split in processing, never at packaging. Carried in `meta.conversation_id` | same |
| **turn / message** | One native record | Native message ID and absolute JSON pointer; 153 text turns | same |
| **episode** | A segment found by subject | Produced at S3 (B6–B7). Its ID is stable from conversation, turn range and segmenter version | to build |
| **Brain document** | One chunk sent to the Brain | One document per chunk of 16,000 characters or fewer. `meta` carries container, package, generation, conversation, episode, turn range, chunk ID and the approved `discovered_at`, within the Brain's 16-key limit | Brain map §1; B7 |
| **indexer run** | One extractor pass on one document | Brain `indexer_run`, unique per (document, pack, version): the Brain's ai_chat extractor; the LangExtract and GLiNER external indexers | Brain map §5 |
| **candidate → fact** | Proposed, then committed | Brain `candidate` (held after Brain change 3) → `knowledge_fact` / `knowledge_edge`. Facts carry `discovered_at` in `objectMeta` | Brain map §5 |
| **record revision** | The full typed record outside the Brain | Namespace `propria`, database `platform`, immutable revisions: created works and every relationship `RELATIONSHIPS.md` marks "full record". Each also gets a JSONL copy in the case vault **[owner 2026-11-14 16:23–16:25, `docs/planning/json-first-durability-20261114.md`]** | `server/analysis/intermediate/store.py` |
| **review correction** | Matt's change to a value | Saved as his, beside the proposed value, keyed to the source span and the target identity (not the Brain row ID), so a re-extraction can reapply it (Brain change 4) | B3, B10 |

Live state to know (review A2 §4–5):

- The platform `container`, `package`, `conversation` and `turn` tables exist and are **empty**.
- The `chatgpt` data sits in schemaless `context_*` and `intermediate_*` tables.
- Container creation writes no PostgreSQL journal, and `intake.package_process_receipt` has no `container_id` (review G §E4).

Retired mappings (do not use):

- `companyId = container ID` and `companyId = matter`, both from `docs/planning/brain-consolidation-plan-20261114.md`.
- A `propria_platform` namespace and an `analysis` output namespace, from the same file.
- "4 adopted packages" for the `chatgpt` export.
