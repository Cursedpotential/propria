**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# llm_probe_ui - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- This UI visualizes evaluation runs; it does not turn model output into canonical facts.
- Display provider/model/prompt identity, progress, errors and the exact validation boundary.
- Keep credentials server-side and out of browser bundles, logs and screenshots.
