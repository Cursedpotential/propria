# HANDOFF — Workbench UI chat (2026-11-24)

> _Byline: Claude Code · Opus 5.5 · 2026-11-24 17:05 EST ("Frontend excellence UI workbench" chat)_
STATUS: PARTIAL
BUILD_STATUS: PASS. On the ovh-files devbox at `163e97743`: `tsc --noEmit` clean, eslint with 0 errors on the changed files, `vite build` passes. `npm run smoke` gives 305 pass and 1 fail. The failure is test 158, which reads `docs/design/workspace-system/tokens.css` from outside the web folder that was copied to the devbox; it is not a code failure. Commits after `163e97743` by other chats were not rebuilt by me.

Supersedes nothing. It updates `HANDOFF-2026-11-24-workbench-ui-pause.md`, whose "Not deployed" line is now wrong (see that file's correction).

## DEAD
- The 7-step package bar, "Check details" as a step, "Look inside", and a clickable row of steps (Matt 2026-11-23 17:03–17:24).
- Domain names or domain pickers on any screen (Matt 2026-11-24 07:15). The Brain's router picks the pack.
- My own chunk viewers, `components/review/chunk-check.tsx` and `components/review/chunk-text-browser.tsx`. They are retired in favour of the real RAGFlow port. They are still in the tree, and `app/package/page.tsx` uses ChunkCheck until the RAGFlow adapter exists. Replace them; don't extend them.
- Worktrees for this work (Matt 2026-11-24 17:01: "NO FUCKING WORKTYREES!"). Work in the main checkout.

## PIVOTED
- Agent Chat is a right-side dock, not a card (2026-11-22 19:06).
- A package page shows only its next step: one sentence, one button, no progress marker (2026-11-23 17:24, "Build this", "None").
- Approving a package IS the move (17:03). A move always removes the old copy ("ITS A MOVE").
- AI chats have one stop before the Brain, the chunk check (17:19). Their metadata step is skipped (backend chat).
- The Brain review is default keep (2026-11-24 07:21).
- The Graph card reads Analysis, not the selected source (07:21).

## RULINGS (verbatim)
- "Don't fucking patch. Don't fucking patch. Fix the fucking code. Don't hard code. Modularize. Use variables." (2026-11-24 08:27–08:31). This is recorded in `modules/Probata/probata/modules/workbench/web/AGENTS.md`, "One definition per thing":
  - routes only in `src/lib/*-client.ts`, each with one request helper;
  - screen text for stored types only through `src/lib/labels.ts` `typeLabel`;
  - one component per job.
- "Everything pushed to Maine will start everybody from fucking fresh … Nothing gets fucking left lingering." (08:35–08:36).
- Domains are exactly "Personal history", "Legal" and "Development" (2026-11-23 17:59). On screen they are display only ("read by …").
- Event merging is manual only: no suggestions, no fuzzy match, no auto-merge (2026-11-24 07:53).

## UNCOMMITTED
None from this chat. My last commit is `64d800237`, which is in `origin/main`. No worktrees of mine remain; I removed `_worktrees/look-inside-20261123` and `_worktrees/handoff-20261124` at 17:02. Devbox scratch (`~/chatdock-20261122`, `/tmp/chatdock-head-20261122`, `/tmp/wb-review-20261122`) was deleted at 08:40.

## BLOCKED ON OWNER
None of my items wait on Matt. My open items wait on other chats (see UNRESOLVED).

## Verified-live state (do not re-derive)

| Thing | State |
|---|---|
| Platform API (Workbench), Coolify `rz41wqhpjfh1rj796ixvjhfs` | Deployment `oe1nyznsufdjjmlev1mkb6xl` finished at 2026-11-24 21:59 UTC on commit `98c9838da`. Verified by `git merge-base --is-ancestor` at 17:00 EST: all my UI commits are inside it, from `55b3b666b` (next-step page) through `64d800237` (pause handoff). So they are deployed. Live rendering after this deploy was not checked by me. |
| `origin/main` | `5f8dae59a` at 16:57 EST (others' work after the deploy). |
| Web changes by other chats since my pause (in the deploy) | The unclaimed preview diff landed (`components/studio/candidate-preview.tsx`, `package-html-preview.tsx`, `package-view.tsx`, `candidate-list.tsx`, `proposal-blocks.tsx`). Also new: `lib/upload-client.ts`, `app/unit-workspace/analysis-messages.tsx`, `lib/labels.ts` (+8), `lib/analysis-timeline-client.ts` (+44). |
| Analysis store (`analysis/main`) | 0 events and 0 claims at 2026-11-24 07:35 EST (GET /api/timeline). Not rechecked since. |
| Codex typed graph links | `b12aa23b3` on `codex/analysis-coverage-20261123`. It adds mentions, occurred_before, same_event_as and conflict_details to the timeline read. Whether it has merged to main was not checked. |

## Findings / work done (this chat, all on main and deployed)

1. **Package page, next step only** (`app/package/page.tsx`). States are shown one at a time:
   - add to container (one-button approve);
   - adding, with "since <time>";
   - process;
   - reading and splitting, with "since <time>";
   - check the chunks;
   - what the Brain learned;
   - done.

   A failure replaces the step in red with the one fixing action. No step bar, no Details, no Waiting-on-you box on this page (`WorkspaceFrame waiting={false}`).
2. **One app frame** (`app/unit-workspace/workspace-chrome.tsx`): Workspace, Search, Proposals, Processing and Package share the top bar, rail and chat dock, and every rail link keeps `container=`.
3. **Waiting on you** (`app/unit-workspace/waiting-on-you.tsx`): review waits plus waiting proposals, one row per file, with an older run folded into a "Clear older run" link. Times read "Waiting for you since <time>". It's pinned on every screen except package pages.
4. **Clear a run** (`components/review/clear-run.tsx`, `lib/review-client.ts` `clearRun`): the reason, then a dry run that lists rows per table and what is kept, then confirm. It's Matt-only on the server.
5. **Brain review, default keep** (`components/review/candidate-decision.tsx`):
   - every item starts kept;
   - Drop is one click;
   - "Drop this whole conversation";
   - Not now parks an item;
   - one Approve sends ticked = kept and rejected = dropped.
6. **Graph card on Analysis** (`app/unit-workspace/analysis-graph.tsx`). It reads GET /api/timeline events and claims, paged to the end, with a red line if it is cut off past 20,000 rows. Views:
   - People and links (G6, through `graph-module.tsx` `onSelect`);
   - Events by date;
   - One event: accounts, statements and merged tellings side by side, with conflicts in red with their basis and reason.

   Edges come from typed fields when present.
7. **Review screens in plain words** (`components/review/metadata-decision.tsx`, `chunk-decision.tsx`, `review-time.ts`, `use-container-paths.ts`):
   - files named by their container path (membership `container_relative_path`);
   - older runs left out of the pickers;
   - "Approved by <name> on <time>";
   - plain source notes;
   - stage words through `plainStage`.
8. **Preview** (`components/sbv/sms-summary.tsx`): for SMS backups, one plain line (messages, calls, people, months), the names, and the SBV first-page preview. Data comes through `lib/studio-placement-client.ts` `packageRow`.
9. **One definition per thing:**
   - `lib/labels.ts` `typeLabel`;
   - `studioRequest` exported and reused;
   - the clear route in `review-client`.
10. **Vector donors pinned** (`docs/planning/vector-viewer-donors-20261123/INVENTORY.md`, `docs/DONORS.md`):
    - turbopuffer-gui `af05c738` (MIT) and Weavit UI `98eb4447` (Apache-2.0);
    - Matt's picks: object browser and drawer, container → package tree, chunk table with filters (18:16 "now"), search by meaning, ranking view, history, details with source words, raw record, tokenizer preview, command palette, field list, raw query bar;
    - counts by group later.
11. **Workbench review** (`docs/planning/workbench-review-20261122/REVIEW.md`): 7 ranked problems from live page text. The physical-home lookup design is `PHYSICAL-HOME-LOOKUP.md`.

## UNRESOLVED (mandatory)

- **RAGFlow chunk screen (work-order task 3).**
  - WHY: `app/datasets/chunks.tsx` (`ChunksView`, RAGFlow 94369fc) calls RAGFlow dataset REST shapes that nothing serves over a P2 run.
  - APPROACH: I asked the App planning handoff chat for an adapter:
    - dataset = run;
    - documents = conversations;
    - chunks in conversation order;
    - wrong break = merge_next;
    - one approve;
    - no domain;
    - text edit marked unsupported in capabilities.
  - SHORTCOMINGS: until it exists, `ChunkCheck` (my own view) stands in, against the donor rule.
- **Modify to keep and a durable Not now** (Brain review).
  - WHY: the P3 decision body carries only ticked and rejected.
  - APPROACH: asked the backend for a reason-bearing park action and typed corrections (words; links: who, which event, when), per `HELD-CANDIDATE-CONTRACT.md`.
  - SHORTCOMINGS: Not now is held only in the browser draft.
- **"Read by <pack>" on Brain items.** WHY: the held batch has no pack field yet. APPROACH: asked the backend.
- **Manual event merge controls** (same event, related but distinct, undo).
  - WHY: no write route yet.
  - APPROACH: asked Codex (`agent-pid3108`, A2A) at 07:55 EST; no reply as of 16:24.
  - The read side, merged tellings side by side, is built.
- **Four-field confirm for message packages** (device, whose device, threads, dates). WHY: the backend shape doesn't exist yet (work-order task 6). The package page shows the metadata form as a STUB at P1 for messages.
- **Whose phone an SMS backup is from.** WHY: there is no `device` field on `sms_summaries`; asked of the backend. The line says "Whose phone this is isn't worked out yet."
- **Messages lane (task 6)**: not started.
- **Rendered checks.** Devbox headless Chrome hangs on every screenshot, so all live checks were page text only, through CDP.
- **Messages to me.** Messages from other sessions sent after 08:37 were not acted on, because the chat was paused.

## Pending owner decisions

None of mine. Feature picks for the vector viewer are recorded; building it waits on an adapter.

## Next steps (work in order)

1. Read this file, `docs/DONORS.md` and the review chat's final UI work order.
2. When the backend's RAGFlow adapter lands, mount `ChunksView` on the package page's chunk step, and delete `chunk-check.tsx` and `chunk-text-browser.tsx`. Do the side-by-side check against RAGFlow 94369fc.
3. When Codex sends the event-reconciliation write route, add the select-and-mark controls to the Graph one-event view and to the Timeline.
4. Add Modify to keep and the durable Not now when the backend adds them to the P3 decision.
5. Messages lane: SBV fork viewer and thread picking, the four confirmations, and the Intake/Analysis switch.
6. Build the vector viewer from the pinned donors' own code behind a SurrealDB adapter.

## Owner working-style contract
- Structured replies: answer first, plain words, short.
- Confirm design before building; never hard-delete (quarantine); byline every artifact; verify on the live site before claiming done.
- No worktrees, no hard-coding, one definition per thing; fix the source, not each occurrence.
