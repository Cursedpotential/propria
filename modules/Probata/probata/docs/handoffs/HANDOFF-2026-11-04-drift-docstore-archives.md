# Handoff 2026-11-04 — drift audit, Docstore fixes, server archives, Temporal archive-sync

> _Byline: Claude Code · Opus 5.5 · 2026-11-04. Session "Propria/SurrealDB knowledge digest plan" (local, [5748a4]).
> A summary with pointers; the facts live in the commits, `modules/Consignatio/docs/LOG.md` and the design doc._

## Lane and coordination

- Lane: Docstore (`modules/Probata/probata/scripts/docstore`, its indexing) and dev-environment tools (ccc, sq.py, the
  propria-docstore client CLI, Temporal archive-sync).
- Cloud coordinator **propria-5c** (session_01Y32DFrrZ2sH9njyd2GoCwz, branch `claude/charming-keller-5cs88s`, PR #49).
  Reach it with SendMessage to `propria-5c` (ListAgents ref [0689a0]; listed as "PreCompact hook script error" until
  2026-11-04 06:10 UTC); its replies arrive directly. Check with it before touching `deploy/` (in general on its branch), `deploy/b2-mount`, `deploy/observability`,
  `deploy/docker/devbox`, tool-gateway, `engine/acquisition`, `engine/toolgateway`, or the Workbench Sources screen.
  `deploy/temporal/archive-sync/` is mine. Tell it before deploying `deploy/docstore.yaml`.
- Local coordinator **dot-coordination-relay** (SendMessage to its uds address). SuperIndex chat owns
  `casebible/tools/server_archive_manifest*` and `si.si_server_archive_manifest`.

## Done (all pushed)

- Hooks re-enabled in `~/.claude/settings.json`; ccc reinstalled from the private fork, guard hook
  `~/.claude/hooks/ccc_fork_guard.py`; ccc search verified (fork `ed35c92`).
- Docstore nightly-sync health-check fix: `01713cbfc`, `547acc4ae` (deploys with the 08:15 UTC nightly from `main`).
- `sq.py` cross-drive crash fixed: `fb6f69f68`. Glossary (Synapse, Kuzu, FalkorDB): `5cabe42c7`.
- Untracked planning docs committed: `e49bf0c2c`. Router pointer and memsearch "current authority" note replaced.
- ovh-files archives moved to B2 and removed: `da0adcdcf` (LOG entry), tools `99a863015`.
- Docstore client CLI connection: `~/.propria/connection.toml`.
- Docstore git-sync design, proposal only: `docs/planning/docstore-git-sync-20261104/DESIGN.md` (`ff698d02d`).
- Owner rule recorded in `~/.claude/AGENTS.md`: no archives on servers.
- Coolify descriptions for `surreal-case` and `surreal-docs` corrected (the HTTP 500 was Coolify's varchar(255)
  description column); coolify-write now refuses a description over 255 characters (propria-plugins `9d84ab9`).

## In flight — resume here

1. **Temporal archive-sync into Coolify** (agreed with propria-5c). Compose committed on `claude/charming-keller-5cs88s`:
   `modules/Probata/probata/deploy/temporal/archive-sync/temporal-archive-sync.yaml` (`18d0c7c69`). Next:
   create the Coolify app on ovh-files like `surreal-intake-backup` (private-github-app, base `/modules/Probata/probata`,
   compose `/deploy/temporal/archive-sync/temporal-archive-sync.yaml`, branch `claude/charming-keller-5cs88s`,
   auto-deploy off); verify the first run in `/mnt/b2/backups/temporal-archive/events.jsonl`; only then disable and
   remove the host units `temporal-archive-sync.{service,timer}` and `/opt/propria/temporal-archive-sync.sh`, and
   delete the host-unit files from `deploy/temporal/archive-sync/`. Worktree: `_worktrees/temporal-archive-coolify-20261104`.
2. **Check the 08:15 UTC Docstore nightly** (`docstore-run-list`): the first run with the health-check fix.

## Waiting on the owner

- Docstore indexing trigger (DESIGN.md options A/B/C; A recommended), CocoIndex 1.1.0 upgrade.
- Whether to split the shared SurrealDB container (12 namespaces, one restart stops all apps).
- SurrealFS for Docstore and the SurrealDB 3.3.5 upgrade (plan only).
- What PostgreSQL holds (journaling only vs metadata plus unit membership); where the Superindex lives.

## Known open problems

- Docstore CLI full `sync` fails: the unselected ADR `projections` response is over the gateway's 1 MiB SSE limit, and
  numeric ADR selectors cannot reach the 101 `adr:legacy_*` records (`scripts/docstore/adr.py` `selection`).
- ccc catch-up logged 8 "ownership transfer" errors; some files may be missing from the index.
- Local `pg_service.conf`/`pgpass.conf` point at dead port 5434; the catalog is on 5433.
