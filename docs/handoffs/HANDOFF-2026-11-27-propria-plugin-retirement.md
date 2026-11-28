# Propria ChatGPT plugin retirement

## DEAD

The owner retired the all-in-one Propria ChatGPT plugin and all current Think ChatGPT definitions. The public n8n registrations were previously removed at the owner's direction. Keycloak, Authentik and the old OAuth bridge are retired. The n8n tool names below record the retired catalog.

## PIVOTED

The owner directed one new private Coolify runtime container for custom MCP servers, with ContextForge continuing to serve them as separate tools and domains. The owner directed a bottom-up Think rewrite and a new Docstore MCP app with an in-chat panel, selector and reusable offline skills. The five target hosts are ChatGPT, Codex, Claude.ai, Claude Code and Letta. Verify hosted AI execution as well as local Codex, Claude Code and Letta Code. Local skill and filesystem access belong to the local execution environment.

## RULINGS

Capture the all-in-one Propria tool inventory before deleting the plugin. Retire its ChatGPT listing along with `think`, `Unified Think`, `thinking` and `Think (Logto)` after preserving that inventory. Coolify Write already exists in ContextForge. Continue using the one Logto identity for the owner and a separate machine identity for agents.

## UNCOMMITTED

At the time of capture the local main was five commits ahead of GitHub main `66d20159aa7ba7ac9de101f26480323139b82cd1` and contained unrelated untracked work. This receipt records the source inventory independently of those changes.

## BLOCKED ON OWNER

The owner approved deleting the five named ChatGPT definitions once this inventory was captured, then confirmed each live deletion. The refreshed `Created by you` catalog showed zero entries for all five and the separately approved obsolete `think uni` and lowercase `docstore`. Other permanent catalog deletions require separate exact targets.

## Source and disposition

The list below was read from the actual Propria app detail in ChatGPT on 2026-11-27. It showed **130 tools**, under the `Write 66` and `Read 64` headings. These are the UI's categories. They do not replace the underlying operation contracts or permissions. The plugin ID is `plugin_asdk_app_6ad11050c3888191a020c611ad065065`.

| Family | Count | Dedicated home and remaining work |
|---|---:|---|
| Advocatio | 10 | A dedicated ContextForge upstream and `/advocatio/mcp` are registered in source. Verify the exact ten tools and owner access before migrating the upstream. |
| Atomic tools | 1 | The registered `atomic-tools` upstream points to the Probata tool gateway. Confirm the dedicated public tool route exposes the intended inventory and a usable call. |
| Coolify Write | 43 | Dedicated ContextForge virtual server at `/coolify/mcp`. The private `coolify-mcp` container is running on ovh-app at source revision `37b559460b592baec6a47a073a9c7024ad6e62f1`. The public route now advertises Logto. The old ChatGPT Coolify RW connector failed a fresh `list_projects` call. |
| Docs SurrealDB | 5 | Dedicated SurrealDB Docs service, separate from governed Docstore. Compare the five operations and their permissions with the dedicated route before calling parity. |
| Docstore | 5 | Existing dedicated `/docstore/mcp` and working Logto connector. A real search returned three rows and fetching one by its exact ID returned its body. The inherited sync failure remains, and the panel, selector and new package are pending. |
| LLM probes | 2 | **Dedicated user-facing home unverified.** Preserve both stored-results readers. Probe execution was outside this legacy app's two named capabilities. |
| SurrealDB Memory | 5 | **Working dedicated path unverified.** Earlier testing found tool discovery without a successful checked read. Keep ownership separate from MemSearch. Compare these five with the dedicated memory route and verify actual reads under its existing scope. |
| MemSearch | 4 | Dedicated `/memsearch/mcp`. Backend authenticated status and semantic search were verified earlier. Full operation parity and ChatGPT authorization for the new connection are still pending. |
| n8n | 54 | Retired gateway exposure. Inventory only. |
| Tool Runner | 1 | Dedicated `/runner/mcp` and `/runner/` in source. The old launcher describes retired Authentik. Verify the actual modern login and menu independently of the old description. |

