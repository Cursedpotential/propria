# Gap register — container model, extraction transport and process journaling

Consolidated 2026-11-14. Supersedes the S4/A1 entries in `GOTCHAS.md` where they are marked.
Every row carries the evidence it was found from; nothing here is inferred from a design document
alone. "Verified" means read from live source, live API or live database this session.

Severity: **S** = incorrect state/meaning or a source-policy violation; **A** = broken or misleading
integration; **B** = bounded friction.

---

## Part 1 — The model these gaps are measured against

Owner, 2026-11-14, in this order:

1. Create container. 2. Add package. 3. Consolidate to B2. 4. Container is a B2/SurrealFS
abstraction. Then process **only through the catalog / SurrealDB view, at package level, inside its
container** — no filesystem view.

| Layer | Holds | Evidence |
|---|---|---|
| B2 | Physical bytes; container storage | `OWNER-RULES.md:79` |
| SurrealDB | Container + package **documents** (the truth), normalized data, vectors, graph | `documents.py:6`, `surrealfs_projection.py:14` |
| Unity `casevault.index.*` | One row per **file** (16 object-level columns, no package concept) | live Unity API, verified |
| SurrealFS | File-shaped **view** of the documents; bytes stay in B2 | `surrealfs_projection.py:14-16` |
| PostgreSQL | Process journaling only: runs, status, move/verification receipts | `OWNER-RULES.md:82` |

Two consequences that decide most rows below:

- **The package row is the unit.** File or directory is not a branch — it is `representation` plus
  `members[]` length. The parser reads the row; it does not discover shape.
- **Sources are catalog rows with pointers, not files.** SurrealFS is a rendering, never an authority.

---

## Part 2 — S: source-policy violations

### S4 — DuckDB extraction stages original bytes on disk *(refined; partially addressed)*

Trigger: `deploy/duckdb-elt/server.py` wrote `ROOT/staging/<uuid>/source` and quarantined it. That
conflicted with `OWNER-RULES.md:79` ("servers hold nothing; everything streams").

Current state: commit `9921c8b84` added **locator mode** (caller-pinned locator, `b2`→`s3` via httpfs,
no bytes over the wire). Verified: secret installs cleanly against real B2, refused schemes, 5 tests
passing. **Still open:**

- The **byte-transfer fallback remains** (`server.py` temp file; `dedicatedelt.Extract`; the
  `openOriginal` branch in `elt_structured_repository.go:240-252`). A temp file is still a staging copy.
  Under "servers hold nothing" this is not an acceptable steady state.
- **No locator extraction has ever run live.** Secret installation is not extraction.

Acceptance: one real extraction, on the devbox, against a real B2 object, with
`source_staged: false` in the receipt and no bytes on the host; byte path deleted.

### S-C1 — The one real package points at a filesystem path, not a catalog row

Trigger: `GET /v1/studio/documents/containers/ctr_b13dad3e…` returns

```
"source_uri": "file:///mnt/b2-vault-v1/chats/chatgpt/_TO_SORT/export_2025-12-20_hash.zip"
```

This is the row that would actually be processed. "Sources are catalog rows with pointers" is
violated in the only live package. Every downstream consumer inherits a local-mount assumption.

Acceptance: `source_uri` resolves to a catalog pointer (Unity `files.file_id` / `bucket`+`key`+
`object_version_id`), and the container document carries no local path.

### S-C2 — `package_count` disagrees between container list and detail *(fixed, not yet committed)*

Trigger: list `/v1/studio/documents/containers` reported `package_count: 0`; detail
`/v1/studio/documents/containers/{id}` reported `package_count: 1` for the same container, which also
returned the package. The list is the view used to answer "what can I process", so it under-reports.

Root cause: `workspace.container_summaries` never selected the count, so `ContainerSummary`'s default
of `0` was returned; `container_document` computed it with an `ADOPTED` subquery. Same data, two code
paths.

Fix: `container_summaries` now selects the identical `count(... WHERE owner = $parent.id AND ADOPTED)`
subquery, and both docstrings state that the two routes must agree. Two assertions added to
`test_candidates_only.py` (0 before adoption, 1 after).

Verified: `tests/test_candidates_only.py` 10 passed; `test_candidates_only` + `test_documents` 16 passed.
The suite's 5 failures and 34 errors are pre-existing — confirmed by stashing these changes and
reproducing the identical counts.

Acceptance: both routes derive the count from the same query; a container with one adopted package
reports 1 on both. **Not yet confirmed against the live container**, because the change is not
deployed.

---

## Part 3 — A: broken or missing integration

### A1 — Retired catalog and normalized-table readers *(partially closed)*

Closed this session: `SuperindexCatalog` over `si.si_catalog_current` replaced in Container Studio by
`WorkbenchSearchClient` (Find-5 endpoints) — commit `92302914d`.

