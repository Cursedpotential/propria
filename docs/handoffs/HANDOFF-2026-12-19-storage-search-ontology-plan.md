# Storage, Retrieval, Search Gaps & SAT-Graph Ontology — Plan & Handoff

Date: 2026-12-19
Repo: `E:\AI_Workspace\Projects\Propria` (base: `main` at `27db507a5`)
Stele: `TASK-330` (Unified Search / Marmot), `TASK-346` (P3 Filestash/Storage), `TASK-317`, `TASK-318`, `TASK-38`, `TASK-295` (one of each thing)
References:
- SAT-Graph RAG core (`arXiv:2505.00039`, Hudson de Martim) — LRMoo Works/Expressions, Component Temporal Versions (CTVs), reified Action nodes
- SAT-Graph Action API (`arXiv:2510.06002`) — deterministic composable retrieval primitives
- Owner rulings: `D-147` (human Action nodes), `D-148` (Contradiction / Changed Action links), `HANDOFF-2026-12-19-shared-search-live.md`, `P3_report.md` (OpenCode audit)

## Hard Rules

1. **NO HARDCODING:** Zero hardcoded host IPs, ports, DB names/scopes, container IDs, model IDs, or credentials.
2. **Do NOT resurrect dead systems (`DEAD-PIVOTED.md`):** NO OpenList, NO Neo4j, NO Weaviate, NO Semantica, NO retired walk process.
3. **Hard Legal Wall:** Probata owns factual records & human conduct (`acquisition_basis = other_party_outside_discovery`, `evidence_promoted: false`). Advocatio (`TASK-38`, moving onto SurrealDB) owns legal *Works*/*Expressions*/CTVs, statutes, best-interest factors, and `DEFENSIVE_ACQUISITION_PREP`.
4. **One authoritative ontology & storage contract (`TASK-295`):** Extend existing `analysis-main` SCHEMAFULL tables — do NOT create competing graph stores or duplicate schemas.
5. **Owner approval before production cutover / deletions:** Stage and verify remotely before retiring legacy endpoints or flushing indexes.

---

## 1. Verified Gaps on `main` (`27db507a5`)

### A. Storage Gaps (`TASK-346` P3 — from OpenCode `P3_report.md`)
- **Duplicate endpoints:** `storage-read`/`storage-write` (Filestash native) alongside `holdings-read`/`holdings-write` (catalog + Filestash) and `holdings-personal`.
- **OAuth / path mismatch:** `docs/CONNECTIONS.md:99` advertises `/holdings-read/mcp`, while Traefik routes `/holdings/mcp` (`contextforge.yaml:264`).
- **Orphaned OpenList tools & leftover files:** `storage_stat`, `storage_search`, `storage_copy` still advertised by installed connectors; `modules/Probata/probata/deploy/openlist.yaml`, `deploy/scripts/openlist_add_storages.py`, and `deploy/docker/progress-board/openlist-bridge.mjs` remain in-repo.
- **Holdings catalog rebuild:** partial (only verified `CURRENT` observation(s) written so far; wider catalog recovery open under `TASK-330`).

### B. Retrieval & Search Gaps (`TASK-330` + Phase 2)
- **Elasticsearch live, coverage partial:** Linode Elasticsearch is green (4 Seafile indexes: `repo_head`, `repofiles`, `wiki`, `wiki_head`; Marmot 0.14.0 running on Linode PG). Holdings index coverage is still partial.
- **Zero message ingest hooks into Elasticsearch/Marmot:** `smsraw/`, `server/api/`, and `server/analysis/` have no ES/Marmot indexing hooks on ingest (messages *are* indexed inside SurrealDB via `message_body` BM25 in `message.surql`).
- **No hybrid vector + lexical + graph retrieval:**
  - `server/api/search_routes.py:54` hardcodes `"vectors_configured": False`.
  - `modules/workbench/web/src/lib/search-client.ts:19` allows `"names"` or `"vectors"`, never `"both"` / `"hybrid"`.
  - `server/api/unified_search.py:69` executes Elasticsearch lexical only — zero `2048`-d SurrealDB HNSW fusion (`chat_passage.surql:19`, `file.surql:25`) and zero graph expansion.
- **Live vector verification pending:** `2048`-d HNSW indexes are updated on `main`, not yet verified against live `analysis/main` (awaiting SurrealDB Logto OAuth / devbox check).

---

## 2. Target SAT-Graph Ontology System (SurrealDB-Native, Zero Neo4j/Weaviate)

