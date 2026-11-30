# TASK-22: every held candidate reviewable, native Brain commit and one pack mapping

Claude Code · Opus 5.5 · 2026-11-29 evening. Takeover authorized by the owner at 22:17 EST ("Pick it up."). Codex's 2026-11-28 claim was force-released and re-claimed.

## DEAD

Superindex, the standalone dataset reader, Weaviate and Neo4j stay dead. The old S5 path that published to Analysis without the Brain's own review commit, refused the `_general` pack and mapped only four predicates by a hardcoded list is gone.

## PIVOTED

- The P3 reader no longer stops at 5,000 candidates. It pages whole Brain documents, and the Workbench reads every page before Approve is allowed.
- S5 now sends Matt's keeps and drops through the Brain's own review route, `POST /v1/documents/{id}/review`, before any Analysis write. Each kept item is published only with the `commitRef` read back from the Brain's audit view.
- The type, table and field rules come from one file, `modules/Probata/probata/modules/forks/inite-brain/propria/pack-mapping.json`. The worker image copies it and names it in `PACK_MAPPING_FILE`.
- Every pack the run used is accepted. The lookup key is the namespaced predicate the candidate carries. The `_general` v3 run emits domain predicates such as `ai_personal_history__asserts` (369), so those candidates map.

## RULINGS (governing, 2026-11-29)

- AI chats have no metadata step. Chonkie's neural chunker splits them, and the Brain picks the domain packs.
- AI chats are never message tables and never evidence.
- Created works are correctable.
- Reviewed knowledge publishes to Analysis.
- Events keep every detail.
- No hardcoding.
- Only Matt decides P3. No agent submitted a P3 decision.

## UNCOMMITTED

None from this session. Commits on main:

- `b6bb5a4c3`: P3 paging, Modify to keep, S5 native commit and mapping
- `5f21ac03e`: read-only P3 browser check
- `941fe41ef`: this handoff
- The follow-up commit: S5 classifies before it commits, and a replayed decision answers `replayed`

Other agents' working-tree edits were left alone.

## BLOCKED ON OWNER

1. **Brain review key for S5.** The Brain commits held candidates only through `brain:admin`, which RUNTIME.md calls the owner key. The worker has only `brain:read`, `brain:write` and `brain:read_pii`. S5 reads the key from `BRAIN_COMMIT_KEY_FILE`; without it S5 refuses before any write (`AnalysisPublishAwaitingBrainKey`). The owner must choose one of two ways to supply it:
   - mount the existing admin key into the proffer worker, or
   - mint a dedicated key with `brain:admin`.
2. **The P3 decision itself.** No P3 decision exists for the run.

## BLOCKED ON ANOTHER LANE

The proffer-worker deploy of `b6bb5a4c3` failed in the image's own Go test, `TestToolkitValidationDeploymentContract` ("deployment mismatch for TOOLKIT_VALIDATION_B2_BUCKET"). Deployment 3383 at `fe1096a85` failed the same way.

- The test expects the literal `salem-data` in `deploy/proffer-worker.yaml`. TASK-263's `0c32a363e` changed that line to `${SOURCE_BUCKET:?set}`.
- Deployment 3378 at `0c32a363e` itself finished. It most likely passed on a cached Go test result; this was not proven.
- The running worker image is 3378's (`0c32a363e`), so the new S5 is not live yet.

## Objective

Matt reviews the AI-chat Brain candidates of the adopted ChatGPT package in P3 (Keep, Modify to keep, Not now, Drop). Kept items are committed in the Brain and published as typed Claims and Timeline events with links back to the exact chat span.

## Evidenced state

- **Run.** `package-process-318f09380fd8074a2d3d5272a46e2ee7b74eed09dcfcb8321b5dc3ad2c336fe2`, package `pkg_b0acbecdf0d6dcf6ec5f3edd`, file `fd4a30eb8d612a81ff6c74d1d`, batch `brainbatch:d97948b9522f53e87af95dc173ff5732f2f5a31081e60bf90d27dd955f812a79`. It is at stage `awaiting_candidates`, P3 revision 1, with 5,954 held candidates across 63 Brain documents. No applied P3 decision (journal read 2026-11-29 22:30 EST).
- **Native inventory** (read-only, the review key, all 63 documents):

  | Pack | Version | Candidates |
  |---|---|---:|
  | `_general` | 3 | 4,325 |
  | `ai_personal_history` | 0.2.0 | 967 |
  | `ai_legal_strategy` | 0.1.1 | 662 |

  391 candidates have no exact span. 1,927 are entities. The rest carry about 400 distinct predicates.
- **Mapped and publishable today** (claim and event writers): about 578 assertions (`asserts`, `alleges`, `reports`, `quotes`, `admits`, `denies`) and 64 `event_occurred` events.
- **Mapped but held: no Analysis writer yet.** recollection 172, interest 238, strategy 189, behavior observation 140, task 103, issue 92, theory 78, interpretation 74, lead 68, question 46, condition 43, decision 9, behavior annotation 6.
- **Destination tables.** All mapped tables exist in `analysis/main`. No schema change was needed. Claim and event currently hold 0 rows.
- **Devbox checks.**
  - pytest: `test_review_held_batch.py`, `test_package_analysis_mapping.py`, `test_package_brain_activities.py`, 15 passed.
  - ruff: clean.
  - mypy: only errors already on HEAD.
  - Workbench web: tsc, eslint, lint and build pass.
