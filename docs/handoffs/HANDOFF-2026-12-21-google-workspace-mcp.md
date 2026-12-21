# Independent Google MCP deployment

Session: 01a29792-e37e-7220-8209-f32af9832243

## Owner direction

Use Taylor Wilsdon’s Google Workspace MCP outside the coding harness and add the Gemini Notebook MCP separately. Register both through ContextForge and connect them directly to the platform. Use the full provider-supported permissions and tools unless the owner says otherwise. The requested Workspace services are Gmail, Calendar, Contacts, and personal notes. Tasks covers task notes, and Google Keep requires separate capability and authorization.

## Verified setup

- Coolify application `propria-google-workspace-mcp` uses the upstream `2.10.2` image with the `complete` tool tier and Gmail, Calendar, Contacts, and Tasks loaded. It has persistent OAuth account storage. [Workspace MCP source](https://github.com/taylorwilsdon/google_workspace_mcp)
- Google Cloud project `mcp1-516012` has the dedicated Web OAuth client on its existing Testing audience. Its callbacks include the Workspace MCP endpoint and the existing ContextForge endpoint. The exposed initial credential was disabled and the disabled state was read back.
- The Gemini Notebook API is enabled on the project. Its published MCP endpoint requires Google OAuth and a personal Google Account. [Gemini Notebook MCP](https://developers.google.com/notebook/docs/mcp)

## Continuation

- **DEAD** The first, unused OAuth secret was disabled after appearing in browser output.
- **PIVOTED** Taylor’s Workspace MCP hosts the requested Workspace services. Gemini Notebook uses its documented remote MCP endpoint.
- **RULINGS** Use the documented setup and full provider-supported permissions unless the owner specifies otherwise. The connectors run independently of the coding and ChatGPT harnesses.
- **UNCOMMITTED** No client secret is kept in Git. The dataset and specialist updates are in their separate handoff.
- **BLOCKED ON OWNER** The Coolify web session requires sign-in before securely transferring the Google client secret to the application. Workspace deployment, both ContextForge registrations, account authorization, and the platform route still need live readback.

After the secure credential transfer, deploy the existing application and verify the served OAuth metadata and tool catalog. Bind the Google accounts through the provider flow. Verify actual platform calls through ContextForge from each authorized account, starting with owner-selected neutral items.
