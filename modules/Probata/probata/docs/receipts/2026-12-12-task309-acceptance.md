# TASK-309 full checks and live acceptance

Date: December 12, 2026. Session: Codex `01a1e504-2443-74e2-bf4c-3c57a81257b0`.

Owner instruction: finish T1 including the failing checks and live verification, then resume existing T2; commit and push each finished piece, update Stele, no new worktrees. [TASK-309](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-309) and [DOC-320](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-320) retain their original scope.

## Full gate — passed

Existing Linode devbox `propria-devbox-devbox-1`, source directory `/home/kasm-user/work/Propria`.

| Command | Observed result |
| --- | --- |
| `npm run lint` | Exit 0, zero errors, 45 existing fast-refresh warnings. |
| `npm run format:check` | Exit 0, all matched files formatted. |
| `npm run smoke` with the existing production build heap setting (1024MiB) | Exit 0; TypeScript/Vite build passed; 307 tests, 299 passed, zero failed, eight existing conditional browser checks skipped. No skip or test deletion was added by this work. |
| `npm run build-storybook` | Exit 0. |

The 23 prior failing checks were reconciled individually against source and existing decisions, rather than waived. [Group A review](../../../../../docs/reviews/antigravity-recovery-20261212/T1-CHECKS-A.md) and [Group B review](../../../../../docs/reviews/antigravity-recovery-20261212/T1-CHECKS-B.md) record each disposition. Each agent independently reviewed the other's changes. Coverage for source/version pins, selection independence, current routing, review bindings, receipt meaning, original attachments and complete token parity is retained. The exact menu dimensions are the recorded implementation of the owner's compact-menu direction; original reviewed token bytes remain preserved.

Four formatting-only files were separately committed as `4771c6e97`. No application runtime behavior or Geo implementation was changed by that formatting increment. The previously recorded baseline gate failures are superseded by this full passing run, while their original logs remain intact.

Evidence: existing devbox `/home/kasm-user/work/task309-finish-{lint,format,smoke,storybook}.log` and matching `.exit` files. The initial narrow two-test rerun also passed. An existing devbox Git fast-forward rejected legacy line-ending differences; its patch and original checked archive were retained, and the exact committed source archive plus scoped overlays were copied into the same existing directory. No Git reset, new checkout, branch, worktree or parallel application was used.

## Live verification

Pre-release inspection used the existing Chromium headless shell and bounded CDP pipe transport on the VPS. Actual authenticated production reads returned seven Cells and three SMS tables, without writes, JavaScript exceptions or failed HTTP responses. This was preliminary readback of the prior release, not acceptance of T1.

Production release and the actual post-release desktop, narrow layout, source/navigation, clipboard and package-chat-context checks remain to be recorded here before TASK-309 is closed. No mock server or synthetic case record is part of the live verification.
