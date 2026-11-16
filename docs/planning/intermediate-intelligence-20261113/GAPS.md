# Gaps and open owner questions

> _Byline: Claude Code · Opus 5.5 · 2026-11-15; defaults made non-destructive the same day._ The earlier G01–G20 list is in Git history; its open items are folded in below.
>
> - Engineering gaps close in the named phase.
> - Owner questions wait for Matt.
> - **[Claude]** defaults are proposals. Nothing is removed, moved or retired until Matt says yes; until then it is left as it is. The old engine workflows are covered by his 16:59 ruling (`E1-ENGINE-DESIGN.md` section 4a).

## Engineering gaps

| # | Gap | Closes in | Proof |
|---|---|---|---|
| E1 | No ADR-0101 package metadata on Container Studio packages; no `device_holder` where it is needed (A, A2) | B4 | B4 exit |
| E2 | `self` speaker and SMS Type 2 assume the holder is Matt (A, A2) | B4 | second-party package check |
| E3 | One clock per record; `knowledge_time` misused; no stored `discovered_at` (C) | B4–B5 | B4 exit, A9 |
| E4 | Brain: no spans, no qualifiers, auto-commit, corrections lost on reindex, `validFrom` required | B3 | B3 exit, A6 |
| E5 | Brain door closed: ingest flag off, no `indexer:write` key, workers paused, 20 pending `job_run` rows (A2) | B3 | B3 exit |
| E6 | Two ingest paths; SBV adapters unrouted; Container Studio and engine format IDs differ (A, A2) | E1 (engine refactor) | E1 exit |
| E7 | No episode record (B C2) | B6–B7 | B7 exit |
| E8 | Two Brain vocabularies, three behaviour label sets, four precision lists (B) | B2 | crosswalk test |
| E9 | Recipes emit wrong record types; their examples are invalid as evaluation (B C1, C3; F point 6) | B8–B9 | B8 receipts |
| E10 | Views group records by type; WP4 filters on tags nobody writes (D; F point 2) | B11 | `WORK-PRODUCTS.md` examples |
| E11 | No testimony record, no kind label, no eligibility fields (D) | B11–B12 | A8, WP8 example |
| E12 | No order or obligation extraction (D WP4) | B12 | WP4 example |
| E13 | Three promotion paths, one in PostgreSQL (D §3) | B13 | A8 |
| E14 | Legal-desktop `assertion_id` and the `ESTABLISHED_FACT` default (D 4.1, 5.2) | B12 | name map applied |
| E15 | The engine context graph has 10 edge kinds and no support edges (B C14). **[Claude]** The Brain is the graph; the engine projection stays structural | B2 | crosswalk |
| E16 | B1 answered most of A2's blocked list (A2 "B1 answers"). Still open, each with an owner: (a) which Proffer flows send non-SMS SBV formats to `parser-activity-runtime` (`engine/temporal/flowbinding.go`; owner B4); (b) PostgreSQL `working.*` column lists, live (owner B4); (c) `CS/catalog.py`, `CS/triage.py` unread (owner B2); (d) two homes for the catalog tables, `intake.context` (PLAN.html D7) and `propria.platform` (Go engine), Matt to rule (Q4/E17) | B1 | answered in A2; (a)-(d) closed by named phases |
| E17 | Platform `container` and `package` tables are empty; `chatgpt` lives in schemaless `context_*` and `intermediate_*` tables (A2 §4a, §5) | B4 (Q4) | `IDENTITY.md` updated |
| E18 | Relative-time anchors missing from payloads (D WP2) | B4 / B9 | WP2 example |
| E19 | An assistant's characterisation stored on a person (E) | B3 / B9 | must-not-appear fixture |
| E20 | Container creation writes no PostgreSQL journal; `intake.package_process_receipt` has no `container_id`; `working.extraction_run` and `context.activity_receipt` have 0 rows (G §E4) | B4 | journal row per stage run |
| E21 | Unity `casevault.index.files` is object-level and cannot hold a package; the package row lives in SurrealDB (G §B7) | `IDENTITY.md` | recorded |
| E22 | Container list shows `package_count: 0` while the detail shows 1 (`workspace.container_summaries`); the fix is uncommitted in the broken tree (G §E6) | Q23 | — |
| E23 | SurrealDB SDK pin: embedded 3.0.0b10 and test environment 3.0.0b8 against production 4.0.1; the suite has 5–7 failures and 34 errors (G §E8) | B0 baseline | recorded |
| E24 | `documents.package_summary` returns a mount path (`file:///mnt/b2-vault-v1/...`) where a catalog pointer belongs (G §E7) | B4 | pointer returned |
| E25 | No JSONL durability copy of records (owner 2026-11-14 16:23–16:25) | B3 onward | JSONL readback per record type |

## Owner questions (default in brackets)

