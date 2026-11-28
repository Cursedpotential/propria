# Propria capability discovery

## Product shape

Ship one starter plugin named Propria Discovery. Give it one public, Logto-protected ContextForge MCP connection and one short starter skill. A person can open a capability browser in an MCP Apps host. An agent can list capability groups and describe an individual action from any supported MCP client. Keep dedicated domain packages for workflows that need their own interface, larger skill packs, or separate authorization, such as Docstore and Coolify Write.

Keep multiple upstream MCP servers behind ContextForge. A deployment may host compatible servers together. Tool execution, data ownership, backend keys and permission checks belong to the individual provider. A discovery connection cannot grant access to another provider.

Publish the starter plugin with its MCP definition and starter skill included. Generate the harness-specific plugin definitions from the same capability manifest so public URLs and operation IDs agree. The discovery plugin needs one MCP connection. A domain package can declare more than one connection when each has a distinct job. Coolify is the example for a hosted CLI operations connector alongside a vendor read-only connector with its own credential. A host that takes one server URL installs the discovery connection first and uses the provider connections from its managed setup. The plan preserves provider authorization when a host cannot activate a connection from inside the picker.

## Where the inventory comes from

ContextForge provides an operator catalog in its Admin UI and at authenticated `GET https://mcp.mitechconsult.com/v1/catalog`. Live readback showed 18 catalog entries, including registered Docstore, MemSearch and Coolify Write entries. It describes upstream candidates and registration state. For the published surface, reconcile that catalog with the virtual server registrations, their tool and resource memberships, and the actual MCP `tools/list` response after authentication. A registered entry can still be unavailable or inaccessible to a specific user.

Add an owner-maintained capability manifest for the information the gateway does not supply. Each published capability needs a stable ID, display name, purpose, category, owning provider, canonical connector, related skills and resources, and available operations. Each operation needs a title, actionable description, input and output schema, required role, change or approval behavior and source reference. Validate the manifest against live registrations before release. The user catalog shows public connector URLs and operations available to the caller. Provider runtime configuration holds the upstream URLs and credentials.

## What a person or agent sees

1. Sign in with the existing Logto identity and open the starter plugin. The initial view shows a few capability groups with clear descriptions. The initial MCP surface exposes **Browse capabilities** and **Describe action**, with **Open capability browser** where the host renders UI.
2. Choose a group. For example, **Infrastructure → Coolify → Application configuration** reveals the runbook, the relevant hosted CLI skill and the available actions. **Storage → Files, PostgreSQL, SurrealDB** exposes three providers with distinct permissions and credentials.
3. Choose an action. Show the exact arguments, target, expected result, permission requirements, and any confirmation the action needs. Load the deeper skill and source resources at this point. If the host cannot open an MCP resource directly, **Describe action** returns the needed excerpt plus resource references.
4. Execute through the provider's existing connector. If the provider is already authorized, use it on the current session. Otherwise request only that provider's authorization and explain which permission is missing. Keep the discover and execute actions separate in the UI, and preserve existing read/write scopes and approval prompts. Avoid an unrestricted generic command tool. If a harness later needs a single callable surface, route only explicitly allowlisted operation IDs with server-side schema validation and enforcement of the caller's provider permissions.

For a Coolify description update, the user or agent selects an application, reads its current description, calls the typed hosted operation, and reads the result back. The hosted runtime has the Coolify API credential. The caller receives the outcome and required permissions through MCP. The same pattern applies to Storage writes, with the relevant CLI skill and an execution environment that already has the appropriate Storage keys.

## Local and cloud harnesses

| Harness | How discovery reaches it | How work runs |
| --- | --- | --- |
| ChatGPT and ChatGPT Work | Install the starter plugin once. Include the starter skill in the package. Show the MCP Apps browser and use the same discovery tools from chat. | Hosted connectors through public ContextForge. Use installed, separately authorized domain connectors when a capability needs one. |
| Claude.ai | Attach the public discovery MCP connection. Load deeper instructions through MCP resources or the text returned by the discovery tools. Verify the host's UI support in the pilot. | Hosted provider connectors through ContextForge. |
| Codex, Claude Code and OpenCode on a workstation | Bundle the starter skill and connector configuration with the matching harness plugin. Plugin installation supplies the local skill. Optional domain skill packs can be added when useful. | Use the same hosted routes by default. A user can choose a local CLI workflow when the approved CLI and keys are available locally. |
| Hosted Codex, hosted Claude Code, and Letta | Provision the public discovery connector with the workload identity. Use the on-demand remote skill resource or the workspace's mounted copy. | Hosted operations execute with provider credentials assigned to the workload. Verify each harness's connector and scope behavior on real calls before listing it as supported. |

## Implementation order and proof

1. **Read-only pilot.** Project the authenticated gateway inventory into a small starter menu for Docstore and Coolify. Compare every advertised operation against a real registered provider. Verify that another identity sees only its allowed capabilities.
2. **Install and exercise.** Test the same discovery request in ChatGPT, a local coding harness, and one hosted agent runtime. In each, discover a deeper skill, inspect the typed action, run it through its existing provider, and read back the result. Keep the text workflow usable where the host cannot render the picker.
3. **Extend by priority.** Bring in MemSearch, Search with `claude-context`, Storage and database providers, Tailscale, ContextForge access and documentation, and the vendor-hosted Cloudflare OAuth MCP as their access paths are verified. Keep adapter and skill versions traceable to the published operation.
4. **Atomic tool coverage.** After the Think and Family Court rewrites, inventory individual workflow steps so a person or agent can discover and run an authorized step on demand. Use the worked pilot to guide naming, schema and audit conventions for the broader inventory.

References. [ContextForge MCP Server Catalog](https://ibm.github.io/mcp-context-forge/latest/manage/catalog/), [MCP Apps in ChatGPT](https://developers.openai.com/plugins/build/chatgpt-ui), and [Coolify CLI authentication](https://coolify.io/docs/cli/authentication).