### A. Split by Hard Legal Wall
| Layer | Owner DB | Ontology Classes | Versioning |
|---|---|---|---|
| **Factual & Conduct Graph** | Probata (`analysis/main`) | `source_account`, `claim`, `proposition`, `event`, **Action (`D-147`)**, **Contradiction / Changed Action (`D-148`)**, `behavior_observation`, `behavior_annotation`, `association_candidate`, `pattern_hypothesis`, 6 intermediate artifacts | Immutable `item_revision` + `scoped_revision_ref` + `full_turn_ref` (lossless verbatim link) |
| **Legal Norms Graph** | Advocatio (`TASK-38`, SurrealDB) | Legal *Work* (statute/rule/opinion), *Expression* (effective-date text), **Component Temporal Version (CTV)**, legislative/court *Action* (amend/repeal/interpret), `DEFENSIVE_ACQUISITION_PREP` | Effective-date interval + CTV reuse of unchanged components (`arXiv:2505.00039`) |
| **Versioned Vocabulary** | Probata (`analysis/main`) | Existing `behavior_definition` (18 seeds), `lexicon_pack` / `lexicon_entry` (7 packs / 180 entries) + additive `ontology_class` / `ontology_relation` registry | Pack/version-pinned with `domain`, `inverse`, `required_provenance`, `temporal_axes` |

### B. Deterministic Action API (`arXiv:2510.06002`)
Expose atomic, composable, read-only/typed primitives under `/v1/analysis/*` (and Code Mode) so agents compose DAGs instead of hallucinating traversals:
1. `hybrid_search` — fuse **Elasticsearch BM25** (holdings/files/docs) + **SurrealDB `message_body` BM25** + **SurrealDB `2048`-d HNSW** (`chat_passage.embedding`, `file.embedding`) using RRF with explicit per-lane provenance and score breakdown.
2. `as_of_query` — point-in-time retrieval over tri-temporal fields (`occurred`/`occurred_stated`, `said_at`, `discovered_at`) returning **`as-lived`** or **`hindsight`** views (NO separate walk process).
3. `bounded_graph_expand` — typed N-hop expansion over `claim`, `event`, `person`, `behavior_observation`, `pattern_hypothesis`, `evidence_relation`, `contradicts_candidate` with mandatory edge-kind filters and hard hop/row caps.
4. `action_contradiction_pairs` — fetch `D-147` Action + `D-148` Contradiction/Changed Action pairs with both source coordinates, timestamps, speakers, and audiences (feeds `TASK-317` Pass 2).
5. `impact_trace` — deterministic dependency traversal emitting `change_impact` records when a source revision, identity decision, or ontology version changes.

---

## 3. Ordered Execution Plan

### Batch 1 — Storage Consolidation (`TASK-346` P3, staged)
1. Audit all consumers of `storage-read`, `storage-write`, `holdings-read`, `holdings-write`, `holdings-personal` (use `P3_report.md`).
2. Fix `/holdings-read/mcp` vs `/holdings/mcp` OAuth/resource-URL mismatch; remove dead OpenList tool ads (`storage_stat`, `storage_search`, `storage_copy`).
3. Quarantine/retire `openlist.yaml`, `openlist_add_storages.py`, `openlist-bridge.mjs` with Rule-8 ledger before removal.
4. Consolidate behind **one Filestash storage MCP endpoint** with full permissions + independent provider access.

### Batch 2 — Message & Catalog Indexing (`TASK-330`)
1. Resume wider Holdings catalog rebuild (verified native observations only).
2. Decide & wire single ingest index contract: keep SurrealDB `message_body` BM25 as authoritative for normalized messages; emit lightweight Elasticsearch projection (or federated search fan-out in `unified_search.py` so messages are searchable from Platform Search **without** duplicating raw bodies blindly).

### Batch 3 — Lightweight Ontology Registry + Tri-Temporal SAT-Graph Action API
*(Explicit owner rule: **NO OWL / NO RDF / NO external ontology framework or reasoner.** Keep it strictly as lightweight SurrealDB SCHEMAFULL tables.)*
1. Add lightweight SCHEMAFULL `ontology_class` and `ontology_relation` tables in `analysis-main` (referencing existing `behavior_definition`, `lexicon_pack`, and the 6 intermediate artifacts — zero table duplication) + seed the core factual classes (`D-147` Action, `D-148` Contradiction/Changed Action, `full_turn_ref` link).
2. Implement the 5 deterministic primitives above in `server/api/unified_search.py`, `server/api/search_routes.py` (dynamic `vectors_configured`), and `/v1/analysis/*`.
3. Update `modules/workbench/web/src/lib/search-client.ts` to support `hybrid` alongside `names` and `vectors`.
4. Coordinate Advocatio's legal-norms CTV ontology separately in `TASK-38` (using Free Law Project `centralia` + `eyecite` after moving Advocatio onto SurrealDB).

### Batch 4 — Remote Verification Gates (Before Cutover Approval)
- Verify live `analysis/main` `2048`-d HNSW indexes + `surrealkit rollout` dry-run + `typegen.py`.
- Run real hybrid query returning: (a) ES lexical hit + Filestash HTTP 206 open, (b) `2048`-d vector hit opening full verbatim `full_turn_ref`, (c) `D-147`/`D-148` Action–Contradiction pair, (d) `as-lived` vs `hindsight` temporal slice returning different knowledge states cleanly.
- Record owner sign-off in Stele before retiring duplicate storage routes or switching defaults.

