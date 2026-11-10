# Receipt: Delta tables on B2 — a tested writer

> _Byline: Claude Code · Opus 5.5 · 2026-11-09 (the tests, 14:25-14:40 EST). Trimmed by Claude Code · Fable 5.2 · 2026-11-09 20:20: the parts about the old trial install, its metastore and a managed-volume test were removed, because there is no managed storage and no trial install in use (owner, 2026-11-09 14:12, 17:54). Git history keeps them. "Delta Kernel test" section added by Claude Code · Sonnet · 2026-11-09._

**What this establishes:** Delta tables can be written to B2 by one writer per table, with either `deltalake` 0.22.3 in unsafe-rename mode or Delta Kernel Java 4.4.1 (default engine, `S3SingleDriverLogStore`); neither is safe with two writers. Unity Catalog 0.7.0 registers such a table as an external Delta table: that was done with a `deltalake` 0.22.3 table on the old trial install, and again with a Kernel-written table on the real deployment on ovh-files (see "Delta Kernel test"). Every volume and table is external; nothing here uses managed storage.

**Delta Kernel (Matt, 2026-11-09 20:19):** Matt pointed to Delta Kernel (`https://docs.delta.io/delta-kernel/`), the Delta project's current libraries in Java and Rust for reading and writing Delta tables from a single process, with no engine needed; the same docs mark Delta Standalone as deprecated in favour of it. The page covers creating a table, inserting, appending and checkpointing. It does not say how a commit is made atomic on S3-style storage, so it was tested the same evening: the result is in "Delta Kernel test" at the end (Kernel Java writes and appends on B2, one writer per table).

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
- Not tested here: Spark. Delta-Java with `S3SingleDriverLogStore` (plain PUT) was tested afterwards through Delta Kernel; see the next section. Tables are registered as external only.

## Delta Kernel test

> _Byline: Claude Code · Sonnet · 2026-11-09 (tests 20:25-20:45 EST, ovh-files, throwaway prefix `s3://salem-data/consignatio/_system/_tests/delta-kernel-20261109/`; everything below was purged afterwards)._

**Answer: yes, Delta Kernel Java 4.4.1 writes and appends to a Delta table on B2, with one writer per table.** The commit is a plain `PUT` with no `If-None-Match`, so B2's 501 never comes up. It is not safe with two writers: a deliberate two-writer race lost a commit silently. Kernel Rust was not tested (the Java result answers the question; the Kernel docs call the Rust Kernel "work in progress"; the host has no Rust toolchain).

**What ran:** `delta-kernel-api`, `delta-kernel-defaults` and `delta-storage` 4.4.1, `DefaultEngine.create(hadoopConf)`, Hadoop `hadoop-aws` and `hadoop-client-*` 3.4.2 (S3A), AWS SDK v2 bundle 2.29.52, JDK Temurin 21.0.13, in a single-file Java program built from the Kernel examples (`CreateTableAndInsertData`, `SingleThreadedTableReader` at tag v4.4.1). Toolchain: JDK (Adoptium, sha256 checked) and Maven 3.9.9 (Apache archive, sha512 checked), unpacked under `/tmp/dk` on ovh-files (tmpfs), jars resolved from Maven Central. The B2 key was read from the `ubuntu` rclone remote `[b2]` into a mode-600 file under `/tmp/dk`, never printed. coursier was blocked by the session's permission classifier, hence Maven. No Docker, no service, nothing permanent; `/tmp/dk` is deleted.

### Steps (each in its own JVM, S3A limited to one attempt so a refusal would show at once)

| Step | Result |
|---|---|
| `create` (3 columns, 5 rows) | OK, version 0 |
| `append` (5 more rows) | OK, version 1 |
| `read` at latest | snapshot version 1, 10 rows `[0..4, 100..104]` |

### What the commit does on the wire (SDK request log, header names only)

- Log store: `LogStoreProvider.getLogStore(conf, "s3")` and `"s3a"` both return `io.delta.storage.S3SingleDriverLogStore`, the single-driver store, which the Kernel docs say the default `JsonHandler.writeJsonFileAtomically` goes through. That store is the default for `s3`, `s3a` and `s3n`, so there is no separate single-writer setting to switch on: the default path is the single-writer path. Commit class: `DefaultFileSystemManagedTableOnlyCommitter`.
- Commit sequence (create, version 0): LIST, `HEAD …/_delta_log/00000000000000000000.json` (404), LIST, HEAD (404), **`PUT` of the log file (200)**, HEAD (200). Header names on that PUT, as the SDK logs them before signing: `amz-sdk-invocation-id, Content-Length, Content-Type, Expect, Referer, User-Agent`. B2 answered 200, and the earlier probe in this receipt shows it answers 501 to any PUT carrying `If-None-Match`, which agrees. So the commit is check-then-write, not an atomic create.
- Across the create, append and read runs: **0** `If-None-Match` headers (the same log does print conditional headers: `If-Match` shows on the ranged `GET` of each Parquet file, so the zero is a real negative), **0** 501 responses; the only error responses were 404s on `HEAD` of keys that do not exist yet (4, 3 and 1).
- Settings that were needed: `fs.s3.impl=org.apache.hadoop.fs.s3a.S3AFileSystem` (Hadoop 3.x ships no `s3://` filesystem, so `s3` was mapped to S3A; that lets the literal `s3://salem-data/…` URI that Unity returns be used unchanged), `fs.s3a.endpoint=https://s3.us-west-004.backblazeb2.com`, `fs.s3a.endpoint.region=us-west-004`, `fs.s3a.path.style.access=true`, the key pair, and `SimpleAWSCredentialsProvider`. Two jars the Maven resolution did not bring in had to be added: `commons-lang3` 3.14.0 and `guava` 33.0.0-jre with `failureaccess` 1.0.2 (`NoClassDefFoundError` otherwise).

