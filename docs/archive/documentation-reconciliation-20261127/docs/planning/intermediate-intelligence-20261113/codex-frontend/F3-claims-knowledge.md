# F3. Claims & Knowledge: P3 review of held Brain candidates

> _Byline: Claude Code · Opus 5.5 · 2026-11-16._ Read `README.md` in this folder first: paths, devbox, rules, gaps G1–G10, report format.
>
> **Do not start the wiring until the prerequisites below are met.** The design is written now so it is settled. Codex may build the screen against the documented shapes and stop at "built, not checked".

## Rules that bind this card (full text: `README.md`)

- **Where:** everything runs on the VPS devbox, never on Matt's workstation. No browser on the workstation.
- **UI:** real data only. Compact cards read-only; editing in the expanded view. One control per kind of choice, next to what it controls. Nothing that looks functional and isn't. No explanatory text. Tick to approve narrows, never widens. A relevance checkbox (`relevant`, `irrelevant`, `unmarked`) on every review surface.
- **HARD RULES:** detectors only detect and packages stay whole: never split a file, never rip apart a dependent file structure, a detector only recommends a candidate. AI chats are context, never evidence. No redaction: full names. Only Matt decides; an agent lists what waits and stops.
- **Git:** own worktree from `origin/main`. Explicit-path staging only; never `git add -A`, `-am`, `stash`, `reset` or `clean`. Uncommitted work you find in your area: follow root `AGENTS.md` "Never ignore uncommitted work". Pull `--no-rebase`, commit to `main`, push. Nothing deploys from another branch.
- **Docs in code:** a docstring on every component, hook and client function (first line one sentence; then inputs, outputs, effects, when to pick it). A byline `Codex · <model> · <date>` on every file you touch.
- **Report:** one row per exit item: `checked live`, `built, not checked`, `blocked: <prerequisite>` or `failed: <output>`, with proof. "Built, not checked" is never written as done.

## Goal, in Matt's words

- "Make sure that it's associated the right person. That the dates are correct. Entities are correct. And then… before it being committed… it just needs to pause at some point before committing everything so I can validate it." **[owner 2026-11-15 16:46]**
- "the point in the check boxes is to be able to modify and approve" **[owner 2026-11-13 02:17]**.
- The Brain's output fills Claims & Knowledge **[owner 2026-11-11 13:40–13:46, `docs/DONORS.md` "Knowledge / claims"]**.

**What Matt does here [Claude, from `../WORK-PRODUCTS.md` P3 list]:** for one batch of held candidates, he ticks what is right, rejects what is wrong, corrects fields, sets flags and relevance, and works the Conflicts queue. Only ticked items commit. Unticked items stay held.

## Where it lives in the code

- **Card:** Claims & Knowledge (`app/unit-workspace/page.tsx:68`, section `claims`).
- With the `chatgpt` container bound, compact and expanded go to `retained-context.tsx:52-58` (the `claims` branch: counts of the older intermediate publications, plus an explanatory sentence). Without a container: `workspace-summary.tsx:427` (`ClaimsSummary`).
- **[Claude]** A new component under `components/review/` (for example `candidate-decision.tsx`), mounted from that branch. The older publication counts stay below it until Matt says otherwise.
- **Do not reuse** `components/review/ai-candidate-review.tsx` or `lib/ai-candidates-client.ts`: they serve the old AI candidate path that E1 removes (`../E1-ENGINE-DESIGN.md` §1d).

## Donor decision

- `docs/DONORS.md` "Knowledge / claims": **INITE Brain, WHOLE behind the Claims card.** The Brain is the engine; the card is the Workbench's own review screen over it. No imitation of another product's UI.
- **The browser never talks to the Brain.** The Brain is behind an API key (`brain:read`; quotes need `brain:read_pii`; commit needs `brain:admin`), and that key never goes to a browser.

## Backend contract (what exists, and what does not)

### What waits (exists)

`GET /api/review/pending` (`server/review/routes.py:330-353`). A batch at P3 has `pause: "P3"`, `batch_key`, `revision` (`modules/engine/packageprocess/reviews_types.go:364-375`; `workflow_reviews.go:108-109`).

### The candidates (Brain routes exist; no Platform API route reaches them: G5)

Brain routes, S3 (`modules/forks/inite-brain/src/documents/review.controller.ts`):
- `GET /v1/review/held?container_id=&package_id=&generation_id=&conversation_id=&source_party=&start=&limit=` (`:184-212`): documents with candidates waiting, oldest hold first. Filter keys: `document-object-meta.ts:127-133`.
- `GET /v1/documents/:id/held?start=&limit=` (`:140-182`; limit 1..200): one document's held candidates. Answer (`candidate-review.service.ts:47-56`): `{documentId, objectMeta?, reviewHold?, total, start, next, candidates: [CandidateRow & {span, quote?}]}`. Each span carries offsets in UTF-16 and code points; `quote` only with `brain:read_pii`.
- Both answer **503 `feature_disabled` while `DOCUMENT_INGEST_ENABLED=0`** (`documents-gate.ts:14-20`), which is the state Matt ordered until B3 is live **[owner E4, 2026-11-16]**.

**Prerequisite:** the parent session adds Platform API read routes that call these two Brain routes server-side with the Brain key and return the answer to the signed-in browser. Codex does not build them and does not put a Brain key or URL in the browser.

### Matt's decision (exists)

`POST /api/review/runs/{workflow_id}/candidate-decision` (`server/review/routes.py:280-289`). Body (`server/review/models.py:232-295`):

