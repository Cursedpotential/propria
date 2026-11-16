# Review: Codex frontend wiring, F0 to F2B (2026-11-16)

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._ This review was requested by Matt at 16:40 EST: "ensure the work is done to a quality standard, looks good, maintains functionality and is usable."
>
> **Scope:** commits `92ced8933` (F0), `c295d041b` (F1, P1 metadata), `305347b78` (F2A, Activity stages), `3fd8edbe5` (F2B, P2 chunk review) and `e7f05c997` (handoff), all on `origin/main` at `a9d8e4c8b`. The uncommitted files in `_worktrees/codex-frontend-20261116` are byte-identical to `main`, so nothing newer from Codex exists.
>
> **Contracts checked:**
> - on `main`: `server/review/routes.py`, `plan_routes.py` and `models.py`; `engine/packageprocess/reviews_types.go` and `workflow_reviews.go`; `server/context_chunks/package_plan.py`;
> - uncommitted gates work in `_worktrees/gates-r2-20261116`: the commit pause, reject and `restart_stage`.

## Verdicts

| Increment | Verdict | One line |
|---|---|---|
| F0 `92ced8933` (docs, research) | **Ship** | It is an accurate baseline and research record. |
| F1 `c295d041b` P1 metadata | **Fix first** | Wiring, revision checks and stale handling are careful. The screen still makes Matt type JSON and the word `null`, shows raw IDs and enum values, ignores the compact-card rule and repeats code that already exists. |
| F2A `305347b78` Activity stages | **Fix first (small)** | Real stages replace inferred counts. It shows a raw 64-character workflow ID and Temporal wording, and without a pinned run it shows less than before. |
| F2B `3fd8edbe5` P2 chunk review | **Redo the screen; keep the model and client** | Matt reviews chunk boundaries from turn numbers and character offsets, with no text. Corrections are typed ISO strings and free-text names, and the screen shows four raw JSON dumps. `chunk-review-model.ts` and `review-client.ts` are sound. |
| `e7f05c997` handoff | **Correct the wording** | "Ready for the coordinator's deployment" must read "built, not checked with populated data". |

**What nobody has seen yet:** a populated P1 or P2 screen has never been rendered, by Codex or by me.
- The pending queue is empty: `GET /api/review/pending` answered `{"runs":[],"truncated":false}` at 2026-11-16 ~21:50 UTC.
- No E1 `package-process-…` run exists in any receipt, the docs or the devbox lanes.
- None of the verdicts above is visual acceptance of the review screens. Their populated layout is judged from source only.

## What Matt's standard is (sources)

- **UI rules** (`~/.claude/AGENTS.md`, "Finishing what the owner asks"):
  - one selector per kind of choice;
  - controls next to what they control;
  - nothing that looks functional and isn't;
  - no explanatory text;
  - professional, standard labels, never AI labels (owner 2026-11-11 23:03, "No AI-slop labels ('YOUR FLAGS')", self-audit ledger);
  - type and spacing right (owner 2026-11-12 03:12, 04:03, 16:02).
- **Card rules** (`PHASES.frontend.md` header):
  - real data only **[2026-10-30]**;
  - compact cards read-only with the common items, editing in the expanded view **[2026-10-26]**;
  - tick to approve narrows and never widens **[2026-11-13]**;
  - a relevance checkbox on every post-intake review surface **[2026-11-15 14:32]**.
