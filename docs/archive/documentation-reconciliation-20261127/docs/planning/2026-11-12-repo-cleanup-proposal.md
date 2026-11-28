# Propria repository cleanup and structure: proposal

> _Byline: Claude Code · Opus 5.5 · 2026-11-12_ · Status: **approved and in progress** (Matt, 2026-11-12 11:19).

## Decisions (Matt, 2026-11-12)

- **Tiers 0–3 approved at their defaults.**
- **4c: drop the Go `vendor/` folder.**
  - Done: the deletions landed in `890c06954` and the Dockerfiles in `50643b27d`.
  - The vendored SBV copy turned out stale. It was missing the fork's `sms_xml_importer.go` fix, which the builds now pick up.
- **4a: flatten the paths.** To be done with Matt when he is back from work, not before.
- **4b stays at its default:** forks remain in the tree.
- **The root `deploy/` folder stays where it is.** The Coolify apps dragonfly, dwarich and superset build from it (found 2026-11-12). It moves with the 4a flatten.
- **Weaviate deploy files stay.** `data-weaviate-native-v1` is still running in Coolify.
- **3b is held for the flatten session.** `deploy/docker/family-court-console/src` is the committed deployment mirror of the plugin `E:/AI_Workspace/plugins/plugins/family-court-toolkit`, per its README. `modules/FL-MCP` is a different product, the Vite/Tauri workbench. The proposed default (move it into FL-MCP) rested on a wrong premise.
  - Options for tonight: leave it as is, or move it to its own module (`modules/family-court-console/`) as part of the flatten.
