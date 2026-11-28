# docker - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- One service image lives in one `deploy/docker/<service>/` boundary; deployment composition is under `deploy/`.
- Keep images purpose-specific and runtime contracts neutral. Do not move canonical authority into a convenience container.
- Community and vendored tool images require observed output tests; an image merely starting is not proof that extraction, metadata or OCR behavior is correct.
- For n8n, also read `n8n/AGENTS.md`.
