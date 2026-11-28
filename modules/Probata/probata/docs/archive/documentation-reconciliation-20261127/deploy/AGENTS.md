# deploy - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Paths are relative to `modules/Probata/probata/`; commits belong to the Propria root with explicit module-prefixed paths.
- Source is edited and validated in this checkout, committed and pushed; Coolify builds and deploys on the VPS. Do not present a duplicate local stack as production progress.
- One Coolify application uses one `deploy/<app>.yaml`; preserve correct watch paths (repository-root prefixes) so unrelated pushes do not bounce data services.
- Tailnet services bind the intended tailnet address, not assumed localhost.
- Do not manually start, stop, remove or replace Coolify-owned containers behind Coolify.
- Never print or persist secrets here. Authentication configuration must stay rotatable without an application-code redeploy.
- A successful build is not a live receipt. Verify health and the actual owner-facing interaction.
