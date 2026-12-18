**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Consignatio — Vault & Intake Filesystem Organizer

**Consignatio** is the Vault project; **Intake** is its application. The original `casebible/` work remains a sibling of Intake.

Read the root [AGENTS.md](../../AGENTS.md) "Required Reading" and "The current workflow". Where this file disagrees with them, they win.

## ⛔ DETECTORS ONLY DETECT (Matt, 2026-11-16 00:22, 02:05, 02:06)

1. **Never split a file.** One file is never cut into several packages or turned into many files (an SMS Backup & Restore XML is one package, not 300; a ZIP is one package, never cut up).
2. **Dependent files stay with their file.** A package is a file plus the files and folders that depend on it (an SMS XML with its `attachments/` and `.derived/`; a Facebook thread folder with its media).
3. **A detector reads, fingerprints, recommends candidates and stops.** Matt reshapes them at approval. "One conversation thread or one directory or one zip ... one set of interconnected dependent files of a singular ... topic or discussion or person."

Full text and Matt's words: `../../docs/OWNER-RULES.md` (top).

## Three-System Boundary (owner 2026-09-12)

- **CCC** = project-local CocoIndex Code indexes only
- **Intake** = CocoIndex-based filesystem workstation (Weaviate advanced search, SurrealDB relationships, multimodal tools)
- **Docstore** = CocoIndex + SurrealDB for project documentation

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
- Read `Intake/docs/` before changing contracts or interface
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
- PostgreSQL `si` on ovh-files is the only complete catalog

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
- Xplorer absorption: `Intake/docs/DEVELOPMENT.md`
- Catalog guide: `docs/CASE-BIBLE-CATALOG-GUIDE.md`

---

_Byline: Restructured 2026-11-17. Original ~8,000 bytes → ~1,800 bytes._
