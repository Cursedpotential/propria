# Linode ingress

Live on `linode-propria` as of `2026-12-09T14:27:03Z`. Coolify server `snqgfjkhypwrseewksjhlava` runs one Traefik v3.8 proxy. The file provider loads [`propria-logto.yaml`](propria-logto.yaml) from `/data/coolify/proxy/dynamic/`. Traefik reaches both Logto ports over the shared Coolify application network.

| Host | HTTPS backend | HTTP behavior |
| --- | --- | --- |
| `login.mitechconsult.com` | `http://logto:3001` | Redirect to HTTPS |
| `logto.mitechconsult.com` | `http://logto:3002` | Redirect to HTTPS |

Both services pass through the original Host and use Traefik's HTTPS forwarding. The issuer remains `https://login.mitechconsult.com/oidc`. The three priority-300 discovery aliases rewrite to `/oidc/.well-known/openid-configuration`. The compression middleware keeps the source content-type exclusions, including `text/event-stream`.

The `letsencrypt` resolver uses `/data/coolify/proxy/acme.json` with mode `0600` and owner `root:root`. The initial 14:27 UTC transfer contained the two Logto certificate/key entries and their resolver account. The later core-ingress merge below retained those certificate entries and the current target account. The original target ACME store, proxy Compose and generated catch-all were captured in `/data/coolify/proxy/backups/task308-logto-before-20261209T142220Z/` before changes. Coolify's proxy setting `redirect_enabled=false` removed the generated fallback and its error-pages container. Unknown hosts now receive Traefik's normal 404.

During staging, the running ACME resolver overwrote the first import. The successful sequence temporarily omitted the routers' resolver references, restored the filtered ACME state and restarted the proxy through Coolify. After Traefik loaded the imported certificates, the final resolver references were restored.

The existing LiteLLM client endpoint is the private Tailscale service `https://litellm.tilapia-skilift.ts.net`. The Linode backend listens on `127.0.0.1:4110`. The public `llm.mitechconsult.com` host is unrouted.

## Core ingress added at 17:48 UTC

[traefik.yaml](traefik.yaml) records the saved Coolify proxy configuration. It preserves the four runtime networks, existing settings and HTTP resolver, pins its existing `probata` address to `172.19.0.8` so the Platform API exact trusted-proxy CIDR remains valid, and adds the source DNS-challenge resolver for private names. Its Cloudflare credential remains in a private mounted file; Git contains only the file reference.

[propria-core-private.yaml](propria-core-private.yaml) routes Workbench to `platform-api:8000` and ContextForge to `contextforge:4444`. [propria-tailnet-only.yaml](propria-tailnet-only.yaml) preserves the exact existing `100.64.0.0/10` and `fd7a:115c:a1e0::/48` allow ranges. No public access was added to either private host.

Thirteen existing public MCP certificates were merged into `acme.json`, retaining both Logto certificates and the existing target resolver account. The source wildcard certificate for `*.int.mitechconsult.com` and its DNS-resolver account were copied into the separate `acme-dns.json`. Both stores remain mode `0600`. The private token moved directly server-to-server. Rollback copies and hashes are in `/data/coolify/proxy/backups/task308-core-before-20261209T174652Z/`.

Traefik was recreated once after importing the stores while stopped. Trusted TLS calls from the tailnet returned HTTP 200 for both private `/health` routes; the same private hosts through the public origin returned HTTP 403. ContextForge public-origin health returned HTTP 200. Private Workbench and ContextForge DNS were changed to `100.124.0.81` by the ingress owner. ContextForge was then verified through its normal private name. Workbench subsequently completed its final data migration and normal private HTTPS returned HTTP 200. The existing Tailscale ContextForge service also returned trusted HTTPS 200 after its exact Linode service host was approved and advertised and the old source host was drained.

The public MCP DNS cutover was rejected by automatic approval review and remains pending. ContextForge is authoritative on Linode through its private entry; the old source app remains stopped. Do not resume its stale source database. The existing Docker labels own public MCP routes; no duplicate file-provider routes were added. See the [ContextForge receipt](../../../../../../docs/receipts/2026-12-09-linode-contextforge.md).

## Logto routing state

Public DNS remains on OVH because automatic approval review requires explicit user approval for the public cutover. OVH Logto resumed, and Linode Logto is stopped. The TLS and route results below record the successful pre-cutover checks. LiteLLM now serves its existing private Tailscale endpoint from Linode. See the [current auth authority](../auth-routing-acceptance.md) before continuing; any new public cutover uses a fresh Logto-only snapshot.

## Verification

| Check | Result |
| --- | --- |
| Trusted TLS at Linode local SNI | Both leaf certificates matched OVH byte for byte. `login.mitechconsult.com` expires `2027-02-20T18:59:41Z`, and `logto.mitechconsult.com` expires `2027-02-20T16:38:17Z`. |
| Canonical discovery and aliases | All three aliases returned the same discovery document as the canonical path. Issuer, JWKS URI, authorization, token and registration endpoints matched OVH. |
| JWKS | One public key, identical to the OVH set. SHA-256 `4e54e6b1a544d23936061c860712388642bc6848a0da9e96eee832e046391884`. |
| Redirects | Both HTTP roots returned 302 to HTTPS. Admin HTTPS root returned 302 to `/console`, which returned 200. |
| Proxy health and private routing | Traefik was healthy, the error-pages container was absent, and the unconfigured public LiteLLM host returned 404. |

The pre-cutover checks used direct origin resolution so the production DNS could remain on OVH. The live route file SHA-256 is `04d5250d90f9658a0ffa43441863ce15075f99a76d90e24d880dcb75fb1198c7`.

Run on Linode to check the issuer through Traefik and verify the installed file:

```bash
curl --fail --silent --show-error \
  --resolve login.mitechconsult.com:443:127.0.0.1 \
  https://login.mitechconsult.com/oidc/.well-known/openid-configuration
sha256sum /data/coolify/proxy/dynamic/propria-logto.yaml
```
