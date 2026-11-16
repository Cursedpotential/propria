# F2. Stage states and the Chunks view: P2 per-file review

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._ Read `README.md` in this folder first: paths, devbox, rules, gaps G1–G10, report format. F1 comes first.

## Rules that bind this card (full text: `README.md`)

- **Where:** everything runs on the VPS devbox, never on Matt's workstation. No browser on the workstation.
- **UI:** real data only. Compact cards read-only; editing in the expanded view. One control per kind of choice, next to what it controls. Nothing that looks functional and isn't. No explanatory text. Tick to approve narrows, never widens. A relevance checkbox (`relevant`, `irrelevant`, `unmarked`) on every review surface.
- **HARD RULES:** detectors only detect and packages stay whole: never split a file, never rip apart a dependent file structure, a detector only recommends a candidate. AI chats are context, never evidence. No redaction: full names. Only Matt decides; an agent lists what waits and stops.
- **Git:** own worktree from `origin/main`. Explicit-path staging only; never `git add -A`, `-am`, `stash`, `reset` or `clean`. Uncommitted work you find in your area: follow root `AGENTS.md` "Never ignore uncommitted work". Pull `--no-rebase`, commit to `main`, push. Nothing deploys from another branch.
- **Docs in code:** a docstring on every component, hook and client function (first line one sentence; then inputs, outputs, effects, when to pick it). A byline `Codex · <model> · <date>` on every file you touch.
- **Report:** one row per exit item: `checked live`, `built, not checked`, `blocked: <prerequisite>` or `failed: <output>`, with proof. "Built, not checked" is never written as done.

## Goal, in Matt's words

- "Need to pause at the chunking to make sure the chunks are right. Make sure that it's associated the right person. That the dates are correct." **[owner 2026-11-15 16:46]**
- Matt previews the split and chunk boundaries, corrects one, and releases the gate **[owner 2026-11-14 11:22, as recorded in `../PHASES.frontend.md` F2]**.
- "It was never sentence and recursive. It was neural from the beginning. That was my decision." **[owner 2026-11-15 16:50]**: the plan comes from Chonkie's `NeuralChunker`.

## Two halves, two readiness states

| Half | What | Backend | Can start |
|---|---|---|---|
| A | **Stage states:** each file's real E1 stage, pause and error for the package | built (S1), read through an existing route | now |
| B | **Chunks view (P2):** the chunk plan, with turn range, episode, speaker and dates per chunk; corrections; release | **blocked on G1** (no plan reader) | after G1 lands |

## Half A: stage states

### Where

- `../PHASES.frontend.md` F2 names "the Context card". In the code the one place the workspace already lists processing stages is the **Activity & Workflow** card: with a container bound, `retained-context.tsx:45-51` (`WorkflowSteps`: adopted, parsed, created works, "Chunked: No chunking receipt", analysis); without one, `components/units/unit-process-progress.tsx` → `components/intake/package-process-panel.tsx` (members table).
- **[Claude]** Show the per-file E1 stage in those two existing places (one list, not a new card). The Context card stays the reader. Matt can move it.

### Read

