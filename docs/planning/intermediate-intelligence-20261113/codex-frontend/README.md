# Codex front-end handoffs: Workbench review cards on the E1 backend

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._
>
> **Matt, 2026-11-16 08:38:** "Start writing handoffs for Codex to start wiring up the front end. I don't know which cards should be done first."
>
> **Labels.** **[owner]** = Matt's words, with date. **[code]** = checked in the repository at commit `8eef539a4` (origin/main, 2026-11-16; the cited code is unchanged at `74c1d14e2`, which changed only root `AGENTS.md` and `docs/blueprint/`), with `path:line`. **[Claude]** = a choice made in these handoffs; Matt can veto it.
>
> **Paths** (all handoffs in this folder): `server/…`, `modules/engine/…` and `modules/forks/…` are under `modules/Probata/probata/`. `app/…`, `components/…` and `lib/…` are under `modules/Probata/probata/modules/workbench/web/src/`. `ContainerStudio/…` and `Intake/…` are under `modules/Consignatio/`. Line numbers are at `8eef539a4`; re-check them before relying on one.

## What this folder is

- One handoff per card. Each one is enough for Codex to start cold.
- Codex builds the Workbench front end on the E1 backend: one engine workflow with three pauses (`../E1-ENGINE-DESIGN.md` §2c).
  - **P1:** file metadata, per file.
  - **P2:** chunks, with the speaker and dates on each chunk, per file.
  - **P3:** held Brain candidates, before anything commits.
- **This folder supersedes the "After B5 / B7 / B9 / B11" lines in `../PHASES.frontend.md` and `../PROMPTS.frontend.md`.** Those predate E1. The card order and prerequisites here follow what is actually on `main`.

## The order, and why

The order is set by **backend readiness**: a card goes first when everything it reads and writes already exists on `main`.

| # | File | Card | Backend it needs | State of that backend |
|---|---|---|---|---|
| 0 | `F0-preflight.md` | none: baseline and card ownership | nothing | ready |
| 1 | `F1-metadata-card.md` | Metadata card: P1 per-file review | S1 workflow + S2 review API | **built, on main, not deployed** (TASKS S1, S2 rows). Two read gaps (below) |
| 2 | `F2-context-chunks.md` | Stage states + Chunks view: P2 | S1 + S2 + S6 chunk plan + **a chunk-plan reader** | S6 built, not deployed. **The reader does not exist** |
| 3 | `F3-claims-knowledge.md` | Claims & Knowledge: P3 | S2 `candidate-decision` + S3 Brain held routes + S3c/S4/S5 Activities | S3 built, not deployed. **Brain ingest is off. No worker serves S3c/S4/S5. No Platform API route reads the Brain** |
| 4 | `F4-work-product-views.md` | Timeline, Graph, Claims views (WP1–WP3, WP5) | B11 view routes on the Brain | **not started** (TASKS B11 row) |

- F1 is the only card whose writes are fully built. Start there.
- F2 can start its stage-state half at once. Its Chunks half waits for the reader.
- F3 and F4 are written now so the design is settled. Codex must not start their wiring until the prerequisites in each file are met.

## Backend gaps found while writing these (each is a prerequisite, not Codex's job)

**Codex never invents a backend route.** If a handoff needs a route that does not exist, Codex stops that part and reports it.

