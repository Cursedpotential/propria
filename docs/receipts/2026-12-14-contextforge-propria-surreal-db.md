# Propria SurrealDB through ContextForge

December 14, 2026. The [private MCP endpoint](https://contextforge.int.mitechconsult.com/propria-surreal-db/mcp) and virtual server `propria-surreal-db` connect to `propria-surreal-analysis` on Linode. This is the SurrealDB 4.0.1 instance the Platform API and Proffer Worker use. The new gateway uses the database's existing [native MCP transport](https://surrealdb.com/docs/integrate/ai-agents/mcp/embedded) over its tailnet HTTPS service. The gateway remains on Hetzner.

## Scope and live proof

The default target is `analysis/main`, which holds the shared Reference and reviewed Analysis data. Root introspection also found `analysis/raw`, `analysis/geo`, `analysis/geo2`, `propria/platform`, `probata/docs` and `think/workspace` on the same instance. They retain their existing access paths and permissions.

- ContextForge published all 14 native operations on the private virtual server. Authenticated `query` returned the expected `analysis/main` scope and `list` returned existing application tables.
- Wrote an actual route verification receipt in a dedicated temporary table through `query`, then opened a new MCP session and read the exact record through `select`.
- Removed the verification table and independently confirmed it was absent. Existing application tables were left intact.
- Anonymous initialization was rejected. The database also denied an explicit `analysis/raw` request from this scoped connection.
- The connection uses a new dedicated database-level Editor for `analysis/main`. ContextForge stores its encrypted upstream authorization and scope headers. Existing credentials and roles were preserved.

The similarly named `surreal-cloud-db` alias still points to the separate vendor-hosted Earth `main/main` instance. Its old operational verification record could be read, and the inspected live application environments on Linode and Hetzner had no configured writer pointing there. The `surrealdb` alias is the existing Surreal Docs connection. Neither is the write destination for Propria Analysis.

## Other ContextForge checks from this audit

| Connection | Observed through ContextForge |
| --- | --- |
| Agent Workers | Restored `/agent-workers/mcp` to the existing team virtual server. The alias published 12 tools and returned the Linode devbox health result. The OAuth resource document matched the alias. |
| File Toolkit | Exercised all eight published tools with real public inputs. PDF, JSON, and XML artifacts reopened and matched their SHA-256 receipts. |
| People Discovery | Opened the app, loaded the hosted workspace resource and ran a source-list call. Workspace actions retain their app visibility. |
| Think | Listed 25 tools. Graph listing and the JavaScript code-mode read passed under its existing owner scope. |
| Docstore and Dev Docs | Docstore search and picker calls returned real data. IBM ContextForge Docs, Context7, and Glide Docs searches returned results. |
| Coolify, Seafile Pro and the shared runtime | Existing control-plane and Seafile instance reads returned results. Both example transports and the Time tool answered live. Individual production mutations were outside these checks. |
| Surreal Cloud DB and Agent Memory | Reconnected their existing private upstreams to the shared Linode runtime without modifying membership or credential bytes. Cloud DB returned its old verification record. Agent Memory exact inspection and context returned the saved fact. Recall returned hits, and those hits did not contain that exact fact. |
| Holdings | Filestash `pwd` and `ls` passed. The distinct Holdings catalog tools still reference a Linode-only Docker hostname from Hetzner, and the actual Linode search backend returned HTTP 503 even using its own correct request shape. The old workflow-status tool also remains unresolved. |
| Storage, Search and legacy Coolify entries | The existing Storage REST tool calls to the former OVH OpenList destination failed. Search's Docstore side passed and its MemSearch side failed. The Coolify virtual server has two legacy LLM-probe REST tools outside its verified Coolify upstream. |

The [hosted MCP assignment](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-291) tracks the remainder. Route definitions are in [Propria SurrealDB ingress](../../modules/Probata/probata/deploy/hetzner/proxy/propria-surreal-db.yaml) and [Agent Workers ingress](../../modules/Probata/probata/deploy/hetzner/proxy/propria-agent-workers.yaml).
