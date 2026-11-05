# Unity / DuckDB / Surreal execution build kit

Owner: Matthew Salem. Prepared 2026-11-04 by Codex. Status: scaffold and development handoff; runtime integration is not implemented by this kit.

The first deliverable is one usable export journey: discover an export, explain its grouping, normalize its available content into durable tables, open it from Surreal with exact source links, and later place the complete container at its verified home. A schema migration or healthy endpoint alone does not complete that journey.

## Start here

**Current Workbench design baseline:** read [the owner approval](../../design/workspace-system/APPROVAL.md), then [Propria Workspace Design System](../../design/workspace-system/README.md). Matthew approved `1.0.0-rc.1` with "Begin" on November 5 at 14:26 EST. That package governs the visual system, current domain cards, expanded workflows and acceptance checks. This November 4 execution kit supplies backend/integration context; its older instruction to preserve the current shell is superseded. Do not restore the rejected frontend or prototype.

Read [current coordination and verified receipts](COORDINATION-ACCEPTANCE-2026-11-05.md) before treating the original phase assignments below as unstarted work. Existing implementation owners retain their files; the design-system chat owns shell, overview and scoped design tokens.

1. Read [HANDOFF.md](HANDOFF.md) for the next executable assignment and current limits.
2. Read [EXECUTION-MAP.md](EXECUTION-MAP.md) for existing entry points, missing connections, and recovery.
3. Follow [PHASES.md](PHASES.md) and the copy-paste instructions in [PROMPTS.md](PROMPTS.md).
4. Use [WALKTHROUGH.md](WALKTHROUGH.md) as the acceptance scenario.

## Kit contents

- [BUILD_GUIDE.md](BUILD_GUIDE.md): product outcome, architecture, constraint, and scope.
- [STACK.md](STACK.md), [DECISIONS.md](DECISIONS.md), [GOTCHAS.md](GOTCHAS.md): technical choices and reconciliation.
- [SPLIT.md](SPLIT.md), [CONTRACT.md](CONTRACT.md): frontend/backend ownership and a small operation contract.
- [DATA-CONTRACT.md](DATA-CONTRACT.md): only the identity, provenance, and publication rules needed to execute.
- [SOURCE-MAP.md](SOURCE-MAP.md), [TOOL-CATALOG.md](TOOL-CATALOG.md): inspected code and service dependencies.
- [scaffold/MAP.md](scaffold/MAP.md): integration stubs and their eventual repository destinations.
- [VERIFICATION.md](VERIFICATION.md): what was actually checked, separate from future runtime acceptance.
- [TASKS.md](TASKS.md): this handoff's task status.

## Local kit checks

From this directory, with Python 3.11+ and the repository's existing dependencies:

```powershell
python -B scripts/validate_kit.py
python -B scaffold/backend/preview_existing_detector.py
```

The preview calls the existing detector on the checked-in synthetic example only. It does not connect to Unity, B2, Temporal, Surreal, or Coolify. Integration functions deliberately raise NotImplementedError until their assigned phases are implemented. No install or deploy command is hidden in these checks.

The kit lives inside the Propria monorepo. It is not a new standalone application or a second catalog authority. All runtime deployment, when authorized, follows main through Coolify on the VPS.
