# Owner step: add the DNS-01 resolver to Coolify's Traefik (TASK-293)

No Coolify tool can restart the proxy. A hand-made `docker compose up` would detach it from its 23 networks, which would take down `login.` and `mcp.`. Make this change in Coolify itself.

Where: Coolify > Servers > ovh-app > Proxy > Configuration.

1. Under `traefik:`, add an `environment:` block:

   ```yaml
       environment:
         - CF_DNS_API_TOKEN_FILE=/traefik/secrets/cf-dns-token
   ```

   The token file already exists on ovh-app at `/data/coolify/proxy/secrets/cf-dns-token`, mode 600. It holds Cloudflare token `0d5364e5`, with DNS Write and Zone Read on mitechconsult.com only. The same value is the Coolify project secret `CF_DNS_API_TOKEN`.

2. Under `command:`, keep the existing `letsencrypt` lines (HTTP-01) and add:

   ```yaml
         - '--certificatesresolvers.letsencrypt-dns.acme.dnschallenge=true'
         - '--certificatesresolvers.letsencrypt-dns.acme.dnschallenge.provider=cloudflare'
         - '--certificatesresolvers.letsencrypt-dns.acme.dnschallenge.resolvers=1.1.1.1:53,1.0.0.1:53'
         - '--certificatesresolvers.letsencrypt-dns.acme.storage=/traefik/acme-dns.json'
   ```

3. Save, then click Restart Proxy.

Afterwards, the agent will do the following. They need no restart.

- Add the dynamic file `propria-int-wildcard.yaml`. It holds a router with `tls.certResolver: letsencrypt-dns` and `domains: [{main: "*.int.mitechconsult.com"}]`.
- Switch every `*.int` router's `certResolver` to `letsencrypt-dns`.

Deadline: after the move, the per-host certificates cannot renew over HTTP-01. The first to expire is `kasm.int` on 2026-12-31, and renewal is attempted from about 2026-12-01. Every other `int.` certificate is valid until February 2027.
