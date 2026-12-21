# TASK-316 continuation · Timeline person keys and discovery time

Session: 01a29793-5e8b-7f20-8e77-03c6e2ab15cc · Codex · 2026-12-21

- **DEAD** — None.
- **PIVOTED** — Continue on the existing Workbench release branch and compiler, preserving the concurrent contextual-search release.
- **RULINGS** — Use the existing Timeline and Graph. Verify one real dated event and a separate undated claim at their exact originals before starting TASK-318.
- **UNCOMMITTED** — None for this slice. Other lanes have ongoing edits in the shared checkout.
- **BLOCKED ON OWNER** — No new design choice is required for the patch. Full acceptance needs an already authorized dated event with an exact source anchor. Live dated Timeline and its API currently return no events. The extraction lane independently confirmed zero published events and reported its first event candidates still require owner review.

## Source and live readback

[TASK-316](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-316) is claimed and in progress. Main commit `2207d887c51cd3d10b44514cceb1da4e1ca9542e` adds UUID-style person keys while preserving legacy keys, binds the discovery axis to the stored discovery time, and keeps undated claims defined by unknown occurrence. Workbench shares the axis with Graph and preserves it in explicit URLs. The scoped diff passed standards and spec review. Four Python modules passed syntax validation on the Hetzner devbox.

On the serving release, open Claims → Undated only → Open exact chat passage. The original loaded, and all 775 characters matched the displayed claim and the versioned citation interval. In the existing Timeline, unfiltered dated events showed No items. The deployed event API returned 200 with zero rows. The pre-release discovery endpoint still returned 422. The earlier graph readback is in [the assignment 05 receipt](HANDOFF-2026-12-21-propria-05-live-readback.md).

## Release checkpoint

Coolify's last confirmed running Workbench source was `15946335f`. The preceding contextual-search release `8da8ab9e2` initially failed compiled-input verification because its image did not contain the new source file. Its subsequent compiler run was observed producing its exact archive. Compile admission belongs to the shared Hetzner lock and 3,000 MiB free-memory bound. Linode delivery needs the existing authorized route. The local default SSH identity was rejected. No compiled-image pin or running service was changed by this slice.

The reviewed seven-file patch was applied to a local release commit `b2a9daadc90ae0ca7fe96f03a4d61e3587d29d7b`, based on `8da8ab9e2`, without changing the shared checkout or pushing the deployment branch. Recheck the active deployment branch before choosing the final release commit. Use the exact compiled inputs and repeat the subject-scoped place read, discovery window and two browser source reopens against the resulting release. Keep TASK-316 open and TASK-318 untouched until the dated event gate passes.
