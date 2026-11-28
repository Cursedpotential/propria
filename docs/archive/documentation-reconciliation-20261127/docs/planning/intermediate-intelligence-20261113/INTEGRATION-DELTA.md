# Existing-repository audit: what changes, per module

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; made non-destructive the same day._ This is App Planning & Handoff stage 5, existing-codebase branch: an audit and a delta, with no scaffold.
>
> - No `AGENTS.md` is overwritten.
> - Every removal, move or retirement below waits for Matt's yes (GAPS Q10, Q11, Q13); until then it is left working. The old engine workflows are the exception: his 16:59 ruling decides them (`E1-ENGINE-DESIGN.md` section 4a).
>
> **On `main` but not verified deployed:** `9962bf9e3`, `92302914d`, `2e926fab4`, `c5824c81d` and `9921c8b84` (Container Studio phone detector and search, calls-XML route, DuckDB-ELT locator mode; review G §E–F).

| Module | Path | Changes | Phase | Must know |
|---|---|---|---|---|
| Container Studio | `modules/Consignatio/ContainerStudio/src/propria_containerkit/` | Package fields from ADR-0101 (holder, device, platform, export tool and format, source party, acquisition, timezone); every package gets its own folder; Matt types or edits package names. **Prerequisite:** the broken uncommitted working tree (GOTCHAS A-11) is repaired by whoever Matt names (GAPS Q23) | B4; E1 format registry | `VOCABULARY.md` §3, `IDENTITY.md` |
| Go engine | `modules/Probata/probata/modules/engine/` | **E1 first** **[owner 2026-11-15 15:40]**: one SBV-derived Temporal workflow with a langchaingo front door, Chonkie as a step, three review pauses (signal/update waits), the old `proffer` workflows and `PackageProcessWorkflow` folded in, SBV routes. B4–B13 are then steps inside it | E1, then B4–B13 | GOTCHAS A-6–A-8 |
| Format and schema registry | new, read by all parsing pieces | One registry of formats and schemas kept as data, read by Container Studio detectors, DuckDB templates, SBV, engine routes and extractors; a new format or schema is added or edited as data **[owner 2026-11-15 15:44]** | E1 | GOTCHAS A-7 |
| Language and memory rule | every new step | Go, Rust or another memory-safe language first; Python only where it streams and its memory bound is checked on the devbox **[owner 2026-11-15 15:44]** | all | GOTCHAS A-13 |
| SBV fork | `modules/Probata/probata/modules/forks/sbv/` | Resolve `self` through `device_holder`; device timezone for zoneless times | B4 | S-7, S-8 |
| DuckDB templates | the ELT template set (`elt_structured.go` and `cmd/duckdb-elt-templates/`) | One field-name set (`occurred_at`, `sender`, `recipients`, `communication_party`); device timezone instead of `America/Detroit` | B4 | `VOCABULARY.md` §2–3 |
| Python server: contracts | `server/contracts/records.py`, `intermediate*.py` | `knowledge_time` treated as `recorded_at`, never a horizon; add `discovered_at`. The 31 variants stay as a specification; the analysis-side types are named "analysis payloads" **[owner 2026-11-14 16:21]** | B4, B11 | S-5 |
| Python server: intermediate (the extraction layer **[owner 2026-11-14 15:54]**) | `server/analysis/intermediate/` | New view routes beside `views.py` (B11); a new external-indexer client beside `brain_adapter.py` (B9); `agent.py` left as it is (GAPS Q13); `extraction.py` (created works) and `store.py` (full records) kept. Uncommitted `store.py`, `service.py` and `overview.py` edits from another session wait for Matt (Q10) | B9–B11 | F1–F3 findings |
| Python server: temporal | `server/temporal/` | Activities: Chonkie chunking and segmentation (B7), router, GLiNER and LangExtract external indexers, episode pass, deterministic facts (B9) | B7–B9 | A-5 |
| Python server: API | `server/api/` | Metadata, chunk-preview, candidate, decision and view routes from `SPLIT.md` | B5, B7, B10, B11 | S-4 |
| JSON-first durability | `docs/planning/json-first-durability-20261114.md` | Every full record and committed fact also written as JSONL to the case vault on B2 and kept in sync by the catalog **[owner 2026-11-14 16:23–16:25]** | B3 onward | RECONCILIATION K5 |
| INITE Brain fork | `modules/Probata/probata/modules/forks/inite-brain/` | Brain changes 1–4; nullable `validFrom`; entity enum; `vocabulary-crosswalk.json`; ai_chat fixtures for symmetry and must-not-appear; ingest flag, key, Temporal-wrapped workers. The `intermediate_context` pack stays installed until Matt decides | B2–B3 | S-3, S-6, S-9, S-11, A-1–A-4 |
| Workbench web | `modules/Probata/probata/modules/workbench/web/` | Metadata, Context, Chunks (with boundary preview), Claims & Knowledge, Timeline, People and Graph cards | F0–F4 | `SPLIT.md` |
| Legal-desktop | `modules/Legal-desktop/api/legal_workspace/` | `assertion_id` → `approved_span_id`; epistemic default `unassessed`; mapping of `StrategyNote`, `LegalIssue`, `InvestigationRequest` and `ClaimRecord` (design in B12; nothing retired without Matt) | B12 | S-1, S-2 |
| Evidence and case management | `server/evidence/`, `server/case_management/` | One promotion path (SurrealDB `evidence`); the PostgreSQL `promote_evidence` path stays until Matt decides | B13 | A8 |
| Timeline / Timesketch | `server/timeline/`, `modules/forks/timesketch/` | Waits on Matt's whole-or-part choice | B11 | GAPS Q5 |
| Geo | `modules/vestigia-geodata_processor/` | Later: same clocks and person labels; `analysis.geo2` is Matt's call | later | `VOCABULARY.md` §2 |
| PostgreSQL process journal | `intake.package_process_receipt` and others | Container creation writes no journal row, and receipts lack `container_id` (review G §E4). Record a journal row per stage run, with container and package IDs | B4 | OWNER-RULES (PostgreSQL = process journaling) |

**Proposed instruction addendum (not written).** After B2, add a short `AGENTS.intermediate.md` next to the Probata module `AGENTS.md`, pointing agents to `VOCABULARY.md` and the no-walks rule. It is to be imported only with Matt's approval.
