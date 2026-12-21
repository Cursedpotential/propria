# TASK-316 continuation · Timeline person keys and discovery time

Session: 01a29793-5e8b-7f20-8e77-03c6e2ab15cc · Codex · 2026-12-21

- **DEAD** — None.
- **PIVOTED** — Continue on the existing Workbench release branch and compiler, preserving the concurrent contextual-search release.
- **RULINGS** — Use the existing Timeline and Graph. Verify one real dated event and a separate undated claim at their exact originals before starting TASK-318.
- **UNCOMMITTED** — None for this slice. Other lanes have ongoing edits in the shared checkout.
- **BLOCKED ON OWNER** — No new design choice is required for the patch. Full acceptance needs an already authorized dated event with an exact source anchor. Live dated Timeline and its API currently return no events. The extraction lane independently confirmed zero published events and reported its first event candidates still require owner review.

## Source and live readback

[TASK-316](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-316) is claimed and in progress. Main commit `2207d887c51cd3d10b44514cceb1da4e1ca9542e` adds UUID-style person keys while preserving legacy keys, binds the discovery axis to the stored discovery time, and keeps undated claims defined by unknown occurrence. Workbench shares the axis with Graph and preserves it in explicit URLs. The scoped diff passed standards and spec review. Four Python modules passed syntax validation on the Hetzner devbox.

On the serving release, open Claims → Undated only → Open exact chat passage. The original loaded, and all 775 characters matched the displayed claim and the versioned citation interval. In the existing Timeline, unfiltered dated events showed No items. The deployed event API returned 200 with zero rows. The pre-release discovery endpoint still returned 422. The earlier graph readback is in [the assignment 05 receipt](HANDOFF-2026-12-21-propria-05-live-readback.md).

## Release checkpoint

Coolify's last confirmed running Workbench source was `15946335f`. The preceding contextual-search release `8da8ab9e2` initially failed compiled-input verification because its image did not contain the new source file. Its subsequent compiler run was observed producing its exact archive. Compile admission belongs to the shared Hetzner lock and 3,000 MiB free-memory bound. Linode delivery needs the existing authorized route. The local default SSH identity was rejected. No compiled-image pin or running service was changed by this slice.

The reviewed seven-file patch was applied to a local release commit `b2a9daadc90ae0ca7fe96f03a4d61e3587d29d7b`, based on `8da8ab9e2`, without changing the shared checkout or pushing the deployment branch. Recheck the active deployment branch before choosing the final release commit. Use the exact compiled inputs and repeat the subject-scoped place read, discovery window and two browser source reopens against the resulting release. Keep TASK-316 open and TASK-318 untouched until the dated event gate passes.

## Live API receipt and investigation plan

Coolify f3ysvgugziy5puymifgzhbwd finished on fa8cf8b4bc64d65fa56ecd09ea80ca08266c3094, with the verified compiled Workbench image from 205cec5fb. It contains the four TASK-316 API files and the separately reviewed decision-write fix. The first queue request replayed the old pin. Updating and reading back the exact source pin corrected it.

Both bare and qualified UUIDs bound to the same registered person in the live place query. Discovery requests with and without a date range returned 200. No discovery timestamp exists on the selected claim. Statement time and Undated returned the same reviewed claim. Dated events returned zero. The version-pinned original for one year-precision draft reopened in Workbench. No disposition or publication was made.

The live API and legacy Timeline routes are registered. The People, Graph and Behavior paths under /v1/analysis returned 404. /v1/work-products returned 404 and is registered only on inspected main. Selected intermediate publication reads have their own live routes. The compiled UI still fetches a bounded Timeline page per kind for Graph, while the compact Graph card is unwired. The UUID and Discovery controls require the pending frontend build.

### Transport rule confirmed in this session

Use HTTP at the caller boundary for the initial command, feedback, human review and steering. Within the workflow, call typed functions in process and use direct RPC, the owning SDK, or a pipe across real process boundaries. The traced claim flow uses Temporal SDK activities, in-process LangChainGo tool calls, and subprocess pipes for Python and the RAGFlow helper. The Timeline route calls its local service and the SurrealDB SDK. The public 404s stop before any workflow stage is selected. The existing Platform API may expose thin browser entry points backed by the same internal operations. Audit other workflows before claiming that all paths meet this boundary. See PRP-002 and the engineering standards.

### Recovery crosswalk and next slice

