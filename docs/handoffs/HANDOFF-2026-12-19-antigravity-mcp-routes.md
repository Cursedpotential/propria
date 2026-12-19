# Antigravity MCP endpoints and SurrealDB compatibility

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f
Date: 2026-12-19 ET
Task: [TASK-293](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-293)

## DEAD

The enabled local Coolify and SurrealDB entries pointing to the retired Linode MCP listener on port 4444 were replaced. No active entry in the Antigravity shared configuration points to that listener. See [DEAD-PIVOTED](../DEAD-PIVOTED.md) for retired standalone app registrations.

## PIVOTED

Current Antigravity/App/IDE/CLI shared configuration is `~/.gemini/config/mcp_config.json`. Enabled 17 named Propria product endpoints as Streamable HTTP. Existing third-party and local entries were preserved. Deprecated standalone Holdings variants and Custom Runtime demos were excluded. Surreal Analysis uses the existing owner-scoped ContextForge virtual server.

## RULINGS

The owner asked to support all active Propria MCPs in Antigravity, eliminate dead client targets, and reuse the old public SurrealDB URL. The intended two compatibility aliases are `https://surreal.mcp.mitechconsult.com/mcp` and `https://mcp.mitechconsult.com/surreal/mcp`. The current Analysis URL remains `https://propria-surreal-db.mcp.mitechconsult.com/mcp`. These use one existing virtual server. The separate Surreal Docs server retains its existing target.

## UNCOMMITTED

The compatibility proxy source is on Propria main at `f524e376b9a447cb61dd549426674eb84e55557b`. It was checked against the live canonical gateway and protected-resource document. The persisted Antigravity config and its protected backup are workstation configuration, outside Git. The operation ledger records their digests.

## BLOCKED ON OWNER

Antigravity CLI 1.5.29 reached Google account verification before it could connect to an MCP server. The account now needs verification or an eligible sign-in. Config listing and server-side protocol checks passed, so consent and actual Antigravity tool invocations remain to be verified.

The owner approved one ContextForge restart. The earlier management timeout and legacy route activation are resolved. Antigravity account eligibility and client consent remain the open acceptance items.

## Verified

- `agy mcp list` read back all 17 enabled named product registrations. Replaced the stale Coolify and SurrealDB transport URLs, keeping unrelated entries and preserving the complete prior config in the existing backup directory.
- All 17 product URLs returned an HTTP 401 OAuth challenge and HTTP 200 protected-resource metadata naming that exact same MCP URL and active Logto issuer. Logto advertises dynamic client registration and S256 PKCE. Owner-scoped data and write grants were preserved.
- After the gateway worker recovered, the existing authenticated Codex plugin again returned `analysis/main` from the canonical endpoint.
- Both old SurrealDB public URLs now use the existing Analysis virtual server. The per-URL resource metadata matches each public URL. Both passed separate OAuth sign-ins and authenticated MCP calls without expanding the underlying team or database grants.
- Native Docstore exact retained-document read returned HTTP 200 and 8,129 bytes. One-result recall returned HTTP 200 and one hit in about 8.4 seconds. The failed sync status is a separate freshness issue.

## Live recovery after approval

- One Coolify restart `gvdqzqrmhxie8a9aqnyalfg7` finished at 08:32:52 UTC on the unchanged gateway revision `463409b72350e928906cc7c0f7911d6ca5f618f7`. The sanctioned administration API advanced the Analysis virtual server from v5 to approved v6 with exactly three resource audiences. The existing issuer, team, scopes and three tools read back unchanged.
- The existing Coolify proxy now routes `https://surreal.mcp.mitechconsult.com/mcp` and `https://mcp.mitechconsult.com/surreal/mcp` to the same Analysis virtual server. The named canonical URL remains active. Both exact legacy URLs passed real Codex OAuth logins, each exposed three authenticated MCP tools, and each executed `RETURN [session::ns(), session::db()];` and returned `["analysis","main"]`. The path login was retried with a fresh client after an invalid-client response. The successful test authenticated using each exact resource.
- Updated the existing `surrealdb` entry in the Antigravity global config to the restored short hostname. CLI readback showed the same 17 enabled Propria registrations and 29 other configuration entries preserved. All 17 passed a fresh exact-URL discovery check after the restart and routing change. The Antigravity runtime still needs an eligible Google account and any Logto authorizations shown by its MCP manager.
