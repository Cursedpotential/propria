# DNS-01 resolver on Coolify's Traefik (TASK-293) — DONE 2026-11-30

Applied 2026-11-30 17:44 UTC by Claude Code (Opus 5.5) from the CLI, through Coolify's own API. No UI, no hand-run `docker compose`.

## Method (repeatable)

Coolify stores the proxy compose in its database (`servers.proxy.last_saved_proxy_configuration`) and rewrites `/data/coolify/proxy/docker-compose.yml` from it on restart. The 16:01 UI attempt never reached that field (the database held only the original `system` version), so the restart regenerated the old file.

The Coolify API (this instance) has the endpoints:

- `GET   /api/v1/servers/{uuid}/proxy` (configuration needs a `read:sensitive` token)
- `PUT   /api/v1/servers/{uuid}/proxy/configuration` body `{"configuration": "<full compose yaml>"}` — saves to the database, records a version, writes the file on the server
- `POST  /api/v1/servers/{uuid}/proxy/restart` — queues Coolify's `RestartProxyJob`, which reconnects the proxy's networks itself

ovh-app server uuid: `fmuao9enq3nxk8qw5hqjzzce`. Calls made with the coolify-write connector's `coolify-write-coolify-api` passthrough (`confirm_destructive=true`).

The saved compose is `coolify-proxy-docker-compose.yml` in this folder. Additions:

```yaml
    environment:
      - CF_DNS_API_TOKEN_FILE=/traefik/secrets/cf-dns-token
...
      - '--certificatesresolvers.letsencrypt-dns.acme.dnschallenge=true'
      - '--certificatesresolvers.letsencrypt-dns.acme.dnschallenge.provider=cloudflare'
      - '--certificatesresolvers.letsencrypt-dns.acme.dnschallenge.resolvers=1.1.1.1:53,1.0.0.1:53'
      - '--certificatesresolvers.letsencrypt-dns.acme.storage=/traefik/acme-dns.json'
```

The token file is `/data/coolify/proxy/secrets/cf-dns-token` on ovh-app (mode 600; Cloudflare token with DNS Write and Zone Read on mitechconsult.com only; same value as the Coolify project secret `CF_DNS_API_TOKEN`).

## Result

- Restart: container started 17:44:39 UTC; networks 21 before, 21 after (same names). Outage about 20-25 s.
- After: `login.` OIDC discovery 200, `mcp./mcp` anonymous 401, coolify.int, workbench.int and `coolify.tilapia-skilift.ts.net` answer.
- Dynamic files (no restart needed): added `propria-int-wildcard.yaml` (wildcard `*.int.mitechconsult.com`, resolver `letsencrypt-dns`); every `*.int` router in `propria-public-portal.yaml`, `propria-coolify-int.yaml` and `filestash-owner-logto.yaml` now uses `letsencrypt-dns`. Backups: `/data/coolify/proxy/backups/*.20261130T174753Z.bak`.
- Wildcard cert issued (Let's Encrypt YR2, valid to 2027-02-28). Names without a valid per-host cert (workbench.int, coolify.int, ...) now serve it. Names that already held a per-host cert (contextforge, filestash, devbox, kasm ...) still serve it until it expires.

## Rollback

`PUT .../proxy/configuration` with the previous compose (Coolify keeps versions; also `ProxyConfigurationVersion`), then `POST .../proxy/restart`. Restore the dynamic files from the backups.
