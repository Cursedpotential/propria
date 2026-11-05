Sources live-subscription reconciliation — 2026-11-05

Requested check: reconcile smoke/studio-intake.contract.test.mjs:178 with the new retained Sources shell before changing the test.

Source inspection confirms the shell owner has already changed page.tsx SourcesView to accept active, call useSourcesLive(active), and remain mounted inside a hidden module panel after its first visit. The test is concurrently changed to require useSourcesLive(active) and active={expanded === "package"}. This lane did not edit that test or shell. The new assertion matches intended active-only streaming while preserving mounted selection/draft state.

Remaining correctness gap: src/components/studio/use-sources-live.ts closes EventSource when enabled becomes false. On reactivation it creates a fresh EventSource but does not invalidate Studio/catalog queries immediately or on open. It only invalidates after change events or a status event explicitly carrying resync:true. The shared QueryClient disables window-focus refetch and uses staleTime 30000; a retained observer becoming visible is not a remount. Therefore this source does not guarantee missed-update recovery after a hidden interval. Do not claim freshness solely from the updated regex assertion. Required follow-up: refresh authoritative Studio/catalog reads on activation and successful stream connection/reconnection, without altering assembly draft, staged request or selected source; verify real hidden-update-return behavior on the existing VPS.

Readiness: previous exact cf99 source passed build/lint/Storybook with smoke 252 pass/3 fail/8 skip; those receipts do not cover the concurrent shell. New shell/test edits remain owned by the design lane and need their own combined checks. This check made no application or test edits and ran no desktop tests.

API dependence: deployed membership enumeration previously returned 404; real selection/Stage/Accept/reload/conflict remains unverified until coordinated backend availability. Derived workspace/catalog/index projections and separate placement integration still require verified bindings. No push, deployment, membership write or physical move occurred.

This finding is recorded in the shared Sources handoff; no outbound chat message was sent.

## Bounded correction candidate

The Sources lane now owns the correction in components/studio/use-sources-live.ts. It invalidates Studio/catalog read queries immediately on activation, including without EventSource support, and on every native EventSource open (initial connection and reconnection). Existing status resync and debounced change handling remain. Cleanup removes the open listener. No assembly, selection, staged command or request-key state is written.

Focused browser check: deploy/workbench-audit/sources-live-refresh.mjs, using the existing sources-membership.mjs auth/CDP/read-only proxy helpers. It checks retained panel identity, local unsaved name draft, source parameters and command-storage identity across hide/reopen; observes both actual API query families; disconnects only its audit-owned proxy stream to check native reconnect/refetch. Actual external-record mutation plus populated membership draft remains a separate unverified case; no fabricated API response or membership state is injected.

Candidate web snapshot: 676265407183441d5151cec8a750c2f119483bf48feae8a2a69e9b37b413defa, 647 files, 5256281 bytes. Captures the current concurrent shell as well as this hook. Existing snapshot extraction and test logs remain preserved. Automatic approval review rejected transfer of this changed payload because prior human approval specifically named the 636-file snapshot. An approval question for this exact updated candidate is pending. No transfer workaround or desktop test was attempted.

Owned application path: modules/Probata/probata/modules/workbench/web/src/components/studio/use-sources-live.ts. Owned verification paths: modules/Probata/probata/deploy/workbench-audit/sources-membership.mjs and sources-live-refresh.mjs. Shell, shared smoke assertions and original source memberships are untouched by this lane. Required candidate gates and browser checks remain pending transfer approval; do not call this fix tested or deployed.
