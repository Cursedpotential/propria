# Handoff: Container Studio into the Go engine agent (2026-11-17 06:50 EST)

> _Byline: Claude Code · Fable 5.2 · 2026-11-17._ Session 294667b2, Propria `main`. Written at Matt's request. Continues `HANDOFF-2026-11-16-e1-deploy-first-run.md` (same folder). The plan below is not new: it is already in `docs/planning/intermediate-intelligence-20261113/E1-ENGINE-DESIGN.md` (answer first, §0a, §2f, §2j) and in Engram `conv_X-QQmtKiywxvEYoU5v0vB` (Matt's 2026-11-16 morning rulings, message 57). This file says what is built, what is not, and the order to finish it.

## Read first

1. `docs/OWNER-RULES.md`, the top rule box (corrected 2026-11-17; edited on disk, not committed).
2. Engram: search `project="Propria"` for the topic before stating any rule. Matt's words are there with dates.
3. `E1-ENGINE-DESIGN.md` answer first, §0a "How it becomes an agent", §2f, §2j.
4. The original handoff, which is the goal: `docs/planning/intermediate-intelligence-20261113/handoff-original/Codex_Graph_Handoff/START_HERE.md`.

## The rules this work must meet

1. A detector looks for a file-name pattern, a file type and a structural pattern. When it matches it suggests a candidate and stops. No hash, no index, no reading through records, no file written.
2. Matt looks at the candidate, fixes it if wrong, creates the container and puts the package in it.
3. Only then is the package hashed, indexed, processed and moved.
4. Files are never renamed. The template name goes on the new package folder and the container. An SMS XML's only dependent folder is `attachments/`.
5. One engine: the Go `proffer-worker`. Python runs as memory-capped child steps inside Go Activities.
6. The engine is a langchaingo agent that runs the whole process: it loops over containers, packages and files and calls every tool as an Activity.
7. Container Studio is called by the Go engine directly as a library through child steps. No HTTP API call between them (Matt, 2026-11-16 10:32, option B; repeated 2026-11-17 06:46).
8. Container creation, package membership and the final commit stop at Matt. The agent never sends a decision for him.
9. Fix the machinery and run the machinery. Do not do its job by hand and do not write a parallel process.

## What is built

| Piece | State | Where |
|---|---|---|
| Step runner: Go Activity runs a Python step as a capped child process | Deployed | `engine/steprunner`, `proffer-worker` at `fe7cedb4d` |
| Container Studio approvals as child steps, no HTTP hop | Deployed | `server/studio/steps.py` (`container_studio_proposal_execute_step`, `…_remind_step`), `engine/studioproposal/` |
| Block proposal (container block plus package blocks) and `/proposals` page | Deployed | `ContainerStudio/.../proposals.py` |
| Package processing workflow with pauses | Deployed; one run waiting at pause 1 | `engine/packageprocess` |
| Container Studio fixes: no `.derived/`, a Takeout stays whole, `attachments/` stays with its XML, `promote-local` removed | Built, devbox-tested (4 failed / 396 passed, same 4 as before), not merged | branch `csfix-20261117`, last commit `ecefd330e` |

## What is not built

| Piece | State |
|---|---|
| Detector does a pattern match only | Half done, uncommitted, branch broken: in the worktree `_worktrees/csfix-20261117`, `sms_sets.read_backup` now reads only the root element, but `census()` still calls the old form. Finish: group backups by folder, owner number unknown, no placeholder people; update `propose_person` and the SMS tests. |
| SMS detect and propose as a child step the Go worker runs | Not started. Today they are HTTP routes only: `POST /api/sms/sets/census`, `GET /api/sms/sets`, `POST /api/sms/sets/propose` in `ContainerStudio/.../api.py`. |
| Rescan as a step | Not started. Today it is a CLI command (`cli.py candidates rescan`), which is why it was hand-run on 2026-11-17 and rewrote 5 of 92 candidate containers before being stopped. |
| The langchaingo agent | Not built. Design in `E1-ENGINE-DESIGN.md` §0a and §2f. |
| Candidates in their own tables | Not built. Candidates and real containers/packages share `cs_container` and `cs_package`. Needs the Surreal adviser and Matt before any table change. |
| Old engine thread-cutter (`derive_sms_threads`, writes `<xml>.derived/`) | Still registered. Not on the `packageprocess` path. To be unregistered and removed. |

## The order to finish it

1. **Finish the detector** on `csfix-20261117` (pattern match only). Devbox tests.
2. **Add the steps.** In `server/studio/steps.py`, in the same pattern as the proposal steps, add one step for SMS detect-and-propose (`census` + `propose_person` + `save_report`) and one for the candidate rescan. Each builds Container Studio's own objects in-process, the way `_runner()` does. Register them with the step runner.
3. **Add the Go Activities** that run those steps, beside `engine/studioproposal/activities.go`. No new service, queue or route.
4. **Remove the HTTP path for those jobs** once the steps run: the three `/api/sms/sets*` write routes and the CLI rescan stop being the way in. Read routes for the page stay.
5. **Merge and deploy** `proffer-worker` and the Platform API, on Matt's go.
6. **Run it through the engine** for the SMS source: one whole candidate per XML, nothing written beside the file. Then the block proposal for container `SMS-K_KINZEL`, package folder `SMS-KK-8102689630-021825`, reaches Matt on `/proposals`.
7. **Build the langchaingo agent inside `proffer-worker`** with the tool table in `E1-ENGINE-DESIGN.md` §0a, plus the new Container Studio steps as tools. It loops containers, packages and files; it starts and watches workflows; it never decides for Matt.
8. Then, one at a time: candidates in their own tables; remove the thread-cutter; SBV keeps every field named on the SyncTech page (`docs/references/files/sms-backup-restore/synctech-xml-fields.md`); the typed objects from the original handoff.

## Live state (read 2026-11-17, read-only)

- One real container: ChatGPT, one package. Its run waits at pause 1, revision 1, with the old dates; the date fix is deployed but the stage was not restarted (Matt: not yet).
- No SMS container exists. The SMS source is still 320 split candidate rows under `ctr_beb06…`.
- Five Takeout candidate containers were rewritten by the hand-run rescan (first five by ID). Not reviewed.
- Engram record of this session: appended to `conv_X-QQmtKiywxvEYoU5v0vB`.

## Do not

- Commit, merge, push or deploy without Matt saying so.
- Hand-run anything against a live system. Use the engine's routes and steps; if one is missing, that is the thing to build.
- Start more than one agent at a time, or start one without a narrow brief. Usage is nearly exhausted.
- Restate or reinterpret a rule without searching Engram first.

## Uncommitted in the main checkout

`AGENTS.md`, `docs/OWNER-RULES.md` (the corrected rule box), and this file.
