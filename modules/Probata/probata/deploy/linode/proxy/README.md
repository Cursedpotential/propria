# Linode Logto ingress

Live on `linode-propria` as of `2026-12-09T14:27:03Z`. Coolify server `snqgfjkhypwrseewksjhlava` runs one Traefik v3.8 proxy. The file provider loads [`propria-logto.yaml`](propria-logto.yaml) from `/data/coolify/proxy/dynamic/`. Traefik reaches both Logto ports over the shared Coolify application network.

| Host | HTTPS backend | HTTP behavior |
| --- | --- | --- |
| `login.mitechconsult.com` | `http://logto:3001` | Redirect to HTTPS |
| `logto.mitechconsult.com` | `http://logto:3002` | Redirect to HTTPS |

Both services pass through the original Host and use Traefik's HTTPS forwarding. The issuer remains `https://login.mitechconsult.com/oidc`. The three priority-300 discovery aliases rewrite to `/oidc/.well-known/openid-configuration`. The compression middleware keeps the source content-type exclusions, including `text/event-stream`.

The `letsencrypt` resolver uses `/data/coolify/proxy/acme.json` with mode `0600` and owner `root:root`. Only the two Logto certificate/key entries and their resolver account were transferred directly from OVH. The original target ACME store, proxy Compose and generated catch-all were captured in `/data/coolify/proxy/backups/task308-logto-before-20261209T142220Z/` before changes. Coolify's proxy setting `redirect_enabled=false` removed the generated fallback and its error-pages container. Unknown hosts now receive Traefik's normal 404.

During staging, the running ACME resolver overwrote the first import. The successful sequence temporarily omitted the routers' resolver references, restored the filtered ACME state and restarted the proxy through Coolify. After Traefik loaded the imported certificates, the final resolver references were restored.

The existing LiteLLM client endpoint is the private Tailscale service `https://litellm.tilapia-skilift.ts.net`. The Linode backend listens on `127.0.0.1:4110`. The public `llm.mitechconsult.com` host is unrouted.

## Current routing state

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