```
{
  request_key: string,
  batch_key: string,
  revision: int >= 0,
  ticked: [candidate id],
  rejected: [candidate id],                      // never also ticked
  corrections: [{ candidate, field: P3Field, value }],
  flags: { <candidate id>: { known_original?: bool, evidence_candidate?: bool, hindsight?: bool, note? } },
  relevance: { <candidate id>: "relevant" | "irrelevant" | "unmarked" },
  conflicts: [{ conflict, action: "keep_unresolved" | "split" | "resolve", value?, note? }]
}
P3Field = kind | said_by | span | stance | hedge | knowledge_basis | certainty | occurred_at | told_at |
          refers_to_time | entity | event_link | ep_parties | scope | order_term | corroborates
kind ∈ claim | recollection | event | primary_source | ai_context | needs_testimony
```

- The workflow refuses every P3 decision while the Brain stages are off: 409 "ReviewBrainStagesOff" (`workflow_reviews.go:653-657`).
- It also refuses `evidence_candidate` on an AI-chat item, a field outside the list, and a stale revision (`workflow_reviews.go:674-712`).
- Success: `outcome: "committing"`. The ticked items go to the S5 commit Activity. **The card never calls the Brain's `POST /v1/documents/:id/review`;** the workflow does, after Matt's decision is stored.

## What the card must enforce (HARD RULES and the P3 list)

- **AI chats are context, never evidence.** On an AI-chat item: no `evidence_candidate` control, and `primary_source` is not offered as a kind. The whole `chatgpt` package is AI chat.
- **An assistant turn is never credited to a person.** No `said_by` person control on assistant text.
- **Spans are re-selected in the source, never typed.** The span control selects exact words in the source text; there is no text input for quoted words (`../WORK-PRODUCTS.md` P3 list).
- **Tick narrows, never widens.** Unticked stays held. Nothing commits without a tick.
- Relevance (`relevant`, `irrelevant`, `unmarked`) on every candidate.
- Full names, no redaction, in every label and test.

## The card (UI)

- **Compact (read-only):** per package, how many candidates wait, by kind, and how long the oldest has waited.
- **Expanded (editing):** one batch at a time.
  - Candidates from both extractors side by side (the LangExtract external indexer and the Brain's ai_chat extractor, `../E1-ENGINE-DESIGN.md` §2b S4), each with kind label, speaker, quote (exact span) and counter-reading where the extractor gives one.
  - One tick, one reject, the correction controls next to the field they correct, the flags, one relevance control, per candidate.
  - A Conflicts queue: two accounts of one event side by side (needs G6).
  - One Send control for the batch.
- No explanatory text. No control without a backend behind it.

## Prerequisites (stop and report if missing; never invent a route)

| # | Needed | State | Who |
|---|---|---|---|
| P-a…P-f | F1's prerequisites (deploys, settings, parity run, `CS_OWNER_SUBJECTS`, read-back, OpenAPI) | see `F1-metadata-card.md` | parent session |
| P-j | S3 Brain changes deployed: hold-for-review, migration `0175_review_hold.surql`, the approver row written before or with the graph write | built, not deployed; the approver-row ordering is an open defect (TASKS S3) | parent session |
| P-k | Brain ingest switched on for the review routes, by Matt's decision once B3 is live (`DOCUMENT_INGEST_ENABLED`) | off by owner order E4 | Matt / parent session |
| P-l | The S3c, S4 and S5 Activities served by a worker (`package_brain_documents_activity`, `package_extract_held_activity`, `package_commit_candidates_activity`), and `PACKAGE_BRAIN_STAGES` switched on | not built: "no worker serves them yet" (`reviews_types.go:46-51`) | parent session (B7, B9) |
| P-m | A defined mapping from `batch_key` to Brain document and candidate IDs | not defined until P-l is built | parent session |
| P-n | Platform API read routes over the two Brain held routes (G5) | not built | parent session (S3 owner) |
| P-o | A Conflicts-queue read route (G6) | not built | parent session (B10) |
| P-p | The `span` correction's value shape (UTF-16 or code-point offsets) agreed between the API and the S5 commit Activity | not defined | parent session (S5 builder) |

## Exit (hard, live, in the devbox Chrome on the `chatgpt` package)

Runs only after P-j to P-p. On the parity run, package `pkg_b0acbecdf0d6dcf6ec5f3edd`, one conversation. Screenshot every step.

1. Candidates from both extractors sit side by side, with kind label, speaker, quote and counter-reading, matching the read route's answer (attach it).
2. No AI-chat item offers `evidence_candidate` or `primary_source`. No assistant turn offers a person as speaker.
3. A decision built by the card (ticks, one correction, one relevance, one flag) and sent by the test client on the parity run returns `outcome: "committing"`. Unticked items are still held after a reload.
4. The Conflicts queue opens two accounts of one event side by side.
5. **`../ACCEPTANCE.md` A6:** Matt's correction (sent by Matt, owner acceptance) survives a forced reindex of that Brain document, with the raw identifier kept.
6. Codex's browser Send gets 403 once `CS_OWNER_SUBJECTS` is set; otherwise do not press Send.
7. **Matt's own check:** he ticks, corrects, sets relevance and flags, and sees them after a reload. Waiting on Matt.
8. Purge: list test decision IDs and any Brain test documents; the parent session purges them.

## Out of scope

- Any Brain, Platform API or workflow change.
- Analysis, support and contradiction scoring (B12) and evidence promotion (B13).
- The grouping views ("narcissistic abuse") **[owner 2026-11-12 15:29: needs more discussion]**.
- Mood labels, until Matt defines mood (GAPS Q9).
