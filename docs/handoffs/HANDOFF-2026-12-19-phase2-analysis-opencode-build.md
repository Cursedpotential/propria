# Phase 2 Analysis — OpenCode Staged Build Handoff

Date: 2026-12-19
Repo: `E:\AI_Workspace\Projects\Propria` (base: `main` at `27db507a5`)
Stele: `TASK-311`, `TASK-314`, `TASK-315`, `TASK-317`, `TASK-318`, `TASK-38`
Scope: **`modules/Probata/probata/` ONLY** (wait until `feat/think-346-staged` is done before checking out a branch in the shared working tree)

## Hard Rules

1. **Branch:** Create and work on `feat/phase2-analysis-staged` from `main` (never commit directly to `main`, never push, never deploy).
2. **NO HARDCODING:** Zero hardcoded host IPs, ports, DB names/scopes, model IDs, or credentials.
3. **Hard Legal Wall (owner ruling 2026-12-19):** Probata carries **zero** statutes, best-interest factors, or defense workflows — only factual `acquisition_basis = other_party_outside_discovery` and `evidence_promoted: false`. Advocatio (`TASK-38`, moving onto SurrealDB) owns all legal logic and `DEFENSIVE_ACQUISITION_PREP`.
4. **Preserve lossless narrative nuance:** Keep the dry condensed layer (`claim`, `proposition`, `event`) separate from full verbatim narrative context (`turn`, `chunk`, `recollection`, `chat_passage`). Always link chunks via `full_turn_ref` (no 300-char cap).
5. **Additive DDL only:** Never drop existing columns or live data (e.g. leave legacy `provenance_brain` on `evidence_assessment.surql` until live row counts are verified).

## Ordered Deliverables (Verified on `main` at `27db507a5`)

### 1. Update `analysis-graph.md` §3
- File: `modules/Probata/probata/docs/specifications/analysis-graph.md`
- Replace retired "Brain" routing/pack language in §3 with `analysis_candidate` + `/v1/review/*` (`Keep | Modify to keep | Not now | Drop`), referencing the current `ExtractApprovedChatClaims` → `ReviewClaimAndAssess` durable child workflow (`modules/engine/chatshistory/claims_workflow.go:26-100`).

### 2. Add the 7 Locked Factual Schema Fields + Forward Rollout
Additively update `modules/Probata/probata/sql/surreal/analysis-main/database/schema/tables/`:
- `chat_passage.surql`: `full_turn_ref` (`TYPE none | string`) — lossless link to full verbatim turn.
- `message.surql`:
  - `screenshot_pkg_kind` (`TYPE none | 'third_party_comms' | 'matt_katrina_comms' | 'non_comms_evidence'`)
  - `acquisition_basis` (`TYPE none | string` — factual only, e.g. `other_party_outside_discovery`)
  - `sentiment_pass1` (`TYPE none | object FLEXIBLE` — Pass 1 sentiment/conduct on **both good & bad** messages)
  - `tz_inferred` (`TYPE none | bool`)
  - `block_status` (`TYPE none | string`)
- `evidence_assessment.surql`:
  - `acquisition_basis` (`TYPE none | string` — factual only)
  - `corroboration_flag` (`TYPE none | object FLEXIBLE`, documenting retirement path from legacy PG `analysis.corroboration_flag` in `server/api/inspect_routes.py:904-1167`).
- Add one forward SurrealKit rollout in `sql/surreal/analysis-main/database/rollouts/` (do NOT mutate existing rollouts). Do NOT alter `2048`-d HNSW vector indexes (`chat_passage.surql:19`, `file.surql:25` are already `2048`-d).

### 3. Retire Dead Brain Contracts in Publication Path
- `modules/Probata/probata/server/analysis/intermediate/review_flags.py`: replace/deprecate `BrainOutcomeReceipt` / `BrainRelationshipReceipt` in favor of `analysis_candidate` + `review_decision` receipts.
- `modules/Probata/probata/server/temporal/package_analysis_projection.py`: remove/replace dead `_verify_brain_document` (`:414`) and `"author": "Brain ai_chat"` (`:628`) coupling so multi-type records (`event`, `behavior_observation`, `pattern_hypothesis`, `contradicts_candidate`) publish directly from reviewed `analysis_candidate` rows.

### 4. Unblock `IntermediateStore` onto the 6 Existing SCHEMAFULL Tables
- File: `modules/Probata/probata/server/analysis/intermediate/store.py`
- Remove the `if bundle.phase != "context": raise ValueError(...)` hard block (`:85-86`) for authorized `analysis`-phase records.
- Route the 6 intermediate artifacts (`conversation_analysis_packet`, `event_reconciliation`, `evidence_assessment`, `issue_analysis`, `investigation_gap`, `change_impact`) to their **existing SCHEMAFULL tables** in `analysis-main` instead of the 3 SCHEMALESS tables (`intermediate_revision`, `intermediate_publication`, `intermediate_review`).
- Keep `evidence_promoted: false` invariant enforced.

### 5. Hybrid Search (Elasticsearch BM25 + SurrealDB `2048`-d HNSW + Tri-Temporal GraphRAG)
- Files: `modules/Probata/probata/server/api/search_routes.py`, `modules/Probata/probata/server/api/unified_search.py`, `modules/Probata/probata/modules/workbench/web/src/lib/search-client.ts`
- Flip `vectors_configured` dynamically from runtime config (zero hardcoding; replace hardcoded `False` at `search_routes.py:54`).
- Add `hybrid` mode fusing:
  1. **Lexical (Elasticsearch BM25)** for holdings/files/messages/documents.
  2. **Semantic (`2048`-d SurrealDB HNSW)** over `chat_passage.embedding` and `file.embedding`.
  3. **Tri-Temporal SAT-GraphRAG expansion** over SurrealDB (`occurred` / `occurred_stated`, `said_at`, `discovered_at` + bounded hops across `claim`, `event`, `person`, `behavior_observation`, `pattern_hypothesis`, `evidence_relation`, `contradicts_candidate`).
- **SAT-Graph semantics (D-147 / D-148) live on SurrealDB `analysis/main` — do NOT resurrect retired Neo4j/Weaviate/Semantica:**
  - **Action (D-147):** real-world human act asserted/evidenced in messages (who did it, when stated, speaker, audience, exact message anchor) — distinct from record edits/deletions.
  - **Contradiction / Changed Action (D-148):** first-class `contradicts_candidate` / reversal link pairing Action 1 (promise/plan/claim) vs Action 2 (contrary act/reversal) with both source coordinates, timestamps, speakers, and audiences — feeding Pass 2 reconciliation (`TASK-317`).
- Keep `as-lived` vs `hindsight` strictly as **queries over temporal fields and knowledge snapshots** (NO separate "walk process" — killed per `DEAD-PIVOTED.md`).

### 6. Verification & Receipt
- Run unit tests / `py_compile` on every touched Python file and note exact devbox checks still required (`surrealkit rollout` dry-run, `typegen.py`, live `2048`-d HNSW check on `analysis/main`, Fresh Geo reload into `analysis/geo_katrina_google` via `modules/geospatial-intelligence/reparse/load_fresh.py`).
- Append `## Build Result` to this file with exact files changed, branch/SHA, checks run, and remaining remote verification before committing on `feat/phase2-analysis-staged`.

## Deferred Reference Leads (Do NOT build in this batch)
- Free Law Project (`centralia`, `doctor`, `juriscraper`, `eyecite`) — indexed in `docs/references/README.md`; `centralia` belongs in **Advocatio (`TASK-38`)**, not Probata.
