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

Other agents' working-tree edits were left alone.

## BLOCKED ON OWNER

1. **Brain review key for S5.** The Brain commits held candidates only through `brain:admin`, which RUNTIME.md calls the owner key. The worker has only `brain:read`, `brain:write` and `brain:read_pii`. S5 reads the key from `BRAIN_COMMIT_KEY_FILE`; without it S5 refuses before any write (`AnalysisPublishAwaitingBrainKey`). The owner must choose one of two ways to supply it:
   - mount the existing admin key into the proffer worker, or
   - mint a dedicated key with `brain:admin`.
2. **The P3 decision itself.** No P3 decision exists for the run.

## BLOCKED ON ANOTHER LANE

The proffer-worker deploy of `b6bb5a4c3` failed in the image's own Go test, `TestToolkitValidationDeploymentContract` ("deployment mismatch for TOOLKIT_VALIDATION_B2_BUCKET"). The cause is TASK-263's `0c32a363e`, which changed `deploy/proffer-worker.yaml`. The running worker keeps its previous image (`c451dbf42`), so the new S5 is not live yet.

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
- **Live paging readback:** see the TASK-22 Stele comment of 2026-11-29 for the page-by-page counts. The browser check is `deploy/workbench-audit/p3-review.mjs` (run with `AUDIT_SCRIPT=p3-review.mjs AUDIT_TUNNEL=1`).

## What Matt does to review

1. Open Workbench Processing for the run: `https://workbench.tilapia-skilift.ts.net/processing?package=pkg_b0acbecdf0d6dcf6ec5f3edd&workflow=package-process-318f09380fd8074a2d3d5272a46e2ee7b74eed09dcfcb8321b5dc3ad2c336fe2&file=fd4a30eb8d612a81ff6c74d1d&batch=brainbatch:d97948b9522f53e87af95dc173ff5732f2f5a31081e60bf90d27dd955f812a79`. The P3 panel reads all 5,954 candidates, 25 per screen page.
2. Each candidate shows its Brain pack and version, the quoted words and an "Open exact source turn" link with code-point offsets. The four actions are:
   - **Drop:** rejected, never published.
   - **Not now:** stays held for later.
   - **Modify to keep:** sets kind, said by, occurred on, stance, knowledge basis or certainty. The Brain proposal itself is kept unchanged.
   - **Keep:** the default.
3. **Warning: everything not dropped or set to Not now counts as kept.** One Approve sends the whole batch. Approve commits the kept candidates in the Brain and starts publication.
4. Only one P3 decision per batch revision is accepted. Not now items stay held in the Brain but are not offered for a second P3 pass on this run.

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