1. **Relevance flag: what each choice does** **[owner 14:32: "We'll figure that out"]**. Partly answered 2026-11-16 (`ANALYSIS-DISCUSSION.md` Q1, Q22): for AI-chat context, relevant items go onto the timeline, the claim sheet and the knowledge base (13:43); the noise filter is Matt's own relevance decision (16:30); messages are filtered by his conversation selection instead (16:33). Still open: what "irrelevant" does. [Irrelevant hides the item from views; it is kept and reversible, never deleted.]
2. **Context to analysis.** [A flag on the item, in Brain tenant `context`; one tenant.] Messages and Geo do not use this path: they go straight into the analysis tables **[owner 2026-11-16 13:46]**.
3. **The [Claude] rows in `VOCABULARY.md`** (B2). [As written.]
4. **Where package metadata lives.** [Namespace `propria`, database `platform`, in its `container` and `package` tables (they exist and are empty); Container Studio writes them.]
5. **Timesketch: whole (A) or part plus likeness over Surreal (B).** [B, as recommended 2026-10-30.]
6. **"Narcissistic abuse" representation** **[reopened 2026-11-12 15:29]**. [Nothing until discussed.]
7. **Gemini 3.8 Flash with billing for the block reviewer.** [Stay on NIM/OpenRouter through LiteLLM unless B8 shows a clear miss gap.]
8. **Created-work definition: do prompts, system prompts and handoffs count?** [Only documents drafted for use outside the chat.]
9. **Mood and sentiment: definition and home.** [Decide after B8.]
10. **Other sessions' uncommitted Nov 14 work:**
    - `docs/planning/brain-consolidation-plan-20261114.md`
    - `docs/planning/reconciliation-map-20261114.md`
    - `docs/blueprint/`
    - the root and Probata `AGENTS.md` "Required Reading" blocks
    - `server/analysis/intermediate/recipes.py`
    - `server/temporal/intermediate_chunk_activities.py`
    - the `worker.py`, `store.py`, `service.py` and `overview.py` diffs

    [No action until Matt says yes; left as they are.]
11. **Retire or replace existing pieces.** Each needs Matt's yes; until then each is left working:
    - the `intermediate_context` pack;
    - `views.py` (new view routes are added beside it in B11);
    - the `brain_adapter.py` rewrite;
    - `source_account` publications;
    - the PostgreSQL `promote_evidence` path and Legal-desktop `LegalSourcePackage`.

    [Each is decided one by one.]

    Decided by Matt's 16:59 ruling, so no longer open here: the walk code (`approvedwalkflow`, SQL `working.walk_*`, `derive_walk`, signed-walk routes), `SendToSurrealWorkflow` and the older `proffer` ingest workflows are removed in the E1 build under `E1-ENGINE-DESIGN.md` section 4a, with the code copied to `docs/archive/ARCHIVED-CODE-SNIPPETS.md` first.
12. **The word "candidate".** It means a Brain extraction candidate, a Python review stage, a timeline authority state, the `evidence_candidate` flag and `event_candidate`. [Keep the Brain `candidate` table and the `evidence_candidate` flag as named. Matt picks the names for the rest.]
13. **LangGraph planner (`agent.py`).** Not decided. The live Go products Activity still calls it (`IMPLEMENTATION.md`). [Leave it running as it is until Matt rules.]
14. **The Brain's own extractor after the comparison.** [Keep it only if B9 shows it adds correct candidates that LangExtract misses.]
15. **Keep the 447,730 existing vectors?** [Keep until the re-embed model is chosen.]
16. **`FOVEA_ATTENTION_HINTS`.** [Off.]
17. **SD-064 / SD-065 unread.** [Find and read them before B2.]
18. **Intensity scale for behaviour labels.** [1–3, per the 2026-09-24 prototype.]
19. **Second-party test package for B4.** [One SMS backup from Katrina Kinzel's phone, if one is adopted.]
20. **`analysis.geo2` copy (A2).** [Matt's call.]
21. **Deleting the 10 Brain eval `extraction_pattern` rows.** [Matt's call.]
22. **E1 order: decided** **[owner 2026-11-15 15:40 "Yes, E1 first"]**. Still open: Matt's sign-off on `E1-ENGINE-DESIGN.md`.
23. **Container Studio's broken uncommitted working tree** (GOTCHAS A-11): `facebook.py` (one package per thread), `home.py`, `surrealfs_projection.py`, `membership_api.py`, `proposals.py`, `studio_models.py`, `workspace.py`, the tests, and `docs/planning/messaging-elt-20261113/*`. [Matt decides who repairs it. No action until then.]
24. **Qdrant alongside SurrealDB** (2026-11-15 01:15, OpenCode e226). [Not part of this plan unless Matt adds it.]
25. **The conflicts K1–K5 in `RECONCILIATION.md`.** [As noted there.]
26. **The catalog and store home for containers and packages** (B1, `e45db2642`). Three places claim it:
    - `container_studio.workspace` holds 93 containers and 1,618 packages;
    - Container Studio's `PLAN.html` puts the catalog in `intake.context`;
    - the engine writes to namespace `propria`, database `platform`.

    [Matt rules on one home; Q4 depends on it.]
27. **Where each AI-chat extraction goes, beside reference documents or not.** "It depends. On what it is" **[owner 2026-11-14 15:14]**. [Matt decides case by case.]
