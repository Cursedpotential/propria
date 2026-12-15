# Propria SurrealDB plugin and OAuth

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f

## DEAD
The old /surreal/mcp path returned a bare bearer challenge and its resource document returned 404. It is absent from the route catalog.

## PIVOTED
Use [the named Propria connector](https://propria-surreal-db.mcp.mitechconsult.com/mcp) in Gemini. The previous private bearer route continues to work. The [directory](../CONNECTIONS.md) distinguishes Propria from Docstore.

## RULINGS
Keep the existing SurrealDB plugin, with the standard MCP login. Native Studio and HTTPS clients retain the private database address. Engram conv_9TEAzcOW_0ELAxQg0OvEd, Stele TASK-293.

## UNCOMMITTED
Only explicit delivery files were published. The shared checkout is behind the remote and retains unrelated work.

## BLOCKED ON OWNER
Gemini account linking requires a signed-in Google account. The independent OAuth test cannot establish a Google grant.

## Objective and evidence
[Propria route change](https://github.com/Cursedpotential/propria/commit/51ada59f4414d3854c9c3c40ecffadd422c01cce) and [SurrealDB 1.2.0](https://github.com/Cursedpotential/propria-plugins/commit/fa625b9c9110ff54cfb42b737fd08d8d0006636f) were pushed. Both installed plugin configurations matched the source. Codex uses the existing client token and Claude advertises OAuth. No new plugin or database was created.

The Logto resource uses the same mcp:access role as the other named servers. ContextForge virtual server 6eb5e5296bbf43ac954dc4c721e7f2ee and gateway d81bb0eef96c49a3bb62e72865e0774a use the existing private team with the two current admin identities. The original machine-only assignment produced an empty catalog after OAuth. A private assignment to Logto alone hid the tools from the machine client. Applying the same team visibility to server, gateway and all 14 associated tools restored both. No team membership, database grant or stored upstream credential was changed.

On Hetzner, anonymous discovery, resource identity and the private challenge passed. A fresh dynamic registration, browser consent, authorization code and S256 PKCE exchange listed 14 tools and ran RETURN [session::ns(), session::db()] through propria-surreal-db-query. The result was analysis/main. The installed connector URL and private URL returned the same result with the machine token. The other plugin connection returned probata/docs. The unrelated Temporal UI remains the one failing inventory check.

## Resumption
For client-specific verification, use [Gemini Connected Apps](https://gemini.google.com/apps). Add the named Propria URL and verify the same read-only query. Preserve the independent Docstore connection.
