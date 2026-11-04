# Docstore: how documents get from Git into the index — design for sign-off

> _Byline: Claude Code · Opus 5.5 · 2026-11-04. Status: **proposal, not approved.** Nothing here is built._
> Owner request, 2026-11-03 23:28 EST: "If we need a better way to transfer files, or an updater, or a
> transfer mechanism, or a CLI, then we need to design that." 23:31: Docstore "was supposed to be
> CocoIndex based … pull the examples from the CocoIndex website for applicable designs." 23:32: any
> CocoIndex version, "if we need to update, we can update."

## 1. The problem, measured

- **New docs never reach the index.** The worker reads a staged folder on ovh-files,
  `/data/probata/volumes/docstore-sources`, bind-mounted over `/app/docs` (`deploy/docstore.yaml`,
  since 2026-10-07/08). Nothing copies Git into it automatically. On 2026-11-03, 288 docs on
  `origin/main` were missing from it and 28 were stale (316 files, 4.3 MB), including
  `docs/agents/*.md` and the 2026-10-27 pivot folder. The last staging was about 2026-10-31.
- **Three feeders exist, and none works:**

  | Feeder | Origin | State on 2026-11-04 |
  |---|---|---|
  | Desktop live updater (`flow_docs.py`, `DOCSTORE_LIVE=1`) | owner order 2026-09-26: "queryable immediately, no commit" | not running; no scheduled task |
  | Staged folder plus nightly sync | Codex, 2026-10-07/08 | filled by hand only |
  | CLI `client.py sync --apply` (source plan/apply over MCP) | Codex, 2026-10-07 | connection fixed 2026-11-04 (`~/.propria/connection.toml`); still fails because the unselected ADR projection response is over the gateway's 1 MiB event limit, and numeric ADR selection cannot reach the 101 `adr:legacy_*` records |

- **Two writers are dangerous.** CocoIndex deletes target rows for anything a run does not declare
  (programming guide, "When no longer declared"). The desktop updater and the server sync are two
  writers to one app, so either can retract the other's documents.
- **The nightly failure is a separate bug, already fixed** (`01713cbfc`, `547acc4ae`): the health
  check's orphan query outgrew the SurrealDB SDK's 30 s reply limit. It deploys with the 08:15 UTC
  nightly rebuild; not yet seen live.

## 2. What CocoIndex offers (research 2026-11-04, cocoindex.io docs and the examples repo)

- Current release 1.1.0 (2026-11-01); Docstore pins 1.0.21. Upgrading is a small step and brings
  the 1.0.24 fix for long Linux updates hanging on the LMDB lock, plus SurrealDB and localfs key fixes.
- No Git source connector exists, and no official Git recipe. Sources: localfs (the only one with a
  file watcher, `walk_dir(live=True)`), S3-compatible and Azure (rescan only), Google Drive, Postgres,
  Kafka/Iggy, OCI.
- Two run modes: one-shot `update_blocking()` and live `update_blocking(live=True)`. State lives in
  one LMDB database per app; one process should own it.
- The closest official shape is the code-embedding examples: `walk_dir` over a checkout.

## 3. Options

**A. The server pulls Git (recommended default)**
- A docs-only checkout of `Cursedpotential/propria` (the seven registry roots) lives on ovh-files and
  is the folder the worker reads, replacing the hand-staged `docstore-sources`.
- On each GitHub push to `main` (webhook), or a short poll of `git ls-remote`, the worker runs
  `git fetch && git reset --hard origin/main` on that checkout, then one CocoIndex `update`.
- Gitignored extras keep coming from `tools/push-local-docstore-sources.py` into `/extras`.
- Retire the desktop live updater and the hand staging. The CLI stays as a manual override only.
- For: Git is the one truth, one writer, nothing on the desktop, smallest code change.
- Against: only committed and pushed docs are indexed, which **reverses the 2026-09-26 "no commit
  needed" order**. Only the owner can decide that.

**B. Same as A, with CocoIndex live mode**
- The worker runs `walk_dir(live=True)` over the checkout and never exits; `git pull` alone triggers
  indexing.
- For: no explicit update step.
- Against: depends on file events crossing the Docker bind mount, which is unproven here; a
  long-running process is harder to observe than one run per push.

**C. Desktop live updater (the 2026-09-26 order)**
- `flow_docs.py` with `DOCSTORE_LIVE=1` runs at logon as a Windows scheduled task (an approved desktop
  indexer). The server-side sync and staged folder are retired.
- For: a saved file is searchable in seconds, drafts included.
- Against: indexing stops when the desktop is off; uncommitted drafts become searchable; the desktop
  checkout is often behind `origin/main` (about 57 commits on 2026-11-03).

## 4. Work for the recommended option (A)

1. Upgrade CocoIndex 1.0.21 → 1.1.0 in `deploy/docker/docstore/requirements.lock`; run one live full
   sync and confirm the CDC attribution check passes.
2. Replace the `docstore-sources` bind mount with a Git checkout volume and a small fetch step in the
   worker's run (`scripts/docstore/worker_sync.py`), keeping the registry's root and exclusion rules.
3. Add the push trigger: a GitHub webhook to the worker API (`/runs`), with the nightly run as the
   fallback.
4. Retire the desktop live-updater instructions in the `propria-docstore` index skill, and the
   hand-staging notes in `deploy/docstore.yaml`.
5. Fix the CLI for manual use: page ADR projections by ID (needs a small server action that returns
   ADR ids, numbers and hashes only) and resolve numeric selectors for `adr:legacy_*` records.

Steps 2 and 3 touch `deploy/`, which propria-5c owns on branch `claude/charming-keller-5cs88s`;
coordinate before building.

## 5. Decisions needed from the owner

1. Indexing trigger: **commit-and-push (A/B)** or **save on the desktop (C)**?
2. If A/B: webhook on push, or a poll every few minutes?
3. Upgrade CocoIndex to 1.1.0 as part of this: yes or no?

## What this proposal adds that the owner did not say

- Treating the choice as save-versus-commit, and recommending A.
- The webhook trigger, the nightly fallback, and keeping the CLI as a manual override.
- The new server action for ADR ids in step 5.
