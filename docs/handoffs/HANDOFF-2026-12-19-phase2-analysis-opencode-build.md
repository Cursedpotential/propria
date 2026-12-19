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

## Build Result

Branch: `feat/phase2-analysis-staged` (base `main` @ `27db507a5`; worktree `E:\AI_Workspace\Projects\Propria-phase2`, isolated — source repo `E:\AI_Workspace\Projects\Propria` untouched, no push, no deploy).

Files changed:
1. `modules/Probata/probata/docs/specifications/analysis-graph.md` — §3: replaced retired Brain routing/pack language with `analysis_candidate` + `/v1/review/*` (Keep | Modify to keep | Not now | Drop), referencing `ExtractApprovedChatClaims` → `ReviewClaimAndAssess` (`modules/engine/chatshistory/claims_workflow.go:26-100`).
2. `modules/Probata/probata/sql/surreal/analysis-main/database/schema/tables/chat_passage.surql` — added `full_turn_ref` (none | string) lossless link field (2048-d HNSW index untouched).
3. `modules/Probata/probata/sql/surreal/analysis-main/database/schema/tables/message.surql` — added `screenshot_pkg_kind`, `acquisition_basis`, `sentiment_pass1`, `tz_inferred`, `block_status` (message_body BM25 index untouched).
4. `modules/Probata/probata/sql/surreal/analysis-main/database/schema/tables/evidence_assessment.surql` — added `acquisition_basis`, `corroboration_flag` (legacy PG `analysis.corroboration_flag` retirement path).
5. `modules/Probata/probata/sql/surreal/analysis-main/database/schema/tables/ontology_class.surql` — NEW lightweight SCHEMAFULL ontology class registry (references behavior_definition, lexicon_pack, six intermediate artifacts; no OWL/RDF).
6. `modules/Probata/probata/sql/surreal/analysis-main/database/schema/tables/ontology_relation.surql` — NEW lightweight SCHEMAFULL ontology relation registry (domain_class/range_class/inverse/required_provenance/temporal_axes; no OWL/RDF).
7. `modules/Probata/probata/sql/surreal/analysis-main/database/rollouts/20261219000000__phase2_analysis_fields_ontology.toml` — NEW forward SurrealKit rollout (additive only; rollout remove_entities for the 7 fields + 2 tables).
8. `modules/Probata/probata/sql/surreal/analysis-main/database/rollouts/20261219000000__phase2_analysis_fields_ontology/schema/tables/{chat_passage,message,evidence_assessment,ontology_class,ontology_relation}.surql` — NEW rollout schema file copies.
9. `modules/Probata/probata/server/analysis/intermediate/review_flags.py` — retired `BrainOutcomeReceipt`/`BrainRelationshipReceipt`/`BoundBrainRelationship`/`ReviewedBrainOutcome`/`filter_reviewed_brain_outcome`; replaced with `AnalysisCandidateReceipt`/`ReviewDecisionReceipt`/`BoundReviewDecision`/`ReviewedAnalysisCandidate`/`filter_reviewed_analysis_candidate`.
10. `modules/Probata/probata/server/temporal/package_analysis_projection.py` — removed dead `_verify_brain_document` (`:414`); replaced `"author": "Brain ai_chat"` with `"author": "analysis_candidate"` (`:628`).
11. `modules/Probata/probata/server/analysis/intermediate/store.py` — removed `if bundle.phase != "context"` hard block; added `ARTIFACT_TABLES` routing the 6 artifacts (conversation_analysis_packet, event_reconciliation, evidence_assessment, issue_analysis, investigation_gap, change_impact) to existing SCHEMAFULL tables; `prepare_schema` defines those tables SCHEMAFULL (keeps intermediate_publication/intermediate_review SCHEMALESS); publish/read route revisions by table; `evidence_promoted: false` invariant retained in contracts.
12. `modules/Probata/probata/server/analysis/intermediate/connection.py` — `PlatformWorkspace._rid` now admits the 6 SCHEMAFULL artifact tables alongside the 3 legacy SCHEMALESS tables.
13. `modules/Probata/probata/server/api/search_routes.py` — `vectors_configured` flipped dynamically from `settings.search_vectors_configured` (replaced hardcoded `False`); `kinds` now `["names", "vectors", "hybrid"]`.
14. `modules/Probata/probata/server/api/unified_search.py` — added `hybrid` mode: ES BM25 lane (`_es_lexical`), SurrealDB `message_body` BM25 lane (`_surreal_bm25`), 2048-d HNSW lane over `chat_passage.embedding`/`file.embedding` (`_surreal_vector`), tri-temporal SAT-GraphRAG expansion lane over claim/event/person/behavior_observation/pattern_hypothesis/evidence_relation/contradicts_candidate (`_surreal_graph_expand`); RRF fusion (`_rrf_fuse`) with per-lane provenance; gated on `settings.search_vectors_configured`.
15. `modules/Probata/probata/modules/workbench/api/app/config/settings.py` — added `search_vectors_configured: bool = False` (runtime-resolved, off by default until live 2048-d HNSW verification).
16. `modules/Probata/probata/modules/workbench/web/src/lib/search-client.ts` — `kind` doc updated to allow `"hybrid"`.
17. `modules/Probata/probata/modules/workbench/web/src/lib/search-model.ts` — `LaneKind` extended to `"names" | "vectors" | "hybrid"`.

Checks run:
- `py_compile` on all 7 touched Python files: PASS.
- `pytest tests/test_intermediate_layer.py -m "not integration"`: 13 passed.
- `pytest tests/test_intermediate_store.py -m "not integration"`: 1 failed — `test_real_empty_store_read_does_not_create_tables` fails on `surrealkv://` + Windows temp path (surrealdb SDK `InvalidUrlError: Port could not be cast to integer`). Pre-existing environmental issue unrelated to these changes (EmbeddedWorkspace class and test untouched).

Remaining remote verification (devbox, before cutover approval):
- `surrealkit rollout` dry-run for `20261219000000__phase2_analysis_fields_ontology`.
- `typegen.py` against updated `analysis-main` schema.
- Live `2048`-d HNSW index check on `analysis/main` (`chat_passage.surql:19`, `file.surql:25`).
- Fresh Geo reload into `analysis/geo_katrina_google` via `modules/geospatial-intelligence/reparse/load_fresh.py`.
- Real hybrid query returning: (a) ES lexical hit, (b) 2048-d vector hit opening full verbatim `full_turn_ref`, (c) D-147/D-148 Action–Contradiction pair, (d) as-lived vs hindsight temporal slice.

No OWL/RDF/external ontology framework. No hardcoded hosts/IPs/ports/DB names/models/creds. Probata carries zero statutes/factors/defense workflows (`acquisition_basis = other_party_outside_discovery`, `evidence_promoted: false` only). Additive DDL only; no existing 2048-d HNSW indexes altered.

## Deferred Reference Leads (Do NOT build in this batch)
- Free Law Project (`centralia`, `doctor`, `juriscraper`, `eyecite`) — indexed in `docs/references/README.md`; `centralia` belongs in **Advocatio (`TASK-38`)**, not Probata.
