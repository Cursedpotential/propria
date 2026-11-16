# F2A independent source review

Research `/root/donor_audit`; persisted by Codex · GPT-6.1 Sol · 2026-11-16. Source-only inspection of package-activity.tsx,package-process-panel.tsx,retained-context.tsx,review-time.ts and bounded shared-hook/engine reads. Child made no edits or runtime calls.

Three findings were reported, then fixed by root before the release check:

1. Closed mixed runs with held_brain_stages_off and failed/error files fell through to Completed with issues because Held required no failures. Keep held count visible when issues coexist. Brain-off files retain their held stage even when aggregate run closes.
2. P1/P2/P3 waiting stages received the active-work indicator because only Brain-off hold was excluded. Pause/awaiting stages must be distinguished from active work. A no-reader held/paused row must say Held/Waiting rather than In progress.
3. Compact Activity omitted legacy context_products_error although expanded shared table showed it. Preserve that actual error in both views.

Positive source findings: actual selected-container membership controls run references; progress package ID is checked before rendering. No identified run does not claim never processed/completed. Activity starts nothing. Full data.members preserves legacy members without file_key; stage falls back to step. E1 stage takes precedence over verified parsing so a waiting file is not marked finished. Membership/pending/progress/run/reminder errors are visible. Existing reader links preserve package/occurrence/version/generation and disappear when pins are incomplete. Activity is independent of retained-output loading/error. Waits use observed read time and retain original timestamps, not an invented server clock.

Root applied the three fixes and checked exact source in the existing VPS devbox. Real legacy progress/source navigation were checked in the built artifact. No actual E1 waiting/held run was available; those states remain source-reviewed rather than live accepted. See the F2A receipt.
