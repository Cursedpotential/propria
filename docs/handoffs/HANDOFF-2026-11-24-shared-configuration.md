# Shared configuration and retired service sweep — 2026-11-24

## Inventory

The code-cleanup skill guided the dead-code, legacy and duplication passes. The evidence combines the Smart Explore symbol index, bounded `ast-grep` matches, pinned Git counts, exact caller reads and Coolify application metadata. The shared checkout's historical index was used to locate symbols. Current source was verified at the cited Git revisions. The file counts below are occurrences, and runtime classification requires caller and deployment evidence.

| Value or pattern | Inventory and one-definition work |
| --- | --- |
| Text embedding model | The review lane listed 44 source and YAML files with 55 lines before the refactor. The new platform authority is `modules/Probata/probata/registry/embedding.yaml`, read through `server/core/embedding_model.py`. Workbench, the active Docstore search/index paths and the Python NIM transport used by document processing read it. The existing Brain embedding-space table is its separate sanctioned authority. |
| B2 bucket | At pinned `64d800237`, exact source/deployment triage found 389 candidate lines in 166 files. Container Studio home, source root, placement, and URI pins have distinct roles. Trace `locations.py:44,144`, `listing.py:20`, `placement.py:23,61`, `pins.py:130,165`, and Go `ai_workproduct_placement.go:504–578` and `toolkit_content_placement.go:762–831`. Stored versioned locators and reviewed schema remain source evidence. |
| Files host and endpoints | `100.91.190.107` occurs on 363 candidate lines in 190 files at the same pin. `deploy/exec.yaml:179,294,309,315,338,347,356,365,369` distinguishes connection URLs, namespaces, credentials and paths. `deploy/proffer-worker.yaml:144,174,178,202,219,297` uses both Docker aliases and remote endpoints. |
| App host and endpoints | `100.72.169.40` occurs on 111 candidate lines in 61 files. `deploy/proffer-worker.yaml:108,160,218,285` and `modules/workbench/web/src/lib/sbv-viewer-link.ts:12` identify current runtime inputs. SBV's frontend uses a Vite build-time origin and has a separate backend-to-Intake URL in `deploy/docker/tool-runtime/supervisord.conf:11`. |
| Other host and URL candidates | A separate extension-filtered count found 20 source candidates for `100.98.98.38`, 53 for the NVIDIA host and 12 for the Workbench tailnet hostname. Intent and deployment authority for those matches still need review. |
| Analysis store | `package_analysis_projection.py:25,265–288` and `package_selected_messages.py:59–83` independently bind writers. Workbench `app/repo/analysis_store.py:39–82` has its own reader binding. `sbv_selection_routes.py:80–98` repeats the fixed identity. Keep VIEWER and EDITOR authentication distinct. `ANALYSIS_SURREAL_*` also means an independent Go context-graph store in `modules/engine/surrealsink/context_graph.go:22`, so that environment name cannot be reused globally. |
| Platform store, prefixes, queue and remaining model settings | The extension-filtered scan found 23 source candidates for `propria/platform` and 12 for `analysis/main`. Queues, container prefixes, other chat model IDs, and the rest of the ports still need a per-caller source and deployment inventory. The counted hits include receipts and legacy scripts in operational paths. |
| Duplicate implementation | `ast-grep` found the two Analysis writer `db.use` calls and the separate platform caller in Temporal. The Workbench reader supplies a third independent Analysis binding. Consolidate target configuration first and preserve each caller's auth role, SDK invocation and task sequencing. |
| Legacy and special-case paths | The older S5 pack gate at `package_analysis_publish.py:147` and per-turn `context_record` lookup at `:160–192` conflict with routed Brain packs and original-export anchors. The existing typed outcome adapter on the Analysis branch depends on the native Brain decision receipt for this wiring. |

## DEAD

Matt's 08:46 ruling is captured in [DEAD-PIVOTED.md](../DEAD-PIVOTED.md), already committed to main at `90b2dfb49`. Coolify listed `data-weaviate-native-v1` and `intake-engine` as `exited:unhealthy` after the review lane reported stopping them without pruning volumes. The branch records 1,289 tracked files under the Xplorer build kit. The Rust `intake_chat_search` handler at `apps/intake-engine/src/routing.rs:85–87` called `ChatEvents20260918` from `chat_search.rs:49–53,265–271`. The Case Bible tools under `comm_timeline_mvp` and Intake `superindex.compose.yml` also reference retired paths.