| Capability coverage | Live proof and uncovered requirement | Next acceptance and ownership |
| --- | --- | --- |
| CAP-001–020, 041–050, 061–070, 101–108. Source proof, attribution, behavior and counteraccounts | Exact source and reviewed claim reopen. Draft assessment exists. Full SBV comparison, independent support, behavior and complete-corpus claims remain unverified. | Carry one real normalized-message range, both accounts, review status and exact originals in one scope. TASK-314/315/317 inputs, TASK-316 read path. IC03–05, IC07–10, IC14–16. |
| CAP-021–030, 039, 106. Occurrence, discovery, fuzzy periods, knowledge at the time | API accepts Discovery time. Zero dated events and no positive stored discovery timestamp in the checked selection. UI build, actor-scoped as-of, alternate intervals and complete time-axis display are outstanding. | Verify one owner-reviewed dated record and a separate undated record, plus an earlier snapshot that excludes later facts. TASK-316/314. IC01–02, IC06, IC13. |
| CAP-031–040. People, identity, provenance and reporting chain | Place read binds real UUID. Dedicated People and Graph operations and compact graph still missing. | Add the bounded authorized server read over existing people, identity, device and qualified edges. Reuse it in the existing picker and Graph; confirm a missing edge stays visible and exact source opens. TASK-316 with Reference and Geo owners. IC05, IC14, IC16. |
| CAP-021–030, 036, 041–045, 098, 106. Shared investigation | The code includes the Geo-scoped Timesketch view, Timeline and Graph; cross-view exact selection and source return have no complete live proof. | Carry the exact window, revisions and source selection through the existing Timesketch fork, native SBV and RAGFlow. Preserve uncertainty and keep device observations separate from reviewed person-presence claims. TASK-316 with TASK-21/29/72. |
| CAP-022/027/029, 061–070, 105/109. Conflicts, resolution and change impact | Existing graph shape has accounts and conflicts. No live correction trace reaches a dependent assessment or paragraph. | Show competing versions, preserve originals, and trace a reviewed decision to affected revisions or explicit staleness. TASK-23/316. Product follow-through deferred behind TASK-318. IC06–07, IC13, IC15. |
| CAP-051–060, 071–100, 105/109/110. Six artifacts and all eight living outputs | Prior selected context bundles and one separate draft assessment reopened. Full typed publication, aggregate route, stable counts and publication timestamps are unverified. | After the gate, reconcile typed artifacts against adopted selection, revision lineage and real publication receipts. Keep legal conclusions, promotion and issuance under their existing authority. TASK-318/23. IC08, IC10–16. |

Use the remaining rows of the recovery capability inventory and its sixteen integration checks in their owning tasks. The first concrete fix after this plan is the compiled Timeline/Graph control release, followed by a reviewed event and an authorized bounded Graph/People read with pinned reopen. The shared builder was below the allowed free-memory floor. TASK-318 remains paused. No new case text or private selectors belong in Git.

## Deployed Workbench and exact-source readback

Coolify deployment `ubfi6schjoe7it1rzkd68apq` finished at 10:23:02 UTC on `9f6ff4353fdedae9131632816ee58e7d48ee0f70`. It preserved chat model settings and coverage from `f2efec24d` and included the coordinated Studio server changes. The dedicated Intel host `hetzner-x86` built compiler revision `be983695c16476b2b06842462695274e11cf818c` through Tailscale. Linode loaded the linux/amd64 image after checksum and revision verification. The old controller builder was stopped while idle. The compiler setup is recorded in `025c2a1e4` and the pre-release runtime image remains tagged `platform-api:rollback-f2efec24d808`.

The real Workbench accepted bare and qualified forms of the same registered UUID in Place lanes. Both API forms returned 200 and selected the same registered person; that scope returned no place entries. The time-axis control switched between Statement and Discovery time, persisted Discovery in the URL and kept it when navigating to Graph Relationships. The API returned 200 for Discovery with and without a date window. Both reads were empty for the checked data.

Claims > Undated only returned one published claim. Open exact chat passage loaded its version-pinned original and all 775 characters matched the displayed quote. A separate private source preview reopened an 843-character retrospective passage with an explicit 2024 reporting period for owner review. It supports year precision. The live dated events API returned zero rows. No dated event was accepted or published by this lane. Keep TASK-316 open for that remaining acceptance check and TASK-318 paused.

## Dated event candidate ready for owner review

A follow-up extraction produced a pending event with an occurrence clock and year precision. Its relative year is grounded in the statement time. The separate retrospective year in the surrounding text does not date this event. The Workbench candidate and its source link reopened the exact versioned 59-character span with both adjacent turns. The earlier 843-character preview was the broader source context. The live published events read still returned zero. Owner disposition and a subsequent published Timeline-to-source read are the remaining TASK-316 acceptance steps before TASK-318.