- **F1 exit:** "Compact card: shows only fields that are missing, conflicting or unapproved."
- **F2 exit:** Matt "previews the split and chunk boundaries, corrects one, and releases the gate".
- **Click-through test, 2026-10-15** (Engram `conv_ElNcauhjSpUJfR9OZgyja`): 28 issues, including "raw internal error dumps, internal jargon in UI, long version codes on filenames".
- **Bulk work:** HIST-03 (owner, Sep 21): "Avoid item-by-item UX" (`historical-complaint-ledger-2026-08-31--2026-10-15.md`).
- **Design:** "Really not a fan of the design … Expanded cards lose the compact card's visual appearance" (owner 2026-11-14 03:12, Engram `conv_zEjtwPgVpZ4byL9BDld9h`).
- **Code quality** (`~/.claude/AGENTS.md`, "Code quality"): no duplicated logic; read the diff as a reviewer. One feature per capability (owner 2026-11-16 10:44, "we don't need to have overlapping functionality").
- **AI chats are hard for Matt to re-read:** "I don't want to go over it again" (`ANALYSIS-DISCUSSION.md` Q1). The review screens should cost him as little reading and typing as possible. The AI proposes and he ticks (Q3).
- **Shipped means checked:** "Built" is never reported as "done" (self-audit ledger 2026-11-13, "Why it keeps happening" 1).

## Findings, by severity

### High

**H1. P2 shows chunk geometry, not the conversation.**
- `chunk-decision.tsx:224-229` renders each chunk as "Segment … · N characters", "Turns 11, 4, 25", "Start: turn 3 at 0 · End: turn 7 before 1234". Turn rows (`:265-276`) show the speaker, date and a link out.
- To judge a boundary, Matt must open each source turn in the Context Reader and come back.
- This fails the F2 exit (Matt "previews the split and chunk boundaries") and the P2 list ("chunks, with the speaker and dates on each").
- Fix: show the turn text in place. The text exists: `retainedReaderHref` already opens the same turns from the retained generation. Read the turn text for the selected chunk through that reader's existing route. If no read-by-turn-range route exists, ask Claude for one; do not reconstruct text in the browser.

**H2. Raw JSON and internal IDs on the review screens.**
- Raw JSON in `<pre>` blocks:
  - `chunk-decision.tsx:91`: the stored decision;
  - `:279`: the plan's correction history;
  - `:280`: "Draft choices";
  - `:290`: previous drafts;
  - `metadata-decision.tsx:316`: previous drafts.
- Raw IDs:
  - `metadata-decision.tsx:151`: a decision ID chip;
  - `:308`: "Decision applied · dec_…";
  - `chunk-decision.tsx:90`, `:284`: decision IDs;
  - `:242`: "run <last 12 hex>" on every option;
  - `package-activity.tsx:140`: the full workflow ID, rendered in shot 03 as `package-process-6150a1df…f07c0`.
- Raw wire values:
  - `ReviewStatusChip label={file.member?.stage ?? …}` shows `awaiting_metadata` (`metadata-decision.tsx:283`) and `P2` (`chunk-decision.tsx:245`);
  - the `delivery_state` chips show `send_failed` and `stored`;
  - source-type options show `ai_chat`, `first`, `unresolved` (`metadata-decision.tsx:120-126`);
  - Activity shows "Run: completed · Temporal: COMPLETED" (`package-activity.tsx:132`).
- **Rule:** the 2026-10-15 click-through ("raw internal error dumps, internal jargon in UI, long version codes"); professional labels (2026-11-11).
- **Fix:**
  - Render stored decisions as sentences ("Approved: File created, Source type · Corrected: Device time zone → America/Detroit · Relevant").
  - Map stages, states and enums to labels.
  - Move IDs into `ReviewDetailsDrawer` (`platform-ui/review-controls.tsx:85`), which exists for this purpose.
  - Delete the draft dumps.

**H3. Corrections are typed as JSON, ISO strings and the word `null`.**
- P1 (`metadata-decision.tsx:71-85, 127`):
  - a correction is free text parsed as JSON when the proposed value is not a string;
  - `null` must be typed literally;
  - quoted strings are JSON-decoded.
- P2 (`chunk-decision.tsx:260-261, 275`; `chunk-review-model.ts:61-69`): dates must be typed as `2025-03-04T18:22:00-05:00` or `null`, with the placeholder "ISO time with offset, or null".
- Speakers and persons are free text (`chunk-decision.tsx:274` "Full name"; P1 `identifier_person`). There is no picker from the case's people, although several people share first names (three Matts, two Jakes; `~/.claude/AGENTS.md`, "No redaction"). A typo creates a new person.
- **Fix:**
  - a date-time control with a time-zone selector;
  - a "Missing" choice instead of typing `null`;
  - a person picker over the case registry, with "add new person" as an explicit second step;
  - a time-zone select for `device_timezone`.
