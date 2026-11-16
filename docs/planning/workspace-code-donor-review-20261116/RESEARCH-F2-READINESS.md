# F2–F4 frontend read-contract readiness

Research: `/root/historical_inspiration`. Persisted by Codex · GPT-6.1 Sol · 2026-11-16. Source534855f85 plus current uncommitted F1 hook/client. No edits/project runtime commands by child. Paths relative to `modules/Probata/probata/` unless stated.

## Eligible F2A increment

| Integration point | Current source | Minimal wiring |
|---|---|---|
|Container Activity,compact/expanded|`modules/workbench/web/src/app/unit-workspace/retained-context.tsx:22–24,61`;summary412;page265|Independent workflow child alongside Metadata wrapper. Existing intermediate-overview loading/error must not hide process reads. Replace static inferred stages|
|Actual package/run membership|`components/review/use-package-reviews.ts:35–79`|Use membership,runs,progress,pending; refs from package URL pins and actual matching pending runs|
|Complete per-file list|hook63–69,intake-client51–70|Render progress.data.members after package-ID verification. hook.files deliberately omits legacy rows without file_key; do not use it as Activity's complete file list|
|Shared process table|`components/intake/package-process-panel.tsx:13–49,85–98`|Extend PackageProcessMembers once: E1 stage else legacy step,pause,waiting,error,decisions; retain format/route/count/B2version and exact source links|
|Existing package view|`components/units/unit-process-progress.tsx:14–33`;panel65–118|Already mounts shared panel. Preserve native ChatGPT routing and explicit Process; Activity remains read-only|
|Query refresh|hook56–60,panel70–72,use-polled-run10–25|Same intake-package-process/package/workflow key. Reuse Query polling; no start on mount or new polling framework|

memberIsTerminal currently treats parsing step verified as whole-file finished. With E1 stage, terminal dispositions are committed,ended_at_parse,failed,cancelled; ended_at_parse is not success of later work. held_brain_stages_off is held, not complete/failed. Preserve legacy fallback. Include stage_error in error sort/count/styling and reminder_error at package level. Preserve actual membership/pending/progress errors,truncation,unresolved queries,no members and no identified run. No known URL or matching pending run does not establish completion.

Intake's existing progress reader verifies package ID and transports E1 fields unchanged, adding Temporal status/poller count. Handler is `modules/Consignatio/Intake/backend/src/casebible_index/investigation/package_process.py:515–575` relative to monorepo root.

## Read contracts and blockers

|Phase|Actual source position|Remaining prerequisite|
|---|---|---|
|F2B chunk review|G1 closed in source: `/api/review/runs/{workflow_id}/chunk-plan?file_key=&plan_ref=[&revision=]` returns lossless plan+plan_revision+workflow_id,409onfile/revision mismatch. DecisionGET also registered; plan_routes94–139,api/main95–97|Client plan binding not yet built; source availability is not deployment. Real P2 plan/readability needed. created_work correction still has undefined target/value validation; no control until defined(F2handoff108,138)|
|F3 held candidates|Pending/candidate-decision routes exist. Brain GET `/v1/review/held` and `/v1/documents/:id/held` exist at `modules/forks/inite-brain/src/documents/review.controller.ts:141–210`|No registered Platform proxies for those reads found. No batch_key→Brain document/candidate-ID mapping or Conflicts queue read. P-m/P-n/P-o; never derive IDs or call Brain directly from browser|
|F3 other prerequisites|Handoff requires deployed Brain hold,owner-authorized ingest,worker-served S3c/S4/S5,span-correction shape. Activity declarations reviews_types46–51 still say no worker serves them; scoped temporal search found no named implementation|Backend owner must establish current implementation/deployment. This child did not re-audit old approver-ordering defect or declare dated defect claims current|
|F4 work products|No B11 row/horizon read contract found in registered routes. Publication `/views` at intermediate_routes253–257 renders older IntermediateBundle/render_living_views|Need WP1/WP2/WP5 Brain-fact read routes,source locators,kind/stage/review fields,discovered_at<=horizon and committed P3 data. WP3 placement/old-view fate remain owner decisions|

Brain's current checkout includes the full `modules/Probata/probata/modules/forks/inite-brain/` prefix; older handoff shortened it. Bounded next work: F2A shared stages and Activity; F2B source plan binding eligible with explicit live prerequisites. F3/F4 decision POSTs and old summaries do not supply missing datasets.
