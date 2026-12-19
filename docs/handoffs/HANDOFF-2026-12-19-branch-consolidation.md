# Propria branch consolidation

Session: 01a28c7b-59b4-70b3-b0fa-b2a3d097893f
Date: 2026-12-19 Eastern

## Objective and rulings

The owner asked each active lane to finish its current work, commit and stop. The consolidation session owns the merges and stops after them. [TASK-345](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-345) holds the individual receipts. Engram conv_0yAWm-9VTfzzuGcPXiL99 preserves the owner messages verbatim.

## Verified source

All observed remote branch tips are ancestors of 2862390b115dda8938c9b8f3ec7a9b58f9cbf604. GPS PRs #52 and #58, People Discovery PR #59, Think, unified search, sentiment, storage reads, the vault package runner and the Geo release and TASK-344 follow-up are integrated. Release branches carrying already-current search, sentiment and storage code were merged while retaining newer main behavior. The Think merge kept the current gateway Compose. Geo uses the TASK-344 registry for both hosted operations and the reparse loader. The reconciled optional Google basemap, Seafile hook and vault SMS rerun require settings from the operator at build, runtime or invocation.

## DEAD / PIVOTED

See [DEAD-PIVOTED](../DEAD-PIVOTED.md) for earlier decisions.

## UNCOMMITTED

The parent audit found three independent Propria clones, registered worktrees, a standalone historical Container Studio buildkit and an independent SBV donor checkout. Source work from the Propria branches was consolidated. Private pre-sync receipts preserve exact workstation bytes outside Git. Windows rejected the original checkout fast-forward. The pre-sync bytes were restored, and an existing clean Propria-fresh checkout was fast-forwarded. The task contains the final local SHA readback. Worktrees with local harness data or an active assignment remain documented.

## BLOCKED ON OWNER / verification

No deployments or data changes were performed by this session. The GitHub workflow failure at run 50450020318 had no executed job steps. Source checks, ancestry and PR state do not verify the combined runtime. The distinct Geo and vault acceptance receipts remain with their lanes.