Source paths [ContextForge catalog](../../modules/Probata/probata/deploy/docker/contextforge/mcp-catalog.yml), [public routing](../../modules/Probata/probata/deploy/contextforge.yaml), and [Tool Runner domains](../../modules/tool-runner/domain_registry.json).

Both current Storage connectors returned HTTP-style `code: 200` with real data when listing `/exchange` from this session. This verifies the read operation only. The owner's reported failure and Storage Write mutations still need an end-user reproduction.

## Consolidated MCP runtime follow-up

The owner confirmed that cloud AI runtimes enter through public ContextForge with Logto. ContextForge reaches custom MCP upstreams privately across Tailscale. New and rewritten custom servers should use Go MCP and `tsnet`. The existing Docstore and MemSearch implementations were reused for the cutover. Family Court and Think are deferred for complete rebuilds. Sync is pending discussion.

The six previously queued commits were pushed. Auto-deploy was off after readback on the new runtime and six existing apps: `b2-mount-ovh-app`, `b2-mount-ovh-files`, `brain`, `dragonfly`, `dwarich` and `surreal-intake-backup`. Only `propria-mcp-runtime` was manually deployed for this change. The runtime uses one container on `ovh-files` and runs Docstore control and the pinned MemSearch fork against the existing backends. MemSearch runtime membership is `eda2dfe5a`, its device fix is `1f7ed9dd0` and the picker resource policy and upstream catalog update are `bfa4db77a`.

ContextForge on `ovh-app` now reaches Docstore through `https://docstore-mcp.tilapia-skilift.ts.net/mcp` and MemSearch through `https://memsearch-mcp.tilapia-skilift.ts.net/mcp`. The two private service IPs are `100.71.173.218` and `100.100.176.138`. Tailscale approved the existing `ovh-files` host for both services using its existing `tag:docker` permission pattern. The installed host CLI proxies each name to the matching runtime port, `8188` or `8189`. The API access token was used only for those two definitions and host approvals. The supplied credentials were saved in the owner's private secrets folder. The transition used the existing tailnet node route until the new service names had certificates and usable responses from the live ContextForge container. Readback preserved virtual server identity, Docstore bearer authentication, tool IDs, ownership and visibility. Old upstreams on ports `8175` and `8476` are retained.

Real calls through public ContextForge retrieved exact Docstore documents from Docstore and Search. MemSearch and Search both returned three results from a query against the existing index and reported a 2,048-dimensional embedding probe. The hosted Docstore plugin returned three results. The legacy hosted `memsearch` plugin still returned MCP `-32603`, despite successful calls to the public MCP endpoint with the machine identity. The existing Storage Read and Storage RW connectors each returned `code: 200` for a real `/exchange` stat. The existing Coolify RW connector still returned `-32603` for `list_projects`.

The picker launcher and actual HTML both worked in a temporary association through the public Docstore route. The live gateway omitted the MCP UI metadata from `tools/list` because its global `MCPGATEWAY_MCP_APPS_ENABLED` setting is off. The association was reverted. The existing Family Court virtual server has eight UI resources without the CSP and sandbox metadata required by that mode. Family Court and the shared gateway setting were left in place per the deferral. Runtime deployment `i7ntqiamgi5mlpet9jttizfz` was read back at `bfa4db77a`. Direct MCP readback confirmed the picker resource declares its script and form sandbox with no external connections or resource origins. Picker rendering in ChatGPT and the other target hosts is pending.

The fresh Coolify package is intended to ship the existing CLI skills plus two connectors: the provided Coolify MCP with read-only permissions, and a hosted Coolify CLI operations environment. The native endpoint was reachable and challenged unauthenticated MCP requests. A valid read-only connection and the hosted CLI operations server have yet to be proven. Devbox Access, A2A and agent cards are separate runtime candidates. Search currently federates the existing Docstore and MemSearch tools through ContextForge. It does not require a new search process for this move.

