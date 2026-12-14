# ContextForge DNS migration MCP readback

December 14, 2026, 23:37–23:39 UTC. The checks ran from Hetzner with the existing Windows user-scoped ContextForge client bearer. ContextForge identified itself as 1.1.2. The live registry showed 20 enabled virtual servers and 24 enabled upstream gateways. [Routing task](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-293) · [Migration plan](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-319)

The tool count comes from an authenticated `tools/list`. A read result requires a successful `tools/call`. Each route below challenged anonymous initialization with HTTP 401. Exact OAuth metadata identifies the named URL as the protected resource and Logto as the authorization server.

| Endpoint | Tools visible to saved bearer | Read-only result | OAuth metadata |
| --- | ---: | --- | --- |
| [Gateway](https://mcp.mitechconsult.com/mcp) | 193 | Aggregate tools listed | Anonymous response omitted a resource metadata URL. Both well-known discovery paths returned 404. |
| [Think](https://think.mcp.mitechconsult.com/mcp) | 0 | Saved bearer has no visible tools. The connected Unified Thinking app returned a graph list. | Advertised the named host with the UUID path. |
| [Agent Workers](https://agent-workers.mcp.mitechconsult.com/mcp) | 12 | Codex health timed out at 19 seconds. | Advertised the named host with the UUID path. |
| [Storage Read](https://storage-read.mcp.mitechconsult.com/mcp) | 3 | Stat of `/exchange` returned a tool error. | Advertised the named host with the UUID path. |
| [Storage Write](https://storage-write.mcp.mitechconsult.com/mcp) | 7 | Stat of `/exchange` returned a tool error. | Advertised the named host with the UUID path. |
| [Surreal Cloud DB](https://surreal-cloud-db.mcp.mitechconsult.com/mcp) | 13 | Database info timed out at 19 seconds. | Advertised the named host with the UUID path. |
| [Surreal Agent Memory](https://surreal-agent-memory.mcp.mitechconsult.com/mcp) | 6 | Inspection of an existing verification record timed out at 19 seconds. An earlier same-turn read of the record returned a result on the UUID route. | Advertised the named host with the UUID path. |
| [Holdings Personal](https://holdings-personal.mcp.mitechconsult.com/mcp) | 0 | The two registered tools are private to the recorded Holdings owner. | Advertised discovery returned 404. |
| [Docstore](https://docstore.mcp.mitechconsult.com/mcp) | 6 | Capabilities returned a result. The direct health call timed out at 19 seconds and the connected Docstore Logto app health check returned healthy. | Exact |
| [Coolify](https://coolify.mcp.mitechconsult.com/mcp) | 48 | Server list returned a result. The connected Coolify RW app returned MCP `-32603` for the same operation. | Exact |
| [Surreal Docs](https://surrealdb.mcp.mitechconsult.com/mcp) | 14 | Named-route database info timed out at 19 seconds. Database info returned data on a separate named-route registry probe and in the connected Surreal Docs tool. | Exact |
| [MemSearch](https://memsearch.mcp.mitechconsult.com/mcp) | 4 | Status returned a tool error. The live registry marks the upstream unreachable, and the connected app also returned MCP `-32603`. | Exact |
| [Dev Docs](https://dev-docs.mcp.mitechconsult.com/mcp) | 7 | Context7 resolved a library for a Python documentation query. | Exact |
| [Search](https://search.mcp.mitechconsult.com/mcp) | 6 | Docstore search timed out at 19 seconds. MemSearch status returned a tool error. | Exact |
| [Seafile](https://seafile.mcp.mitechconsult.com/mcp) | 0 | The private upstream gateway and both private tools have a different registered owner from the virtual server. The saved bearer saw zero on both named and UUID paths. | Exact |
| [Holdings Read](https://contextforge.int.mitechconsult.com/holdings-read/mcp) | 13 | Filestash working-directory read timed out at 19 seconds. | Private bearer route |
| [Holdings Write](https://contextforge.int.mitechconsult.com/holdings-write/mcp) | 18 | Filestash working-directory read timed out at 19 seconds. | Private bearer route |
| [People Discovery](https://contextforge.int.mitechconsult.com/people-discovery/mcp) | — | Initialized. Tool listing timed out on two sessions. The public UUID route exposed one model-visible tool in a separate probe, and the workspace resource did not load there. | Private bearer route |
| [Propria Surreal DB](https://contextforge.int.mitechconsult.com/propria-surreal-db/mcp) | 14 | Listing existing tables timed out at 19 seconds. The earlier database-specific receipt records successful reads through this route. | Private bearer route |
| [Custom Runtime](https://contextforge.int.mitechconsult.com/custom-runtime/mcp) | 30 | Time tool returned a result for `America/New_York` in 18.9 seconds. | Private bearer route |
| [File Toolkit](https://contextforge.int.mitechconsult.com/file-toolkit/mcp) | — | Initialized. Tool listing timed out on two sessions. A separate UUID probe listed eight, and the repair catalog read timed out. | Private bearer route |

The earlier database-specific and gateway migration receipts preserve their own operation-level readbacks. A timeout above records this run’s observed client result. [December 14 database receipt](2026-12-14-contextforge-propria-surreal-db.md) · [December 13 ContextForge handoff](../handoffs/HANDOFF-2026-12-13-contextforge-hetzner.md)

## Retest after routing and capacity changes

The second pass started at 23:40 UTC. It used the same saved bearer at two concurrent requests. All 14 named public aliases rejected anonymous initialization with HTTP 401, served the advertised discovery document, and advertised their exact named `/mcp` URLs and Logto. Each of the six private aliases also rejected anonymous initialization and returned an authenticated tool list.

| Endpoint | Retest evidence |
| --- | --- |
| Agent Workers | Codex health returned a result in 15.4 seconds. |
| Surreal Cloud DB | Database info returned a result in 18.7 seconds. |
| Surreal Agent Memory | Inspected the existing deployment verification record in 11.7 seconds. |
| Holdings Read and Write | Both Filestash working-directory reads returned results, in 15.8 and 13.2 seconds. |
| People Discovery | Listed one model-visible tool and returned the sources read in 1.2 seconds. |
| Propria Surreal DB | Listed the existing database tables in 2.1 seconds. |
| Search | Docstore search returned results in 18.3 seconds. MemSearch status returned a tool error. |
| File Toolkit | Listed eight tools and returned the repair catalog in 1.2 seconds. |
| Docstore and Surreal Docs | On a subsequent pass with a longer client deadline, Docstore health returned in 1.2 seconds. Surreal Docs listed tables in 32.6 seconds and returned database info in 1.5 seconds. |
| Coolify, Dev Docs, and Custom Runtime | Server list, Context7 library resolution, and the Time operation passed again. |
| Storage Read, Storage Write, and MemSearch | Their tool calls returned explicit errors again. |
| Think, Holdings Personal, and Seafile | The saved machine bearer continued to see zero tools. The three named OAuth resource documents matched. |

## MemSearch forwarding diagnosis

The live ContextForge gateway targets [the private MemSearch service](https://memsearch-mcp.tilapia-skilift.ts.net/mcp). From Hetzner, it resolved to the Tailscale service IP `100.100.176.138` and returned HTTP 502 to MCP initialize. On OVH-Files, Tailscale Serve showed the existing tailnet-only service forwarding `/` to `http://100.91.190.107:8189`. The host has no listener on 8189. Docker publishes the running MemSearch container on the host’s tailnet address at `100.91.190.107:8476` and the host listener is bound to that address.

A direct MCP session from Hetzner to `http://ovh-files.tilapia-skilift.ts.net:8476/mcp` initialized, listed `search`, `expand`, `recall`, and `status`, and returned a successful status result. The real collection `agent_session_memory_nemotron3` reported 15,459 rows. The status check skipped the embedding probe. The route test and host inspection were read-only. [Documented service history](../handoffs/HANDOFF-2026-11-27-propria-plugin-retirement.md) · [MemSearch task](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-292)

The routing operator updated the existing OVH-Files Tailscale Serve handler to `http://100.91.190.107:8476` on HTTPS port 443. The private service then initialized, listed all four tools, and returned successful status. ContextForge initially still returned immediate tool errors. Its live registry marked the existing gateway and tools reachable at 23:42:49 UTC. A fresh saved-bearer check then confirmed that [MemSearch](https://memsearch.mcp.mitechconsult.com/mcp) and [Search](https://search.mcp.mitechconsult.com/mcp) both returned status with 15,459 rows and two semantic hits for the same engineering query. [Tailscale Services](https://tailscale.com/docs/features/tailscale-services)

The installed MemSearch connector still returned MCP `-32603` in a separate check after direct ContextForge reads succeeded. Its saved OAuth grant lists `mcp-gateway` and standard OIDC scopes. The live named, legacy, and UUID MemSearch resources each advertise `mcp:access` instead. The working Docstore Logto connector shows a saved `mcp:access` grant. The legacy and UUID MemSearch routes also returned successful status with the saved machine bearer. The grant mismatch is a concrete connector-side finding. The hosted error gives no downstream OAuth response, so the exact rejection remains unverified. The November audit observed the same connector error while its machine route worked. [Current MemSearch OAuth metadata](https://memsearch.mcp.mitechconsult.com/.well-known/oauth-protected-resource/mcp) · [Prior connector evidence](../handoffs/HANDOFF-2026-11-27-propria-plugin-retirement.md)

## Existing client routes

These checks replayed each configured URL with its saved bearer from Hetzner. Counts show tools visible to that credential. The Think entries in Codex, Claude Code, and OpenCode use their own OAuth sessions. Fresh interactive sign-in was outside this run.

| Client | Current configured routes |
| --- | --- |
| Codex | Surreal Docs UUID lists 14. Agent Workers UUID lists 12. Think uses `https://mcp.mitechconsult.com/think/mcp` with OAuth. |
| Claude Code | Agent Workers UUID lists 12. Think uses the same OAuth alias. |
| Gemini CLI | The saved `propria-docs` UUID `aca1b85df0ef49acaf152617f043bc96` returns authenticated HTTP 404 and is absent from the live virtual-server registry. |
| OpenCode | Docstore alias lists 6. Surreal Docs, Coolify, and MemSearch UUIDs list 14, 48, and 4, respectively. Think uses the same OAuth alias. Saved `n8n-mcp` UUID `c961807d29e24cd790987ff05d940e7c` and `family-court-console` UUID `0b85f64905be468ba477d75cb2a80323` return authenticated HTTP 404 and are absent from the live virtual-server registry. |
| Connected tools | Docstore Logto health, Unified Thinking graph list, and Surreal Docs info returned data. Coolify RW and MemSearch returned MCP `-32603`. Storage Read and Storage RW each returned an error for `/exchange` stat. |
