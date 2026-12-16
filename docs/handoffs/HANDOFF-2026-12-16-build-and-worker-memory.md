# Linode and Hetzner deployment handoff

Session: 01a22d7b-ddf9-7e92-aa5f-d2c962b8573b

- **DEAD** — The OVH build suggestion is withdrawn. The old Windows Git archive export also changed line endings. Do not deploy its two outputs.
- **PIVOTED** — BuildKit compiles tracked Git blobs on Hetzner. Linode verifies the input manifest and assembles the existing private runtimes.
- **RULINGS** — The owner wants a plan first, isolated builds, weighted Temporal scheduling, then bounded RAGFlow retrieval. Use live checks, Stele and Engram. The authorized hosts are Linode and Hetzner.
- **UNCOMMITTED** — The shared Windows checkout has independent work and is behind main. Only explicit remote-parent commits from this lane are release inputs. Check main and this task's latest receipt before acting.
- **BLOCKED ON OWNER** — None at the last update.

## Objective and restart

Keep the approved claim readable while reducing memory pressure from builds, overlapping work and bulk message reads. The [deployment plan and receipts](../planning/2026-12-16-build-and-worker-memory.md#checkpoints) carry the current step, command references, measurements and rollback points. Read them together with [TASK-328](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-328) and Engram `conv_SIERB5uEw7YHOfuSU_z95`. The [operator guide](../../modules/Probata/probata/deploy/builds/README.md) covers both components. If a deployment loses contact, inspect the existing deployment ID and runtime image before doing anything else. Preserve the original approval and source data.

## Verified stopping point

The three ordered stages are live. Read the final receipt in the linked plan. The previous runs have completed. No further approval, extraction, deployment or case mutation is pending for TASK-328. A later source change needs a new build of each affected component before release. Avoid extrapolating the reduction in text transfer to whole-worker RAM. Track the Linode disk warning separately and preserve rollback assets.
