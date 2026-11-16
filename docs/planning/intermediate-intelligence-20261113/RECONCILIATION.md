# Reconciliation: owner rulings against existing code

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; OpenCode rulings added the same day._ Replaces the 2026-11-13 reconciliation, which mapped the 31 record variants to Python code and treated the Brain as an ingress (REEVALUATION F1). That version is in Git history.
>
> Term-by-term mapping: `VOCABULARY.md`. Relationships: `RELATIONSHIPS.md`. Per-module changes: `INTEGRATION-DELTA.md`.
>
> OpenCode rulings are cited by date, time and session (e252, e24f, e226) from review G (`docs/reviews/2026-11-15-vocabulary-alignment/G-opencode-logs-20261114-15.md`), where the verbatim text is.

## Rulings and where they land

| Owner ruling (date) | Existing code | Lands in |
|---|---|---|
| The Brain is the extraction engine; custom logic goes in as packs or pack changes (2026-11-09/10/11). "Build more of our steps into the braincode" (2026-11-14 11:36:47, e252) | Brain fork with ai_chat pack v0.2.0; no document from this package has reached it (A2) | Brain changes 1–4 (B3); external indexers (B9). See conflict K1 |
| LangExtract and others beside the Brain's own extractor, compared before review; model reviews; multipass (2026-11-15 14:17) | `langextract_adapter.py`; `brain_adapter.py` with the 19-predicate pack | B6, B8, B9 |
| One SBV-derived, Temporal-wrapped Go engine; langchaingo (2026-11-14 11:24–11:25, e252; 2026-11-15 14:39–14:44) | One engine with two ingest paths; SBV imported as a library | E1, first after B0/B1 ("Yes, E1 first", 2026-11-15 15:40); Chonkie and the three review pauses inside it (15:39); B4–B13 built in it |
| A preview step during split and chunk (2026-11-14 11:22, e252) | none | B7 gate; F2 |
| Tri-temporal labels and graph labels; no walks; horizon delta (2026-11-15 14:26–14:28) | One clock per record; `knowledge_time` = ingest time; six hindsight forms; walk code | B4. Walk code removed in the E1 build (Matt's 16:59 ruling; E1 section 4a) |
| ADR-0101 naming: named people, device holder, first/second/third party (2026-10-30) | `self`, `first_party`/`acquired_third_party`; no package fields | B4 |
| Package = processing unit; one ZIP = one package (2026-11-13). Every package gets its own folder (2026-11-14 16:02, e24f). Matt types the name (2026-11-15 06:52, e24f) | Container Studio derives names (`package_label`, `_slug`); uncommitted rework broken (GOTCHAS A-11) | `IDENTITY.md`; B4. See conflict K2 |
| Packages are graphed in a separate package graph (fingerprint, template), not in the content graph (2026-11-15 09:37–09:38, e24f) | none | `RELATIONSHIPS.md` note; package-graph design later |
| A container is a SurrealDB document with a SurrealFS file view over B2; Unity holds member files only (2026-11-14 13:49–13:53, 14:05, e24f) | Container Studio membership; Unity `casevault.index.files` is object-level only | `IDENTITY.md` |
| JSON-first durability: JSONL to the case vault and into Surreal, with the catalog keeping them in sync (2026-11-14 16:23–16:25, e252; `docs/planning/json-first-durability-20261114.md`) | not built | every writer from B3 on. See conflict K5 |
| **Reference and legal documents are separate from AI-chat extractions** (2026-11-14 14:52–15:14 and 16:24, e252; corrected by Matt 2026-11-15 15:37):<br>- Reference and legal documents (case law and similar) are added to the vault's reference or case-law section, embedded and searchable. They get no intake and no container pipeline: "If it's just a legal document, no, it's not going through this process" (15:11:22).<br>- AI-chat extractions are derived works. A related derivative goes in its container and package (14:52:36, 14:53:18).<br>- Derived extractions are written as JSON to the Case Vault on B2 and ingested into SurrealDB (16:24:01).<br>- Whether one belongs beside the reference documents "depends on what it is" (15:14:24); Matt decides.<br>There is no unconditional shared home. | created works in namespace `propria`, database `platform` | `IDENTITY.md`; reference documents are outside this pipeline |
| "Intermediate layer" is just the extraction layer (2026-11-14 15:54, e252); analysis-side types are "analysis payloads" (16:21) | the folder name `intermediate` | names in this plan. The folder name stays |
| P1 per-file metadata pause (2026-11-15 14:21); tick to approve (2026-11-13) | Message data editor revision pattern (uncommitted, messaging lane); Container Studio tick-to-approve (`f587b8dcb`) | B5 |
| Midpoint review with a Conflicts queue (2026-10-24); relevance flag on every review surface (2026-11-15 14:32); relevance "really just to filter noise" (2026-11-14 15:02, e252) | context review overlay (`context-review.tsx`, `context_review.py`) | B10. See conflict K3 |
| Claims and events never become evidence; AI chats never evidence (2026-10-08, 2026-11-15 14:34) | three promotion paths; Legal-desktop `assertion_id`; `ESTABLISHED_FACT` default | B12–B13 |
| Behaviour labels on episodes, symmetric (2026-11-11/12) | `ep_*` predicates (compliant); seed and jev tags (not) | B2 |
| Created works first (2026-11-11 22:18) | `full_work_product_spans`, 61 verified revisions | kept; each work also becomes its own Brain document (B7) |
| Context → analysis → evidence, an owner approval at each step (2026-10-31, 2026-11-11) | stage fields scattered | one `stage` field (`VOCABULARY.md` §5) |
| The Brain is already in SurrealDB in its own namespace; no "Send to Surreal" (2026-11-15 14:30) | `SendToSurrealWorkflow` in the engine | removed in the E1 build (Matt's 16:59 ruling; E1 section 4a) |

## Conflicts for Matt (not chosen by this plan)

- **K1.** "Build more of our steps into the braincode" (2026-11-14 11:36) against LangExtract and GLiNER as **external** indexers (option B, 2026-11-15 14:17).
  - The newer ruling is B, and the plan follows B.
  - Moving steps inside the Brain's code later (option D) stays open.
- **K2.** "I will type it" (2026-11-15 06:52) against "Suggest detector names. I'll edit and approve" (10:38).
  - The plan follows the newer one: names are suggested, and Matt edits and approves.
  - Nothing is ever derived without his approval.
- **K3.** The relevance step "is going to get a new namespace or something, some shape we haven't gotten there yet" (2026-11-14 15:02) against "It's really just to filter noise" (15:02:38).
  - Answered by Matt, 2026-11-16 16:30: "The noise filter is me deciding what is actually relevant and leaving the rest behind when we move into analysis". For messages it is his conversation selection in the SBV preview (16:33); for AI-chat context it is the relevance flag (GAPS Q1–Q2). _(Claude Code · Opus 5.5 · 2026-11-16)_
- **K4.** "Once it's processed though, all of those files should be for the most part independent and will move into the structure that the platform is going to use it in" (2026-11-14 15:04) against the owner rules that every derived record keeps its container, package, source-version and generation links.
  - The plan keeps the links. Where files physically move is open.
- **K5.** "AI chats go to Weaviate (context)" (2026-11-14 11:19:03) against "Weaviate is retired for the platform" (OWNER-RULES, 2026-10-31 and 2026-11-09). The same message ends "all surreal / unity".
  - The plan uses SurrealDB.
  - JSON-first durability (JSONL copies) has no conflict and is added.
