# F1. Metadata card: P1 per-file review

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._ Read `README.md` in this folder first: paths, devbox, rules, gaps G1–G10, report format.

## Rules that bind this card (full text: `README.md`)

- **Where:** everything runs on the VPS devbox, never on Matt's workstation. No browser on the workstation.
- **UI:** real data only. Compact cards read-only; editing in the expanded view. One control per kind of choice, next to what it controls. Nothing that looks functional and isn't. No explanatory text. Tick to approve narrows, never widens. A relevance checkbox (`relevant`, `irrelevant`, `unmarked`) on every review surface.
- **HARD RULES:** detectors only detect and packages stay whole: never split a file, never rip apart a dependent file structure, a detector only recommends a candidate. AI chats are context, never evidence. No redaction: full names. Only Matt decides; an agent lists what waits and stops.
- **Git:** own worktree from `origin/main`. Explicit-path staging only; never `git add -A`, `-am`, `stash`, `reset` or `clean`. Uncommitted work you find in your area: follow root `AGENTS.md` "Never ignore uncommitted work". Pull `--no-rebase`, commit to `main`, push. Nothing deploys from another branch.
- **Docs in code:** a docstring on every component, hook and client function (first line one sentence; then inputs, outputs, effects, when to pick it). A byline `Codex · <model> · <date>` on every file you touch.
- **Report:** one row per exit item: `checked live`, `built, not checked`, `blocked: <prerequisite>` or `failed: <output>`, with proof. "Built, not checked" is never written as done.

## Goal, in Matt's words

- "the point in the check boxes is to be able to modify and approve" **[owner 2026-11-13 02:17]**.
- "I want to see it before it's committed, that's all… What I should be able to adjust. Make it work." **[owner 2026-11-15 16:50]**.
- P1 shows each proposed value and where it came from; Matt approves, corrects or changes it **[owner 2026-11-15 14:21, as recorded in `../E1-ENGINE-DESIGN.md` §2b]**.
- "We will wire shit later as long as I can … do it programmatically." **[owner 2026-11-15 17:04]**: the API came first; this card is the "later".

**What Matt does on this card [Claude, from E1 §2c]:** for one file waiting at P1, he sees every proposed field with its value and its source. He ticks the fields he accepts, corrects the ones that are wrong, sets the file's relevance, and sends. The file then goes on to chunking.

## Where it lives in the code

- **Card:** Metadata (`app/unit-workspace/page.tsx:60`, section id `metadata`).
- **With the `chatgpt` container bound** (`?container=ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`), both views of this card go to `RetainedContainerContext`:
  - compact: `workspace-summary.tsx:412` → `retained-context.tsx:34-37` (the `metadata` branch, today a phase/count list);
  - expanded: `page.tsx` `ExpandedModule`, the `RETAINED_CONTEXT_SECTIONS` branch → the same component with `expanded`.
- **[Claude]** Put the P1 review in a new component under `components/review/` (for example `metadata-decision.tsx`) and mount it from the `metadata` branch of `retained-context.tsx`, compact and expanded. Keep the existing retained-context fields below it.
- **Reuse the layout, not the backend, of** `components/metadata/metadata-field-table.tsx` (value as recorded, correction beside it). Its client (`lib/review-overlays-client.ts`) writes the old overlay routes; do not call those for P1.
- **Do not reuse** `components/review/ai-candidate-review.tsx` or `lib/ai-candidates-client.ts`: they serve the old AI candidate path, which E1 removes (`../E1-ENGINE-DESIGN.md` §1d, "AI candidate staging … remove (old ingest)").

## Backend contract (exact, from the code)

### Read: what waits

`GET /api/review/pending?workflow_id=<id>&limit=<1..200>` (`server/review/routes.py:330-353`).
- Any signed-in caller may read. 403 without a signed-in identity.
- Without `workflow_id` it reads up to `limit` running package runs (default 50) and sets `truncated` when there were more. Show `truncated` on the card; never drop rows silently.
- Answer: `{runs: [{workflow_id, run_id, pending, error}], truncated}`.
- `pending` is the workflow's `pending_reviews` query (`modules/engine/packageprocess/reviews_types.go:364-382`):

```
PendingReviews { workflow_id, package_id, reviews: [PendingReview] }
PendingReview  { file_key, batch_key?, path, pause: "P1"|"P2"|"P3", revision, waiting_since, reminders_sent,
                 proposal?: MetadataProposal, plan_ref? }
MetadataProposal { file_key, revision, fields: [ProposedField] }
ProposedField    { field, value (JSON, may be null), source (text), targets?: [raw identifier] }
```

