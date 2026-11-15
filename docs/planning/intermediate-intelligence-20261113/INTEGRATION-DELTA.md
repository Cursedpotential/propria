# Existing-repository audit: what changes, per module

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ This is App Planning & Handoff stage 5, existing-codebase branch: an audit and a delta, with no scaffold.
>
> - No `AGENTS.md` is overwritten.
> - The uncommitted root `AGENTS.md` "Required Reading" block and `docs/blueprint/` belong to other sessions. They are left for Matt (GAPS Q10).

| Module | Path | Changes | Phase | Must know |
|---|---|---|---|---|
| Container Studio | `modules/Consignatio/ContainerStudio/src/propria_containerkit/` | Package fields from ADR-0101 (holder, device, platform, export tool and format, source party, acquisition, timezone); one format-ID registry shared with the engine | B4–B5 | `VOCABULARY.md` §3, `IDENTITY.md` |
| Go engine | `modules/Probata/probata/modules/engine/` | One ingest path (fold `proffer` and `packageprocess`); route the SBV iMessage, Google Voice and Google Chat adapters; langchaingo front door; metadata and review gates as signals; chunk and Brain-document Activities; `approvedwalkflow` removed if Matt confirms | B4–B9 | `GOTCHAS.md` A-6–A-8 |
| SBV fork | `modules/Probata/probata/modules/forks/sbv/` | Resolve `self` through `device_holder`; device timezone instead of UTC for zoneless times | B5 | S-7, S-8 |
| DuckDB templates | `modules/engine/cmd/duckdb-elt-templates/` and the template set | One field-name set (`occurred_at`, `sender`, `recipients`, `communication_party`); no hard-coded `America/Detroit` | B5 | `VOCABULARY.md` §2–3 |
| Python server: contracts | `server/contracts/records.py`, `intermediate*.py` | `knowledge_time` no longer a horizon; add `discovered_at`; the 31 variants stay as a specification, and only full-record types are stored | B5, B11 | S-5 |
| Python server: intermediate | `server/analysis/intermediate/` | `views.py` replaced by `WORK-PRODUCTS.md` views reading the Brain; `brain_adapter.py` rewritten to the ai_chat vocabulary with relations and qualifiers; `agent.py` (LangGraph) parked; `source_account` publications stop; `extraction.py` (created works) and `store.py` (full records) kept | B9–B11 | F1–F3 findings |
| Python server: temporal | `server/temporal/` | Activities: router, GLiNER, LangExtract external indexer, episode pass, deterministic facts | B7–B9 | A-5 |
| Python server: API | `server/api/` | Metadata, candidate, decision and view routes from `SPLIT.md` | B6, B10, B11 | S-4 |
| INITE Brain fork | `modules/Probata/probata/modules/forks/inite-brain/` | Brain changes 1–4; nullable `validFrom`; entity enum; `vocabulary-crosswalk.json`; retire `intermediate-context.pack.json`; ai_chat fixtures for symmetry and must-not-appear; ingest flag, key and Temporal-wrapped workers | B2–B3 | S-3, S-6, S-9, S-11, A-1–A-4 |
| Workbench web | `modules/Probata/probata/modules/workbench/web/` | Metadata, Context, Chunks, Claims & Knowledge, Timeline, People and Graph cards | F0–F4 | `SPLIT.md` |
| Legal-desktop | `modules/Legal-desktop/api/legal_workspace/` | `assertion_id` → `approved_span_id`; epistemic default `unassessed`; map `StrategyNote`, `LegalIssue`, `InvestigationRequest` and `ClaimRecord` to the records here, or retire them | B12 | S-1, S-2 |
| Evidence and case management | `server/evidence/`, `server/case_management/` | One promotion path (SurrealDB `evidence`); `promote_evidence` (PostgreSQL) retired or redirected | B13 | A8 |
| Timeline / Timesketch | `server/timeline/`, `modules/forks/timesketch/` | Waits on Matt's whole-or-part choice | B11 | GAPS Q5 |
| Geo | `modules/vestigia-geodata_processor/` | Later: same clocks and person labels; the `analysis.geo2` copy (A2) is Matt's call | later | `VOCABULARY.md` §2 |

**Proposed instruction addendum (not written).** After B2, add a short `AGENTS.intermediate.md` next to the Probata module `AGENTS.md`, pointing agents to `VOCABULARY.md` and the no-walks rule. It is to be imported only with Matt's approval.
