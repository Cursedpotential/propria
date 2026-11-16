# F1 UI implementation map

Research: `/root/donor_audit`. Persisted by Codex · GPT-6.1 Sol · 2026-11-16.

Source534855f85, isolated frontend worktree. No child edits, project execution or runtime claims. Use the existing workspace shell and review controls, a thin typed review client and one per-file decision component. Legacy metadata rows supply geometry; their per-field persistence does not match P1.

| Touchpoint | Implementation boundary |
|---|---|
| New `src/lib/review-client.ts` | Pending/proposal/decision types, pending GET, metadata POST, stored-send retry; retain HTTP error bodies. Central hand-written types are a documented G3 stub until OpenAPI bodies exist, not placeholder functionality |
| New `src/components/review/metadata-decision.tsx` | Container-filtered package/file reviews; compact path/wait/missing-unapproved fields; expanded selector, proposed/source/tick/correction rows, relevance, one Send |
| `src/app/unit-workspace/retained-context.tsx` | Mount review independently from overview loading/error, preserve retained fields below. Existing early returns24–25 precede metadata branch34 |
| `src/app/unit-workspace/page.tsx` | Preserve compact/expanded routing; visited panels stay mounted and hidden242–243, so collapse/expand needs no global draft store |

Paths are under `modules/Probata/probata/modules/workbench/web/`. Ready exports:

| Export | Source / purpose |
|---|---|
| ReviewSelection | `src/platform-ui/review-controls.tsx:59`; label, boolean/mixed checked, boolean callback, optional disabledReason; transient ticks only |
| ReviewStatusChip | same:22; label, neutral/attention/error tone; no inferred approval |
| ReviewResultNotice | same:180; loading/empty/error, message/action; distinguish actual empty, truncated and read failure |
| Checkbox | `src/components/ui/checkbox.tsx:34`; Radix controlled mixed state; existing pw tokens |
| Input,Label,Button | same folder input:21,label:24,button:64; tokens already supplied; explicit button type |
| useStudioContainerView,packageLabel,studioErrorText | `src/app/unit-workspace/container-data.ts:32`; membership and existing labels/errors |
| readPackageProcess,newRequestKey | `src/lib/intake-client.ts:174,211`; status GET, UUID helper; private intakeCall is not a review transport export |

`MetadataFieldTable`, `FieldRow`, `CorrectionSubmit` are exported by `components/metadata/metadata-field-table.tsx:31`, but Save/Withdraw uses old overlays. Do not reuse its writer for P1. P1 sends all choices for one file once.

Membership uses `pending.package_id` against `StudioPackage.unit_id`, never label/path/container ID. Polling data and local drafts remain separate; same-revision reads must not clear edits/focus. Revision changes preserve the draft and block Send until explicit reconciliation. Start with no approval ticks; correcting removes acceptance of that field. Only proposal fields may be sent.

Preserve JSON types: `unknown`/JSON is not universally string; the existing metadata parser/formatter collapses some distinctions and is unsuitable as a general serializer. `identifier_person` needs its advertised raw-identifier target; `source_party:unresolved` needs raw_id. Preserve relevant/irrelevant/unmarked through one explicit three-state control. Extend intake types for actual E1 stage/pause/revision/relevance/decision/error fields; do not call legacy step an E1 stage.

Refetch pending on focus and immediately before Send. Freeze request body/key across double-clicks and ambiguous transport failures. If stored delivery fails, keep decision ID and retry `/api/review/decisions/{id}/send`, without a replacement body. Show403/409/422 beside Send. Refresh pending and package progress after applied delivery; retain success receipt when pending disappears. Never label a local draft independently read-back applied metadata.

Stable package/file/field keys and unique `useId` associations are needed because compact/expanded instances coexist. Keep edits in Metadata, no new drawer/modal/nested card shell or styling system. Polling must not move focus.

Parent reconciliation: the initial child map referred to G2 as pending; the independent backend audit confirms a new signed-in decision GET exists in source. Deployment remains separate. At13:18 Matt corrected that drafts are tied to a package; package ownership supersedes earlier workflow/file shorthand. File, source revision and workflow delivery coordinates remain nested under that package. Applies to created-work drafts as well as staged review choices; a workflow is not their owner.