- Match a run to the selected container by `package_id` against the container's packages (`useStudioContainerView`, `app/unit-workspace/container-data.ts`).
- **Today's proposal content** (`modules/engine/packageprocess/activities_reviews.go:109-144`): `file_created_at` (B2 object time), `discovered_at` (proposed from it, except for AI chats), `source_type` (from the registry). For AI chats (task datesfix, owner 2026-11-16 22:15): `file_created_at` is provenance only, `discovered_at` is `{from, to}` from the chats' own first and last message times, and a 13th field `content_dates` (an object: file-level range and counts plus per-conversation `created_at`, `updated_at`, `first_message_at`, `last_message_at`, bounded at 500 conversations with `conversations_truncated`) is proposed; `pending_reviews` proposals and `progress` members also carry `content_range`. `content_dates` is not yet in the web `METADATA_FIELDS`, so the card shows it but cannot approve it until that list gains it. Every other field arrives with `value: null` and source "not proposed yet: the B4 labels Activity (D9) fills it; Matt can set it now". Document fields appear only for documents. `identifier_person` appears only once B4 finds raw identifiers.

### Read: per-file stage

`GET /api/intake/packages/{package_id}/process/{workflow_id}` (browser alias, `server/intake/mount.py:102-107` at HEAD; handler `Intake/backend/src/casebible_index/investigation/package_process.py:515`). Each `members[]` row carries the E1 fields `file_key`, `stage`, `pause`, `revision`, `waiting_since`, `source_type`, `plan_ref`, `relevance`, `decisions[]` and `stage_error` (`modules/engine/packageprocess/types.go:164-198`). Use it to show a decided file's state after reload.

### Write: Matt's P1 decision

`POST /api/review/runs/{workflow_id}/metadata-decision` (`server/review/routes.py:256-268`). Body (`server/review/models.py:115-175`, all models `extra="forbid"`):

```
{
  request_key: string (1..256),          // idempotency key: same key + same body = same decision
  file_key: string,                      // from pending_reviews
  revision: int >= 0,                    // the proposal revision shown
  approved_fields: [P1Field],            // ticked as proposed
  corrections: [{ field: P1Field, value: any, target?: raw id (identifier_person only),
                  raw_id?: (source_party "unresolved" only, then required), note?: string <= 4000 }],
  relevance: "relevant" | "irrelevant" | "unmarked"
}
P1Field = file_created_at | device_timezone | tz_source | discovered_at | source_type | source_party |
          device_holder | device_id | platform | export_tool | acquired_at | acquisition_method |
          identifier_person | document_author | document_date | document_court | document_type
source_type  ∈ messaging | ai_chat | document | media | other
source_party ∈ first | second | third | unresolved
```

Refusals the card must show plainly, next to the Send control:
- **422:** a field both ticked and corrected; an empty decision; a bad `source_type`/`source_party`; `target` or `raw_id` where they don't belong (`models.py:128-165`).
- **403:** anyone but Matt (`routes.py:82-100`).
- **409 `rejected`:** the workflow's validator refused it: stale revision ("ReviewStale"), a field not in the proposal, a target not among the proposed raw identifiers (`modules/engine/packageprocess/workflow_reviews.go:512-561`).
- **409 request_key conflict:** the same `request_key` already names a different decision (`routes.py:242-249`).
- **404 / 503 `send_failed`:** the decision is stored, the send failed. The answer carries `retry: {method: "POST", path: "/api/review/decisions/{id}/send"}` (`routes.py:133-134, 291-310`). Offer that retry as the one control.

Success: 200 with `{decision_id, workflow_id, pause, update_name, target_key, revision, decided_by, is_test, delivery_state: "applied", attempts, run_id, outcome, error, created}` (`routes.py:109-135`). `outcome` is the workflow's `DecisionResult` (`reviews_types.go:227-240`): `outcome: "released"`, `next_stage: "chunking"`.

### Semantics the UI must respect

- **One Send per file.** Any accepted P1 decision releases the file to chunking at once (`workflow_reviews.go:766-803`). Ticks and corrections stay in the browser until Send. There is no partial save.
- **A field is ticked or corrected, never both** (422).
- **Stale tab:** refetch `pending` on window focus and right before Send. If the file's revision changed or the file left P1, show the conflict on the card and disable Send for that file. The server's 409 is the backstop.
- **`request_key`:** create one per Send attempt and reuse it for every retry of that attempt (the pattern in `components/intake/package-process-panel.tsx:59-76`).
- **Values:** send dates as ISO 8601 strings and names as the person's full name **[Claude]**. Format, parser and route are never on this card: the registry picks them and the API refuses them.

## The card (UI)

- **Compact (read-only):** for the bound container, the files waiting at P1, each with its path and how long it has waited, and per file the fields that are missing (`value: null`) or not yet approved. No other fields. The proposal carries no conflict marker today, so "conflicting" fields cannot be shown until B4 adds one; do not invent one.
- **Expanded (editing):** one file at a time. One row per proposed field: label, proposed value, its source, a tick, a correction input beside the value. One relevance control for the file. One Send control for the file.
- One selector for the file being reviewed. No explanatory text. No control that does nothing.
- After Send: the file shows its new stage from the process route, and the decision ID.

