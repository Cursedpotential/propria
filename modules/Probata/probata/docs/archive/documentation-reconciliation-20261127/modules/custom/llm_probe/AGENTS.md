**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# llm_probe - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Probe output is evaluation data, not evidence or established fact.
- Remote providers only on this machine; do not restore local ONNX/model inference.
- Record provider, model, prompt/version, timestamps and failure boundaries for comparable runs.
- Never print, persist or expose provider credentials.
