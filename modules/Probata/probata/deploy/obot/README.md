# obot Deployment on Coolify

This directory contains the Docker Compose configuration for deploying obot on Coolify.

## Quick Start

1. Copy `.env.example` to `.env` and fill in the required values:
   ```bash
   cp .env.example .env
   # Edit .env with your values
   ```

2. Deploy via Coolify:
   - Create a new application in Coolify
   - Set the base directory to `modules/Probata/probata/deploy/obot`
   - Set the Docker Compose file to `docker-compose.yml`
   - Add the environment variables from `.env`

## Required Environment Variables

| Variable | Description |
|----------|-------------|
| `OBOT_BOOTSTRAP_TOKEN` | Secure token for initial admin bootstrap |
| `OBOT_SERVER_DSN` | PostgreSQL DSN for obot's database |
| `OBOT_SERVER_DATABASE_URL` | Database URL (same as DSN) |
| `OBOT_SERVER_TUNNEL_PEER_TOKEN` | Token for MCP tunnel peer authentication |

## Network Configuration

The obot service connects to two external networks:
- `probata` - Internal network for Probata services (database, etc.)
- `coolify` - Public network for Traefik proxy access

## Health Check

The container includes a health check that polls `/health` endpoint every 30 seconds.

## Volumes

- `obot-data` - Persistent data volume (external, managed by Coolify)
- `/var/run/docker.sock` - Docker socket for hosted MCP servers

## DNS & TLS

- Domain: `obot.mitechconsult.com`
- TLS: Managed by Traefik via Let's Encrypt (RFC 2136 via CoreDNS)
- ACME challenge delegation: `_acme-challenge.int.mitechconsult.com` → CoreDNS

## Authentication

- OIDC via Logto (configured in obot UI after deployment)
- Bootstrap token for initial admin user creation