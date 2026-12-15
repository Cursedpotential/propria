# Legal Work Desk private hostname

The existing OVH route for [Legal Work Desk](https://legal.int.mitechconsult.com/) now forwards to the native private Tailscale service. The alias accepts the owner's verified Tailscale workstation peer over IPv4 and IPv6 and removes caller-supplied proxy identity headers. The native browser backend signs its requests to the independent Legal API. The former upstream passed the alias as its Host, triggering the old public ingress check and returning HTTP 401.

## Live verification

December 14, 2026 Eastern. Tests used HTTPS with normal certificate validation. The owner-peer requests ran from OVH through a temporary SSH reverse forward that originated the HTTPS connection on the owner's workstation.

| Request | Result |
| --- | --- |
| Owner peer, `GET /` | HTTP 200, page title `Legal Workspace`, no redirect |
| Owner peer, `GET /review` | HTTP 200, no redirect |
| Owner peer, `GET /api/legal/v1/auth/whoami` | HTTP 200, identity source `signed-bff` |
| Owner peer, `GET /api/legal/v1/claims` | HTTP 200, zero records returned |
| Non-owner Linode peer to OVH's Tailnet address, `GET /` and `GET /api/legal/v1/auth/whoami` | HTTP 403 for both, including with caller-supplied identity headers |
| Linode to the OVH public IP using the alias for TLS, the same two paths | HTTP 403 for both |
| Native private service, `GET /` | HTTP 200 |
| Owner peer, `GET /office/hosting/discovery` and `GET /api/legal/v1/office/status` | HTTP 200. Office discovery still advertises the native Tailscale hostname. Embedded editing from the custom origin remains unverified. |

OVH Traefik loaded the [tracked route](../planning/routing-auth-plan-20261129/traefik/propria-public-portal.yaml) at SHA-256 `940c0db9a93b6c129aea27575343af80a3501c83f98077456916bf2ecfbf9b15`. Its original copy is retained at `/data/coolify/proxy/backups/propria-public-portal.pre-legal-owner-20261214.yaml`. The DNS record still points to the existing OVH Tailnet address. The browser render and embedded editing require separate owner verification. [TASK-293](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-293).