- `components/metadata/metadata-format.ts` already has `formatValue` and `parseCorrectedValue`; use them instead of the new `valueText` and `correctedValue` (see M4).

**H4. Gates are coming and the screens have no commit, reject or restart (next increment; blocks deployment of gates).**
- The gates work (uncommitted, `_worktrees/gates-r2-20261116`) adds:
  - pause `commit` and stages `awaiting_commit`, `publishing` and `rejected`;
  - `reject`/`reason` on P1 and P2;
  - `POST …/commit-decision` and `…/restart`.
- On the frontend:
  - `ReviewPause` and `DecisionView.pause` (`review-client.ts:8, 34`) do not include `commit`;
  - neither card lists commit-pause files;
  - `package-process-panel.tsx` `memberIsTerminal` does not include `rejected`, and `memberIsWaiting` does not catch it, so a rejected file shows "In progress" with the working animation;
  - there is no Reject or Restart control.
- After gates deploys, every file waits at `awaiting_commit` with no button anywhere, and "final commit to stores stops at me" (owner 2026-11-16 11:13) cannot be done in the UI.
- Not a Codex defect: the contract was not on `main`. It must ship together with gates.

### Medium

**M1. P1 compact card lists every proposed field.**
- `metadata-decision.tsx:276` joins all field names. F1 says the compact card "shows only fields that are missing, conflicting or unapproved".
- With today's proposals (14 of 17 fields `null`) the line becomes a 17-name run-on.
- Fix: show counts ("3 proposed · 14 missing") and the missing names only.

**M2. No bulk approval.**
- Each file needs one tick per field (`:295`). There is no "approve all proposed" for a file and no multi-file action.
- A 17-field form per file, across a Takeout or SMS package, is the item-by-item UX HIST-03 rejects.
- Fix: one "Approve all proposed" tick per file that narrows (untick a field to leave it out), and one action over the selected files of a package.

**M3. Send does not say what it does.**
- Every P1 decision releases the file to chunking (`workflow_reviews.go:794`, outcome `released`), including a decision that ticks 1 of 17 fields or sets relevance only. The button says "Send" (`metadata-decision.tsx:310`).
- Fix: label it "Release to chunking" (P1) and "Approve plan" / "Re-chunk with changes" (P2), matching the outcome.

**M4. Duplicated logic and a donor layout not reused.**
- `deliver` (`metadata-decision.tsx:208-251` and `chunk-decision.tsx:155-193`) and `pin` (`:195-202` / `:143-149`) are near-copies.
- The readback components are near-copies too (`MetadataReadback` and `ChunkReadback`).
- The F1 handoff said to "Reuse the layout … of `components/metadata/metadata-field-table.tsx`". Codex's UI map (`RESEARCH-F1-UI-MAP.md:26`) only rules out its writer, then hand-builds a new `<table>` (`:287-305`) and new value formatting.
- Fix:
  - one `useReviewDelivery(pause)` hook;
  - one readback renderer;
  - reuse `MetadataFieldTable`'s row layout and `metadata-format`.

**M5. Relevance uses a target selector and one shared checkbox.**
- `chunk-decision.tsx:263-264`: a "Relevance target" dropdown (File / Selected chunk / Selected segment / Selected conversation) drives a single checkbox.
- This breaks "controls next to what they control" and "one selector per kind of choice".
- Fix: put a checkbox on each chunk row and each conversation header, plus one for the file in the header.

**M6. The three-state relevance checkbox hides its states.**
- `review-relevance.tsx:338-339` cycles unmarked → relevant → irrelevant → unmarked on one checkbox; "indeterminate" means unmarked.
- To clear a mark, Matt clicks through "Not relevant". He gets no direct way to pick "not relevant".
- Fix: a three-position segmented control (Relevant / Not relevant / Unmarked), or a checkbox plus an explicit "Not relevant" option. Confirm the shape with Matt, since he asked for "a relevance checkbox".