| # | Gap | Evidence | Who builds it | Blocks |
|---|---|---|---|---|
| G1 | **No reader for a P2 chunk plan.** `pending_reviews` gives only `plan_ref`. The plan document sits in SurrealDB table `package_chunk_plan`; no Platform API route returns it | `modules/engine/packageprocess/workflow_reviews.go:106-107`; `server/temporal/package_chunk_plan_activities.py:52, 346-352`; no other reader (grep of `server/`) | parent session (owner of S1/S6) | F2 Chunks view |
| G2 | **No browser read-back of an applied decision.** Once a file leaves a pause, `pending_reviews` drops it. `decision_view` carries no payload. The only payload read is `GET /v1/reviews/decisions/{id}`, the workflow's tailnet route with no identity layer | `server/review/routes.py:109-135, 312-328`; `journal.py:52` (one SELECT by ID, no listing) | parent session (owner of S2) | F1 "values persist after reload"; F2 the same |
| G3 | **Review request bodies are not in OpenAPI.** The routes read the raw body and validate it by hand, so the generated schema has no body types. The web app has no OpenAPI type generator | `server/review/routes.py:213-222`; `modules/workbench/web/package.json` (no generator) | parent session (S2 owner) for the schema; Matt or the parent for adding a generator | the "types from generated OpenAPI" rule (`../PROMPTS.frontend.md`) |
| G4 | **A tailnet browser can pass as Matt.** `CS_OWNER_SUBJECTS` is not set, so `is_owner` accepts the `tailnet-owner` principal. A Codex browser on the tailnet would decide as Matt | `ContainerStudio/src/propria_containerkit/membership_api.py:55-68`; TASKS S2 row, open item (2) | parent session / Matt (set `CS_OWNER_SUBJECTS` in `deploy/exec.yaml`, redeploy platform-api) | every decision click in a browser |
| G5 | **The Brain is not reachable from the card.** No Platform API route reads the Brain held routes. The Brain key never goes to a browser. The held routes answer 503 while `DOCUMENT_INGEST_ENABLED=0` (E4). No worker serves S3c/S4/S5, so no batch exists. How a `batch_key` maps to Brain documents and candidate IDs is not defined | `server/tools/brain.py` (search/status/remember only); `forks/inite-brain/src/documents/review.controller.ts:158, 199`; `documents-gate.ts:14-20`; `reviews_types.go:46-51` | parent session (S3 owner) | F3 |
| G6 | **No Conflicts-queue reader.** S3 added held routes only; no route lists two accounts of one event | grep of `forks/inite-brain/src` | parent session (S3/B10) | F3 Conflicts queue |
| G7 | **No work-product view routes on the Brain (B11).** The existing `/api/intermediate/.../views` render the older intermediate bundle (`server/analysis/intermediate/views.py`), not WP1–WP5 over Brain facts. What happens to that file is GAPS Q11 (Matt) | `server/api/intermediate_routes.py:253`; TASKS B11 "not started" | parent session (B11) | F4 |
| G8 | **No People card.** The workspace renders 12 cards; none is People. Adding a card changes the card set, which is Matt's call | `app/unit-workspace/page.tsx:58-70` | Matt | F4 People (WP3) |
| G9 | **Nothing is deployed.** S1, S2, S3, S4, S6 are built and on `main`, not deployed. The decision table DDL is not applied. Settings are not set | TASKS S1, S2, S3, S6 rows (dated 2026-11-16); not observed live by these handoffs | parent session; DBA for the SQL | every live exit check |
| G10 | **No E1-path run exists on `chatgpt`.** The two recorded runs (`package-process-a3f6fb14…`, `package-process-6150a1df…`) are legacy runs | `../LIVE-READBACK-20261114.md:28-30` | parent session starts the throwaway parity run (E1 §5 step 2) and names its workflow ID | every live exit check |

## Card count: a mismatch, not resolved here

- `../PHASES.frontend.md` header: "nine-card workspace" **[owner 2026-10-30]**.
- `docs/DONORS.md` "Donor contract": "the twelve-card Workspace shell".
- The page renders **12 cards** in four rows of three (`app/unit-workspace/page.tsx:58-70, 178`), plus the Document Reader and Context Reader as expanded-only views (`:72-73`).
- **[Claude]** Codex keeps the current card set. It adds no card and removes none. Matt settles the count.

## How Codex runs (root `AGENTS.md`, "RUN ON THE VPS DEVBOX")

- **Nothing runs on Matt's Windows workstation.** No `npm`, no build, no lint, no browser there. Headless Chrome froze it (owner ban 2026-09-24).
- **Where:** the existing devbox on ovh-files (`100.91.190.107`), the Coolify `devbox` service (`deploy/devbox.yaml`). Find the container with `docker ps --filter label=com.docker.compose.service=devbox`.
- **Lane:** one task folder per card, `/home/kasm-user/work/codex-<card>-<yyyymmdd>/`. Put the exact source being checked there, including your uncommitted edits. Transfer only source and config: no secrets, no corpus files, no workstation `node_modules`.
- **Before running anything,** record the host, the devbox container name, and the source revision (commit plus the list of edited files).
- **Commands:** from `modules/Probata/probata/modules/workbench/web` inside the lane: `npm ci --no-audit --no-fund`, `npm run lint`, `npm run build`, `npm run smoke`, `npm run build-storybook` (web `AGENTS.md`).
- **Browser:** the devbox has Google Chrome at `/opt/google/chrome/chrome` and Node 22. The live Workbench is `https://workbench.tilapia-skilift.ts.net`. The `chatgpt` container opens at `/workspace?container=ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`.
- **Never use a production service container as a test sandbox.** Create no new container, database or helper service for tests (owner 2026-10-28).
- **If the devbox is down,** report the blocker. Do not fall back to the workstation.

