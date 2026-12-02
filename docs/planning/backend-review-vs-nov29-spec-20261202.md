# Backend review against the Nov 29 spec and the Dec 2 rulings (2026-12-02)

> _Byline: Claude Code · Opus 5.5 · 2026-12-02. A read-only review agent wrote this. Its subagents gathered the file:line citations, and the citations were not re-verified one by one._

Session: 8923beba-efd1-44aa-b137-7e9dd0d008cc

## Rules checked

- **PRP-002 §1 (Nov 29):** one API surface, with MCP generated from it.
- **The rulings of 2 Dec:**
  - Claude owns the backend; Codex owns the front end.
  - Every display is a read from the API.
  - Accept is one REST call, made only on Matt's approval.
  - The SMS raw copy goes to `analysis/raw`.
  - The Brain is removed.
  - Failed runs are cleared.

`P` = `modules/Probata/probata`.

**Not checked:**
- live Coolify, Temporal, Surreal and Postgres state
- a full route-table dump
- the Intake and Container Studio kit routes
- the live ContextForge catalog
- Consignatio and Vestigia MCP

## Headline

The Nov 29 single-API ruling was written into the spec but never built. There are:
- **Two route namespaces**: `/v1`, which is the platform API, and `/api`, which is the Workbench API, folded into the same process.
- **More API layers behind them**: the Go starter, the tool-gateway, the agent API and the tool-runtime facade.
- **Accept actions that bypass the platform API.**
- **MCP tools that are hand-written** instead of generated.
- **A Brain wired into 7 places.**

## 1. API surface

| Surface | Verdict | Evidence |
|---|---|---|
| Platform API (FastAPI, port 8000, about 190 routes) | The one API in practice | `server/api/main.py:39` |
| Workbench API (about 242 routes under `/api/*`) | Runs in the same process but is a separate namespace | `main.py:128-144` (`register_workbench`) |
| Go engine runtimeapi, the "proffer starter" (about 93 handlers) | A second API. The Workbench and the platform forward to it. | `temporal/cmd/starter/main.go:304-358` |
| Go parser runtime, Go tool-gateway (8099, includes `/mcp`), Go agent API, tool-runtime facade, Python tool gateway | Further second APIs | — |
| tool-runner (8790) | A facade over ContextForge, not a route owner | `modules/tool-runner/app.py:415` |
| Container Studio kit | A nested sub-app at `/api/studio` | `server/studio/__init__.py:51` |

- **Auth is inconsistent.** `/v1/*` checks no identity, while `/api/*` sits behind the Workbench identity middleware.
- **The front end calls same-origin `/api/*` only.** It makes no direct database or B2 calls.
- **Front-end paths with no route found** (unverified): `/api/monitored-actions`, `/api/intake/discovery/neighbors`, `/api/media` and `/api/proffer/staged/{id}`.

## 2. MCP

**MCP is not generated from the API.** The hand-written tool sets are:

| Server | Tools |
|---|---|
| Docstore control | 71 |
| Advocatio | 10 (the registry says 5) |
| devbox bridge | 9 |
| memory | 7 |
| Family Court | about 30 |
| Brain | about 50 |
| Go agent tools | — |

**The only generator-like piece is `scripts/register_sbv_contextforge.sh`,** which builds tools from OpenAPI through ContextForge. It runs dry by default, and it was not confirmed as ever applied.

## 3. Accept and review actions

| Decision | Plain API call? |
|---|---|
| P1/P2/P3 commit, restart, resend, sbv-selection, clear, knowledge-reconcile | Yes, on the platform API (`server/review/routes.py:387-489`) |
| Proffer preview, handler and repair decisions | No. They go Workbench API → Go starter → Temporal signal (`proffer.py:130-160`). |
| Context candidate and package review, ai-candidates, bulk review, third-party approve | No. Workbench API only. |
| Container Studio proposal approve/reject | No. A separate kit API (`membership_api.py:1108`). |
| Run gates (continue, abort) | A plain route, but it hardcodes the actor "owner" with no identity check (`run_ledger.py:174`) |

- **One automatic accept exists.** Policy `clean_checks` records `auto:clean-checks` without Matt (`activities/auto_approval.go:53-76`). No caller that enables it was found.
- **"Modify to keep" has no route.** The P3 UI offers Keep, Drop and "Not now", but the route only takes ticked and rejected lists.

## 4. Duplicates

