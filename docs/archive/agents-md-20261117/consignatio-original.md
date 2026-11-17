# Consignatio — agent contract

<!-- Updated by: Codex | Date: 2026-09-12 | Rev: 1 | Platform: Codex / win32 | Changes: record three-system boundary | Context: explicit owner clarification -->

**Owner decision — 2026-09-12:** CCC means project-local CocoIndex Code indexes only. Intake is the multifaceted CocoIndex-based filesystem workstation, using Weaviate for advanced search and SurrealDB for relationships, with multimodal tools/libraries (OCR, STT, video transcription/processing, advanced SLM extraction/classification). Docstore is CocoIndex + SurrealDB for project documentation. Keep their apps, tracking state, locks, configuration and target ownership isolated; shared technology is not a shared runtime. This defines scope, not proof every feature is implemented.

See [CCC / Intake / Docstore boundaries](../../SYSTEM-BOUNDARIES.md) for indexing eligibility, duplicate provenance and the human-agent organizing workflow.

Before starting, read the root [AGENTS.md](../../AGENTS.md) "Required Reading" (blueprint and intermediate-intelligence handoff) and "The current workflow". Where this file disagrees with them, they win.

`E:/AI_Workspace/Projects/Propria/modules/Consignatio` is an imported application
module of the Propria monorepo. Its current Git root is
`E:/AI_Workspace/Projects/Propria`, verified 2026-10-11. Read the root handoff at
`../../docs/DOCUMENTATION-RECONCILIATION-2026-10-11.md` for active Case Vault/package,
catalog-recovery and shared-placement owners. This routing correction does not authorize
moving source bytes or resuming stopped processing.

> ## ⛔ HARD RULES — DETECTORS ONLY DETECT. (Matt, 2026-11-16 00:22, 02:05, 02:06)
>
> 1. **Never split a file.** One file is never cut into several packages or turned into many files (an SMS Backup
>    & Restore XML is one package, not 300; a ZIP is one package, never cut up).
> 2. **Dependent files stay with their file.** A package is a file plus the files and folders that depend on it (an
>    SMS XML with its `attachments/` and `.derived/`; a Facebook thread folder with its media).
> - What a detector recommends (02:06): "one conversation thread or one directory or one zip ... one set of
>   interconnected dependent files of a singular ... topic or discussion or person." The larger set is the candidate
>   container. A detector reads, fingerprints, recommends candidates and **stops**; Matt reshapes them at approval.
> - Applies to every Container Studio detector, Intake scan and catalog proposal in this module. Full text and
>   Matt's words: `../../docs/OWNER-RULES.md` (top). _(Added by Claude Code · Opus 5.5 · 2026-11-16, S5; corrected
>   to the two hard rules, S5b.)_


## Safety

- **Owner standing storage rule (2026-09-11): E: is the designated development
  drive.** Project files, dependency downloads, tool caches, build outputs,
  runtime data and job temporary files must use E:, not the Windows C: drive.
  Check effective paths before installations/builds, including child processes,
  TEMP/TMP, Cargo/Rustup, npm/pnpm and Python/uv caches. No silent fallback to C:.
  If a tool cannot comply or E: lacks space, stop that operation and report it.
  Do not substitute D: without owner direction. Existing shared caches require
  a verified, coordinated relocation; never move active stores blindly.
  This is a rule for agent-controlled workloads, not a claim that Windows or
  third-party applications perform zero incidental writes to C:.

- Never permanently delete files. Move material that must be removed into this
  repository's `to_be_deleted/` directory; only the owner may delete from there.
- Never reset, clean, stash, broad-stage, or overwrite concurrent work.
- Never stage evidence bytes, databases, generated indexes, exports, credentials,
  or machine-local configuration.
- Before staging or committing, run `git rev-parse --show-toplevel` from the target
  path and confirm it resolves to the owning Propria checkout (canonical root
  `E:/AI_Workspace/Projects/Propria`).
- Stage only explicit, reviewed paths. Never use `git add .` or `git add -A`.
- Never initiate host reboot, restart, shutdown, sleep, hibernation or logoff.
- Do not hydrate cloud placeholders, scan a corpus, start recurring workers or
  run local model inference as an incidental development step. Use small explicit
  fixtures, bounded concurrency, timeouts and per-instance state.

## Load order and execution

See the notes at the end of this file; they route to the specific application or legacy lane.
Load applicable installed skills before implementation, especially user-named
skills. If unavailable, identify that limitation rather than pretending to use them.
Use the current request as the scope: diagnosis is read-only; authorized builds
should reach a tested slice without repeatedly asking permission for ordinary edits.
Do not replace approved technologies or expand scope without owner approval.
Keep plans, implementation and verified results distinct. Record material work in
the lane's development receipt and TODO. Never label a simulated job as real work.

## Authority boundary

