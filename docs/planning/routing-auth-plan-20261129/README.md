# Routing and external MCP sign-in plan — 2026-11-29

Status: plan only. The owner has not approved execution. Owner words are in Engram
`conv_0vJmrj0toHs9M5QK5e0ic` (20:16–20:32 EST). This file is Claude's summary.

## Target exposure model (owner)

| Name | Reachable from | How |
|---|---|---|
| `mitechconsult.com` (root) | Outside | Public |
| `mcp.mitechconsult.com` (possibly `mcp.int.`, shape to decide) | Outside | Only through the MCP server, behind the proxy, with authentication |
| `<service>.int.mitechconsult.com` | Inside only | Internal proxy, for ease of use; never exposed externally |

- Filestash is externally available only through MCP.
- Go services and MCP servers use mcp-go with tsnet, so each gets its own Tailscale address and service.
- Coolify's proxy terminates HTTPS. Every name keeps HTTPS.
- ContextForge virtual servers have UUID URLs; each gets a short MCP alias.
- Nothing may break: test every working route before and after each change.

## Facts so far

- Every `*.int` name is a public Cloudflare A record to ovh-app (40.160.5.19). This violates the model, and the owner attributes it to Codex.
- `id.int.mitechconsult.com` does not resolve at all, publicly or locally, yet MCP configs name it as the identity host. If that is the issuer, no external client can sign in.
- Cloud agents (Letta Cloud is a remote agent with remote MCP connections) fail with roughly "no authorized callback URL". Auto-discovery is not working properly.
- The old routing used Authentik plus an extra worker and proxy. That design is retired, so do not restore it. Logto has never been made to work correctly.
- Four systems interact: Cloudflare DNS, Logto, Coolify/Traefik and ContextForge.

## Steps

0. **External MCP sign-in.** Get Logto OAuth, OIDC and dynamic client registration working correctly.
   - Build from current Logto and ContextForge documentation.
   - Trace one real failing cloud connection; Letta is the test case.
   - Coordinate with TASK-35 (Logto migration, Codex), not duplicate it.
   - Evidence probe in progress: `step0-oauth-evidence.md`, to be committed here.
1. **Inventory today's routes**, all four layers per service. Reuse Stele DOC-229 and DOC-101 and `docs/planning/mcp-discovery-20261128/`.
2. **Target map**, one row per service, for the owner's sign-off. Open questions:
   - Is the external name `mcp.` or `mcp.int.`?
   - Where does sign-in live publicly?
   - Which browser UIs stay external?
3. **Fix routing one service at a time.**
   - Record each DNS record and route before changing it.
   - Switch internal certificates to DNS validation. This needs a Cloudflare DNS-edit token, which we do not have.
   - Do Logto and Coolify last.
   - Re-test the full list after each change.
4. **Upgrade ContextForge** to the current release, with the optional web UI, desktop companion app and CLI.
   - Record virtual-server IDs before the upgrade; re-check every alias after it.
5. **Drift check.** A read-only script compares the four layers against the map and reports drift. It blocks nothing.

## Standing checks

- `holdings-write` (delete tools) must refuse unauthenticated calls from outside. Re-check after every auth change.
- Simplification items 2–7 (TASK-259..264) must not change routing or auth hosts while this plan runs.
