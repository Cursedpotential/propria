# TASK-309 recovered interface patch

Agent: `recover_t1`, GPT-6.2-Sol. Date: December 12, 2026.

## State as recovered

The existing patch implements most approved F1–F7 changes across eight `unit-workspace` source files and `smoke/unit-workspace-remediation.contract.test.mjs`. TASK-309 was still in progress, and no scoped VPS or deployed acceptance receipt was found.

The source audit found:

1. `workspace-summary.tsx` still rendered `MediaSummary` after its definition was removed. Its branch was already unreachable behind the unwired section handling.
2. The smoke assertion forbidding a location replacement invocation also matched a newly added explanatory comment.
3. The new desktop overview-height selectors outranked mobile overrides, retaining fixed heights at narrow widths.
4. The mobile navigation toggle's later 32px rule overrode the intended 44px target.
5. Canonical native pins clear legacy query parameters. A pin check using only legacy parameters therefore allowed a pinned source to exit to SBV even though existing in-shell readers support that pin.
6. The new clipboard button ignored unavailable access and unhandled rejection. The existing Origin UI `useCopy` hook already handles both and cancels timers.

## Bounded repair

The worker removed the dangling branch, corrected the source assertion, preserved explicit native selections and invalid pins in the shell, reused the existing clipboard hook with visible accessible feedback, repaired mobile height specificity, and preserved the coarse-pointer targets. It retained Antigravity's approved layout, rail grouping, disclosure, source cues, alert styles, terminology and package chat context.

Only the eight existing dirty source files and the existing untracked smoke contract were changed. The worker ran `git diff --check`; it did not run builds, tests, a browser, a server or a commit. The parent owns verification in the existing Linode devbox and actual deployed acceptance.

## Exact recovery scope

Under `modules/Probata/probata/modules/workbench/web/`:

- `src/app/unit-workspace/analysis-graph.tsx`
- `src/app/unit-workspace/analysis-timeline.tsx`
- `src/app/unit-workspace/container-summary.tsx`
- `src/app/unit-workspace/page.tsx`
- `src/app/unit-workspace/workspace-chrome.tsx`
- `src/app/unit-workspace/workspace-sections.ts`
- `src/app/unit-workspace/workspace-summary.tsx`
- `src/app/unit-workspace/workspace.css`
- `smoke/unit-workspace-remediation.contract.test.mjs`

The package already defines lint, formatting, build, smoke and Storybook commands. Browser Back, exact source preservation, clipboard feedback and rendered responsive geometry require actual application checks; textual smoke assertions alone do not prove them.
