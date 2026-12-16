# Propria build isolation and memory deployment

16 December 2026 · [TASK-328](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-328) · [current topology](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-319) · Engram `conv_SIERB5uEw7YHOfuSU_z95`

## Start here after an interruption

Read the latest checkpoint at the end, then read the latest TASK-328 comment and Engram messages. Treat the last completed live check as the restart point. Check GitHub main, both Coolify deployment queues and actual running images again. If a command timed out, inspect its receipt before repeating it. Do not launch a second rollout or repeat a review decision.

- The owner approved the three steps in order. The correction to Linode and Hetzner supersedes the earlier OVH suggestion. Keep the controller, identity, DNS, ContextForge and LiteLLM on Hetzner. Keep Workbench, the Platform API, Proffer, data, Temporal and the existing devbox on Linode. No new server, public registry, access change, paid model, manual data mutation or replacement stack.
- The local Propria checkout is shared, behind main and dirty. Use `git fetch --no-tags origin main`, `git ls-remote origin refs/heads/main`, then read source with `git show origin/main:<path>`. Read root, Probata, engine and deploy AGENTS files. Stage explicit paths in a private temporary index seeded from the verified remote parent. Verify its patch and file list, commit with only that parent, push fast-forward only and read back the resulting SHA. Do not stage the local checkpoint or change another agent's index. Keep credentials, runtime state, case identifiers and browser output outside Git.
- Baseline at plan time was main `825c495df`. The last finished worker release used `5b1a2d1e7` and API used `2d5e5f186`. Verify their image IDs and preserve rollback tags before each change. Live deployment targets are the existing Coolify apps `propria-proffer-worker-linode` and `propria-platform-api-linode`. Look up IDs through Coolify and check repository, branch and Compose paths. Check status, active Temporal executions and current free RAM, disk, swap, OOM counters, CPU and health. Avoid interrupting active writes.
- The running hosts were checked directly. Linode recorded an earlier LiteLLM kill and a devbox Node kill coincident with a lost build connection. The second event was followed by a successful serialized build. Hetzner had about 3.4 GiB available, 60 GiB free disk and no swap. Recheck values at execution time. Host memory available and sustained pressure matter more than cache or an idle snapshot.

## 1. Isolate the builds

1. Read the worker and API Dockerfiles, ignore files and Compose manifests under [deploy/linode](../../modules/Probata/probata/deploy/linode). Inspect base image pins and watch paths. Keep the large private runtime bases, mounts and service settings on Linode. Copy only the explicit Git build inputs at a verified revision. Exclude private files, credentials, runtime exports, plus the workstation tree and untracked files. Use existing authenticated SSH aliases supplied outside source.
2. Run a dedicated BuildKit builder on Hetzner. Serialize builds with a shared lock. Start with one compiler process, one heavy stage, a hard memory ceiling around 2 GiB and CPU quota, leaving at least 1 GiB for control services beyond the build allowance. Check cgroup enforcement and guard capacity before accepting work. Abort on unhealthy controller or identity services, OOM, unexpected concurrent work or insufficient headroom. Never evict services or prune shared caches to make room.
3. Compile the worker, forked RAGFlow binary, SBV preview and Workbench/SBV frontend remotely. Transfer versioned code artifacts privately to Linode. Verify content and provenance, pin the matching build output in deployment configuration, refuse source drift, and use Coolify for final runtime assembly and rollout. No compiler or frontend dependency installation on the production host. Release one app at a time. Confirm both real running containers use the expected binaries/assets, Workbench renders the saved claim and messages and the worker polls Temporal. Check controller, Logto, database and API health after the build.
4. If transfer, pinning or compilation fails, keep running images in place. If cutover fails, restore the previous verified image through the same Coolify app with its original settings. Preserve both images and the receipt until the replacement is checked. Record build host, source revision, output identity, deployment IDs, memory and actual user checks before advancing.

## 2. Weight Temporal activities

1. Inspect [worker options](../../modules/Probata/probata/modules/engine/profferworker/worker.go), [configuration](../../modules/Probata/probata/modules/engine/profferworker/config.go), step declarations and the pinned SDK. Confirm how many processes share the queue. Existing cap was one activity per worker. A slot is reserved before the SDK knows the activity name. Apply weights at the typed activity boundary. Keep workflow tasks, signals and human waits independent.
2. Load a validated, replaceable policy from deployment configuration. Initial proposal is a 16-unit pool with 128 MiB per unit, light reads at one, message retrieval at two, parsing at four, bigger exports at eight and indexing at twelve. Honor larger declared step requirements. Use conservative exclusive admission for unknown activities. Enforce bounded concurrency, fairness, cancellation, error and panic release. Reject invalid budgets at startup. Keep waits visible. Avoid forcing work to time out while it waits. The weight controls admission and does not guarantee process RSS.
3. Exercise actual read-only jobs on the live queue. Verify overlap within the cap, queuing above it, counts returning to zero and human waits consuming no processing slots. Check real workflow receipt IDs, duration and memory. Keep sensitive payloads out of logs and Temporal history. On regression restore single-activity operation with the previous image/config, recheck polling and let Temporal resume outstanding work.

## 3. Limit RAGFlow retrieval memory

1. Preserve the existing [agent tool](../../modules/Probata/probata/modules/engine/agent/claim_sources.go), fork, authorization, scope, stable ordering and source pins. Gather IDs, lightweight scores and revision checks before materializing text. Deduplicate and rank deterministically. Reopen only the bounded winners, validate every pin and send them to the real fork. Bound payload sizes. Make a changed or missing source explicit. Keep empty search distinct from service failure. Do not promote a match to supporting evidence.
2. Use the same approved revision and current index for before/after comparison. The previous durable run used 63 query terms, 64 candidates and eight related messages. Changes in the corpus can change the winners. Compare IDs, scores, order, checksums and materialized body counts on a stable snapshot. Measure peak memory separately from candidate volume. Use a read-only Temporal pass if a saved assessment would merely return a cached receipt. Do not trigger new Keep decisions, overwrite evidence or run paid models.
3. In Workbench open the saved assessment, compare the linked message text with each source window, reload and reopen the original passage. Verify one approval remains, native references and time fields are unchanged, no sensitive text entered the new history, and the worker still serves normal jobs. Roll back the worker on mismatch.

## Completion and ownership

Every stage needs its own Git commit, live readback, Stele update and Engram checkpoint. Keep TASK-328 open until the three checks pass. Record actual failures and the next command for any unverified branch. Leave unrelated SMS, storage, DNS, extraction, graph and review tasks with their owners.

## Checkpoints

- Plan recorded before implementation. No host assignments or deployments changed in this phase. Next step is the bounded Hetzner build of current main with rollback images retained on Linode.

### 1 · Live, 16 December 2026

undefined

[Compiler and release guide](../../modules/Probata/probata/deploy/builds/README.md). The original worker image was saved as `platform-proffer-worker:rollback-b1af5a4e12f1` and Workbench as `platform-api:rollback-f5551655daa2`. The new archive SHA-256 values start with `541449e20bb4` and `c6227ba67d9e` respectively. Earlier worker deployment `bfyduvmqq7d81ehf3uizzdeq` detected source drift and `pe04z12luigzdny8rwaxcctv` failed during Compose interpolation. Both left the old container serving traffic. The account and source bodies remain in the original case stores.