## Donor decision

- `docs/DONORS.md` has **no donor row** for per-file metadata review. Build it from the Workbench's own components (`components/metadata/*` layout, Glide or the existing table, `--pw-*` tokens) under the Chrome row (shadcn, ReUI, Origin/COSS). Do not imitate a donor under its name (anti-knockoff rule).

## Prerequisites (stop and report if missing; never invent a route)

| # | Needed | State | Who |
|---|---|---|---|
| P-a | S1 worker deployed (proffer-worker with `PLATFORM_STORE`, `PLATFORM_API_URL`), replay gate run | built, not deployed (TASKS S1) | parent session |
| P-b | S2 platform-api redeployed; DBA applied `sql/bootstrap/package_review_decision_20261116.sql`; `KEYCLOAK_JWT_ALLOWED_CLIENTS`, `REVIEW_TEST_CLIENT_ID`, `REVIEW_TEST_WORKFLOW_IDS` set | built, not deployed (TASKS S2) | parent session; DBA |
| P-c | A running E1-path parity run on `chatgpt` with a file at P1, and its workflow ID (G10) | none exists | parent session |
| P-d | `CS_OWNER_SUBJECTS` set to Matt's two subjects, so a tailnet browser is not Matt (G4) | not set | parent session / Matt |
| P-e | A browser read of an applied decision's values (G2) | not built | parent session (S2 owner) |
| P-f | Request body types in OpenAPI (G3) | not in the schema | parent session (S2 owner) |

- **[Claude] Until P-f lands:** keep the request and response types in one file, `lib/review-client.ts`, with a header citing `server/review/models.py:115-175` and `reviews_types.go:141-154, 227-240, 262-277, 364-382`, marked `// STUB: hand-written until the review bodies are in OpenAPI (G3)`, and add that stub to `modules/Probata/probata/docs/URGENT-TODO.md`. Replace with generated types when P-f lands.
- Codex can build and run lint/build/smoke before P-a to P-d. That state is "built, not checked".

## Exit (hard, live, in the devbox Chrome on the `chatgpt` package)

Run against `https://workbench.tilapia-skilift.ts.net/workspace?container=ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`, on the parity run named by the parent session, package `pkg_b0acbecdf0d6dcf6ec5f3edd`. Screenshot every step.

1. The compact Metadata card lists the file waiting at P1, with only its missing and unapproved fields.
2. The expanded card shows every field of that file's proposal with its value and its source, exactly as `GET /api/review/pending?workflow_id=<parity run>` returns them (attach the JSON).
3. Ticking and correcting work in the browser, and the Send body the card builds is valid against `models.py` (capture it from the network log).
4. **Codex never sends a decision as Matt.** With P-d in place, pressing Send in Codex's browser returns 403 and the card shows it beside Send. If P-d is not in place, do not press Send; report "blocked: G4".
5. **The success path** is sent by the test client (`propria-review-test`, client-credentials token from the parent session; never print the secret) on the parity run only, with the same body the card built: 200, `delivery_state: "applied"`. After a reload, the card no longer shows the file at P1, and shows its new stage and the decision ID. With P-e in place, it also shows the approved and corrected values.
6. **Stale tab:** open the file in two tabs; apply a decision in one (step 5); the other tab shows a visible conflict on focus and does not send. Also send a decision with an old revision through the API and show the 409 answer.
7. **Matt's own check (owner acceptance, not Codex's):** Matt opens one file, ticks some fields, corrects one, sends, reloads, and sees his values. Codex prepares this and reports it as waiting on Matt.
8. **Purge:** the parent session purges the parity generation and the test decisions (`is_test`) per `../E1-ENGINE-DESIGN.md` §5 step 7. Codex lists every test decision ID it created.

Also: `npm run lint`, `npm run build`, `npm run smoke`, `npm run build-storybook` pass on the devbox, or each failure is shown to exist in the F0 baseline.

## Out of scope

- P2 and P3 (F2, F3).
- Any backend route, model, workflow or SQL change. Report gaps instead.
- Rendering format, parser or route as editable.
- The Messages card's message data editor (another lane).
- Deploying. Deployment and live verification after deploy are the parent session's.

## Gotchas

- `MetadataDecision` refuses an empty decision: Send needs at least one tick, one correction or a relevance other than `unmarked`.
- `identifier_person` needs `target` from that field's `targets`; nothing else takes `target`.
- `source_party: "unresolved"` needs `raw_id`; nothing else takes it.
- A run can be legacy (no `pause` on its members). Show nothing for it on this card.
