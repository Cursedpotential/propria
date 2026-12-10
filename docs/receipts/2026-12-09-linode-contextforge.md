# Linode ContextForge restoration — December 9, 2026

## Current service and data authority

ContextForge is running on Linode with the current operational PostgreSQL snapshot. The restored private entry is **https://contextforge.int.mitechconsult.com**, resolving to **100.124.0.81**. The existing private Tailscale service **https://contextforge.tilapia-skilift.ts.net** was also restored and returned trusted HTTPS 200 for health. Its exact Linode service host was approved and advertised; the old source service host was drained without ACL changes. The old OVH ContextForge app is stopped; its retained database is a recovery snapshot, not the current writer.

Automatic approval review rejected the public MCP DNS change. The public apex and wildcard MCP records still point to OVH, and that public cutover remains pending explicit approval. Do not resume the old app against its stale database or treat this as completed public routing.

## Current registry and scoped upstream changes

The source registry was queried directly and read back after restoration:

| Record | Preserved count |
| --- | ---: |
| Gateways | 26 |
| Virtual servers | 17 |
| Tools | 202 |
| Server/tool associations | 217 |

At **17:45:53 UTC**, four gateway URL fields and 76 corresponding tool URL fields were retargeted on Linode in one transaction:

| Existing upstream | Linode upstream | Tools |
| --- | --- | ---: |
| `http://100.72.169.40:8765/mcp` | `http://coolify-mcp:8765/mcp` | 46 |
| `http://mcp-runtime.tilapia-skilift.ts.net/time/mcp` | `http://mcp-runtime-linode.tilapia-skilift.ts.net/time/mcp` | 3 |
| `http://mcp-runtime.tilapia-skilift.ts.net/everything/mcp` | `http://mcp-runtime-linode.tilapia-skilift.ts.net/everything/mcp` | 14 |
| `http://mcp-runtime.tilapia-skilift.ts.net/everything-http/mcp` | `http://mcp-runtime-linode.tilapia-skilift.ts.net/everything-http/mcp` | 13 |

Predicates checked each expected old URL and count before writing. A before/after fingerprint verified that IDs, encrypted gateway credentials and OAuth configuration, encrypted tool credentials and headers, server IDs and associations stayed identical. Its SHA-256 is `444366bfb3fd2834c32c06df95f718108ed5845c53408ae317b21b9f4fe4481c`.

Other older backend addresses were preserved pending their own restoration. The retained MemSearch registration does not mean that its excluded backend was migrated or repaired.

## Actual authentication and tool use

Verification used the existing configured administrator credential through the application's supported **POST /auth/login** endpoint. No JWT claims were fabricated and no authentication setting was disabled. The verification session was logged out afterward.

| Check | Result |
| --- | --- |
| Unauthenticated canonical MCP initialize | HTTP 401 with a bearer challenge |
| Native administrator login | HTTP 200 |
| Runtime virtual server initialize | HTTP 200 |
| Runtime tools/list | HTTP 200, 30 tools |
| Runtime `runtime-time-get-current-time` call | HTTP 200, `isError=false`, no JSON-RPC error |
| Coolify virtual server initialize | HTTP 200 |
| Coolify tools/list | HTTP 200, 48 tools |
| `coolify-write-list-servers` call | HTTP 200, `isError=false`, no JSON-RPC error |
| Verification session logout | HTTP 200 |

The original server IDs are retained: runtime `c67acc8362244ef8b3f9f8c8a381af87` and Coolify `e0bc95b5e93148e785154c350fc72830`.

Through the prepared public HTTPS origin, `/coolify/mcp` rejected an unauthenticated initialize with HTTP 401 and the exact metadata URL `https://mcp.mitechconsult.com/.well-known/oauth-protected-resource/coolify/mcp`. Both alias and canonical protected-resource metadata returned HTTP 200. They retain the Logto authorization server `https://login.mitechconsult.com/oidc`, their corresponding resource URLs, header bearer transport and the original scopes.

## Ingress and private access

The ingress owner changed the existing unproxied private ContextForge and Workbench DNS records to Linode while preserving TTL 300. ContextForge's normal private hostname returned HTTP 200 for health at **100.124.0.81**.

Traefik retains the existing source tailnet-only middleware, allowing only `100.64.0.0/10` and `fd7a:115c:a1e0::/48` for the private names. Trusted HTTPS tests from OVH through the tailnet returned HTTP 200; requests for the same private names through Linode's public address returned HTTP 403.

The existing source DNS-challenge resolver and its credential file were carried over directly between servers. The current target HTTP ACME account and both Logto certificate entries were preserved; 13 selected MCP certificates were added. One existing wildcard certificate and its DNS-resolver account were imported into the separate DNS ACME store. The proxy was recreated once and returned healthy. No duplicate public MCP file-provider routers were added; the application Docker labels remain their owner.

[Proxy configuration and receipt](../../modules/Probata/probata/deploy/linode/proxy/README.md) records the exact paths, rollback snapshot, preserved network memberships and Logto boundary.

Private runtime receipts are under `/data/probata/migration-20261209/core-apps/`: `contextforge-registry-topology.json`, `contextforge-retarget-receipt.json`, `contextforge-entry-verification.json`, and `ingress-prep/`. Credentials and private keys are outside Git.


## Later restored backends

The existing Holdings and native worker backends were subsequently restored. Ten Holdings tool URLs now use the local Docker alias, and the native worker gateway, nine tools, and three A2A endpoints use Linode's private address. Counts, IDs, encrypted credentials, and associations stayed intact. Real ContextForge calls returned an existing Holdings observation and the Linode devbox identity. The [Holdings/workers receipt](2026-12-09-linode-holdings-workers.md) records exact transactions and tests.

The existing Docstore gateway remains at `https://docstore-mcp.tilapia-skilift.ts.net/mcp`. After its protected service moved to Linode, the existing ContextForge virtual server `87cc9de6ea614d6b9bb816061be4c172` listed all six tools. An actual `docstore-search` call with `domain=probata`, `query=Propria`, `limit=1`, and `rerank=false` returned HTTP 200 with no JSON-RPC or tool error. Its stored gateway credential, tool/server IDs, and schema were unchanged; the verification session was logged out.

The managed proxy now pins its existing `probata` address to `172.19.0.8`, matching the Platform API's exact trusted-proxy CIDR. A managed recreation preserved that address, all four network memberships, and healthy proxy status. Normal private Workbench HTTPS returned HTTP 200 after its final data migration.
