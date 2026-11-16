# Container Studio — standalone buildkit

> ## ⛔ HARD RULES — DETECTORS ONLY DETECT. (Matt, 2026-11-16 00:22, 02:05, 02:06)
>
> 1. **Never split a file.** "Don't split a ... file. ... Don't take one file and turn into a bunch of ... files.
>    Don't rip apart." One file is never cut into several packages. An SMS Backup & Restore XML is one package, not
>    300; a ZIP is one package, never cut up or pointed into.
> 2. **Dependent files stay with their file.** "Dependent ... file structure." A package is a file plus the files
>    and folders that depend on it: an SMS XML with its `attachments/` and `.derived/`; an HTML export with its
>    attachments folder; message JSON with its media; a Facebook thread folder with its media.
>
> **What a detector recommends (Matt, 02:06):** "one conversation thread or one directory or one zip. Ultimately,
> one set of interconnected dependent files of a singular ... topic or discussion or person. Which may or may not be
> part of a larger set." That set is the candidate package; the larger set (one export, or a collection) is the
> candidate container.
>
> - A detector reads names and a bounded header, fingerprints, says what it is, recommends **candidates** and stops:
>   no record parse, no extraction, no normalized messages, parsed text or chunks.
> - Matt reshapes the candidates at approval: takes files out, splits, merges, packages at a higher folder level.
> - Splitting, extraction and normalization happen only in processing, after Matt adopts the package.
> - Full text and Matt's words: the monorepo's `docs/OWNER-RULES.md` (top).

> _Byline: Vault copy layout without compressed/uncompressed (owner 2026-11-13): Claude Code · Opus 5.5 · 2026-11-13;
> stale-path checks: Claude Code · Opus 5.5 · 2026-11-16 (task S5); HARD RULES block and dependency-boundary
> providers: Claude Code · Opus 5.5 · 2026-11-16 (task S5b)_

**Version 0.3.2a1 · Optional Tauri desktop + single-owner workspace · Python 3.11+**

> **Source validation candidate, not a desktop installer or production release.**
> **82 Python tests passed; 2 native-engine tests skipped.** TypeScript syntax
> checks passed for 16 files; semantic typecheck/Vite build and Rust compilation
> are NOT verified. Start with [Connection ownership and desktop handoff](docs/SESSION_AND_DESKTOP.md).
> The prior [SurrealKV native validation gate](docs/SURREALKV_VALIDATION.md) remains required.

## New in this candidate

- One backend-owned AsyncSurreal connection per workspace, with serialized operations.
- Cross-process embedded workspace lock; no second CLI/Tauri owner of the same directory.
- Exception-safe application shutdown; no automatic replay of ambiguous writes.
- Optional Tauri 2 shell around the existing React/TanStack UI and Python backend.
- Private framed stdio bridge to the SAME Unit API; no desktop TCP listener.
- Single-instance desktop configuration, bounded queue, supervised shutdown,
  protected native Save dialogs, hash routing and a desktop status panel.
- Native sidecar packaging script with mandatory real-engine and frozen-process tests.

Embedded/hosted remains configurable. This increment does not create a separate
session-manager service, rewrite provider plugins in Rust, or open a second database.
The browser/API/CLI modes and stable Intake/Probata unit contract are preserved.

Container Studio's detectors find **candidate containers** and propose **packages inside each**. It is designed for disorganized original archives, extracted copies, independent HTML/JSON/TXT/PDF presentations, loose media, and existing catalog rows.

