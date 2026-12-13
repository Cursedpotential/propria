# Logto cutover to Hetzner

## DEAD

- OVH Logto application stopped after the final PostgreSQL snapshot. The OVH database and migration snapshot remain available for recovery.

## PIVOTED

- Cloudflare DNS sends the public issuer directly to Hetzner Traefik. During verification, Cloudflare’s HTTP proxy returned error 1010 to a standard Python OAuth client. Hetzner returned 200 for the same client signature.
- The admin console uses `logto.int.mitechconsult.com` over Tailnet. The legacy admin hostname redirects there after its DNS change.

## RULINGS

- ContextForge is assigned to another session. Keep the existing Logto issuer `https://login.mitechconsult.com/oidc` and preserve owner-only MCP access.
- Deploy GitHub-backed Coolify apps. Restrict the `int.mitechconsult.com` DNS suffix to the Tailnet resolvers on Hetzner and Linode.

## UNCOMMITTED

- The abandoned local `modules/Probata/probata/deploy/hetzner/logto.yaml` draft is outside the release. Coolify uses `compose.logto-hetzner.yaml`.

## BLOCKED ON OWNER

- Fresh consumer ChatGPT and Claude browser session acceptance requires the owner session and any requested credentials or consent. Claude consumer acceptance is deferred by the owner.

## Live receipts

| Check | Evidence |
| --- | --- |
| Logto first writer | Coolify app `opkfx5kaz0kfmgleusnw04tv`, deployment `fjozn6wzxkl2frjwhh9m3wci`, source revision `6d8d1fc88` |
| PostgreSQL migration | Final bundle `logto-final-20261213T190138Z`. Source and target agree on 14 applications, two tenants, two users and 153 row-level security policies before registration tests. |
| Discovery and key continuity | Four OIDC and OAuth metadata URLs returned the canonical issuer and S256. The Hetzner and OVH public signing keys matched before DNS cutover. |
| Dynamic registration | `none`, `client_secret_post` and `client_secret_basic` each registered a fresh client. The token endpoint authenticated each client and rejected a deliberately invalid code with `invalid_grant`. These are distinct from a successful owner authorization-code exchange. |
| Tailscale DNS | CoreDNS applications `j9stkglpeucp3imgc74rtwxu` and `4ryoc6hmkpfpcigpanbctuax`, source `ead138921`, answer on `100.77.129.19:53` and `100.124.0.81:53`. The restricted suffix is active and the Windows system resolver returns the private admin address. |
| Logto console | `/console/` over ordinary Windows DNS and the Tailnet route returned 200. The same hostname forced to the public origin returned 403. The source-preservation rule is installed by `propria-tailnet-https-source.service`, source `21c51843c`. |
| MCP cloud connector | With its existing authenticated connection, the Codex cloud app created and read hosted Think graph `197434497632472584e54b6b149d8c0f`. The anonymous connector returned 401 and advertised the stable Logto issuer through RFC 9728 protected-resource metadata. |

## Outstanding verification

- Exercise a fresh owner sign-in from the consumer ChatGPT connector and the loopback PKCE browser client. Verify the returned authorization code, token and authenticated read separately from the existing connector receipt.
- Legacy Cloudflare records for other `.int` services are still present. The private resolver carries their current addresses to preserve access while their owning lanes complete migration. The Logto admin hostname has no public DNS record.
- The restored target database from the failed first attempt is preserved as `logto_pre_cutover_185821`. The final restored database `logto` is authoritative. No recovery data was deleted.

## Coordination

- Stele [DOC-319](https://app.stele-ai.dev/p/propria-bhian/nodes/DOC-319) records the migration evidence and the separate ContextForge assignment.
