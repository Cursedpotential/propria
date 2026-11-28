# Coolify Write hosted CLI and MCP discovery

## DEAD

The retired all-in-one Propria plugin, Keycloak login, and old MCP OAuth bridge remain retired.

## PIVOTED

The owner requested the working `coolify-write` plugin as the deliverable reference, with a hosted official CLI, usable skills, and an actual write through ContextForge. The deployed package retains the established connector and adds typed CLI inspection and description updates. A single discovery entry point is proposed in the [capability discovery plan](../planning/mcp-discovery-20261128/README.md).

## RULINGS

The hosted runtime supplies the assigned Coolify API credential. Preserve existing Logto routing, tool scopes, lifecycle guards, and manual deployment. Keep the native Coolify read-only connector as a separate permission boundary in the package design. Leave the platform-wide atomic catalog until the Think and Family Court rewrites.

## UNCOMMITTED

The legacy plugin was edited in an isolated checkout based on current GitHub main. The owner's sorted checkout was preserved. The seven reviewed plugin files are committed and pushed as `cbe3819`.

## BLOCKED ON OWNER

The separate ChatGPT Coolify (Logto) listing showed **Connect** and had no authorized account. The older connected Coolify RW listing returned an internal error after **Refresh tools**, its panel showed the old inventory, and **Reconnect** opened the retired `id.int.mitechconsult.com` login. A ChatGPT-hosted invocation remains unverified. The public ContextForge machine route and server-side CLI write passed.

## Live proof

- Existing Coolify app `coolify-mcp` was manually deployed from plugin commit `cbe3819`, job `xmyzclnxgqvuldyixhlaulfi`. It reached `running:healthy`. The official CLI binary is pinned to `1.11.0`.
- The existing Logto connector at `https://mcp.mitechconsult.com/coolify/mcp` exposes 48 tools. Only the three new CLI tools were added to its membership. An authenticated call to `coolify-write-get-hosted-cli-skill` returned the packaged instructions with the exact CLI write action and its `expected_description` input.
- `coolify-write-cli-update-application-description` changed the live `contextforge-docs` application description. An independent Coolify API read returned the test value. The same CLI action restored the exact original, and the independent read confirmed restoration. The target stayed `running:healthy`, and the repository, branch, build pack, and auto-deploy setting matched before and after.
- ContextForge's authenticated catalog at `/v1/catalog` returned 18 entries, including registered Coolify Write, Docstore, and MemSearch entries. The discovery plan uses that operator inventory alongside actual published virtual-server memberships and an authored capability manifest.

## References and resumption

- [Legacy Coolify Write package commit](https://github.com/Cursedpotential/propria-plugins/commit/cbe381975a83bd7ba20a29ecc30751547db017e6)
- [Hosted CLI skill](https://github.com/Cursedpotential/propria-plugins/blob/cbe381975a83bd7ba20a29ecc30751547db017e6/plugins/coolify-write/skills/coolify-write/references/HOSTED-CLI.md)
- At the next ChatGPT authorization opportunity, test the installed Logto profile with the same two read-only tool calls before declaring cloud-client parity.
- Implement the discovery plan as a read-only Docstore and Coolify pilot. Its release criteria require real calls from ChatGPT, a local coding harness, and a hosted agent.
