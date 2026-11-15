# Enforcement and the edits other docs need

> **DRAFT — awaiting Matt's approval; not in force.** Every check here is a [Claude·new] proposal unless marked. Nothing was built or run. All checks would run on the VPS devbox and in GitHub Actions, never on the workstation (root `AGENTS.md`, 2026-11-13).
>
> _Byline: Claude Code · Opus · 2026-11-15 (canonical draft)_

## 1. Checks that fail on drift

| # | Check | Fails when | Builds on |
|---|---|---|---|
| E1 | **Retired-word gate** | A new or changed line adds unit, accept, seal, kit, mark, walk, `self`/`me` as a stored speaker, or the namespaces `propria_platform` / `analysis` (as an output namespace) | `scripts/check_naming.py` (diff mode for new lines; report mode for existing code, because OWNER-RULES keeps identifiers such as `IntakeUnitWorkflow` for now) |
| E2 | **Vocabulary crosswalk test** | A predicate, edge kind, entity type or enum value (review state, precision, source party, flags) is not mapped in the crosswalk | the plan's B2 test on `vocabulary-crosswalk.json` [Claude·plan]; extended to the tables in `graph-labels.md` and `vocabulary.md` |
| E3 | **Format registry test** | A format string in Go `routeTable`, `templates.json`, the SBV `formatMappings` or Container Studio detectors is not a registry id or alias | existing `packageprocess/routes_test.go`, which already checks routes against `templates.json` |
| E4 | **Row schema test** | A template or parser emits a field not in its registry row schema (catches `source_role` vs `sender`, `ts_ms` vs `occurred_at`) | the registry's `row_schema` (not yet defined) |
| E5 | **Clock test** | A writer fills `discovered_at` or `occurred_at` from `now()`, or stores a time field not named in `time.md` outside raw native metadata | none today |
| E6 | **Single-constant prefix test** | A container home prefix is written anywhere except one constant (today `listing.HOME_ROOT`) | none today |
| E7 | **One-copy test** | A canon fact (namespace names, prefixes, clock names) is asserted in a doc other than `docs/canon/`, outside history folders. `docs/OWNER-RULES.md` is exempt as the ruling log; OPEN whether a fact's home is the ruling log or the canon file | `check_naming.py` `CANON_DOCS` list |

`check_naming.py` exists twice: `scripts/check_naming.py` (root) and `modules/Probata/probata/scripts/check_naming.py`. They differ, and the root copy's allowlists name Probata-relative paths (`docs/NAMING.md`, `modules/engine/vendor/`). One copy has to go before E1 is built.

## 2. Pointer for every AGENTS.md (text for Matt to approve; not applied)

> **Canon (read before naming anything, adding a field, a format, an edge or a storage path):** `docs/canon/README.md`. Use its terms, clocks, labels, IDs, format ids and prefixes. A name that is not there is a proposal for Matt, not a choice for the agent.

Goes in: root `AGENTS.md` ("Required Reading"), `modules/Probata/probata/AGENTS.md`, `modules/Consignatio/AGENTS.md`, `modules/Consignatio/Intake/AGENTS.md`, engine `AGENTS.md`.

## 3. Existing docs that conflict, and the edit each needs on approval

| Doc | Conflict | Edit on approval |
|---|---|---|
| `docs/OWNER-RULES.md` "Status, 2026-11-12" | Three volumes at `propria-containers` / `propria-vault`, against the newer `vault/propria-containers/` and one `vault` volume | Matt confirms the prefix; the older paragraph is rewritten |
| plan `VOCABULARY.md`, `IDENTITY.md`, `RELATIONSHIPS.md` | Same facts as `docs/canon/` | Target terms and rules become pointers; the old→target tables stay as the crosswalk source |
| ADR-0101 §1, §3, §4, §5 | §1 container = "one export as arrived" and §5 immutable archives: superseded by OWNER-RULES 2026-11-09. §1 "in code, unit means package", §3 Superindex as catalog, marking and refusals: superseded by Matt's later rulings (retired words, Unity, nothing locked). §4 manifest names `<name>.propria.json` vs `.propria/`: [Claude·new] finding, not a ruling | Superseded text deleted or replaced by pointers; §4 goes to Matt |
| Probata `docs/glossary.md` | Evidence "immutable", HITL approval "mandatory before any write", Agno AgentOS | Rewritten to point at `vocabulary.md`, or retired |
| Probata `docs/NAMING.md` | Requires strike-through corrections (global rule: delete superseded text); lists `vestigia` as a live product (now the Workbench Geo Data card) | Strike-through rule removed; product rows corrected |
| Probata `docs/CONVENTIONS.md` | `glm-5.1` as a byline example (banned model); parser path `server/tools/parsers/<domain>/<format>.py` without registry ids | Example replaced; `<format>` = registry id |
| Probata `docs/PROJECT_CANON.md` §0 | Its "Document contract" names its own authorities | Adds the canon pointer |
| `docs/agents/*.md` (generated) | `domain_rules.md` still describes Dev/Live (removed 2026-10-31); `data_model.md` names namespaces `intake` and `analysis` | Fixed through the generator's inputs, not by hand |
| `docs/planning/json-first-durability-20261114.md` (untracked) | `propria_platform` and `analysis` namespaces; one object per file vs JSONL; pre-target folder names | Corrected before it is committed |
| `modules/Consignatio/LEVEL-2-ARCHITECTURE.md`, auto-memory `casevault-is-the-home-root` | `consignatio/casevault/` as every file's home root | Marked as source-material layout only |
| Container Studio `home.py` docstring | `package.yaml` + `manifest.json` per package; code writes one `package.json` pointer | Docstring matches the code |
| Brain `propria/STORAGE.md` | Bytes under `propria-containers/.brain/` without `vault/` | Matt confirms the prefix |
| Probata `docs/DECISION_LOG.md` | "Append; strike when reversed, don't delete" | Left as history; not a canon source |
| `modules/Consignatio/docs/CASE-BIBLE-CATALOG-GUIDE.md` (header read only) | PostgreSQL as working inventory, Weaviate as search projection; both superseded by Unity Catalog and the SurrealDB vector home (owner 2026-11-08 to 11-11) | Marked as history, or pointed at the Unity catalog |

Read only as far as the header, no conflict found at that depth: `design-contract/README.md` (UI tokens) and `docs/DONORS.md` (donor per surface). Both are outside this set.