- **Deploys.**
  - Platform API (Workbench): deployment `ujs0i6jdzynwoqztzfetg5i6` at `b6bb5a4c3`, container `platform-api-…-20261130T035323` healthy. The deployed `held_batch.py` and the `candidate-decision` bundle carry the change.
  - Proffer worker: failed, see "Blocked on another lane".
- **Live paging readback** (deployed code in the Platform API container, about 23:30 EST):
  - six pages: after -1 → 1,005 candidates in 13 documents; after 12 → 1,024 in 15; after 27 → 1,222 in 11; after 38 → 1,063 in 9; after 47 → 1,069 in 11; after 58 → 571 in 4, cursor null
  - 5,954 read against 5,954 recorded, in 63 documents; 5,563 carry an exact span; 439 seconds
- **Rendered screen** (`deploy/workbench-audit/p3-review.mjs`, headless Chrome in the devbox over the audit tunnel, all non-GET requests blocked, 2026-11-29 23:40–23:48 EST, run alone):
  - all six held-batch pages answered HTTP 200
  - the panel read "5,954 held candidates read from 63 of 63 Brain documents."
  - each of the 25 rows on the screen page had Drop, Not now and Modify to keep; Approve was enabled; no alerts
  - Modify to keep opened Kind, Said by, Occurred at, Stance, Knowledge basis and Certainty
  - the first "Open exact source turn" link opened the source reader with no alerts; browser errors were 0
  - load time 457 seconds (about 7.6 minutes; the Brain read is throttled)
  - the tunnel was torn down afterwards (no `forward.py`, no port 18443 listener on ovh-files)
- **Brain audit view** (used once a decision exists): for one recorded document, `/candidates` rows with `heldAt` matched `/held` exactly (36 = 36, same IDs, same span, matchKey, runId and kind). The audit view carries no quoted words, so the decided view shows the source links without the quote.

## What Matt does to review

1. Open Workbench Processing for the run (or Activity → "Waiting on you" → Candidate review → Review candidates): `https://workbench.tilapia-skilift.ts.net/processing?package=pkg_b0acbecdf0d6dcf6ec5f3edd&workflow=package-process-318f09380fd8074a2d3d5272a46e2ee7b74eed09dcfcb8321b5dc3ad2c336fe2&file=fd4a30eb8d612a81ff6c74d1d&batch=brainbatch:d97948b9522f53e87af95dc173ff5732f2f5a31081e60bf90d27dd955f812a79`. The P3 panel reads all 5,954 candidates, 25 per screen page. It takes about 7.6 minutes to load; wait for "5,954 held candidates read from 63 of 63 Brain documents."
2. Each candidate shows its Brain pack and version, the quoted words and an "Open exact source turn" link with code-point offsets. The four actions are:
   - **Drop:** rejected, never published.
   - **Not now:** stays held for later.
   - **Modify to keep:** sets kind, said by, occurred on, stance, knowledge basis or certainty. The Brain proposal itself is kept unchanged.
   - **Keep:** the default.
3. **Warning: everything not dropped or set to Not now counts as kept.** One Approve sends the whole batch.
4. **Do not press Approve until the worker build and the Brain review key are settled.** Until then S5 cannot run.
   - After a decision the run parks at `awaiting_analysis_publish`; nothing is lost.
   - S5 runs as its own workflow. If it fails, the screen offers "Retry Analysis publication". No reset is needed.
5. Choices are kept in this browser tab's session storage. They survive a reload but not closing the tab.
   - Approve re-reads every page first, so it takes the same 7.6 minutes.
6. Only one P3 decision per batch revision is accepted. Not now items stay held in the Brain and are not offered again on this run.
7. On Approve, S5 commits in the Brain only the kept items it can publish (mapped predicate, Analysis writer, exact span, not generated words unless relabelled AI context). It records Matt's drops as Brain rejects. Every other kept item stays held in the Brain, with its reason in the run's coverage.

## Remaining

- Owner: the Brain review key (above), then the P3 decision.
- TASK-263 owner: fix the worker contract test, then redeploy the proffer worker at or after `b6bb5a4c3`.
- After a decision:
  - verify the native `commitRef` readback,
  - verify Claims and Timeline rows and their source links in the Workbench,
  - verify that held, rejected and Not now items stay out of Analysis.
- Analysis writers for the other mapped record types (recollection, interest, strategy and the rest) do not exist yet. Those items are held with that reason.
- Unchanged:
  - the `context_record` dependency in S5 (remove only with a verified replacement),
  - the event reconciliation path for `same_event_as`,
  - whether `_general` unnamespaced predicates (`said`, `instruction`, `name` and others) should ever map. They stay held as unmapped. Only Matt decides.
