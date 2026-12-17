# ContextForge client authorizations | 2026-12-17

## DEAD
Expired interactive requests were superseded. No clients or services were retired.

## PIVOTED
The pending authorizations in the [original deployment handoff](HANDOFF-2026-12-16-contextforge-workspace.md) are complete. Gemini automatic registration now succeeds with the standard endpoint.

## RULINGS
Owner approval in Engram conv_F_bQkJr4h_CZ3beJD79Uf. [TASK-291](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-291) and [TASK-293](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-293).

## UNCOMMITTED
The source fix was pushed on main through an isolated index. The shared checkout is behind main and can show the two published changes as local modifications. No unrelated work was included.

## BLOCKED ON OWNER
No remaining consent. Claude's paused subscription prevents a chat invocation. No billing changes made.

## Objective and evidence
Use the existing hosted workspace through all three client accounts.

- ChatGPT already had a valid connection. Opened the app, read the directory, ran the Connection check again after the Logto deployment and got healthy version 1.1.2. The private connector independently verified the named resource and tool membership.
- Claude successfully returned from a new Logto request, retained Connected status after reopening and listed the interactive, search and execute tools. Send was disabled by the billing warning.
- Gemini initially reached a 400 at registration. Its six redirects exceeded the five-URI limit. [Change e1a24890f](https://github.com/Cursedpotential/propria/commit/e1a24890f9e24984fbe79a03bec97289e8828db4) changes the shared cap to six and bumps the image revision. Per-URI checks and exact redirect matching are unchanged. The first Coolify deploy reused the prior pin. Updated the existing Hetzner Logto application pin to this revision and verified deployment h1xcvbhgjvbyu1cmvjrtl29r, healthy r6 image and issuer metadata.
- Real Gemini registration returned 201 with six redirects stored. Google consent completed. Gemini synced the three tools and saved the connector as ContextForge. Approved only cf.health() once. [Gemini result](https://gemini.google.com/app/38929742fc87d2ad) returned healthy version 1.1.2 and uptime 282. No default tool permissions changed.

## Resume
When Claude chat access is active, run cf.health() through the already connected plugin. No new registrations required.