**Containers and candidates (owner, 2026-11-09):** a container exists only when a person creates one (`POST /api/containers`; the row carries `record_kind: "working"`). What a detector finds (`/api/scans`, `/api/reassemble`, the Takeout and SMS set routes) is a *candidate*: it is saved as proposals and read back through `/api/packages` and `/api/findings`, and it is never returned by `GET /api/containers`, `GET /api/containers/{id}`, `/view` or `/volume`, which answer only for created containers (a candidate's id is a 404 there). Files and directories become packages, packages go into containers, and a file never goes into a container on its own: pick a directory (`POST /api/membership/enumerations`), create a container, then make a package from the chosen entries (`create_package` in `POST /api/containers/{id}/membership`). `GET /api/listing/containers` lists the created containers with their package and file counts.

A container **does not equal a ZIP**. For example, a phone-message container can include `+number.zip`, `+number.txt`, `+number.pdf`, a `+number - Contact/` folder and its attachments, with one human-conversation package referencing the appropriate original members. Snapchat's `chat_history.json` is one package: one whole file, never cut into record ranges.

**Defaults:** Read-only source inspection; no source mutation, no deletion, no Propria integration, no repository push, and no automatic KEEP decisions or global detector rules. Sidecars require an explicit destination *outside* the source tree. Local Vault promotion requires explicit approval and independently hashes source and copied bytes.

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate; Linux/macOS: source .venv/bin/activate
python -m pip install -e .
python -m propria_containerkit plugins
python -m propria_containerkit scan --root /path/to/export --provider auto
python -m propria_containerkit roster --root /path/to/snapdata --provider snapchat
```

Install the optional integrations only when needed:

```bash
python -m pip install -e '.[analytics]'  # DuckDB + PyArrow for Parquet
python -m pip install -e '.[s3]'        # S3-compatible AWS/B2/R2
python -m pip install -e '.[pg]'        # read-only PostgreSQL catalog
python -m pip install -e '.[drive]'     # Google Drive OAuth/ADC read-only source
python -m pip install -e '.[test]'      # pytest
```

### Select people and create package manifests

```bash
# Start by seeing all people represented in chat packages, without exposing messages.
container-studio roster --root /path/to/snapdata --provider snapchat

# Only this username is marked KEEP; all other package candidates remain unregistered.
container-studio scan --root /path/to/snapdata --provider snapchat \
  --keep example_username --write-sidecars --output /separate/output

# Or use bulk selection policy, including group-chat overrides and exclusions:
container-studio scan --root /path/to/export --provider facebook \
  --triage-file examples/triage.yaml --write-sidecars --output /separate/output
```

**Important:** By default **all** candidate packages appear in the transient discovery report/roster, but **only KEEP packages** receive package sidecars when writing to output. Other original file occurrences remain in the container manifest/inventory. You can change the triage policy and regenerate sidecars at any time, without touching originals.

### Compare two Snapchat or Facebook JSON exports

```bash
container-studio compare-json first/chat_history.json second/chat_history.json --provider snapchat
```

Returns counterpart-level record fingerprints and differences, **not** a claim that one export's missing record was deleted. A newer export need not be more complete.

### Catalog-only discovery (without original-file access)

```bash
container-studio catalog-scan --jsonl /path/to/source_inventory.jsonl --provider auto
container-studio catalog-scan --parquet /path/to/catalog.parquet --use-duckdb
```

Catalog-only scanning identifies potential containers and path-supported package candidates, marked as **unverified**. It cannot prove attachment bytes or completeness.

### Inspect archives without extraction

```bash
container-studio scan --root /path/to/multipart/takeout --provider google_takeout --inspect-zip
```

ZIP header parsing uses seekable local files or S3 ranged reads. It does **not** extract archive members onto disk. Malicious traversal member names are rejected/flagged.

### Optional, explicit local-only Vault copy

```bash
container-studio promote-local --root /path/to/export --provider phone \
  --destination /separate/vault --approve-copy
```

Copies every source member of the recognized logical container under `containers/{id}/` by its own name, without the scan folders above it (no `compressed/` or `uncompressed/`; owner 2026-11-13), hashes both source and destination, and writes `.propria/transfer-receipt.json`. **No original is deleted.** The current CLI does not support remote B2 promotion; S3/B2/R2 can be read as storage inputs, and remote promotion remains an integration seam.

## Buildkit CLI

| Command | Purpose | Writes? |
|---|---|---|
| `scan` | Recognize containers/packages, findings, scoped unresolved links | No by default |
| `scan --write-sidecars --output ...` | Write JSON/YAML sidecars, Parquet inventory (if PyArrow installed) or honest JSONL fallback | Only external output |
| `roster` | List conversation packages by group key (export, number or backup file) | No |
| `candidates check-sources` / `candidates rescan` | Resolve saved candidates against the current roots (progress on stderr, exit 3 on a miss); re-run detectors, re-find moved files in Unity by hash and size, flag the rest (never blocks, exit 0; `--apply` to write, `--no-unity` to skip the lookup) | Rescan with `--apply` only |
| `compare-json` | Record fingerprint comparison between exports | No |
| `catalog-scan` | Catalog-only candidate identification | No |
| `rule` | Draft, test, optionally approve a *scoped* heuristic; never installs globally | No |
| `new-provider` | Generate an inert new provider module template | Only specified output |
| `plugins` | List implemented provider plugins and planned future ones | No |
| `promote-local` | Explicit byte-verified COPY-only Vault placement | Yes, only on `--approve-copy` |

Use `container-studio COMMAND --help` to see exact parameters. All scanning commands are also available through `python -m propria_containerkit` without installing a console entry point.

## Output layout

```text
external-output/
  ctr_<deterministic_id>/
    .propria/
      container.yaml
      manifest.json
      inventory.parquet       # with optional PyArrow
      inventory.jsonl         # fallback only; never mislabeled Parquet
      verification.json
      packages/
        pkg_<deterministic_id>/
          package.yaml
          manifest.json
```

Original archives and unmodified extracted trees are copied into a Vault **only when explicitly requested**, each under its own name at the container root. A source occurrence can also remain at a remote Drive/B2 path and be referenced by URI in a sidecar without local materialization.

## Provider plugins included

Every provider recommends **candidate packages along dependency boundaries**, read from file and folder names (and
a bounded header where noted). The export is the candidate container. No provider parses a record.

- `generic_phone_messages` — one package per E.164 number set (ZIP, TXT, PDF, named folder with its attachments);
  names only, the ZIP's central directory is opened to confirm it; the transcript is never read.
- `snapchat` — one package per file or folder with its dependents: each file in `json/` and `html/` (`chat_history.json`
  is one package, one file); an HTML page with its same-named folder of subpages (`html/chat_history.html` +
  `html/chat_history/`); `memories/` and any other folder as one package; a loose root file or a ZIP on its own.
  Account username from a bounded prefix of `json/account.json`; the export's HTML indexes checked against the files
  present (counts only).
- `facebook_meta` — one package per thread folder with all its JSON, HTML and media; every other file with the
  shallowest folder on its path that directly holds a file (an activity folder with its media); a loose root file or
  a ZIP on its own. Media-only thread folders flagged. No `message_N.json` is opened.
- `google_takeout` — the parts of one Takeout stitched into one candidate container (no byte-joining); each ZIP part
  is one whole package, with the products inside it named from its central directory as metadata; an extracted tree
  (`Takeout/`, `Takeout (1)/`, or a scan from inside it) gives one package per product folder. The export-wide `archive_browser.html` index is checked;
  account-email signals.
- `sms_backup` — one package per `sms-*.xml`/`calls-*.xml` file with its `<xml>.derived/` output and the plain
  `attachments/` folder beside it; when several backups share one `attachments/` folder (stored once,
  referenced by all), those XMLs, the shared folder and each `.derived/` are ONE package, with an informational
  `shared_attachments_folder` note; first bytes only.
- `ai_chat` — one context-only package per export file with its companions (owner 2026-11-13); bounded head reads only.
- `generic_unknown` — bounded unclassified inventory, no aggressive automatic grouping.

The export folder is found from each provider's own folder names (where the thread folders or `json/`/`html/` sit),
so a scan from above the export, with its ZIP beside it, gives the same candidates. An archive and its extracted
folder of the same name are two representations of one export: the ZIP is one package, the extracted folders are
their own packages, and they are linked `SAME_EXPORT_FORM` (finding `same_export_other_form`), never bound together. A package's `group_key` (the
default package and folder name) is one file or folder name, never a path; the path is in `identity`.

Catalog-only discovery (`engine.discover_from_catalog`) uses the same names-only boundary functions
(`facebook.boundaries`, `snapchat.boundaries`, `takeout.boundaries`, `sms_backup.dependents`), so a catalog proposal
and a scan recommend the same candidates.

**Stale candidate locations (Matt C5, 2026-11-16).** A saved candidate's location is its scan root plus its path,
resolved against the root configuration (`CS_SCAN_ROOTS_JSON`, `CS_SUPERINDEX_PREFIXES_JSON` (a root-to-B2-key-prefix map, not a catalog; the name is historical),
`CS_MOUNT_ALIASES_JSON`, `CS_RETIRED_KEY_PREFIXES_JSON`) when it is read, checked or rescanned; the stored URI is a
hint. `container-studio candidates check-sources` streams the rows with progress on stderr and exits 3 when any
candidate source does not resolve; `container-studio candidates rescan [--apply] [--no-unity]` re-runs today's detectors
on the saved candidates over their current locations (dry run by default). A source not found under the roots is
looked up in Unity by its stored sha1/md5 and size; one still not found stays on its candidate as a flag
(`source_state=unresolved`, reason, last-known path) and never blocks the container or the run (Matt 2026-11-16
11:18; task studio, Claude Code · Opus 5.5). See `src/propria_containerkit/locations.py`.

Provider manifests (`src/propria_containerkit/providers/*/plugin.json`) declare the API version, package types, index sources, and implementation. See [Plugin SDK](docs/PLUGINS.md), [Architecture](docs/ARCHITECTURE.md), [Observed pattern catalog](docs/SOURCE_PATTERNS.md), [Capability and limitations matrix](docs/CAPABILITIES.md), and [Test matrix](docs/ACCEPTANCE_TESTS.md).

## Testing

```bash
python -m pip install -e '.[test]'
pytest -q
```

The tests use **synthetic fixtures** that reproduce observed file layouts and counts, not private conversation content. In the original scaffold environment DuckDB/PyArrow packages could not be downloaded; core tests run, but live Parquet integration, external provider services, and production catalog contracts are **not verified**. See `docs/CAPABILITIES.md` for exact states.

## Project boundaries

No provider-specific source data is interpreted as a legal claim. Container Studio is a reversible recognition/manifest layer. Actual source ingestion, legal evidence handling, Propria migrations, identity authority, and release ownership remain outside this standalone kit. Integration goes through Accept: the platform catalog lives in SurrealDB `intake/context` (owner, 2026-11-04, plan D1); PostgreSQL keeps run and receipt journals only; processing uses the existing Go/Temporal workflows.

---

## v0.3.0: TanStack React UI + configurable SurrealDB workspace

The standalone buildkit now includes `web/`, a TanStack Router / Query / Table interface, an internal Unit API, and a **configurable local-first SurrealDB catalog**. This extends, rather than replaces, the original container/package detectors and the v0.1.0 source-pattern/acceptance fixtures.

**Default storage is persistent embedded SurrealKV** (no SQLite and no remote service needed). To join an existing hosted SurrealDB server later, set `CS_DB_MODE=hosted` and `CS_DB_URL=wss://.../rpc` with a dedicated namespace/database. This uses the **same SurrealDB tables and `container-studio.unit/v1` contract** in either mode. Switching the connection URL alone DOES NOT copy data or write to Propria. A separate `db snapshot-export` / `db snapshot-import --apply` transfers local state explicitly; the backend never silently falls back if unavailable.

```bash
python -m pip install -e '.[embedded,ui,test]'
container-studio db status
container-studio db status --probe
export CS_SCAN_ROOTS_JSON='{"Exports":"/absolute/path/to/my/exports"}'
container-studio serve            # 127.0.0.1:8765 API
# another terminal:
cd web && npm install && npm run dev   # 127.0.0.1:5173 React UI
```

Full setup and contract: [Database modes](docs/DATABASE_MODES.md), [TanStack UI](docs/UI.md), [Platform Unit API](docs/UNIT_API.md). Working source files must not live in the SurrealKV data directory. The default UI is local only; never expose an unauthenticated instance to the public internet.

**Platform interoperability:** `GET /api/units/{container_id}/bundle` returns versioned, source-preserving, navigable containers/packages/record pointers. Stage into a durable local outbox; only a separately configured platform import endpoint can accept an explicit POST and acknowledge its matching SHA256 receipt. Accept writes the platform catalog: the platform catalog lives in SurrealDB `intake/context` (owner, 2026-11-04, plan D1); PostgreSQL keeps run and receipt journals only. A hosted SurrealDB connection alone is not an Accept.

**Verification limits:** The Python API and injected-client tests run offline; actual SurrealDB native engine/hosted connectivity and the npm/Vite production build require their optional dependencies and registry connectivity. Those features are not called production-verified until exercised in an appropriate environment.
