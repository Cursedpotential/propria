**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Prototype Instructions

> _Byline: Codex · GPT-5.6 · 2026-08-27 (prototype decision note)._

Owner-approved visual direction: graphite application shell, warm light workspace, compact
operations density, plain-language labels, and a light/dark theme control. The first prototype is
deliberately limited to one complete browser-local intake preview and decision slice. Do not add
inactive dashboards, advanced-workspace destinations, or backend claims before those paths are
actually wired.

Run the local server yourself and open the preview in the browser available to this environment. Do not give the user server-start instructions when you can run it.

Before making substantial visual changes, use the Product Design plugin's `get-context` skill when the visual source is unclear or no longer matches the current goal. When the user gives durable prototype-specific design feedback, preferences, or decisions, record them in `AGENTS.md`.

When implementing from a selected generated mock, treat that image as the source of truth for layout, component anatomy, density, spacing, color, typography, visible content, and hierarchy.

Build app UI in `src/`. Keep `.openai/hosting.json`, `worker/index.js`, `scripts/prepare-sites-build.mjs`, and `tests/sites-worker.test.mjs` intact so the same local prototype can be handed to Sites. Before a Sites handoff, run `npm run build` and `npm run test:sites`; the build must leave `dist/client/index.html`, `dist/server/index.js`, and `dist/.openai/hosting.json`.

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Owner directive: graphite shell, warm light workspace, compact operations density, plain-language labels and a light/dark theme control are the approved visual direction.
- First complete slice is intake: choose data, local extraction, show hash/metadata and parser details, preview the normalized conversation, reject or confirm, and show an honest receipt.
- A browser-local simulation must label itself as such. Confirmation does not make chat evidence and does not claim a production write unless the governed backend returns a production receipt.
- Preserve the approved layout while wiring real APIs. Do not replace it with the legacy Workbench.
- Run `npm run build` and `npm run test:sites` after UI changes; live deployment verification is a separate requirement. Exact `src/App.jsx` rationale: `src/.agent-memory/App.jsx.md`.

_Byline: Claude Code · Sonnet · 2026-11-12_