`GET /api/intake/packages/{package_id}/process/{workflow_id}` (browser alias at `server/intake/mount.py:102-107` at HEAD; handler `Intake/backend/src/casebible_index/investigation/package_process.py:515-575`).
- Answer: `{package_id, state, temporal_status, pollers, members[], platform_store?, registry_version?, brain_stages_enabled?, reminder_error?, error?}` (`modules/engine/packageprocess/types.go:204-213` plus the route's own fields).
- Each member (`types.go:164-198`): `path`, `detected_format`, `route`, `step`, `record_count`, `generation_id`, `verify_result`, `error`, and the E1 fields `file_key`, `stage`, `pause`, `revision`, `waiting_since`, `source_type`, `plan_ref`, `relevance`, `decisions[]`, `stage_error`.
- Stage values (`reviews_types.go:60-78`): `parsing`, `ended_at_parse`, `proposing_metadata`, `awaiting_metadata` (P1), `chunking`, `awaiting_chunks` (P2), `held_brain_stages_off`, `brain_documents`, `extracting_held`, `awaiting_candidates` (P3), `committing`, `committed`, `failed`, `cancelled`.
- `brain_stages_enabled: false` means every file stops at `held_brain_stages_off` after P2. Show that state as it is.
- Workflow ID: the existing panel keeps it from the start answer (`POST /api/intake/packages/{id}/process` → `{workflow_id}`, `components/intake/package-process-panel.tsx:59-76`). `GET /api/review/pending` lists running runs with their `package_id`. If neither gives the run for a container-bound view, report it; do not add a lookup route.

### UI

- Compact: per file, its stage and, when it waits, the pause and how long. Errors (`error`, `stage_error`, `reminder_error`) shown plainly on the file.
- Expanded: the same list, every file, with `decisions[]` IDs.
- A legacy run (members without `stage`) shows its existing `step` only.

## Half B: the Chunks view (P2)

### Where

- **Knowledge Processing** card (`page.tsx:64`, section `chunks`), its **Proposed** tab. Today that tab is a placeholder with explanatory text (`page.tsx:309-311`). Replace the placeholder with the P2 view; keep **Completed** as it is.
- **Donor (`docs/DONORS.md`, "Datasets and chunks management"): RAGFlow, PART of the web UI only** (pin 94369fc): preview, chunk list and edit. The ported panels are in `app/datasets/` (`chunks.tsx`, `dataset-panels.tsx`, `donor-provenance.json`, `LICENSE.ragflow`), "not wired to canonical chunks". Wire those panels to the P2 plan; do not write a look-alike. If a needed RAGFlow behaviour is not ported yet, port it from the pinned source with its provenance entry (anti-knockoff rule).

### Read: what waits

`GET /api/review/pending?workflow_id=<id>` (`server/review/routes.py:330-353`). A file at P2 has `pause: "P2"`, `revision` (the plan revision), and `plan_ref` (`reviews_types.go:364-375`; `workflow_reviews.go:106-107`).

### Read: the plan (G1, not built)

- The plan is one record in SurrealDB table `package_chunk_plan`, ID `package_chunk_plan:<sha256>`, in the run's pinned platform store (`server/temporal/package_chunk_plan_activities.py:17-19, 52, 338-352`). **No Platform API route returns it.**
- **Prerequisite:** the parent session (owner of S1/S6) adds a read route for one plan by `plan_ref`. **Codex does not build it, call SurrealDB from the browser, or call a `/v1` route from the browser.**
- The stored document, contract `package-chunk-plan/v1` (`server/context_chunks/package_plan.py:72, 387-454`; envelope `package_chunk_plan_activities.py:493-523`):

```
{ contract, plan_ref, package_id, file_key, generation_id, source_type, chunker, recipe, segmenter,
  max_chunk_chars (16000), min_chunk_chars (4000), counts, basis{metadata_decision_id, rechunk_decision_id,
  previous_plan_ref}, corrections{applied[], refused[]}, this_round{applied, refused}, digest, created_at,
  turns:    [{ ordinal, conversation_id, role, raw_speaker, speaker, speaker_source, occurred_at,
               occurred_precision, time_source, … }],
  segments: [{ segment_id, conversation_id, first_ordinal, last_ordinal, turn_count, route_label }],
  chunk_starts: [[ordinal, offset]],
  chunks:   [{ chunk_id, index, segment_id, conversation_id, first_ordinal, start_offset, last_ordinal,
               end_offset, turn_ordinals[], chars, speakers[], roles[], occurred_from, occurred_to,
               turns_without_date }],
  overrides, p1 }
```

- Whether the reader returns turn text is the reader's call. The source turn opens in the existing Context reader at its ordinal (`page.tsx` `ExpandedModule` reader branch, `context_start` and `record` parameters; `retainedReaderHref` in `lib/intermediate-client.ts`).

### Write: Matt's P2 decision

`POST /api/review/runs/{workflow_id}/chunk-decision` (`server/review/routes.py:270-278`). Body (`server/review/models.py:178-229`):

```
{
  request_key: string,
  file_key: string,
  plan_revision: int >= 0,
  approve: bool,
  corrections: [{ kind, target, value, scope: "item" | "identifier" | "file", note? }],
  relevance: [{ target, value: "relevant" | "irrelevant" | "unmarked" }]
}
```

Targets and values the plan accepts (`server/context_chunks/package_plan.py:623-760, 811-826`):

| kind | scope | target | value |
|---|---|---|---|
| `chunk_boundary` | item | `chunk:<chunk_id>` | exactly one of: `{"split_before": "turn:<n>"}` (a turn inside the chunk, after its first turn: starts a new chunk there); `{"merge_next": true}` (joins the next chunk; refused on the last chunk of a segment, which is a segment correction); `{"end_after": "turn:<n>"}` (a turn of the chunk's segment at or after its start: the chunk ends after it). `turn:<n>` may also be the bare ordinal (`package_plan.py:664-700`) |
| `segment_boundary` | item | `segment:<segment_id>` | exactly one of: `{"split_before": "turn:<n>"}` (a turn inside the segment, after its first turn: splits the segment); `{"merge_next": true}` (joins the next segment, only inside one conversation); `{"end_after": "turn:<n>"}` (a turn of this segment or of the next one in the same conversation: the segment ends after it) (`package_plan.py:702-732`) |
| `speaker` | item | `turn:<ordinal>` | the person's full name, or `{"person": "…"}`. Refused on an assistant turn |
| `speaker` | identifier | the turn's `raw_speaker` | same. Refused for an assistant identifier |
| `occurred_at` | item | `turn:<ordinal>` or `chunk:<chunk_id>` | ISO 8601 with offset, or `{"value": …, "precision": …}`, or null |
| `occurred_at` | file | the file's `file_key` | same |
| `route_label` | item | `conversation:<id>` | `"keep"` or `"leave_behind"` (per conversation only **[owner 2026-11-11 11:09]**) |
| `created_work` | item | **undefined** | **undefined.** The plan stores the target and value as given, unchecked (`target_checked: False`, `package_plan.py:805-806`). Do not build the created-work control until prerequisite P-v defines both |
| relevance | — | `file_key`, `conversation:<id>`, `segment:<id>` or `chunk:<id>` | three values |

### Semantics the UI must respect

- **One Send control. What it sends depends on the edits [Claude]:**
  - with any `chunk_boundary`, `segment_boundary` or `created_work` correction: `approve: false`. The run re-chunks and P2 waits again with a higher plan revision and a new `plan_ref` (`workflow_reviews.go:599, 805-858`, outcome `rechunk`). Speaker, date and relevance edits ride along.
  - otherwise: `approve: true`, with the speaker, date and relevance edits. The file is released (outcome `released`, next stage `held_brain_stages_off` while the Brain stages are off).
- **The API refuses a boundary correction with `approve: true`** (422, `models.py:217-218`).
- **The workflow refuses a decision that neither approves nor corrects a boundary** (409, `workflow_reviews.go:644`). So a speaker-only or date-only correction must go with approve.
- **Mismatch to report, not to work around:** the API lets `created_work` ride with `approve: true` (`models.py:72` leaves it out of `BOUNDARY_KINDS`), but the workflow treats `created_work` as a re-chunk (`workflow_reviews.go:599`). Send `created_work` without approve.
- A speaker or date correction with scope `identifier` or `file` raises the file's P1 revision (`workflow_reviews.go:832-838`). Refetch after Send.
- An approved plan is not rewritten with the approved speaker and date edits; they live in the stored decision. Showing them after release needs G2.
- **Only `ai_chat` files get a plan.** Any other source type stops with `ChunkPlanSourceTypeUnsupported` (`package_chunk_plan_activities.py:27-29`). Show the error on the file.
- Stale tab, `request_key`, 403/409/404/503 handling: as in F1.

### The view (UI)

- **Compact:** per file at P2, the counts (segments, chunks), the largest chunk's size against 16,000, and the number of turns without a date.
- **Expanded:** one file at a time. A chunk list (RAGFlow panel) with, per chunk, its episode (segment), turn range (`first_ordinal`–`last_ordinal`), speakers, `occurred_from`–`occurred_to`, size, and an open-source-turn link. Boundary edits sit on the chunk they change. Speaker and date edits sit on the turn. One relevance control per chunk, conversation or file. One Send control.
- No explanatory text. Assistant turns show no speaker control.

## Prerequisites (stop and report if missing)

| # | Needed | State | Who |
|---|---|---|---|
| all of F1's P-a to P-f | deploys, settings, parity run, `CS_OWNER_SUBJECTS`, read-back, OpenAPI | see `F1-metadata-card.md` | parent session |
| P-g | S6 deployed: the Python worker serves `package_chunk_plan_activity`, with `PLATFORM_API_URL` and `PROPRIA_PLATFORM_SURREAL_URL`/`_USER`/`_PASSWORD` set | built, not deployed (TASKS S6) | parent session |
| P-h | **The chunk-plan reader (G1)** | not built | parent session (S1/S6 owner) |
| P-i | The parity run's file released from P1, so it reaches P2 | needs F1's step 5 | Codex via the test client, on the parity run |
| P-v | The `created_work` correction's target and value shape (keep or remove, start and end), checked by the plan | stored unchecked today | parent session (S6 owner) |

## Exit (hard, live, in the devbox Chrome on the `chatgpt` package)

On the parity run named by the parent session, package `pkg_b0acbecdf0d6dcf6ec5f3edd`, container `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`. Screenshot every step.

1. **Half A:** the stage list shows each file's real stage from the process route (attach the JSON), including `awaiting_chunks` for the file at P2 and `held_brain_stages_off` after release.
2. **Half B:** the Proposed tab lists the plan's chunks with turn range and episode, matching the reader's answer (attach it). Opening a chunk's source turn lands on that turn in the Context reader.
3. A chunk boundary correction (sent by the test client on the parity run, with the body the card built) returns `outcome: "rechunk"`. After a reload, the view shows the new plan revision with the boundary moved.
4. A speaker and a date correction on one chunk, sent with approve by the test client, returns `outcome: "released"`. The file moves to `held_brain_stages_off`. No Brain document is created (E1 §5 step 3).
5. Codex's browser Send gets 403 once `CS_OWNER_SUBJECTS` is set (G4); otherwise do not press Send.
6. Stale tab: as F1.
7. **Matt's own check:** he previews, corrects one boundary, releases, reloads, and sees his correction. Waiting on Matt.
8. Purge: list every test decision ID; the parent session purges per E1 §5 step 7.

Also lint, build, smoke and Storybook on the devbox, against the F0 baseline.

## Out of scope

- The chunk-plan reader and any other backend change.
- Messaging segmentation (S3a model not chosen).
- The Completed tab, retrieval testing, vectors (turbopuffer-gui / Weavit donors).
- P3 and the Brain.