**M7. Spacing: the new content sits on the card edge.**
- In shots 01, 02, 03 and 05, the new `<section>`s have no inner padding.
- "No files waiting for metadata review." starts at the card border (x≈187 expanded, x≈753 compact). The existing rows below start at x≈207 and x≈773.
- In Activity, "61 work revisionsOpen in reader" runs together (`package-process-panel.tsx` result cell).
- Rule: "type and spacing right" (2026-11-12).
- Fix: use the card body's existing padding class, as the retained-context rows do.

**M8. Activity without a pinned run shows less than before.**
- `305347b78` removed the inferred `WorkflowSteps` list ("Packages adopted / Parsed & extracted / Created works…").
- Without a `wf_<package>` pin or a pending run, the card now says "No identified process run." for a package whose completed run exists. Shot set 1 (unpinned) shows this; shot set 2 (pinned) shows the completed run with 225 records.
- Removing the inferred counts was right ("real data only"). The finding is that no route lists a package's runs; Codex recorded this as a backend limit.
- Ask Claude for `GET …/packages/{id}/process` (list); until then, link the package's last known run.

**M9. The polling cost is unbounded.**
- `use-package-reviews.ts:212-216` polls `/api/review/pending?limit=200` every 15 s while any of three cards is mounted. Without `workflow_id`, the server lists running runs and sends one Temporal query per run (`routes.py:350`).
- Acceptable today, with 0 runs; at scale that is up to 200 queries every 15 s.
- Fix: scope the read to the container's packages once a list route exists, or poll only while a card is expanded.

### Low

- **L1.** The P2 plan "identity check" (`review-client.ts:162`) compares `plan.workflow_id` to the request, but `plan_routes.py:117` echoes the path's `workflow_id`. The check proves nothing, and the backend does not bind a plan to its run. Note it for Claude (backend); drop the client comparison.
- **L2.** `chunk_decision_<package>` is written to the URL (`chunk-decision.tsx:147`) but never read; only `sessionStorage` recovers a P2 receipt. P1 reads its URL receipt (`metadata-decision.tsx:183-184`). Read it in P2 too, or stop writing it.
- **L3.** Drafts and `prior[]` are never cleared after an applied decision (`use-package-review-drafts.ts`), so session storage grows for the tab's life.
- **L4.** After a decision applies, the P1 proposal table is hidden (`metadata-decision.tsx:287` `!applied`). Only the readback's field names remain, without the values Matt approved beside them.
- **L5.** P2 refuses a decision with label or relevance corrections but no approval or boundary change (`chunk-review-model.ts:104`), although the backend accepts relevance-only (`models.py:216`). This is acceptable if intended; say so on the control.
- **L6.** Lines of 300+ characters in `chunk-decision.tsx:262-276` and `metadata-decision.tsx:280, 297, 313` are hard to review, against "read the diff as a reviewer".

## What is good

- **Identity is carried exactly.**
  - Drafts are keyed by package and file (`packageDraftKey`), separate from the delivery run.
  - The revision and `plan_ref` are pinned in the draft and re-checked against a fresh `pending` read before Send (`metadata-decision.tsx:217-225`, `chunk-decision.tsx:166-172`).
  - Member generation, occurrence and version are checked on the plan read (`review-client.ts:163`).
- **Delivery states are handled.**
  - `stored` and `send_failed` retry the stored decision without rebuilding it.
  - A 409 key conflict keeps the conflicting decision.
  - A refusal after a retry is not treated as "never stored".
  - The idempotency key is frozen before the POST, and draft persistence must succeed first (`:228`).
