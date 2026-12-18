**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# api - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- HTTP routes expose platform-owned contracts; any framework mounting layer is an adapter, not the authority or public vocabulary.
- Route handlers stay thin and call application/domain services; they do not bypass custody, approval, lineage or PostgreSQL receipts.
- All capabilities need complete API coverage before MCP wrapping; a mounted placeholder is not coverage.
- Authentication and authorization must be externally rotatable where possible and must not rely on UI labels or Tailscale alone for write authority.
- Stream run progress from durable run-event state; do not manufacture progress in the browser.