The live filesystem organizer is stage one. Its browsing, search, grouping and
user-directed file operations do not require evidence acceptance or candidate
review. The following evidence/review boundaries apply when working in those
downstream workflows, not as a prohibition on organizing the owner's files.
Intake's filesystem CocoIndex app and Surreal database are separate from the
downstream evidence index and evidence-analysis database.

- PostgreSQL and governed custody workflows remain canonical for Platform state.
- The Workbench is a human review and orchestration surface, not a second evidence
  store or approval authority.
- Source media in Immich or PhotoPrism remains unchanged unless a separately
  approved, receipt-producing connector action says otherwise.
- Imported source values are immutable. Human annotations and machine proposals
  live in separate, provenance-bearing overlays.

## Application

The desktop Intake application lives under `Intake/`, with its corpus backend in
`Intake/backend/`. The original deduplication, metadata and vault-structure work is
preserved under `casebible/`, alongside Intake. Read `Intake/docs/` before
changing its contracts or interface. Keep the browser UI usable independently of
the Tauri host; privileged filesystem and process operations must pass through
explicit, least-privilege native commands.

## Xplorer provenance and source ownership

The application fork at `Intake/xplorer-copilot-buildkit/xplorer-copilot/` and the
build-kit source are imported under the Propria root. Preserve their license, upstream
provenance, local contracts and historical private-source records in `REPOSITORIES.md`.
Their former child-remotes/branch instructions are historical, not current push targets.
Check `git rev-parse --show-toplevel` from the selected path before staging. Never mirror
all archival branches; excluded private corpus history remains excluded.



## Execution direction

<!-- Moved here from `CLAUDE.md` on 2026-09-26 when that importer was removed. -->
> _Byline: Claude Code · Opus 5 · 2026-09-26_

- Follow the current owner request and the applicable local contract. Read the
  relevant skill instructions before acting; listing a skill is not using it.
- Briefly state scope, owned paths and verification, then execute the authorized
  slice. Do not substitute another architecture, indexing engine or database.
- Stop for a consequential scope change or unsafe ambiguity, not every routine
  implementation step. If told to stop, stop mutations and your background work.
- Prefer bounded tests and inspect-first diagnostics. Never infer permission for
  corpus ingestion, cloud hydration, model downloads or a persistent worker.
- Preserve concurrent work and credentials. Do not dump secrets into commands,
  permission rules, logs or prompts. Report failures honestly; no fabricated
  successful jobs, provider results or deployment claims.
- Finish with changed paths, test evidence and the next concrete test the owner
  can perform. These instructions are guardrails, not a guarantee of model
  behavior.

### Receipts and where file-truth lives

- `docs/receipts/` holds receipts, catalog exports, hash ledgers, zero-file lists
  and missing lists. Payloads stay gitignored; the `.md`, `.py`, `.sql` and `.txt`
  files are tracked. The tools under `casebible/tools/` write here.
- PostgreSQL `si` on ovh-files is the only complete catalog. `docs/receipts/`
  is its human-readable side, and `docs/LOG.md` is the only log (open items: `docs/URGENT-TODO.md`; finished: `docs/COMPLETED-TODO.md`; owner 2026-10-02). Do not
  create another index or README for this — extend the log's 2026-09-15 map instead.

## Claude-Reflect Learnings

<!-- Auto-generated by claude-reflect. Do not edit this section manually. -->

### Project Conventions
- Receipts, catalog exports, hash ledgers and missing lists live in `docs/receipts/` (payloads gitignored); never a workspace-root scratch folder. (owner 2026-09-15)
- One log: `docs/LOG.md`. Record a change there once; no README/memory/handoff fan-out of the same fact. (owner 2026-09-15)
- To-dos: `docs/URGENT-TODO.md` holds open items only; a finished item moves to `docs/COMPLETED-TODO.md` with date and proof in the same turn. (owner 2026-10-02)
- Fix known bugs in our own apps instead of working around them; if blocked, package the patch with proof and name the blocker. (owner 2026-09-15)

<!-- End claude-reflect section -->

## Catalog and lake usage (owner-requested guide, 2026-10-04)
Before creating or refreshing a catalog or lake projection, read [the Case Bible catalog guide](docs/CASE-BIBLE-CATALOG-GUIDE.md). Use the existing all-bucket inventory and registry; dated Parquet is a published generation, not another independently maintained catalog. Check generation and coverage. Preserve historical observations. The owner expressly requested this guide, superseding the older prohibition on a separate guide for this task.

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Consignatio is the Vault project; Intake is its application. The original `casebible/` work remains a sibling of Intake; do not fold it into the frontend.
- Docstore, Probata custody, global MemSearch and `ccc` are separate lanes.
- Git relocation: `Intake/docs/GIT-RELOCATION-RECEIPT-2026-09-10.md`. Xplorer absorption: `Intake/docs/DEVELOPMENT.md`. Historical receipts keep old paths; current run commands use the current layout.

_Byline: Claude Code · Sonnet · 2026-11-12_
