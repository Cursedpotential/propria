# Docstore: how documents reach the index from Git and from the desktop

> _Byline: Claude Code · Opus 5.5 · 2026-11-04. Status: **option D approved by the owner 2026-11-04 02:12 EST**
> (he first picked E, stopped it, then pasted D's description with "for the same file, the desktop copy wins").
> Not built yet; build order in section 7._
> Owner, 2026-11-03 23:28 EST: "If we need a better way to transfer files, or an updater, or a transfer
> mechanism, or a CLI, then we need to design that." 23:31: Docstore "was supposed to be CocoIndex based …
> pull the examples from the CocoIndex website for applicable designs." 23:32: any CocoIndex version, "if we
> need to update, we can update." 2026-11-04 01:29 EST: it should "pick up both from git and from the local
> store. That was kind of what it was supposed to do. The whole idea about using CocoIndex was that it would
> detect any changes in the local storage and push it out."

## 1. What the owner has said (history checked 2026-11-04)

Searched: Claude session logs (DuckDB), Codex rollouts, Engram, memsearch, Docstore memory and ADRs.

- 2026-09-26 23:56 UTC, rejecting a git-only server design ("any change becomes any commit"): "You don't
  always commit, and I want the … decisions immediately. We can use an API to … embed. The application can
  run … locally without embedding locally." The local live indexer was made a required dependency of the
  `propria-docstore` skill.
- 2026-09-26 23:52 UTC: "nothing gets embedded locally. It stays local, it doesn't get embedded locally."
- 2026-09-26 ~21:08 EDT: the indexer runner is separate from Docstore ("the indexer could be for more than
  just this project"); ".vigil sure go" (state in `~/.vigil/indexes/<name>/`, first index `propria-docs`).
- 2026-09-26 22:24 UTC, after 24 docs existed only in the Docstore copy: "fix this so it doesn't happen, or
  make sure that it gets caught. And resynced properly." Origin of the rule that nothing is retracted unless
  named.
- 2026-11-04 01:29 EST: both Git and the local store, CocoIndex detects local changes and pushes them out.
- Not found: any owner approval of the server staged folder plus nightly sync (Codex, 2026-10-07/08), any
  statement on what happens while the desktop is off, or on which copy wins when Git and the desktop differ.

## 2. The problem, measured

- **New docs never reach the index.** The server worker reads a hand-staged folder on ovh-files,
  `/data/probata/volumes/docstore-sources`, over `/app/docs` (`deploy/docstore.yaml`). On 2026-11-03, 288
  docs on `origin/main` were missing from it and 28 were stale; 362 files exist only on the server side.
- **The desktop live indexer is not running.** `flow_docs.py` with `DOCSTORE_LIVE=1` (`walk_dir(live=True)`,
  `update_blocking(live=True)`) exists; no scheduled task or Vigil runner starts it.
- **Two writers to one CocoIndex app would fight.** CocoIndex retracts target rows for anything a run does
  not declare ("When no longer declared"). If the desktop updater and the server sync both write the same
  app, each run retracts the other's documents.
- **Nightly sync failure:** separate bug, fixed (`01713cbfc`, `547acc4ae`); first run with the fix is the
  2026-11-04 08:15 UTC nightly.

## 3. What CocoIndex offers (cocoindex.io docs and examples, 2026-11-04)

- Release 1.1.0 (2026-11-01); Docstore pins 1.0.21.
- Sources: localfs (the only one with a file watcher, `walk_dir(live=True)`), S3-compatible and Azure
  (rescan), Google Drive, Postgres, Kafka, OCI (live via an event stream). No Git connector.
- An app declares target state; targets include tables, vector stores and files (the "OCIToFiles" example
  writes files). One LMDB state per app; one process owns it.

## 4. Options

All options keep embedding remote (NIM) and the index in hosted SurrealDB.

**D. Desktop pushes, server indexes Git plus the pushed overlay (recommended default)**
- *Desktop:* a small CocoIndex app run by Vigil at logon watches the doc roots with `walk_dir(live=True)`.
  Its target is not the index: it declares each changed file as an object under an overlay prefix on the
  server (B2 `salem-data/docstore-overlay/<root>/<path>`, which ovh-files sees through the b2-mount app).
  Edit a file → the object is rewritten within seconds; delete or revert it → CocoIndex retracts the object.
  Drafts are included. Nothing is embedded on the desktop.
- *Server:* one CocoIndex app, the only writer to the index. It reads two declared sources: a docs-only Git
  checkout of `main` (updated by `git fetch` on each GitHub push, nightly as a fallback) and the overlay.
  For the same path, the overlay copy wins; when the overlay object is retracted, the Git copy comes back.
- *Desktop off:* the last pushed overlay stays indexed; Git pushes keep flowing.
- For: matches every owner statement (local changes pushed immediately, no commit needed, Git also picked
  up), one writer, no CocoIndex state on two machines for one app, works with the desktop off.
- Against: the most work; a draft overrides `main` until it is committed or deleted (a stale overlay entry
  needs an "overlay matches Git, drop it" check); b2-mount latency adds seconds.

**E. Two CocoIndex apps, two writers, kept apart by source tag**
- Desktop app indexes local files directly into SurrealDB (today's `flow_docs.py` live mode); the server
  app indexes the Git checkout. Each app owns only rows tagged with its own source, so neither retracts
  the other's.
- For: closest to the code that exists; fastest for local edits.
- Against: the same document is indexed twice when both copies exist, so search must de-duplicate and pick
  a winner; the CDC and attribution checks were written for one app and need reworking; the desktop holds
  index credentials.

**A. Server pulls Git only** (the earlier recommendation)
- Against: only committed and pushed docs are indexed, which the owner rejected on 2026-09-26.

**C. Desktop live updater only** (the 2026-09-26 shape)
- Against: Git changes made elsewhere (cloud sessions, Codex, the devbox) reach the index only when the
  desktop checkout pulls them; nothing is indexed while the desktop is off.

## 5. Work for the recommended option (D)

1. Upgrade CocoIndex 1.0.21 → 1.1.0 (`deploy/docker/docstore/requirements.lock`); one live full sync with
   the CDC attribution check passing.
2. Server: replace the `docstore-sources` bind with a docs-only Git checkout plus the overlay mount; declare
   both sources in `flow_docs.py` with overlay-wins-by-path; run it live in the worker.
3. Push trigger: a GitHub webhook to the worker API runs `git fetch` on the checkout; nightly fallback.
4. Desktop: the overlay pusher as a Vigil index (`~/.vigil/indexes/docstore-overlay/`), started at logon;
   the `propria-docstore` index skill and `deploy/docstore.yaml` notes updated to match.
5. Overlay hygiene: drop an overlay entry whose content hash equals the Git copy.
6. Retire the hand-staged folder after one verified run; it is archived to B2, not kept on the server.
7. CLI fixes for manual use: page ADR projections by ID, resolve numeric selectors for `adr:legacy_*`.

Steps 2 and 3 change `deploy/docstore.yaml`; tell propria-5c before deploying.

## 6. Decisions needed from the owner

1. Option **D** (desktop pushes, server is the one writer) or **E** (two writers kept apart)?
2. When a desktop draft and `main` differ for the same file, should the draft win until it is committed?
3. Upgrade CocoIndex to 1.1.0 as part of this: yes or no?

Answered 2026-11-04: option D; the desktop copy wins for the same file. CocoIndex 1.1.0: not answered; default
is to upgrade in step 1 (owner 2026-11-03: "if we need to update, we can update").

## 7. Approved build (option D), CocoIndex-native at both ends

CocoIndex's change detection does the work on both machines; no separate watcher or sync tool is added.

- **Desktop app `docstore-overlay`** (CocoIndex, run by Vigil at logon, state in `~/.vigil/indexes/docstore-overlay/`):
  source `localfs.walk_dir(live=True)` over the registry roots; it declares one object per file **that differs from
  `origin/main`** (compared by Git blob hash, with a periodic `git fetch`), so a committed and pushed file stops being
  declared and its overlay object is removed automatically. Target: objects in B2 `salem-data` under
  `server-staging/ovh-files/docstore-overlay/<project>/<path>` through a small custom CocoIndex target (CocoIndex has no
  S3 target; the custom-target API is documented). After a batch of changes it asks the worker API for a run.
- **Server app** (the existing Docstore app, the only writer to the index): sources are a docs-only Git checkout of
  `main` (`git fetch` + reset on a GitHub push webhook, nightly as a fallback) and `amazon_s3.list_objects` over the
  overlay prefix (B2's S3 endpoint; pattern from the CocoIndex S3 incremental-ETL example). Overlay wins by path;
  component keys stay the source path, so existing rows are reused and only changed chunks are re-embedded.
- **Freshness:** seconds after a save on the desktop (push, then a run request). If that is not fast enough, the
  CocoIndex-native upgrade is a streaming source (Valkey protocol; the existing Dragonfly speaks it).

Build order:
1. CocoIndex 1.0.21 → 1.1.0 in the worker image; one live full sync with the CDC attribution check passing.
2. Server sources: Git checkout + overlay, overlay-wins merge in `flow_docs.py`; `deploy/docstore.yaml` changes (tell
   propria-5c before deploying).
3. Webhook and run-request route on the worker API.
4. Desktop `docstore-overlay` app and its Vigil index; `propria-docstore` index skill updated.
5. Live check: edit a draft on the desktop → searchable on the server; commit and push it → overlay object gone,
   Git copy indexed; desktop off → last overlay still indexed. Test edits purged afterwards.
6. Retire the hand-staged `docstore-sources` folder (archived to B2, not kept on the server).

## What this proposal adds that the owner did not say

- Options D and E and their mechanics: the B2 overlay prefix, overlay-wins-by-path, the webhook, the
  nightly fallback, the hash-equal overlay cleanup, and running the desktop side as a Vigil index.
- Recommending D.
- Reading "pick up from git" as the `main` branch only.
- Section 7: pushing only files that differ from `origin/main`, the custom B2 target, the run request after a push,
  the B2 prefix, and upgrading CocoIndex by default.