### ChatGPT picker verified

ContextForge image commits `a3dd6b4f4` and `910275ab6` project MCP Apps metadata for the registered Docstore launcher and picker resource. Manual gateway deployment `veplzdanpakm2cv6oyd5nzb7` is live. The global MCP Apps setting remained off. Docstore's existing Logto virtual server gained its picker tool and resource. Family Court and Think were outside the change. The first gateway build failed before replacement because the patch searched the wrong install path.

The first ChatGPT launch rendered the panel, but Search failed when the widget inferred the wrong tool name. Runtime commit `45faff75c` calls the published ContextForge aliases explicitly and adds launcher parameter descriptions. Manual runtime deployment `heamnjmmnwozqbao3n1ragud` served the corrected HTML through the existing connector's canonical URL. ChatGPT kept the earlier HTML until the installed Docstore (Logto) connection was refreshed. Its existing OAuth account stayed connected. The app's editable description was filled and read back.

In the [live ChatGPT test](https://chatgpt.com/c/6b0a64cb-2648-83ea-b2d0-a042202e854b), the picker returned five matches for `ContextForge OAuth`. Selecting `REPO STRUCTURE — the one structure` displayed the document body and exact source reference. Clicking **Add reference to chat** showed **Reference added for your next message**. Logto discovery and authenticated tool listings also passed for Docstore, MemSearch, Search, Storage Read and Storage Write. See [urgent follow-ups](../URGENT-TODO.md) for the owner's next connector priorities. Storage writes still depend on the CLI skill, execution environment and the appropriate credentials.

## Exact legacy tool names

```text
advocatio-case-claim-gaps
advocatio-case-claims
advocatio-convert-office-document-to-pdf
advocatio-create-case-claim
advocatio-ocr-image
advocatio-open-probata-legal-response
advocatio-order-images-by-original-time
advocatio-plan-claim-followup
advocatio-read-file-metadata
advocatio-scrub-pdf-metadata
atomic-tools-atomic-tools
coolify-write-cancel-deployment
coolify-write-check-port-collision
coolify-write-coolify-api
coolify-write-create-application
coolify-write-create-database
coolify-write-create-project
coolify-write-create-service
coolify-write-delete-application
coolify-write-delete-application-env
coolify-write-delete-database
coolify-write-delete-project
coolify-write-delete-service
coolify-write-deploy-application
coolify-write-get-application
coolify-write-get-application-logs
coolify-write-get-database
coolify-write-get-deployment
coolify-write-get-infrastructure-overview
coolify-write-get-server
coolify-write-get-service
coolify-write-get-service-env
coolify-write-github-app-webhook
coolify-write-list-application-envs
coolify-write-list-applications
coolify-write-list-databases
coolify-write-list-deployments
coolify-write-list-deployments-for-app
coolify-write-list-projects
coolify-write-list-servers
coolify-write-list-services
coolify-write-restart-application
coolify-write-restart-database
coolify-write-restart-service
coolify-write-set-service-image
coolify-write-start-application
coolify-write-start-database
coolify-write-start-service
coolify-write-stop-application
coolify-write-stop-database
coolify-write-stop-service
coolify-write-update-application
coolify-write-update-project
coolify-write-upsert-application-envs
docs-info
docs-list
docs-query
docs-run
docs-select
docstore-capabilities
docstore-get
docstore-health
docstore-query
docstore-search
llm-probes-results-summary
llm-probes-tracked-models
mem-info
mem-list
mem-query
mem-run
mem-select
memsearch-expand
memsearch-recall
memsearch-search
memsearch-status
n8n-add-data-table-column
n8n-add-data-table-rows
n8n-archive-workflow
n8n-call-agent
n8n-create-agent
n8n-create-data-table
n8n-create-folder
n8n-create-workflow-from-code
n8n-delete-agent
n8n-delete-data-table-column
n8n-discover-agent-assets
n8n-execute-workflow
n8n-explore-node-resources
n8n-get-agent
n8n-get-agent-builder-reference
n8n-get-data-table-rows
n8n-get-node-types
n8n-get-workflow-best-practices
n8n-get-workflow-details
n8n-get-workflow-execution
n8n-get-workflow-history
n8n-get-workflow-sdk-reference
n8n-get-workflow-version
n8n-get-workflow-versions-diff
n8n-list-agent-versions
n8n-list-credentials
n8n-list-n8n-connect-services
n8n-list-workflow-tags
n8n-move-workflows-to-folder
n8n-mutate-agent
n8n-prepare-workflow-pin-data
n8n-publish-agent
n8n-publish-workflow
n8n-rename-data-table
n8n-rename-data-table-column
n8n-restore-workflow-version
n8n-revert-agent
n8n-search-agents
n8n-search-data-tables
n8n-search-folders
n8n-search-nodes
n8n-search-projects
n8n-search-workflow-executions
n8n-search-workflows
n8n-test-workflow
n8n-unpublish-agent
n8n-unpublish-workflow
n8n-update-agent-integration
n8n-update-folder
n8n-update-workflow
n8n-validate-agent
n8n-validate-node-config
n8n-validate-workflow
n8n-verify-agent-mcp-server
propria-runner-open-runner
```

## Resumption

Use the inventory to compare exact tool names, auth scopes and real readbacks as each custom server moves to the private Coolify runtime. Keep high-privilege endpoints, service identities and database boundaries separate inside the shared deployment. Preserve stable ContextForge resource URLs and retire old plugin entries by backend identity after migration or explicit owner approval. Treat headless MCP tool parity and interactive panel support as two live acceptance checks. Letta's server-side client and Letta Code are separate OAuth compatibility checks.

The new [runtime definition](../../modules/Probata/probata/deploy/mcp-runtime.yaml) starts with the existing authenticated Docstore control process. Its index and worker remain in the existing Docstore service. The VPS built the candidate image from the checked-out source. A probe inside the deployed Docstore environment used the current live worker API, fetched the picker HTML through MCP, returned three search matches, and read one complete document by its exact ID. This verifies the candidate's backend behavior. The interactive host bridge and the replacement plugin packages still require user-facing tests.

## Runtime membership

The owner directed reuse of existing MCP implementations and movement of the private upstream URLs after live checks. Keep the current ContextForge virtual server identities, Logto audiences, ownership and tool names.

| Server or family | Runtime treatment |
|---|---|
| Docstore | Existing control process plus the new picker. The worker, source tree and index stay in their existing locations. |
| MemSearch | Existing packaged fork at `927d52379e5d4d2ac498e2ac76c1ffa6217e4035`. The shared container runs that image's own entry point. It keeps the existing Milvus collection and embedding configuration. |
| Search | Keep the existing ContextForge virtual server. It combines tools from other backends. The Docstore and MemSearch tool IDs can continue to serve both their own virtual servers and Search after the gateways move. A separate Holdings/Unity search contract belongs with the Platform API. |
| Think | The owner directed a bottom-up rewrite. Preserve the existing source and tool inventory. The current deployment also has a persistent execution volume on the other VPS, which requires explicit placement if execution history is carried forward. |
| Sync | Held for the owner's requested discussion. |
| Coolify Write | Existing standalone service and ContextForge gateway. Its credential grants infrastructure writes. Verify the equivalent tool surface and private credential isolation before moving its upstream. |
| Family Court, Advocatio, Atomic Tools, Storage and Tool Runner | Existing custom capabilities to evaluate after Docstore and MemSearch. Confirm which are independent MCP processes and which are entry points in existing applications before moving their runtime. |
| LLM probes, SurrealDB Docs and SurrealDB Memory | Retained inventory. LLM probe read tools require a working dedicated route. SurrealDB MCP services keep their backing stores and separate scope. |
| Third-party servers and retired routes | Third-party servers stay federated. Retired tool names are historical inventory. |