- **3a done** (`a1090aec3`): `data-neo4j.yaml`, the Graphiti MCP image build and the Agno `agent-ui` Dockerfile moved to `deploy/_retired/`.
  - Still to rule on: `deploy/compose.yaml` (the legacy bundle with neo4j, graphiti and agno services; no Coolify app found), and `gateway.yaml` / `sandbox.yaml` (no `exec-gateway` or `exec-sandbox` app appears in Coolify's list).

Counts come from `git ls-files` on `main` at `9be191d7b` (2026-11-12). There are 21,848 tracked files and the pack is 578 MB.

## 1. What the mess actually is

About a third of the tracked files are application code. The rest falls into the buckets below.

| Bucket | Tracked files | What it is |
|---|---:|---|
| Go `engine/vendor` | 4,789 | **In use.** The proffer-worker Dockerfile builds with `-mod=vendor`. |
| Forks (`probata/modules/forks`) | 3,924 | The Brain (`inite-brain`) has 2,766, Timesketch 1,015 and SBV 142. |
| Donor source `server/vendored/semantica` | 617 | Upstream copy with `UPSTREAM.md`. |
| Doc-type folders across the repo | ~4,900 | handoffs 1,538 · receipts 467 · reviews 246 · awaiting-verification 95 · adr 81 · `_stale` 79 · pending-review 70 · others |
| Root `docs/planning` | 973 | Mostly dispatch and evidence trees from the workbench rebuild. |
| `deploy/docker/family-court-console` | 496 | An **application** (`mcp-app` 65, `skills` 53, `content` 375 including benchbook PDFs) sitting inside a deploy folder. |

Specific defects found:

1. **Committed `node_modules`.** `probata/modules/workbench/design-mockups/unified-operator-surface/node_modules/` holds a 10.6 MB `esbuild.exe`.
2. **Handoff folders are mostly run output, not handoffs.** `probata/docs/handoffs` has 1,517 files, of which only 156 are `.md`. The rest are 445 json, 272 png, 206 log, 173 txt, 137 py, 33 jsonl and 27 gz. `u04-ai-master-reader` alone has 340 files.
3. **The same large files appear twice.** The MJI benchbook PDFs (11.8 MB and 8.1 MB) are in both `family-court-console/src/content/...` and `Legal-desktop/docs/planning/original-context/...`.
4. **Large data files are committed as docs:** `Consignatio/docs/receipts/2026-10-02-scrambled-files-all.csv` (9.4 MB) and `probata/docs/research/.../npm-community-node-catalog.raw.jsonl` (6.3 MB).
5. **Instructions are spread across many files.** There are 34 `AGENTS.md` and 30 `AGENT_MEMORY.md`, and the root `AGENTS.md` is 58 KB, mostly dated decision history rather than routing.
6. **To-do and log files live in several places.** The rule says `Consignatio/docs/LOG.md` and `URGENT-TODO.md`. Others still exist: `Intake/backend/docs/MASTER-TODO.md`, `memory/TODO-propria-5c.md`, `casebible-coordination/LOG.md` and `xplorer-copilot-buildkit/docs/planning/2026-09-09-TODO.md`.
7. **Deploy files still describe retired stores.** Matching whole words in deploy folders: Weaviate in 23 files, Neo4j in 19, Agno in 31, including live-looking `data-weaviate*.yaml`, `data-neo4j.yaml` and `admin-surfaces/weaviate-ui`. `deploy/_retired/` exists but holds only 5 files.
8. **The root is cluttered.**
   - Tracked strays: `preview.md`, `preview (2).md`, `design-qa.md`, `filestash_verify_local.py`.
   - Top-level folders that belong to no module: `twelvelabs-search/` (33), `video-sweep/` (7), `make-it-work/`, `memory/` (9), `session/` (4), `reviews/`, `_handoffs/`, `tests/`.
   - A second `deploy/` (dragonfly, dwarich, superset) beside `probata/deploy`.
   - About 67 MB of ignored local files: three `*.ssdb` files (~60 MB), `dscand.dupeguru`, the 2026-08-31 patches, `_owner-turns-0827-0829.csv`, `_changed_lines.txt` and `cc_index.*`.
9. **Paths nest deeply.** Paths like `modules/Probata/probata/modules/engine` contain "modules" three times. 750 tracked files plus 39 CI lines reference `modules/Probata/probata`, along with Coolify base directories, watch paths and the Docstore source registry.

Already fine: `.Secrets/`, `.local/`, `.runtime/`, `.anchor/` and `.remember/` are gitignored, and only one worktree exists.

## 2. Proposal, tiered by blast radius

Tiers 0–2 change no code paths or deploys. Tier 3 changes deploy files. Tier 4 renames paths and is optional.

### Tier 0: fix outright defects (small, safe)

- **0a.** Untrack the committed `node_modules` (2 files) and add `**/node_modules/` to `.gitignore` if it's missing.
- **0b.** Keep one copy of each duplicated benchbook PDF, under the owner the content says it belongs to, and point the other place at it.

### Tier 1: root tidy (no code paths)

- **1a.** Move the tracked strays to their owners after reading each one:
  - `preview*.md` and `design-qa.md` → `docs/` or the module they describe.
  - `filestash_verify_local.py` → `scripts/`.
- **1b.** Give each top-level folder an owner, by content:
  - `twelvelabs-search` and `video-sweep` → `modules/` (one "media-tools" module, or under Probata `modules/custom`).
  - `memory`, `session` and `_handoffs` → `docs/`.
  - root `deploy/` → `probata/deploy/`.
- **1c.** For the ignored root files: read each one, record it in the `si` catalog, copy it to B2 (`b2:salem-data/...`, prefix to be chosen) with checksum verification, then remove the local copy. Count and size get stated before anything moves.
- **End state:** the root holds only `AGENTS.md`, `README.md`, `SYSTEM-BOUNDARIES.md`, `SURFACE-DESIGN-CONTRACT.md`, dot-config, `design-contract/`, `docs/`, `modules/`, `scripts/` and `.github/`.

### Tier 2: documentation consolidated by content

- **2a. Separate run output from documents.** Of the ~1,360 json/png/log/txt/py/gz files under the handoff, evidence and dispatch folders:
  - **Option A (default):** move them to B2 under one prefix, with a manifest in the catalog. The handoff `.md` keeps a link to the B2 location.
  - **Option B:** keep them in git, gathered into one `docs/runs/<date>-<topic>/` folder per run.
- **2b. One document layout per module:** `docs/decisions/`, `docs/receipts/`, `docs/planning/`, `docs/handoffs/` (markdown only) and `docs/reference/`. Each file goes where its content says, not where its current folder name says. That includes `_stale`, `pending-review` and `awaiting-verification`, which get read and either filed or flagged superseded.
- **2c. One to-do list and one log.** Fold the other to-do and log files into `Consignatio/docs/URGENT-TODO.md`, `COMPLETED-TODO.md` and `LOG.md`.
  - **Option:** move those three to root `docs/`, since they cover the whole platform, not Consignatio.
- **2d. Slim the instructions.**
  - The root `AGENTS.md` keeps routing, commands and live rules. Dated decision history moves to `docs/decisions/` with a one-line pointer back.
  - Check whether the 29 module `AGENT_MEMORY.md` files are still read by anything; merge each into its module's `AGENTS.md` where it isn't.

### Tier 3: deploy folder

- **3a.** Check in Coolify which apps are stopped. Move the deploy files of stopped Weaviate, Neo4j and Agno apps into `deploy/_retired/`. Deploy files of running apps stay where they are.
- **3b.** `family-court-console` is an app, not a deploy input.
  - **Option A (default):** move its source to `modules/FL-MCP/console/` (or its own module) and leave only the Dockerfile in deploy. This needs a Coolify base-dir change.
  - **Option B:** leave it where it is.

### Tier 4: paths and third-party code (options; each one is costly)

- **4a. Flatten the module paths.**
  - **Option A (default):** no rename.
  - **Option B:** rename `modules/Probata/probata` → `modules/probata`, `modules/Probata/probata/modules/engine` → `modules/engine`, and so on. Cost: 750 files, 39 CI lines, every Coolify base directory and watch path, the Docstore source registry and the memory junctions. It should be one scripted commit plus a Coolify update in the same window.
- **4b. Where forks and donor code live.**
  - **Option A (default):** keep them in the tree, as ruled on 2026-09-26.
  - **Option B:** make the Brain, Timesketch and SBV git submodules pointing at their private fork repos. That removes about 3,900 files from the main tree, but builds and Coolify need a submodule checkout.
  - **Option C:** move them to `modules/forks/<name>` at the top level so they stop sitting inside Probata. Same path cost as 4a.
- **4c. Go vendor.**
  - **Option A (default):** keep it, since the build uses it.
  - **Option B:** drop `vendor/` and `-mod=vendor` and rely on the Go module cache in the Docker build. Removes 4,789 files; the build then needs network access.
- **4d. History.** Large blobs stay in the pack after any of the above. Rewriting history (as was done on 2026-11-02 for large binaries) is a separate decision.

## 3. Suggested order

Tier 0 → 1 → 3a → 2 (one module per pass, starting with Probata `docs/handoffs`) → decide 3b and Tier 4.

Rules for every step:
- Each move is one commit with explicit-path staging.
- Paths that other sessions have changed in the working tree are left alone.
- Anything leaving git goes to B2 and the catalog first.

## 4. Added by Claude, not stated by Matt

- The tier split and the order.
- The root end-state list.
- The doc layout in 2b.
- Moving the to-do and log files to root `docs/` (option in 2c).
- "media-tools" as a module name.
- `docs/runs/` as a folder name.
- The defaults on 2a, 3b, 4a, 4b and 4c.
