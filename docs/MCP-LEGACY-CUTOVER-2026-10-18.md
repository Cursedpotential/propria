# Propria legacy connector contraction — 2026-10-18

Byline: Codex · GPT-6 · 2026-10-18. This is an operational receipt for the owner-authorized incremental cutover. It does not claim completion of the broader storage administration or Docstore synchronization work.

## Owner instruction and applied result

The owner directed that replaced tools be struck from the old Propria plugin as their replacement endpoints come online, so tests exercise the intended endpoint. The legacy connector is now reduced from 130 native tools to 5. Its 10 duplicated Family Court resources and 2 prompts were removed from that connector; they remain available through the separate Court domain.

The guarded membership update completed at **2026-10-18T15:29:44Z**. The server is `320572d2bdd440f3ac61c8b64418d7b3`. Only its associated tool/resource/prompt lists changed. Native registrations, domain memberships, stored data and service configuration were preserved. The protected identity, enablement, ownership, visibility and OAuth fields passed before/after comparison.

| Replacement domain | Tools removed from legacy | Tested replacement endpoint |
|---|---:|---|
| Admin / Coolify | 43 | https://mcp.mitechconsult.com/admin/mcp |
| Docstore | 5 | https://mcp.mitechconsult.com/docstore/mcp |
| Storage | 10 | https://mcp.mitechconsult.com/storage/mcp |
| n8n | 54 | https://mcp.mitechconsult.com/n8n/mcp |
| Platform | 13 | https://mcp.mitechconsult.com/platform/mcp |
| **Total** | **125** | |

All 125 names, input schemas, output schemas and annotations were inspected through their replacement endpoints and compared with their native definitions before removal. The following six read calls passed before and after the membership update: infrastructure overview, Docstore health, documentation storage info, memory storage info, n8n workflow search with limit 1, and the tracked-model catalog. No mutation tool or court submission was executed for verification.

One initial verification attempt encountered an upstream error on the Platform tracked-model read and stopped before any membership change. A fresh direct read succeeded. The completed guarded pass and every post-cutover read then passed. Large responses were expanded through the endpoint's existing authorized result-resource mechanism; discovery was paged in groups of 10.

## Five remaining legacy tools

- `memsearch-expand`
- `memsearch-recall`
- `memsearch-search`
- `memsearch-status`
- `propria-runner-open-runner`

The four Memsearch tools remain pending a correction to their shared MCP client initialization. Although their normal tool bodies read existing content, the lazy initialization path can create a missing Milvus collection. Merely changing their read-only annotations would be inaccurate. The smallest identified correction is to give this MCP reader a no-create store connection and fail if the expected collection is missing, preserving the normal indexing clients. That source correction, its cold-start regression check, deployment and Search-domain execution verification have **not** been performed by this cutover. The runner launcher remains intentionally available.

Source inspection: `E:/AI_Workspace/plugins/forks/memsearch/plugins/claude-code/mcp/server.py:69`, `src/memsearch/core.py:88`, and `src/memsearch/store.py:118-155`. The source review also identified a remote dimension-detection embedding request on first initialization. No corpus re-indexing was started.

## Preserved surfaces and live readback

At **2026-10-18T15:31:27Z**, all eight domain catalogs loaded from their live native servers. The same catalog function used by the deployed human runner returned **292 unique tools**. Domain counts before deduplication: n8n 54, Docstore 5, Storage 28, Platform 13, Court 31, Think 101, Search 19, Admin 43. The full human catalog remains independent of marketplace package selection. A signed-in browser Run-button journey was not repeated.

Each of the eight short domain endpoints returned its five discovery/execution interface tools and successfully exposed its full native count through discovery. These interface counts are not native tool counts.

Family Court remains separately selectable at https://mcp.mitechconsult.com/court/mcp with **31 native tools, 243 resources and 2 prompts**. The existing mobile app's private `/api/health` returned HTTP 200. Its public `/api/health` returned the expected HTTP 302 to the existing Authentik authorization host; authenticated public browser access was not retested. The mobile app, its shared data and its source/reference library were not replaced by this operation.

The current ChatGPT conversation can retain cached tool definitions from its previous connected-app catalog. The authoritative legacy `tools/list` now returns only the five retained names, with zero legacy resources and zero legacy prompts. A client-side manifest refresh was not verified. Test replacement functionality through the named short endpoints, not through cached old Propria tool labels. Do not repopulate the old aggregate to accommodate a stale client catalog.

## Trial applications stopped

The owner's annotation that the trial applications should have been shut down was applied:

| Application | UUID | Before | After |
|---|---|---|---|
| trial-coolify-mcp | mid9czimlv3tfwdbwvlalll0 | running:healthy | exited:unhealthy |
| trial-propria-docstore | ifghtuybr3ccmwptdqjmh6v0 | running:healthy | exited:unhealthy |

Both are on `ovh-trial-app`; auto-deployment was already disabled and remains disabled. Independent container inspection found no running containers for either application UUID. The stopped applications' configuration and data were retained, with Docker cleanup disabled. No host power action occurred. Production Coolify MCP and Docstore remained `running:healthy` on their existing production hosts.

## Rule for subsequent cutovers

1. Record the canonical source, domain and exact replacement URL.
2. Verify discovery and full schema fidelity through that URL. Exercise an appropriate bounded read. Keep schema verification distinct from successful write execution.
3. Remove only the verified replacement's associations from the legacy connector. Preserve a local before-membership receipt and protect authorization and unrelated memberships against concurrent changes.
4. Read back both catalogs and repeat the replacement read after removal. Keep unresolved tools pending with the exact reason; do not restore the broad legacy aggregate.
5. Retain local repository receipts. Treat deployment, client manifest refresh, hosted document delivery and indexing as separately verified states.

This rule records the owner's requested operating sequence. It is not an unattended migration service.

## Receipt files

- `legacy-cutover-plan.json`: exact 125 tool IDs/names, grouped replacements, schema parity counts, read-result digests and retained reasons.
- `legacy-cutover-before-memberships.json`: pre-change associated tool/resource/prompt lists, without credentials.
- `legacy-cutover-applied.json`: actual legacy readback, protected-setting verification and all post-change read results.
- `legacy-cutover-surfaces.json`: eight endpoint discovery checks, full human catalog coverage and Family Court health observations.
- `trial-app-stop-receipt.json`: stopped trial identities, auto-deployment state and production health observations.
- `legacy_cutover.py`, `verify_cutover_surfaces.py`: the bounded operation and verification source used for these receipts. The membership operation is a guarded one-time operation expecting the 130-tool pre-state; it is not safe to rerun as a state-repopulation script.

The local record is retained in the Propria repository and the existing private plugin-audit branch. Hosted Docstore delivery or indexing of these new files is not established by their local presence.
