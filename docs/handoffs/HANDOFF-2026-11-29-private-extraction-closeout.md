# Propria workspace and private extraction closeout — 2026-11-29

## DEAD, PIVOTED, RULINGS

- SuperIndex remains retired. Holdings owns the replacement discovery interface. See `docs/DEAD-PIVOTED.md`.
- The owner directed that real extraction artifacts stay out of versioned source and that any repository-local copy be Git-ignored. The established `/_private/` rule and the exact legacy-path rule cover the two locations. See commits `48272a597` and `a7a6c0808`.

## UNCOMMITTED, BLOCKED ON OWNER

- The case bundle is local data under `_private/extractions/manual-example-20261124/`. No Git commit is appropriate for its contents. Concurrent changes in the original worktree belong to their existing lanes.
- No owner action remains for this relocation. TASK-74 owns canonical checkout recovery.

## Verified outcome

- Moved the intact bundle out of `docs/planning/intermediate-intelligence-20261113/manual-example-20261124/`. All 40 file hashes matched before and after the move. Git reports the destination ignored and neither path tracked.
- GitHub rejected the original non-fast-forward push. Canonical checkout recovery is recorded under [TASK-74](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-74). The mixed checkpoint `f5ded3b57` survives at the local recovery ref `refs/recovery/canonical-checkout-20261129-f5ded3b57`. Its ancestry is excluded from GitHub main. Keep the recovery ref local.
- The earlier Docstore work was already committed and its verification is recorded in [the Docstore sync handoff](HANDOFF-2026-11-28-docstore-full-sync.md). That receipt covered unchanged-source verification on November 28. Subsequent Docstore work belongs to its existing tasks.
- Engram closeout `conv_w8bVyFxwNUTAxnFmNQoTi`. Use the ignored private path for this bundle and canonical Git for source and documentation.
