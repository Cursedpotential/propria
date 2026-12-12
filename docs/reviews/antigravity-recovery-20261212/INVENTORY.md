# Existing checkout and infrastructure inventory

Agent: `recovery_inventory`, GPT-6-Luna. Date: December 12, 2026. Read-only inventory.

## Checkouts

`git worktree list --porcelain` identified the existing main checkout and seven other registered checkouts. All seven non-main checkouts returned clean short status. No new checkout was created, and none was reset, cleaned, stashed, deleted or moved.

Main contains several groups of uncommitted work. The T1 frontend and T2 schema/SDK/helper groups correspond to the current DOC-320 plan. The Logto DCR patch and three Hetzner compose files correspond to DOC-319's prepared phase 4 work. Root agent/session artifacts, AI-export ELT changes and separately owned SMS work were not attributed from filenames alone and must not be broadly staged.

## Antigravity notes

The three most recently modified Antigravity brain directories were inspected for task, implementation, walkthrough and checkpoint notes. None contained the usual task/walkthrough files. The `c8ff1023-298d-4452-8342-ff303c2c0077/reconciliation-plan.md` artifact describes the T1/T2 source groups but predates current main. Its own audit status does not claim code completion or live verification. No scoped Markdown checkpoint in the inspected generated/scratch locations supplied stronger verification evidence.

These local notes are discovery evidence. Current Stele DOC-320, its ten tickets, Engram `conv_SpQjendwAS9iaBrT7ooCE`, and the scoped current repository contracts govern continuation. Topic correspondence does not prove individual file authorship.

## Infrastructure readback

Read-only `hetzner-ts` Docker inventory showed the existing Coolify controller/core, proxy and Coolify MCP containers. No auth-pg, Dragonfly or Logto container was present, running or stopped. Therefore the three local Hetzner compose files are prepared source, not evidence that DOC-319 phase 4 is deployed. No matching remote task/test directory was found in the scoped Hetzner search.

The parent separately verified current Linode access and found the existing `propria-devbox-devbox-1`, `/home/kasm-user/work/Propria`, and `/home/kasm-user/work/task310-t2`. All execution continues through those existing resources. The inventory agent made no changes and ran no builds or tests.