Still open: entity extraction reads `context.normalized_record_identity` in PostgreSQL
(`server/tools/extractors/entity_events/pages.py:57`), and `synapse_activity` writes `context.*`
tables. Normalized data in PG violates `OWNER-RULES.md:81`.

### A2 — Detector support exceeds workflow routes *(unchanged, extended)*

`callsbackuprestore_xml` now routes to `RouteSBV` (commit `2e926fab4`). Still `needs_parser`:
iMessage TXT/HTML, Google Voice HTML, Google Chat JSON, and Snapchat has no route at all.

### A-C3 — No container-lifecycle journal exists in PostgreSQL

Verified against live `platform` DB:

```
SELECT … WHERE column_name ~* 'container|ctr_'  →  (0 rows)
```

Not one column in the whole database references a container. Container creation
(`membership_api.py:255-288`) writes SurrealDB + B2 home + SurrealFS projection and **nothing to PG**.
So created / adopted / membership-changed / consolidated produce no run, no receipt, no actor record.

The house pattern exists and is alive: `intake.package_process_receipt` (4 rows) has
`workflow_id, run_id, package_id, state, member/verified/failed/record_count, error, members jsonb,
recorded_at`. `working.extraction_run` and `context.activity_receipt` exist with 0 rows.

Acceptance: container lifecycle events journalled in the same flow as the document write, with
before/after membership revision and a receipt readable back.

### A-C4 — The one live journal cannot express provenance

`intake.package_process_receipt` has `package_id` and `members jsonb`, but no `container_id` and no
member locators. It records *that* a package processed, not *which catalog rows* it consumed — so
"which source rows produced this output?" is unanswerable.

Acceptance: journal records container + the member locators consumed (object ref + byte range /
whole object), keyed to the same identifier the container document's `members[]` uses. **Open
question:** that identifier is not yet confirmed — `context.source_version`, Unity `file_id`, or the
SurrealDB record ID. Must be traced before the columns are written.

### A-C5 — `parser.LocatorType` cannot express an archive member

`parser/parser.go:189-192` defines exactly two values:

```go
LocatorByteRange   LocatorType = "byte_range"
LocatorWholeObject LocatorType = "whole_object"
```

Yet `InventoryRow` carries `archive_uri` and `record_pointer`, and the phone detector already handles
ZIP membership. Archive members are described in one place with fields the locator type cannot
express — this is the shape gap that "the parser must know the shape" runs into first.

### A-C6 — Unity cannot hold a package (design fact, undocumented consequence)

Verified from the live Unity API: `casevault.index.files` is 16 object-level columns
(`file_id, provider, bucket, key, object_version_id, size, sha1, md5, media_type, current_location,
original_location, read_only, modtime, last_seen, sha256, quickxor`). No `kind`, no `member_count`,
no `package_id`, no parent/child. A directory is a key ending in `/`, indistinguishable from a
zero-byte file.

So the layering is forced: **package → SurrealDB; member → Unity; bytes → B2.** Unity is the file
catalog, never the package catalog. This is correct, but nothing in the docs states it, and the
container `source_uri` gap (S-C1) is what happens when code assumes otherwise.

---

## Part 4 — B: verification debt

### B-C7 — No devbox verification

Every Go build, vet, pytest and Python check this session ran in the **workstation** checkout, which
the root contract forbids as verification. No claim of a passing remote check is made.

### B-C8 — Production SurrealDB 4 vs embedded 3.0.0b10 *(unchanged)*

SDK pinned at 3.0.0b10, production is 4.0.1. Live read-only inspection passed; no production
create/adopt test performed.

---

## Part 5 — Order of work

Each step is independently verifiable.

| # | Gap | Why here |
|---|---|---|
| 1 | ~~S-C2 `package_count`~~ **done in source, uncommitted** | Misled the owner directly; contained |
| 2 | S-C1 `source_uri` → catalog pointer | The rule violation in the row that would be processed |
| 3 | S4 live locator extraction, then delete byte path | Proves the transport before removing the fallback |
| 4 | A-C3 container lifecycle journal | Needs the A-C4 identifier decision first |
| 5 | A-C4 provenance columns | Blocked on tracing the member identifier |
| 6 | A-C5 archive locator type | Real, not blocking 1–5 |
| 7 | A2 remaining parser routes | Independent; largest |
| 8 | B-C7 devbox run | Required before any completion claim |

---

## Part 6 — What is *not* a gap

Recorded so it is not re-litigated:

- **SurrealFS holding no bytes** — correct. It is the file-shaped view; bytes stay in B2.
- **SurrealDB database files not on the FUSE mount** — correct and required (`OWNER-RULES.md:79`).
- **Container list vs detail returning different shapes** — the detail route legitimately returns
  the container plus its packages; only the *count* is wrong (S-C2).
- **Unity not holding packages** — correct by design (A-C6); the gap is the undocumented consequence,
  not the schema.