**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# core - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Core owns configuration, database/session construction, provider selection, embedding, reranking and neutral runtime helpers. It must not import outward domain layers.
- Use the configured application role at runtime; reserve superuser access for the owner/developer operations path.
- Remote model and retrieval providers only on this machine; do not restore ONNX or local model inference.
- Never print or persist secrets. Resolve settings through the configured secret/runtime layer.
- Current database targets and role cutovers are deployment facts that need live verification, not assumptions from default settings.
