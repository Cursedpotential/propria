# CoreDNS Public - ACME DNS-01 for Internal Zones

## Overview
Single CoreDNS instance serving both:
- **Internal**: `int.mitechconsult.com` (Tailscale clients) via Tailscale IP
- **Public**: `_acme-challenge.int.mitechconsult.com` (Let's Encrypt DNS-01) via public IP

## Architecture
```
┌─────────────────────────────────────────────────────────────┐
│                    Single CoreDNS Container                 │
├──────────────────────────────┬──────────────────────────────┤
│  Internal (Tailscale IP)     │  Public (Public IP)         │
│  int.mitechconsult.com:53    │  _acme-challenge.*.*.int:53 │
│  CNAMEs → Tailscale          │  RFC 2136 for ACME          │
│  DoT :853                    │  DoT :853                   │
└──────────────────────────────┴──────────────────────────────┘
```

## Files
```
deploy/dns/
├── Corefile.template          # Template with {{COREDNS_TSIG_SECRET}}
├── Corefile                   # Rendered at deploy time
├── Dockerfile                 # coredns/coredns:1.12.0 + zones + certs
├── docker-compose.yml         # Public ports 53/853 on public network
├── .env.example               # Environment template
├── deploy.sh                  # Render + validate + deploy
├── Corefile                   # Rendered at deploy time
├── int.mitechconsult.com.zone # Internal zone (CNAMEs → Tailscale)
├── zones/
│   └── _acme-challenge.int.mitechconsult.com.db  # ACME zone
├── certs/
│   ├── server.crt             # DoT cert (self-signed)
│   └── server.key             # DoT key
├── .env.example               # Environment template
└── deploy.sh                  # Render + validate + deploy
```

## Quick Start

### 1. Generate TSIG Secret
```bash
tsig-keygen acme-updater > /tmp/tsig.key
# Output: key "acme-updater" { algorithm hmac-sha256; secret "BASE64_SECRET=="; };
```

### 2. Configure Environment
```bash
cp .env.example .env
# Edit .env and set COREDNS_TSIG_SECRET=BASE64_SECRET_FROM_STEP_1
```

### 3. Deploy
```bash
./deploy.sh
```

## Cloudflare Setup (One-Time)
In Cloudflare DNS for `mitechconsult.com`:
```
Type: NS
Name: _acme-challenge.int
Target: ns1.int.mitechconsult.com
Proxy: DNS Only (gray cloud)

Type: A
Name: ns1.int
Value: <OVH-APP-PUBLIC-IP>
Proxy: DNS Only
```

## Traefik ACME Config
```yaml
certificatesResolvers:
  letsencrypt-rfc2136:
    acme:
      email: "you@mitechconsult.com"
      storage: "/traefik/acme-rfc2136.json"
      dnsChallenge:
        provider: "rfc2136"
        dnsServer: "<PUBLIC_COREDNS_IP>:53"
        tsigKey: "acme-updater"
        tsigSecret: "BASE64_TSIG_SECRET"
        tsigAlgorithm: "HMACSHA256"
```

## Test ACME
```bash
lego --dns.rfc2136 \
     --dns.rfc2136.server=<PUBLIC_IP>:53 \
     --dns.rfc2136.tsig-key=acme-updater \
     --dns.rfc2136.tsig-secret=BASE64_TSIG_SECRET \
     --dns.rfc2136.zone=_acme-challenge.int.mitechconsult.com \
     --email=you@mitechconsult.com \
     --domains="*.int.mitechconsult.com" \
     --domains="int.mitechconsult.com" \
     run
```

## Cloudflare DNS (One Record)
```
Type: NS
Name: _acme-challenge.int
Target: ns1.int.mitechconsult.com
Proxy: DNS Only (gray)

Type: A
Name: ns1.int
Value: <OVH-APP-PUBLIC-IP>
Proxy: DNS Only
```

## What Stays on Cloudflare
- Primary zone `mitechconsult.com` (CDN, proxy, WAF, free tier)
- Public subdomains: `mcp.mitechconsult.com`, `www`, etc.
- CDN, proxy, WAF, DDoS protection - all preserved

## What Moves Off Cloudflare
- DNS-01 ACME for `*.int.mitechconsult.com` wildcard certs
- No more `CF_DNS_API_TOKEN` in Traefik
- No more `letsencrypt-dns` resolver