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

### First production run and follow-up

Coolify deployment `dgyizvfe0dyuucuot5psuvrf` finished at `cd62a97f03c8d21ce98a7dcb14a76193f20f26d6`. Actual production browser checks proved two columns with the chat dock open at 1440px, three with the dock collapsed, one at 430px, a 44px mobile navigation toggle, same-tab Messages → SBV and Browser Back, Package ID in chat context, retained four-part source pins, exact catalog-version clipboard content with announced feedback, and the Timeline filters without horizontal overflow. The read-only run sent no writes and recorded no JavaScript exceptions. Private evidence is in existing devbox `task309-live-details/` and the earlier layout captures.

The run also exposed a Package reader-discovery HTTP 500. The live source resolver still selected B2; the account denied access. The owner reconfirmed the already-approved Google Drive / new-server object store / local recovery direction. Restoring B2 is not a dependency to request from the owner. [Current storage decision](../../../../../docs/decisions/2026-12-11-google-drive-source-recovery.md) and [existing cutover frontier](../handoffs/HANDOFF-2026-12-12-sms-drive-cutover.md) govern that work. The selected ChatGPT package also reached a Claude-shaped reader-discovery route; that probe supplied no displayed count. Recovery of the ZIP alone does not establish reader compatibility.

A separate wide-layout cascade defect was found: the two-card row modifier preceded the equally specific row definitions, which overrode its two equal columns. The existing modifier was moved immediately after those definitions. No new dimensions were introduced. On the exact updated source, format, full smoke/build (299 passed, zero failed, eight existing skips) and Storybook passed again; logs are `task309-pair-{format,smoke,storybook}.log` with exit 0. The live two-card width check remains pending deployment of this follow-up.

### Reader correction — full gate passed

`PackageNextStep` no longer probes arbitrary ZIPs through the Claude-only split reader. The existing validated Claude detector retains its native reader link. Completed AI members use `memberReaderParams` and the existing Context reader with their actual Package, occurrence, version and generation IDs. [Reader and placement analysis](../../../../../docs/reviews/antigravity-recovery-20261212/STORAGE-READER-BOUNDARIES.md) records the boundaries. The exact changed source passed format, lint (zero errors, 45 existing warnings), full build/smoke (299 passed, zero failed, eight existing skips), and Storybook in the existing devbox. Logs are `task309-reader-{format,lint,smoke,storybook}.log` with exit 0. Final deployed browser acceptance remains pending.

## Final production acceptance — passed

Coolify deployment `py465fcm3ilyhmpid4l3sngb` finished at **21:07:46Z** on commit **`355533790030e9082c813a188e1fe4d3379a93a4`**. The actual production browser completed all **20 steps** at **21:09:35Z**, exit 0: overview; disclosure open/close; equal full-width two-card row at 1920px; two columns with dock open and three with it closed at 1440px; dock restore; single-column 430px layout with 44px toggle and navigation open/close; desktop return; same-tab SBV; Browser Back; Package chat context; exact pinned provenance; full-version clipboard and announced feedback; pinned overview and Messages navigation; Timeline filters; and populated real source-pinned Context records.

The run observed **487 requests, zero failed HTTP responses, zero JavaScript exceptions and zero writes**. Live Cells and SMS tables returned HTTP 200 with seven and three items respectively. The prior speculative ChatGPT/Claude read failure is absent. Actual wide and narrow screenshots were independently inspected; private evidence stays in existing devbox `task309-live-final/` and ignored workstation recovery scratch. Browser checks use actual production endpoints and retained source data, with no mocks or synthetic fixtures.

TASK-309's original interface acceptance is satisfied. Claims/Timeline publication and the downstream backend tasks retain their existing sequence; this receipt does not claim populated typed publication or a completed source-processing/storage migration. [Operational storage and original-byte recovery](../../../../../docs/receipts/2026-12-12-operational-storage-recovery.md) records the separately verified Linode work and remaining Studio/Drive binding.