**Extraction runs on four stacks plus a fifth that is probably dead:**
- A: Go + LiteLLM (`engine/extraction/model/extract.go:392`). It has the typed schema and span grounding.
- B: Python LangExtract (`langextract_extractor.py:280`), plus a second wrapper.
- C: Semantica.
- D: the Brain.
- E: `ai_chat_pilot`, probably dead.
- spaCy, Presidio and Dify have no code.

**Model clients:** about 15 independent clients, each with different env names.

**SMS:**
- The old gated path is live: `sbv_selection_routes.py:270`, `package_selected_messages.py`, and `messenger_selection.go:136` writing to `analysis/main`.
- The new raw copy (`forks/sbv/internal/surreal_sink.go`) has no caller yet.
- The conversation key is defined four times.

**Surreal writes:** five write mechanisms. `analysis/main` is written from three places.

## 5. Dead and Brain code still wired in

**The Brain is wired in at runtime in 7 places:**
1. `deploy/brain.yaml`
2. the tool-runtime image
3. `server/tools/brain.py`
4. the Go worker and workflows
5. the Python stages
6. the required `BRAIN_BASE_URL` (in `proffer-worker.yaml` and `exec.yaml`)
7. the UI

**Removing it takes two preparation steps:**
- The AI-chat S5 publish step goes through the Brain commit client, so it has to be rewired first.
- The proffer-worker Dockerfile copies `forks/inite-brain/propria/pack-mapping.json`, so that file has to move out first.

DEAD-PIVOTED has no Brain row yet.

**Other leftovers:**
- The Go package `engine/superindex` holds live code under a dead name. It needs renaming.
- Agno leftovers remain in config and comments.
- Xplorer is still used in Intake `App.tsx`.
- `server/evidence/derivation.py` is an orphan from the walk process.
- `*-trial.yaml` deploy files remain.
- A superindex registration script remains.

**Run clear misses:**
- the Brain's Surreal data
- `intake.package_review_decision`
- `ops.workflow_run*`
- `working.extraction_run`
- `analysis.discovery_*`
- the `context.*` receipts
- `analysis/main` publishes
- Temporal histories

## 6. Hardcoded values

| Value | Occurrences | Shared variable that should replace it |
|---|---|---|
| `salem-data` | about 95, in about 45 files | `SOURCE_BUCKET` |
| `100.91.190.107` | 16 | — |
| `100.72.169.40` | 10, including `:4110/v1` | `LITELLM_BASE_URL` (exists but is unused) |
| Platform API port | code says `:8000` | the shared variable says `:9071` |
| `analysis/main` | about 12 | — |
| `propria/platform` | about 15 | — |
| `tilapia-skilift.ts.net` | 6 | — |
| vault prefix | 25 | — |

`server/core/model_catalog.py` also holds a literal list of about 40 model IDs.

## Ranked fix list

All items are backend (Claude) unless marked otherwise.

1. **One OpenAPI contract for the platform API.** Fold the Workbench `/api` routes and the Go starter pass-through into it. Publish it first so Codex builds against it.
2. **Every accept and decision becomes a platform REST route.** Each checks the owner and stores the decision before Temporal. Codex repoints the screens.
3. **Generate MCP from the contract.** Delete the hand-written tools that mirror API operations.
4. **Remove the Brain:**
   1. Move `pack-mapping.json`.
   2. Replace the S5 publish step with the new typed-extraction path.
   3. Delete the stages, activities, tool, env, deploy and fork.
   4. Add the DEAD-PIVOTED row.

   Codex removes the Brain UI states.
5. **SMS:** make the raw copy the one SMS write path. Delete the old `analysis/main` SMS and Messenger writers, and collapse the conversation keys into `smsaddress.ConversationKey`.
6. **Extend run clear to every table, read from one list.**
7. **One extraction interface,** with each stage chosen by a shared variable. Delete the other stacks.
8. **One model client per language,** through LiteLLM.
9. **One Surreal writer per language.**
10. **Hardcoded values become shared variables.** The web constants are Codex's.
11. **Decide with Matt** whether the `clean_checks` auto-approval and the run-gate owner bypass stay.
12. **Delete the dead leftovers** and rename the `superindex` package.
13. **Front-end paths with no backend route:** Codex verifies them first.
14. **One identity rule across the API.**

## Decisions for Matt

- Do Unity and Delta stay? They are live, and DEAD-PIVOTED lists only the message trials as dead.
- Which extractor is kept: A (Go, typed and grounded) or B (LangExtract, the brief's first pick)?
- Does the `clean_checks` auto-approval stay?
