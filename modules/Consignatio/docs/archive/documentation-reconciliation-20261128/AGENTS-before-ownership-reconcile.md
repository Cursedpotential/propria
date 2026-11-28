# Consignatio — Vault & Intake Filesystem Organizer

## Progressive discovery

Start with the [root guide](../../AGENTS.md) and [shared specification index](../../docs/specifications/00_START_HERE.md). Read PRP-002 architecture and PRP-003 data/storage only when relevant to the task. For organization use `Intake/AGENTS.md`; for adoption, manifests and placement use `ContainerStudio/AGENTS.md`. Read the exact relevant local document under `docs/`. Descend into narrower AGENTS.md files and exact executable contracts when touching those paths. Do not load unrelated module trees, legacy designs or archive snapshots as instructions. Current approved owner decisions and scoped contracts govern; historical names or plans below are not independent authority.


**Consignatio** is the Vault project; **Intake** is its application. The original `casebible/` work remains a sibling of Intake.


## ⛔ DETECTORS ONLY DETECT (Matt, 2026-11-16 00:22, 02:05, 02:06)

1. **Never split a file.** One file is never cut into several packages or turned into many files (an SMS Backup & Restore XML is one package, not 300; a ZIP is one package, never cut up).
2. **Dependent files stay with their file.** A package is a file plus the files and folders that depend on it (an SMS XML with its dependent `attachments/`; a Facebook thread folder with its media).
3. **A detector performs bounded read-only format/structural inspection, recommends candidates and stops; no mandatory extra record-hash pass or unsolicited extraction/body indexing.** Matt reshapes them at approval. "One conversation thread or one directory or one zip ... one set of interconnected dependent files of a singular ... topic or discussion or person."

Full text and Matt's words: `../../docs/OWNER-RULES.md` (top).

## Three-System Boundary (owner 2026-09-12)

- **CCC** = project-local CocoIndex Code indexes only
- **Intake** = filesystem organizer using shared Holdings discovery and adopted-source SurrealDB relationships; no platform Weaviate
- **Docstore** = development documentation service, redesign deferred before approved specification publication

Keep apps, tracking state, locks, configuration and target ownership isolated. Shared technology ≠ shared runtime.

## Safety

- **E: is the designated development drive.** Project files, dependency downloads, tool caches, build outputs, runtime data and job temp files must use E:, not C:. Check effective paths before installations/builds.
- Never permanently delete files. Move to `to_be_deleted/`; only owner deletes from there.
- Never reset, clean, stash, broad-stage, or overwrite concurrent work.
- Stage only explicit, reviewed paths. Never `git add .` or `git add -A`.
- Verify `git rev-parse --show-toplevel` resolves to owning Propria checkout before staging.

## Application

- Desktop Intake app: `Intake/` with corpus backend in `Intake/backend/`
- Original deduplication/metadata/vault-structure work: `casebible/` (sibling of Intake)
- Read the exact Intake contract when changing its interface
- Keep browser UI usable independently of Tauri host; privileged ops through explicit least-privilege native commands

## Execution

- Diagnosis is read-only; authorized builds reach a tested slice without repeatedly asking permission
- Stop for consequential scope change or unsafe ambiguity, not every routine step
- Prefer bounded tests and inspect-first diagnostics
- Never infer permission for corpus ingestion, cloud hydration, model downloads or persistent worker
- Report failures honestly; no fabricated successful jobs, provider results or deployment claims

## Receipts & Logs

- `docs/receipts/` holds receipts, catalog exports, hash ledgers (payloads gitignored)
- `docs/LOG.md` is the only log (open: `docs/URGENT-TODO.md`; finished: `docs/COMPLETED-TODO.md`)
- Use the current Holdings decision; historic `si` is not the target catalog. PostgreSQL owns operational state and receipts, DuckLake metadata; SurrealDB indexes adopted sources.

## Build / Test (VPS devbox only)

| Command | Purpose |
|---------|---------|
| `cd Intake && npm run build` | Intake UI |
| `cd Intake && npm run test` | Intake tests |
| `cd Intake && npm run backend:test` | Backend tests |
| `cd Intake && npm run backend:lint` | Backend lint |
| `cd ContainerStudio && pytest -q` | Container Studio |
| `cd ContainerStudio/web && npm run typecheck && npm run build` | Container Studio web |

## Notes

- Docstore, Probata custody, global MemSearch and `ccc` are separate lanes
- Git relocation: `Intake/docs/GIT-RELOCATION-RECEIPT-2026-09-10.md`
- Historical Xplorer reference (retired): `Intake/docs/DEVELOPMENT.md`
- Catalog guide: `docs/CASE-BIBLE-CATALOG-GUIDE.md`

---

_Byline: Restructured 2026-11-17. Original ~8,000 bytes → ~1,800 bytes._