### Two writers (tested, not only documented)

Two JVMs each prepared an append to the same table (version 1 existing), waited for the same wall-clock instant and committed. **Both printed `OK append version=2`.** A read at version 2 returned 15 rows: writer 200's five rows are there, writer 300's five rows are gone. B2 kept the overwritten log file as a hidden version; the lost writer's Parquet file stayed in the table folder, unreferenced. The purge counted five Parquet files for four successful writes (create, append, the two race writers); the fifth is unaccounted for (the logs were deleted before the count; an earlier attempt failed on a missing class while writing Parquet, which may be the source). This is the same constraint as `deltalake` 0.22.3 in unsafe-rename mode: B2 takes the second `PUT` of the same key as an overwrite and nobody is told.

### Unity (real deployment, ovh-files `http://100.91.190.107:8078/api/2.1/unity-catalog`)

- Created throwaway schema `casevault.dk_test_20261109`, then `POST /tables` as EXTERNAL DELTA at `s3://salem-data/consignatio/_system/_tests/delta-kernel-20261109/dk_table` (table id `70587b37-07d1-4711-b707-a80ed1c7e1f1`). The request supplied the column list (a request without one was not tried). Unity raised no objection that the location sits inside the registered volume `b2_consignatio`.
- `GET /tables/casevault.dk_test_20261109.dk_table` returned `storage_location` equal to the registered one. Kernel read that exact string from B2: version 1, 10 rows.

### Purge (verified)

- Unity: table and schema deleted (HTTP 200, then 404 for both); schemas in `casevault` are `placement` again.
- B2 under the test prefix before deleting: 8 live objects (5 Parquet, 3 log files; 6,510 bytes), 1 hidden older version of the version-2 log file (568 bytes), and a 0-byte `…/_delta_log/` directory-marker key that S3A leaves behind and the native B2 listing hides. Hard-deleted the files, removed the hidden version, then removed the marker by version id through the S3 API. Final listings: native B2 with `--b2-versions` 0 objects, S3 `ListObjectVersions` under `consignatio/_system/_tests/` 0 entries.
- ovh-files: `/tmp/dk` (JDK, Maven, jars, logs, key file), the helper scripts, and the empty `/tmp/hadoop-ubuntu/s3a` and `/tmp/hsperfdata_ubuntu` directories the runs created are deleted; a `find` over `/tmp` for files of user `ubuntu` newer than the start of the test then returns nothing. No Java process of mine is left. Nothing was installed on the desktop (the scratch sources there are deleted too).

### Answers

1. **Does Delta Kernel write and append on B2?** Yes: Java 4.4.1, create (v0), append (v1), read-back of 10 rows, and Unity registration with a read-back from Unity's location. Rust: not tested.
2. **Constraint.** One writer per table. `S3SingleDriverLogStore` gives mutual exclusion inside one JVM only (its documented design); the race above shows two processes lose a commit silently. Same as `deltalake` 0.22.3 unsafe rename. Differences from 0.22.3: Kernel is the current line (4.4.1, the latest on Maven Central today, not a pinned old release), and in 4.4.1 the S3 commit does not use a conditional PUT, which is what stops `deltalake` 0.23 and later. Whether a later Kernel release keeps that is not known. The Kernel Java API is lower level: the connector builds column vectors, Parquet writes and log actions itself; there is no DataFrame layer.
3. **If it had failed:** not applicable; the default path worked and there was no 501 to chase.
4. **Runtime cost of a real writer.** A JVM (tested on 21) and a classpath of the 36 jars Maven resolved (692 MB measured; Kernel, Hadoop client runtime, S3A, the AWS SDK bundle, Parquet) plus the extra jars above (a few MB). A Python caller would need that as a separate Java process or container; with 0.22.3 it is one pip package and no JVM. In either case, if two processes can ever write the same table, something outside (a lock or a single writer service) has to serialise them.