- **Stale tab:** a changed revision locks editing and offers "Review current proposal" while keeping the old draft. This meets F1's "visible conflict, not an overwrite" in source; it is not checked with real data.
- **Real data only:** no placeholders, fake counts or `NOT_WIRED` text in the new components; empty states say what is true. "Approve" ticks start empty, so tick to approve narrows.
- **Boundary options** come only from real plan turns, and the parent-chain order is kept (`chunk-review-model.ts:26-55`). It is covered by a pure model test (`smoke/chunk-review.contract.test.mjs`). Turn ordinals are unique per file (`package_plan.py:206`), so `turn:N` targets are safe.
- **Documentation:** every function has a docstring and a byline, and the hand-written types are a loud, tracked stub (`review-client.ts:2`, URGENT-TODO row G3).
- **Accessibility basics:** labelled selects and inputs, `role=status` and `role=alert`, and checkbox labels.

## Checks I ran (VPS devbox, lane `/home/kasm-user/work/fe-review-20261116`, source `origin/main` `a9d8e4c8b`)

| Check | Result |
|---|---|
| `npm run build` | exit 0 |
| `npm run lint` | exit 1: 2 errors, 47 warnings. The two errors are in `components/studio/consolidation.tsx` (48:21 set-state-in-effect, 88:245 eqeqeq), not a Codex file. No finding in any `components/review/*` file Codex wrote. |
| `npm run smoke` | 311 tests: 302 pass, 1 fail, 8 skipped. The failure is `not ok 152 - workspace controls use the approved semantic tokens…`, the token test Codex's receipts already record as failing. |
| Headless Chrome against the built app, live read routes (all writes blocked by the proxy; harness from Codex's `preview-f2b.mjs`) | **Set 1, unpinned** (`shots/`): every review card shows its empty state; Activity shows "No identified process run."; no runtime errors; no horizontal overflow at 1600 px. **Set 2, real completed run pinned** (`shots-pinned/`): Activity lists the chatgpt member (`verified`, 225 records, 4 context windows, 61 work revisions) under the raw workflow ID; review cards are empty. |

Screenshots (devbox): `/home/kasm-user/work/fe-review-20261116/shots-pinned/01-overview.png`, `02-metadata-expanded.png`, `03-activity-expanded.png`, `04-knowledge-expanded.png`, `05-knowledge-proposed.png`, plus the same names under `shots/`. The JSON receipts are `review-shots.json` in each folder.

## Concrete fixes for Codex, in order

1. **P2: show the turn text** of the selected chunk in place (H1). Ask Claude for a read-by-turn route if the reader's route cannot serve it.
2. **Remove every `<pre>` JSON dump and raw ID** from P1, P2 and Activity. Render decisions as sentences, map enums and stages to labels, and put IDs in `ReviewDetailsDrawer` (H2).
3. **Replace typed corrections with controls:** date-time plus time zone, a "Missing" choice, a person picker over the case registry, and a time-zone select (H3).
4. **Build the gates surface** with Claude's gates deployment: commit, reject and restart controls; the `commit` pause; `rejected` as a held state (H4).
5. **P1 compact:** counts and missing fields only. **P1 expanded:** "Approve all proposed" per file plus multi-file approval. Buttons named for their outcome (M1-M3).
6. **Factor out** one delivery hook and one readback renderer; reuse `MetadataFieldTable` and `metadata-format` (M4).
7. **Relevance beside each item**, with no target selector; settle the three-state control with Matt (M5, M6).
8. **Card padding** on the new sections, and a space before "Open in reader" (M7).
9. **Restate the handoff and receipts** as "built, not checked with populated data". The F1 and F2 exits stay open until the first real E1 run reaches P1 and P2 and Matt uses the screens.

## What I could not check

- **Populated P1 and P2 screens:** no E1 run exists, so I saw no editing, Send, retry, stale-tab, readback or reload behaviour with data.
- **Rendering against the deployed revision:** I rendered `main`'s built snapshot through a read-only proxy to the live API, not the deployed Workbench.
- **Brain, P3, F3 and F4:** out of scope.
- **Storybook:** not built.
- **Engram:** nothing was published by this review.

## Choices I made that Matt did not state

- The verdict words ("ship", "fix first", "redo the screen").
- Severity ranks.
- Treating H4 (gates) as a blocker for the gates deployment rather than as a Codex defect.
- The proposed labels ("Release to chunking").
- The segmented-control option for relevance (M6), which needs Matt's call.
