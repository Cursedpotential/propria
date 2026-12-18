**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# n8n - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- n8n provides visual, business-visible mini-workflows used within the Temporal-controlled process.
- Temporal owns durability, retries, timers, signals, workflow identity and resumable waits. n8n does not become the durable orchestrator merely because it invokes a stage.
- Custom Go, Python, JavaScript, TypeScript and off-the-shelf extraction nodes wrap the same Activity contracts and reference-only payload rules.
- Tika, metadata, EXIF, OCR, archive, extraction, comparison, classification and splitting nodes are candidates; configuration acceptance is not proof. Validate with observed output before treating a community node as usable.
- One shared error workflow records a durable failure reference and receipt; it does not hide a failed stage or report completion.
- Human review: preview and decision waits remain durable Temporal workflow state. Short-lived response caching may improve the surface but cannot own approval state or canonical data.
- Authority docs: `docs/plans/N8N-BUILDER-AGENT-GUIDE.md`, `docs/runbooks/N8N-PIPELINE-GOLIVE-RUNBOOK.md`, `docs/reviews/2026-08-25-schema-audit/TEMPORAL-N8N-WORKFLOW-AND-GAPS.md`.
