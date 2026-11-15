# Gaps and open owner questions

> _Byline: Claude Code · Opus 5.5 · 2026-11-15._ The earlier G01–G20 list is in Git history; its open items are folded in below.
>
> - Engineering gaps close in the named phase.
> - Owner questions wait for Matt and carry a **[Claude]** default.
> - Nothing below is decided until Matt says so.

## Engineering gaps

| # | Gap | Closes in | Proof |
|---|---|---|---|
| E1 | No ADR-0101 package metadata on Container Studio packages; no `device_holder` anywhere it is used (A, A2) | B5 | B5 exit |
| E2 | `self` speaker and SMS Type 2 assume the holder is Matt (A, A2) | B5 | second-party package check |
| E3 | Only one clock per record; `knowledge_time` misused; no `discovered_at` (C) | B5–B6 | B5 exit, ACCEPTANCE A9 |
| E4 | Brain: no spans, no qualifiers, auto-commit, corrections lost on reindex, `validFrom` required (Brain map, C) | B3 | B3 exit, A6 |
| E5 | Brain door closed: ingest flag off, no `indexer:write` key, workers paused, 20 pending `job_run` rows (A2) | B3 | B3 exit |
| E6 | Two ingest paths; SBV adapters unrouted; CS and engine format IDs differ (A, A2) | B4 | B4 exit |
| E7 | No episode record (B C2) | B7 | B7 exit |
| E8 | Two Brain vocabularies plus three behaviour label sets plus four precision lists (B) | B2 | crosswalk test |
| E9 | Recipes emit wrong record types; their examples are invalid as evaluation (B C1, C3; F point 6) | B8–B9 | B8 receipts |
| E10 | Views group records by type; WP4 filters on tags nobody writes (D, F point 2) | B11 | `WORK-PRODUCTS.md` examples |
| E11 | No testimony record; no kind label; no eligibility fields (D) | B11–B12 | A8, WP8 example |
| E12 | No order or obligation extraction (D WP4) | B12 | WP4 example |
| E13 | Three promotion paths, one in PostgreSQL (D §3) | B13 | A8 |
| E14 | Legal-desktop `assertion_id` and the `ESTABLISHED_FACT` default (D 4.1, 5.2) | B12 | name map applied |
| E15 | Engine context graph has 10 edge kinds and no support edges (B C14) | B2 decides: the Brain is the graph; the engine projection stays structural only **[Claude]** | crosswalk |
| E16 | A2 blocked items: `parser-activity-runtime` routing of non-SMS SBV formats; Brain `job_run` contents; other Surreal namespaces (`intake`, `consignatio`, `container_studio`, `probata`); Container Studio `PLAN.html` | B1 | answered in A2 |
| E17 | Platform `container` and `package` tables are empty; `chatgpt` lives in schemaless `context_*` and `intermediate_*` tables (A2 §4a, §5) | B5 (Q4) | `IDENTITY.md` updated |
| E18 | Relative-time anchors missing from payloads (D WP2) | B5 / B9 | WP2 example |
| E19 | Assistant characterisation stored on a person (E) | B3 / B9 | must-not-appear fixture |

## Owner questions (default in brackets)

1. **Relevance checkbox: what each choice does** **[owner 14:32: "We'll figure that out"]**. [Relevant moves the item to the analysis stage. Irrelevant hides it from views; it is kept and reversible, never deleted.]
2. **Context to analysis.** [A flag on the item, in Brain tenant `context`; one tenant.]
3. **The [Claude] rows in `VOCABULARY.md`** (phase B2). [Accept as written.]
4. **Where package metadata lives.** [`propria.platform` `container`/`package` tables, which exist and are empty; Container Studio writes them.]
5. **Timesketch: whole (A) or part plus likeness over Surreal (B).** [B, as recommended 2026-10-30.]
6. **"Narcissistic abuse" representation** **[reopened 2026-11-12 15:29]**. [Nothing until discussed; at most a saved S6 query.]
7. **Gemini 3.8 Flash with billing for the block reviewer.** [Stay on NIM/OpenRouter through LiteLLM unless B8 shows a clear miss gap.]
8. **Created-work definition: do prompts, system prompts and handoffs count?** [Only documents drafted for use outside the chat; prompts stay context.]
9. **Mood and sentiment: definition and home.** [Deterministic series in code plus stretch labels; home decided after B8.]
10. **Other sessions' uncommitted Nov 14 work:**
    - `docs/planning/brain-consolidation-plan-20261114.md`
    - `docs/planning/reconciliation-map-20261114.md`
    - `docs/blueprint/`
    - the root and Probata `AGENTS.md` "Required Reading" blocks
    - `server/analysis/intermediate/recipes.py`
    - `server/temporal/intermediate_chunk_activities.py`
    - the `worker.py`, `store.py`, `service.py` and `overview.py` diffs

    [Move the two plan files and `docs/blueprint/` to `to_be_deleted/`; remove the "Required Reading" blocks; keep the code diffs for review in B9.]
11. **LangGraph planner (`agent.py`).** [Park it. langchaingo is the front door.]
12. **Brain's own extractor after the comparison.** [Keep it only if B9 shows it adds correct candidates that LangExtract misses.]
13. **Walk code:** `approvedwalkflow`, SQL `working.walk_*`, `derive_walk`, signed-walk routes. [Remove in B4.]
14. **Keep the 447,730 existing vectors?** [Keep until the re-embed model is chosen.]
15. **`FOVEA_ATTENTION_HINTS`.** [Off.]
16. **SD-064 / SD-065 unread.** [Find and read them before B2.]
17. **Intensity scale for behaviour labels.** [1–3, per the 2026-09-24 prototype.]
18. **Second-party test package for B5.** [One SMS backup from Katrina Kinzel's phone, if one is adopted.]
19. **`analysis.geo2` copy (A2).** [Matt's call.]
20. **Deleting the 10 Brain eval `extraction_pattern` rows.** [Matt's call.]
21. **Engine refactor plan (B4).** [Written first, approved by Matt before code.]
