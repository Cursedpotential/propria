**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# workbench - folder notes

_Byline: Claude Code · Sonnet · 2026-11-12_

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- The Workbench visual system and frontend workflow in the original note are historical; use the active instructions at `web/AGENTS.md#active-workbench-design-authority` for the redesign and acceptance references.
- The six steps (owner, 2026-09-22 19:54; full statement `docs/PURPOSE.md`): 1 open a file or folder through an index; 2 verify it is relevant; 3 make sure it has a hash; 4 pick a parser or extractor and get it into context and the analysis platforms; 5 preview the result to check the machine did it right; 6 fill in gaps and missing context. Before adding anything to a surface, name which step it serves; if none, it does not go on the surface. Sources owns 1-4; Review is 5-6 plus the decision, full screen, nothing else. Run status, receipts, stores, lineage and tool catalogs are not primary content on either.
- Historical direction: an everyday Evidence Operations Desk plus a more advanced Modular Service Cockpit in one visual language with light/dark themes; single-user, single-case; plain-language labels, visible case/court context, compact density; finish a vertical slice before adding a destination, no stubs or disconnected dashboards; Timesketch available as a timeline view; traces, logs and progress (including LLM operations) stream in real time.
- The legacy Operator Console and its LanceDB staging design are not the approved unified product. Do not revive, redeploy or present them as progress.
- Approved implementation: `design-mockups/unified-operator-surface/AGENTS.md`.
