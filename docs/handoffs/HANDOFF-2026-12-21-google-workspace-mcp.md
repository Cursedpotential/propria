# Independent Google MCP deployment

Session: 01a29792-e37e-7220-8209-f32af9832243

## Owner direction

Connect Taylor Wilsdon’s Google Workspace MCP and Google’s Gemini Notebook MCP through ContextForge independently of Codex and ChatGPT. Expose the full provider-supported tools and permissions for the selected services directly in the platform. Start with Gmail, Calendar, Contacts, and Tasks. The Google Cloud project keeps its existing External Testing audience.

## Verified setup

- The Coolify application `propria-google-workspace-mcp` serves the upstream `2.10.2` release with OAuth 2.1, persistent credential storage, and the complete Gmail, Calendar, Contacts, and Tasks tool tier. The exact host route and OAuth discovery are live. [Workspace MCP source](https://github.com/taylorwilsdon/google_workspace_mcp)
- Both independent ContextForge upstream connections have valid grants for the selected Google account. Workspace has 17 scopes, including Gmail send and modify, full Calendar, Contacts, and Tasks. Notebook has the official full Notebook scope. [Gemini Notebook MCP](https://developers.google.com/notebook/docs/mcp)
- ContextForge published complete catalogs of 35 Workspace tools and nine Notebook tools. The serving virtual servers returned real Gmail labels, Calendar lists, Contacts, Tasks lists, and notebooks. The catalog includes Workspace writes and Notebook creation, updates, and source uploads.
- Both catalogs are live in Workbench after the coordinated deployments. The final checked API source was dde8b128e, and Coolify deployment euoormylwzb4matxmpahnium finished. GET /api/tools returned 35 Workspace tools and nine Notebook tools. POST /api/tools/call returned real Gmail labels, calendars, contacts, task lists, and notebooks. Inbox search and Notebook listing both succeeded after the rollout. Both catalog entries survived browser reload.
- Google’s External Testing audience gives these grants a seven-day refresh-token lifetime. The provider scopes cover one selected Google account on each connector. Personal Google Keep is a separate service from Tasks and Notebook. [Google OAuth refresh behavior](https://developers.google.com/identity/protocols/oauth2) [Google Keep API](https://developers.google.com/workspace/keep/api/guides)

## Continuation

- **DEAD** The first unused Google OAuth secret was disabled and then removed. Runtime uses a replacement stored in Coolify.
- **PIVOTED** The ContextForge portal popup returned invalid state. A native ContextForge authorization transaction succeeded for each connector after its original browser-binding cookie was kept with the actual consent and callback.
- **RULINGS** Use full provider-supported scopes and the complete catalog unless the owner directs otherwise.
- **UNCOMMITTED** None for this integration. Environment-specific configuration and credentials live in the production runtime file. The Google configuration required no source or image pin change.
- **BLOCKED ON OWNER** None for the tested connection. One Google account was authorized for each service. The browser catalog lists the tools and the Workbench tool-call API executes them. This rollout exposes the catalogs and API calls.

The ContextForge virtual server UUIDs are 0e3c703220604aa1ad9080db54279c16 and 6d21e09778b44af3b99b4c8a6bd4106a. Use the configured production gateway host. The alternate Tailscale hostname returned 502 at this checkpoint. No private Google records or credentials are in this handoff.
