# Implementation prompts

Each prompt inherits current repository/owner scope. No prompt authorizes deployment, evidence promotion, spending, external communication, destructive cleanup or another session's files. Maintain TASKS.md and verify actual behavior.

## B1: typed contracts

Implement B1 in `modules/Probata/probata/server/contracts/intermediate*.py` and focused tests. Read RECONCILIATION.md, GAPS G03/G08 and GOTCHAS S5/S6/S8/B2. Reuse SourceSpan/MentionAtom and foundation payload semantics, bind to one temporal-reference envelope, preserve phase and provenance, and generate JSON Schema. Completion: all 31 variants validate; source-free/dangling/cross-scope/false-precision cases reject; the old envelope is not a second time authority. Verify with existing module Python/pytest/ruff and deterministic schema regeneration.

## B2–B3: ELT, recipe and extraction adapters

Work in `server/analysis/intermediate/`, reusing `ai_content.full_work_product_spans` and existing native decoder/source IDs; read G01/G02/G04–G07 and S1/S7/A1–A6. Consume source-version/generation pins from current Studio. Map LangExtract classes/attributes/exact spans to the owning typed payloads. Reuse evaluation/example references; keep native Brain external-candidate shape/grounding limits explicit. Completion: exact work alternatives and uncertain dates survive; typed extraction errors retain coverage; compatible candidates avoid duplicate document extraction. Verify with the actual supplied fixture and source/Unicode/role/retry negative cases; no new local models/services/databases.

## B4–B5: native persistence and living views

Use current Platform API/Studio connection and current propria.platform boundary, under `server/analysis/intermediate/` and an additive `server/api/intermediate_routes.py` adapter. Read G08–G16 and S2–S5/A7. Preserve exact immutable revisions, captured inputs, actor-bound review, permission closure, safe publication and change-impact paths. Generate API descriptions from actual models/routes. Completion: real transaction/readback proves no dangling packet, deterministic retry/conflict, retained old reports/reviews and correct eight bounded living views. Verify against existing services without retaining test corpus or creating infrastructure; report deployment separately.

## F1–F3: existing client

Read the active Workbench instructions before editing its actual consumer. Use SPLIT.md and generated wire types; consume existing source-opening and presentation patterns. Do not create a new app or redesign the Workspace. Completion: the existing app previews recovered documents and context timeline/claims/strategy with exact originals and honest phase/coverage states. Run appropriate existing typecheck/build and live readback; report unavailable backend scope rather than substituting static results.
