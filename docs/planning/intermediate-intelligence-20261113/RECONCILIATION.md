# Reconciliation: owner rulings against existing code

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ Replaces the 2026-11-13 reconciliation, which mapped the 31 record variants to Python code and treated the Brain as an ingress (REEVALUATION F1). That version is in Git history.
>
> Term-by-term mapping: `VOCABULARY.md`. Relationship mapping: `RELATIONSHIPS.md`. Per-module changes: `INTEGRATION-DELTA.md`.

| Owner ruling (date) | Existing code | Disposition |
|---|---|---|
| The Brain is the extraction engine; custom logic goes in as packs or pack changes (2026-11-09/10/11) | Brain fork with ai_chat pack v0.2.0 installed; no document from this package has ever reached it (A2) | Reuse. Brain changes 1–4 (B3); the external-indexer door for LangExtract (B9) |
| LangExtract and others beside the Brain's own extractor, compared before review; model reviews; multipass (2026-11-15 14:17) | `langextract_adapter.py` (Python); `brain_adapter.py` with the 19-predicate pack | Adapt. LangExtract becomes a Brain external indexer in the ai_chat vocabulary; `brain_adapter.py` is rewritten |
| One SBV-derived, Temporal-wrapped Go engine; langchaingo front door (2026-11-15 14:39–14:44) | One engine with two ingest paths (`proffer`, `packageprocess`); SBV imported as a library | Refactor (B4) |
| Tri-temporal labels and graph labels; no walks; horizon delta (2026-11-15 14:26–14:28) | One clock per record; `knowledge_time` = ingest time; six hindsight forms; `approvedwalkflow` | Fix (B5). Remove walk code if Matt confirms (B4) |
| ADR-0101 naming: named people, device holder, first/second/third party (2026-10-30) | `self`, `first_party`/`acquired_third_party`; no package fields | Fix (B5) |
| Per-file metadata approval (2026-11-15 14:21); tick to approve (2026-11-13) | Message data editor revision pattern (uncommitted, messaging lane); Container Studio tick-to-approve (`f587b8dcb`) | Reuse the patterns (B6) |
| Midpoint review with a Conflicts queue (2026-10-24); relevance checkbox on every review surface (2026-11-15 14:32) | Context review overlay (`context-review.tsx`, `context_review.py`) | Extend (B10) |
| Claims and events never become evidence; AI chats never evidence (2026-10-08, 2026-11-15 14:34) | Three promotion paths; Legal-desktop `assertion_id`; `ESTABLISHED_FACT` default | Fix (B12–B13) |
| Behaviour labels on episodes, symmetric (2026-11-11/12) | `ep_*` predicates (compliant); seed and jev tags (not compliant) | `ep_*` is the set; the others map or retire (B2) |
| Created works first (2026-11-11 22:18) | `full_work_product_spans`, 61 verified revisions | Keep. Each work also becomes its own Brain document (B7) |
| Context → analysis → evidence, an owner approval at each step (2026-10-31, 2026-11-11) | stage fields scattered across `authority_state`, `review_state` and others | One `stage` field (`VOCABULARY.md` §5) |
| Brain already in SurrealDB, its own namespace; no "Send to Surreal" (2026-11-15 14:30) | the old `SendToSurrealWorkflow` in the engine | Retire in B4 |
