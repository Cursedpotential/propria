# Receipt: Delta tables on B2 — a tested writer

> _Byline: Claude Code · Opus 5.5 · 2026-11-09 (the tests, 14:25-14:40 EST). Trimmed by Claude Code · Fable 5.2 · 2026-11-09 20:20: the parts about the old trial install, its metastore and a managed-volume test were removed, because there is no managed storage and no trial install in use (owner, 2026-11-09 14:12, 17:54). Git history keeps them._

**What this establishes:** Delta tables can be written to B2 by one writer per table, with `deltalake` 0.22.3 in unsafe-rename mode, and Unity Catalog 0.7.0 registers such a table as an external Delta table. Every volume and table is external; nothing here uses managed storage. The Unity registration below was done on the old trial install and has not been repeated on the real deployment on ovh-files.

**Delta Kernel (Matt, 2026-11-09 20:19):** Matt pointed to Delta Kernel (`https://docs.delta.io/delta-kernel/`), the Delta project's current libraries in Java and Rust for reading and writing Delta tables from a single process, with no engine needed; the same docs mark Delta Standalone as deprecated in favour of it. The page covers creating a table, inserting, appending and checkpointing. It does not say how a commit is made atomic on S3-style storage, so whether Delta Kernel can commit on B2 is **not yet tested**. Until it is, the pinned `deltalake` 0.22.3 below is the only writer proven on B2.

## B2 S3 behaviour (probed with curl SigV4 on ovh-trial-app, prefix `containers/_tests/wp11-probe-20261109/`)

| Call | Result |
|---|---|
| Plain `PUT` | 200 |
| `PUT` + `If-None-Match: *`, new key | **501 `NotImplemented`, `<Header>If-None-Match</Header>`** |
| `PUT` + `If-None-Match: *`, existing key | **501**, same body |
| `GET` | 200, body read back |
| `CopyObject` (`x-amz-copy-source`) | 200 |

So B2 cannot do the conditional create that Delta clients use for an atomic log commit. A file write into a volume is a plain PUT and works. The 501 only matters for Delta log commits (WP 2.2).

## WP 2.2 — Delta on B2 (ovh-files, `uv run`, throwaway, prefix `containers/_tests/wp22-delta-20261109/`)

| `deltalake` | Options | Result |
|---|---|---|
| 1.6.6 | none | 501 `If-None-Match` on `_delta_log/…0.json` |
| 1.6.6 | `AWS_S3_ALLOW_UNSAFE_RENAME=true` | same 501 |
| 1.6.6 | `AWS_CONDITIONAL_PUT=disabled` (± unsafe rename) | refused: "`PutMode::Create` when conditional put is disabled not yet implemented" |
| 0.25.5, 0.24.0, 0.23.2 | unsafe rename | 501 |
| **0.22.3**, 0.20.2, 0.18.2 | **unsafe rename** | **OK**: overwrite then append, read back version N, rows `[1, 2]` |
| 0.18.2 | none | refused: "Atomic rename requires a LockClient for S3 backends" |

- Registered the 0.22.3-written table in Unity as `propria.wp11_test.probe_delta` (EXTERNAL DELTA, table id `49d05b12-…`). Read it back through the location Unity returned: rows `[2, 1]`.
- **Constraint:** unsafe rename is safe only with **one writer per table**. With two concurrent writers, a commit can be silently overwritten. Releases newer than 0.22.3 cannot write to B2 at all without conditional PUT support.
- Not tested: Spark/Delta-Java (`S3SingleDriverLogStore`, plain PUT). Tables are registered as external only.