## Rules every card follows

**UI rules** (`../PHASES.frontend.md` header, Matt's):
- Real data only, no placeholders **[2026-10-30]**.
- Compact cards are read-only and show the common items. Editing happens in the expanded view **[2026-10-26; 2026-11-05]**.
- One control per kind of choice. Controls sit next to what they control. No explanatory text **[global rules]**.
- Nothing looks functional unless it is.
- Tick to approve. A tick may narrow a proposal, never widen it **[2026-11-13 02:17]**.
- A relevance checkbox (`relevant`, `irrelevant`, `unmarked`) on every post-intake review surface **[2026-11-15 14:32]**.

**Design:** the approved workspace tokens only (`--pw-*`, `app/unit-workspace/workspace-tokens.css`; web `AGENTS.md` "Active Workbench design authority"). No light mode. Glide grids use `useWorkspaceGridTheme`. TanStack Query owns server state; TanStack Router search owns shareable view state.

**HARD RULES** (root `AGENTS.md`, `docs/OWNER-RULES.md`):
- **Detectors only detect. Packages stay whole** **[owner 2026-11-16 00:22]**. Never split a file. Never rip apart a dependent file structure. A detector only recommends a candidate.
- **AI chats are context, never evidence.** No AI-chat item may be flagged `evidence_candidate` or labelled `primary_source`. Assistant text is never credited to a person.
- **No redaction.** Full names everywhere (Katrina Kinzel, never "the other party"), in the UI, tests, commits and reports **[owner 2026-11-01]**.
- **Only Matt decides.** A card sends a decision only from Matt's sign-in. An agent lists what waits and stops there **[owner 2026-11-15 17:04]**.

**Git:**
- Work in your own worktree created from `origin/main`. On the workstation that is under `E:\AI_Workspace\Projects\Propria\_worktrees\`. On the devbox, a clone or worktree inside your lane.
- Stage explicit paths only. Never `git add -A`, never `-am`, never `git stash`, never `reset`, never `clean`.
- Diff every shared file before staging it, and stage only your own hunks.
- Commit to `main` (pull with `--no-rebase` first), then push. Nothing is deployed from any other branch **[owner 2026-11-04]**.
- **Uncommitted work you find in your area** (owner 2026-11-16, root `AGENTS.md` "Never ignore uncommitted work"): read it, find the session that wrote it, coordinate if it is still running, otherwise review it, commit what is sound, move the rest under `to_be_deleted/`, and report both.
- **[Claude, assumption]** If the devbox has no push credential, hand back a `git format-patch` series and the parent session commits it.
- Every commit message ends with the attribution lines the parent session gives you.

**Docstrings and bylines:**
- Every new component, hook, client function and route call carries a docstring: one-sentence first line, then inputs, outputs, effects, and when to pick it over its siblings **[owner 2026-10-02]**.
- Every file you create or edit carries a byline: `Codex · <model> · <date>`.

**Engram:** before starting, search Engram `project="Propria"` for the card's topic (limit 10) and read the relevant conversations whole. At each finished increment or blocker, append to the matching `Propria | YYYY-MM-DD | <topic>` conversation and read it back (root `AGENTS.md`).

## Report format (every card)

One row per exit item:

| Exit item | State | Proof |
|---|---|---|
| … | one of: `checked live`, `built, not checked`, `blocked: <prerequisite>`, `failed: <actual output>` | screenshot path in the lane, command output, or commit |

- **"Built, not checked" is never written as done.** A green build, a passing unit test or a 200 from an API is not a checked card.
- Name the host, devbox container, lane folder and source revision.
- List every choice you made that the handoff did not state.
- List test data you created and show it was purged.

## Docs this folder makes stale (for the parent session)

- `../PHASES.frontend.md` F1–F4 "After Bn" lines and exits.
- `../PROMPTS.frontend.md` F0–F4 blocks.
- `../TASKS.md` row "F0–F4 Workbench cards: not started".
