# HANDOFF 2026-11-24: Workbench UI chat paused

_Claude Code · Opus 5.5 ("Frontend excellence UI workbench" chat). Matt, 08:34 EST: "you better have fucking codecs, do most of the work, and have everybody else pause." The UI work moves to the Codex chats._

## DEAD
- The 7-step package bar, "Check details" as a step, "Look inside", and the clickable step row (Matt 17:03–17:24).
- Domain names or pickers on any screen (Matt 2026-11-24 07:15). The Brain's router picks the pack; the review may show "read by <pack>" only.
- My own chunk viewers: `components/review/chunk-text-browser.tsx` and `components/review/chunk-check.tsx`. They are retired in favour of the real RAGFlow port. They are still in the tree and `package/page.tsx` still uses ChunkCheck until the adapter lands; replace, don't extend.

## PIVOTED
- Chat is a right-side dock, not a card (2026-11-22 19:06).
- A package page shows only its next step: one sentence, one button, no progress marker (17:24, "Build this", "None").
- Approving a package is the move (17:03).
- AI chats have one stop before the Brain: the chunk check (17:19).
- Brain review is default keep (07:21).

## RULINGS (verbatim where quoted)
- "Don't fucking patch … Fix the fucking code. Don't hard code. Modularize. Use variables." (08:27–08:31). Recorded in `modules/Probata/probata/modules/workbench/web/AGENTS.md`, "One definition per thing".
- Domains are exactly "Personal history", "Legal", "Development" (17:59). They are display only, from the Brain's record.
- Graph is part of analysis (07:21). Merging events is manual only: no suggestions, no auto-merge (07:53).
- The final UI work order (review chat, Matt's go 17:45): build to the donors and plans, no invented screens.

## UNCOMMITTED
- None from this chat. Everything is on `origin/main`; head at this pause is `163e97743`.
- The worktree `_worktrees/look-inside-20261123` is removed after this note.
- Devbox scratch build copies (`~/chatdock-20261122`, `/tmp/chatdock-head-20261122`, `/tmp/wb-review-20261122`, about 3.8 GB) are dropped.
- Unclaimed shared-checkout edits (not mine): the Container Studio preview diff. Its web half is `candidate-preview.tsx`, `package-html-preview.tsx`, `package-view.tsx`, `candidate-list.tsx`, `proposal-blocks.tsx`, `studio-client.ts`, `studio-membership-client.ts` and dompurify in package.json. It is useful: it restores Preview on Sources candidates, which Matt asked for ("It's a preview"). Land it together with its ContainerStudio backend half, after one devbox build and test. I did not build-test it.

## BLOCKED ON OWNER
- The fresh start: his one yes on the backend chat's dry-run list.
- ~~Deploys, which the App planning handoff chat holds.~~ _Correction 2026-11-24 17:05 EST: Platform API deployment `oe1nyznsufdjjmlev1mkb6xl` (commit `98c9838da`, finished 21:59 UTC) contains every commit listed here, so they are deployed. See `HANDOFF-2026-11-24-workbench-ui-v2.md`._ The last Platform API deploy carried the AI-chat path (`8e1c5fec2` / `623d5f541`). Everything after it is on main and not deployed:
  - the five-step bar, then the next-step page;
  - the chunk check;
  - plain review labels and container paths;
  - default-keep Brain review;
  - the Analysis Graph card;
  - the modularization.

## State by work-order task
1. **Invented layers removed:** done in code (`55b3b666b` onward), not deployed.
2. **Sources:** rebuilt to the 11-20 plan on 11-21; a live walk waits on the fresh start.
3. **RAGFlow chunk screen:** blocked. The backend has to serve the RAGFlow dataset REST shapes over a P2 run (asked of the App planning handoff chat): documents = conversations, chunks in conversation order, wrong-break as merge_next, one approve, no domain, and free-text edit marked unsupported in capabilities. Then mount `app/datasets/chunks.tsx` (`ChunksView`, RAGFlow 94369fc) and delete ChunkCheck and chunk-text-browser.
4. **What the Brain learned:** default keep, Drop, drop a whole conversation, Not now, one Approve (`components/review/candidate-decision.tsx`). STUBs remain: Modify to keep (typed correction route), a durable Not-now reason action, and the pack name on held items.
5. **Graph card on Analysis** (`app/unit-workspace/analysis-graph.tsx`): people and links, events by date, one event with tellings and conflicts side by side. It reads `GET /api/timeline` plus Codex's typed links (mentions, occurred_before, same_event_as, conflict_details; `b12aa23b3`, on `codex/analysis-coverage-20261123`). Analysis had 0 rows at 07:35. The manual merge, related-distinct and undo controls wait on Codex's event-reconciliation write route.
6. **Messages:** not started (SBV fork, four confirmations, Intake/Analysis switch).
7. **Vector donors:** pinned, and Matt picked features (`docs/planning/vector-viewer-donors-20261123/INVENTORY.md`). Nothing built.

## Not verified
No screenshots: devbox headless Chrome hangs on capture, so live checks were page text only. The last live check (17:14 on 2026-11-23): Check chunks loaded 63 chunks across 4 conversations for the chatgpt run; Results and claims were empty.

## Resume here
Read this note, `docs/DONORS.md`, and the work order in the review chat ("Project review and gaps"). Start with task 3 once the RAGFlow adapter exists, then the merge controls when Codex sends the route.
