# Handoff — orchestrator session, 2026-11-10 04:50 EST

> _Byline: Claude Code · Fable 5 · 2026-11-10. Operational checkpoint for the next instance. Matt's words are quoted; everything else is Claude's record._

## Direction (Matt, newest wins)

- 02:38: "The search needs to be finished and defined. Before we move on to. Utilizing the search in. Container studio or intake or anything else. We have to start at the beginning of the workflow and work our way down. And we need to do it in smaller fucking pieces and functions."
- 04:29–04:37: re-embed the files. Latest: Google Colab, "whatever open model we want or free model" ("Olama model"). Model NOT chosen. Whether the 447,730 existing Nemotron vectors are kept: NOT stated. This supersedes the 11-09 "never re-embed" rule for this work; repo docs (SEARCH.md, root AGENTS.md:221, PLAN-v2.md:34) still say reuse — NOT yet updated.
- 04:36–04:38: separate from embedding, an agent does a full inventory of exactly these b2:salem-data folders + subdirectories, nothing else: server-archives, server-staging, superindex, validation, cleanup-archive, consignatio/intake, consignatio/reconciliation, consignatio/timeline_mvp_20260918, consignatio/.propria, consignatio/_system, db_backups.
- 04:49: the eight uncommitted Container Studio files (see below): "You need to find out if it's viable. Relevant code. And either reuse it. Pick up where it left off or get the fuck rid of it."

## State

| Thing | State |
|---|---|
| Search | Defined only as a draft: `docs/planning/unity-conversion-20261109/SEARCH.md` (Find-1..8). Matt has NOT confirmed it. Nothing built. |
| Vectors | 447,730 in SurrealDB `propria.index.chunk` (ns `propria`, db `index`), HNSW 2048 cosine, verified live. Receipt `docs/receipts/2026-11-09-b4-vectors-into-surrealdb.md`. Only other vectors anywhere: PG `si.si_image_vector_jina_v4_20261015` (28,733). Weaviate case collections all 0. |
| B2 inventory | Listing done: 364,676 files (scratchpad `inv/*.tsv`). Sonnet agent `b2-inventory` running → `docs/receipts/2026-11-10-b2-folder-inventory.md`. Verify vs tsv before committing. |
| C2 (Unity converter) | Killed+archived by Matt. Its 7 uncommitted files saved at `to_be_deleted/2026-11-10-c2-uncommitted/c2-uncommitted.patch` (applies cleanly forward); tree restored to main. |
| 8 modified CS files in tree | `modules/Consignatio/ContainerStudio/src/propria_containerkit/{api,engine,sms_sets,workspace}.py`, `detectors/{sms_backup,snapchat}.py`, `tests/test_detector{s,_audit_fixes}.py` — mtimes 11-09 14:21–23:55, PRE-DATE the C2 cleanup, another session's uncommitted work. Matt 04:49: triage — viable → pick up where it left off, else quarantine. Do not blind-commit or revert. |
| SurrealDB backup | B2 `server-staging/ovh-files/backups/surrealdb/surreal-case/20261110T071555Z/` 63 files 15.27 GB (listing only; maker unknown). |
| PreCompact hook | Working: `~/.claude/hooks/precompact_handoff.py` prints Matt's prompt (`precompact-handoff-prompt.md`); verified live in CLI and desktop. |
| main | Pushed through `de51296cd`. Coolify deploys from main. Only orchestrator deploys Platform API (`rz41wqhpjfh1rj796ixvjhfs`). |

## Rules that bite

- Verify live before claiming; never relay a surface check as verified.
- Vocabulary: "candidates" from detectors; never "pick/pickable/unit/accept/seal/kit". Detectors are NOT banned.
- Stage explicit paths only; quarantine to `to_be_deleted/`, never delete; no archives on servers; count+size+sign-off before data moves.
- Folders/prefixes never decide what counts. Full names, no redaction.
- Read before acting: root AGENTS.md Product ownership, ADR-0101 as amended, SYSTEM-BOUNDARIES.md, docs/DONORS.md.
- Engram decision record: `conv_PYclv8zPlfu5CeiqIwxEr` (04:15–04:38 rulings appended 04:46).

## Next actions

1. Triage the 8 CS files (diff vs main, run their tests, judge viable/not) → report to Matt; reuse or quarantine on his call.
2. When `b2-inventory` reports: verify, commit receipt only, report.
3. Record re-embed direction in SEARCH.md / AGENTS.md:221 / PLAN-v2.md:34 (quote 04:29–04:37).
4. Needs Matt: Colab model choice; whether old vectors are kept; SEARCH.md confirmation; any search build.

## Open questions

- Colab model + where queries get embedded at search time (must match the index's model).
- Keep or replace the 447,730 Nemotron vectors.
- Unity file-list table shape (PLAN-v2 §4 proposal, no ruling).
- Who made the 02:15 SurrealDB backup; who deployed `surreal-analysis` v4.0.1.