Platform API still registers `server/api/context_retrieval_routes.py` through `server/api/main.py:56,69`, with Weaviate-backed reads in `server/core/retrieval_readers.py`. `server/analysis/document_context.py:758–809,835,1017` uses the NIM adapter and still couples it to a Weaviate configuration/publication surface. `server/analysis/ai_content.py:2115–2116` and `server/analysis/ai_context.py:1155–1156` also import that transport. `deploy/proffer-worker.yaml:306,372–373` and `deploy/temporal-worker.yaml:160–161` still read mounted credentials whose directory name refers to intake-engine. Those mounts by name are not proof that the stopped app supplies the credentials. Removal requires tracking the actual consumer of each path.

The Go NIM adapter at `modules/engine/embedding/nim.go:36` has no production imports at the pinned source. The retired Xplorer/Rust, Go adapter, stopped family-court console and retired Weaviate retrieval literals were excluded from conversion. The live `memsearch-mcp` deployment builds `Cursedpotential/memsearch`, whose separate registry work remains pending. Historical vector metadata and migrations still record the original provider model.

The review branch removes the dead Intake proxy at prior `deploy/docker/progress-board/server.mjs:20,473–526`, its three retired health entries at `health-endpoints.json:11–12,19`, the obsolete explorer entry at `surfaces.json:68`, and the old portal link at `deploy/portal/tailnet/services.yaml:229`. Git search found no tracked active caller of `/intake/storage/api/` outside the retired build kit and the proxy itself. A first verification pass found the landing page still embedded Xplorer. The cleanup also removes the board's retired Intake static routes, asset map, preview mount and portal links. The Workbench Sources navigation remains the supported entry. No files were deleted. The remaining build kit, API routes and workflow references need further caller resolution and a release decision.

## PIVOTED

The shared-configuration task precedes further Analysis publisher work. The single-source review rejects the 14-file literal replacement at `6e390ee85`. The retained Workbench route derives the LiteLLM alias from the registered model and preserves omission of `input_type`. Docstore's direct NVIDIA adapter keeps its existing provider transport. The compatible-space cache identity preserves the previous contextual memo key while new provenance records the current provider ID.

## RULINGS

One definition per shared value, explicit failure on missing settings, exact paths staged, small reviewed commits from current main, and VPS devbox verification. The owner designated the current model and directed retention of previous vectors. Preserve originals and TEST artifacts. The operating instruction still holds deployments and real data changes for the owner. The latest removal message also requires proving callers before removing code.

## UNCOMMITTED

The safe implementation is on `codex/shared-config-20261124`. There are no deployment or database changes from this lane. The review branch is separate from the existing Analysis and embedding review worktrees.

## BLOCKED ON OWNER

Coolify returned Brain with Git branch `main`, auto-deploy enabled and `watch_paths: null`. A main push may start an unapproved deployment. Runtime cleanup is also subject to the owner's earlier no-file-deletion instruction and the remaining caller audit. Source validation and review commits can proceed during that decision. A pending App Planning receipt reported TEST document A held with 20 candidates, zero published entities and facts, and the other documents still extracting.

## Verification and resumption

The VPS devbox compiled the combined Python sources, checked the Brain table source and parsed the three Compose definitions. It read back the selected model, 2,048 dimensions, derived LiteLLM alias and recognized historical model label. The central registry's local and devbox SHA-256 matched, `f35cbad6589e3fe5d9a3ffe946c446f5d6409d2783690fd2f65d0a729eb02ef3`. The Docstore devbox comparison used the actual `docs/blueprint/index.md` source. The before/after contextual policy and cache key `5553eb5136511430ab8ad1b802cd40eb80bc196413ca9b5f013ce9c63a7357e0` were equal. New provenance used the current model with the same cache identity. No indexing or provider requests were involved. Live gateway routing and retrieval against retained vectors still need proof.

The final Progress Board VPS check passed `node --check`, parsed the two JSON fixtures and the three YAML definitions, and verified the edited sources contain none of the retired probe, proxy and preview references. Existing live application behavior has not been changed by this branch.

Verify the combined source, preserve the review branch and record the release decision. Then resolve the proven retired-path callers and continue the shared-value sweep by authority. Resume the Analysis lane from its dedicated TEST ledger once the exact native Brain commit readback arrives.
