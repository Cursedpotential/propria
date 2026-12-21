# TASK-316 clean chat extraction and Graph
Session: 01a29793-5e8b-7f20-8e77-03c6e2ab15cc · 2026-12-21

- **DEAD** — None.
- **PIVOTED** — Restarted extraction on the selected chat with first-pass focus on events, feelings, experience, reflection, needs, and evidence leads. The existing Graph now shows a selected extraction run.
- **RULINGS** — Preserve the earlier extraction and its source pins. Open the exact originals for a dated event and an undated claim. HTTP is for the workflow entry point, feedback, steering, and human review. Keep TASK-318 behind TASK-316.
- **UNCOMMITTED** — The scoped code is committed. The private run manifest, model settings snapshot, and Workbench Graph links are in the chat visualization directory outside Git.
- **BLOCKED ON OWNER** — Publication of the drafted dated event awaits the owner's review decision. The published Timeline-to-source check remains open.

## Verified

- Main `2a7af6172` validates occurrence year on the exact source span and keeps age separate from date. Main `695db180c` adds a source-linked view to the existing Workbench Graph. Release `40dc16c81` served that Graph. `93fdea2b8` fixed numeric year display in candidate review. The following Platform API release `be66a0b95` preserved the compiled Workbench and independently reopened the existing 775-character reviewed undated claim.
- In the revised two-model-call canary, Graph displayed 28 pending drafts, including the birthday at year precision and a separate undated reported experience. Both exact versioned source links reopened. Workbench highlighted quotes that matched the selected drafts verbatim. The receipt records zero reuse and reports ambiguous source references.
- A read-only replay of a real malformed extraction passed through Propria's in-process `repair_json_text` helper. Two JSON repairs recovered 20 proposals. All passed the exact source-reference validator. The worker has the same helper and the pinned package. The live ContextForge File Toolkit catalog has file-based JSON repair. Its repair job accepts an operator-staged file, and the live gateway separately enables `JSONRepairPlugin` for MCP tool results. The direct model call does not cross that MCP hook. Worker integration and reviewed rollout are pending in the extraction lane.
- The first clean recipe uses the existing initial sentiment task followed by one extraction model call. The earlier source mode and other modes were preserved. The revision 6 recipe and exact source selections are preserved privately. The first attempt under revision 5 had a correct literal year reference with the wrong clock classification. An explicit time reference contract corrected that case at revision 6.

## Remaining

The workflow still reopens the approved source over an internal HTTP endpoint between Temporal stages. Workbench Graph accepts one extraction run at a time. The private review index links each checked run to its Graph. A whole-conversation Graph view, clean source coverage after repaired output, and the published dated Timeline read remain open. No case decisions were made in this slice.

## Baseline checkpoint

At the last complete readback, 11 of 34 exact source windows had finished with 88 pending candidates, 50 semantic proposals and 22 model calls. Four windows returned only basic extraction because the semantic output was malformed. Earlier candidates were never imported. The edited recipe was saved as revision 6 with sentiment first. The case-private review index and selection manifest retain the exact version, every known run ID and the receipt state.

Offline submissions stopped after Linode exhausted swap and the kernel killed Elasticsearch. Operations restored SSH access and restarted Elasticsearch, then requested no additional submissions while stabilizing. Workbench health returned 200 and the single later acknowledged extraction was still running on readback. The next step is to reconcile that run, wait for confirmed runtime capacity, and finish the frozen baseline at reduced concurrency. The extraction lane is preparing an opt-in repaired run with the same selection and verifiable lineage.

## Production repair and pause

The coordinated release serving Workbench at close was `9129cb819`. In a production run on the same failed selection, the extraction model again returned malformed JSON. The existing repair helper made two formatting repairs in the worker and the extraction pass recovered 16 proposals. The complete comparison saved 22 pending candidates versus six in the baseline, with zero reused rows. The receipt records invalid references separately. Workbench rendered all 22 and reopened the exact highlighted source of a selected reflection.

Workbench Model settings lists **Baseline and targeted recovery**. In the source reader, selecting **Local rules and model review** exposes **Run fresh for comparison** and an enabled **Extract candidates** button. A fresh launch was left for later at the owner's direction. This path runs Go Temporal activities and Python model calls and repair. It has no LangChainGo stage. The full-chat cohort still requires multiple per-window submissions, and the private baseline checkpoint is now 15 of 34 windows, 116 pending candidates, 70 semantic proposals and 30 model calls. The remaining 19 windows are deferred. No case decisions were made.