---

## 4. Multi-Scope Behavioral Ensemble Design (Owner Direction 2026-12-19)

Do **NOT** pick a single model as "the winner" and do **NOT** overwrite earlier passes. Run **all** scoring models across **progressively wider scopes** and surface the **delta** between them:

- **Ensemble signals (stored separately with model ID/version + threshold — never collapsed into one opaque score):**
  - `SamanthaStorm/abusedetector`, `SamanthaStorm/tether-darvo-regressor-v1`, `SamanthaStorm/boundary-violation-predictor`, `SamanthaStorm/intentanalyzer` (CPU on VPS worker venv)
  - Baseline tone & turn mechanics (`go_emotions`, `esconv`, `daily_dialog` — **both good & bad stretches**; stream `ConvoKit CGA`, `lad-multiturn-adversarial`, `diplomacy_detection`, `Real-Life Trial Deception`, `MELD` as cold-start few-shot examples in `behavior_definition.examples`, progressively replaced by owner P3 `Keep`/`Drop` labels)
  - Objective non-word signals (`D-147`/`D-148` contradictions, Fresh Geo dwells in `analysis/geo_katrina_google`, response-gap spikes, one-sided deletions)
- **Progressive scopes (separate immutable runs, never overwriting prior passes):**
  1. **Scope 1 (`as-lived`):** single Matt↔Katrina thread up to time `T` — captures how the exchange read with what Matt knew then.
  2. **Scope 2 (+ third-party & cross-thread):** adds her messages with friends / other threads (`third_party_comms`, `google_photos_comment_raw`, gap-filled screenshots).
  3. **Scope 3 (+ external reality & hindsight):** adds Fresh Geo dwells (`analysis/geo_katrina_google`), deletions, and later-discovered statements (`discovered_at`).
- **The finding is the delta (`Scope 3 / Scope 2 − Scope 1`):** each pass pins its exact `scope`, `knowledge_snapshot_ref`, `model_versions`, and `as_of` cutoff; contradictions and **tone-vs-reality shifts** (including high-affection/friendly Scope 1 windows overlapping contradicting `D-147` Actions, third-party messages, or Fresh Geo dwells in Scope 2/3) surface with mandatory `counterexample_refs` (preserving uncontradicted positive stretches honestly) and `alternative_readings` (including `ordinary_conflict_or_miscommunication`).
- **Hierarchical 4-Level Synthesis (map-reduce over the graph, NOT brute-force giant windows):**
  1. **Level 1 — Exchange / Episode (5–10 turns, cheap model):** Emits `behavior_observation`, `claim`, `D-147` Action + all separate ensemble scores, anchored via `full_turn_ref`.
  2. **Level 2 — Arc Digest (days–weeks, deterministic join FIRST):** Joins Level 1 outputs across threads, Fresh Geo dwells, deletions, and `D-148` contradictions; LLM summarizes only overlapping/delta arcs + sampled baseline arcs.
  3. **Level 3 — Pattern Synthesis (months–years, stronger model only here):** Reads Level 2 digests + graph topology to emit `pattern_hypothesis` records with `counterexample_refs` and `alternative_explanations`.
  4. **Level 4 — Meta-Pattern / SK104–SK105:** Connects distinct `pattern_hypothesis` clusters (longitudinal, multi-actor, cumulative effects) and emits `investigation_gap` tickets for missing discriminating evidence. Every Level 4 line traces down to `full_turn_ref`, and new data only recomputes affected arcs (`change_impact`).
- **Three-Register Output Rule (owner direction 2026-12-19):**
  1. **Evaluation-Prep / Clinical-Concept Register (`restricted_analysis`, hypothesis-only):** maps observable pattern clusters to clinical/psychological *concepts* strictly to prepare questions and documentation for a licensed evaluator — never asserted as an AI/lay diagnosis, always carrying `counterexample_refs` and `alternative_explanations`.
  2. **Court-Safe Lay Register (Probata default output):** translates the exact same records into plain, observable, non-expert conduct wording (zero clinical labels, zero motive claims, zero statutes).
  3. **Legal Register (Advocatio `TASK-38`, SurrealDB — across the hard legal wall):** consumes pinned Probata records and owns all statutory/best-interest/evidentiary mapping and `DEFENSIVE_ACQUISITION_PREP`.
- **Bidirectional Conduct & Preceding-Sequence Context:** track **both** parties' conduct symmetrically (never omit Matt's own reactions or shortcomings). Every flagged reaction carries `preceding_trigger_refs`, elapsed window, and escalation trajectory so evaluators and courts see the full chronological sequence rather than isolated snapshots.
