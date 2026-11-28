# Receipt: Delta tables on B2 — a tested writer

> _Byline: Claude Code · Opus 5.5 · 2026-11-09 (the tests, 14:25-14:40 EST). Trimmed by Claude Code · Fable 5.2 · 2026-11-09 20:20: the parts about the old trial install, its metastore and a managed-volume test were removed, because there is no managed storage and no trial install in use (owner, 2026-11-09 14:12, 17:54). Git history keeps them. "Delta Kernel test" section added by Claude Code · Sonnet · 2026-11-09._

**What this establishes:** Delta tables can be written to B2 by one writer per table, with `deltalake` 0.22.3 in unsafe-rename mode, Delta Kernel Java 4.4.1 or Delta Spark 4.4.1 (the last two through `S3SingleDriverLogStore`); none is safe with two writers. Unity Catalog 0.7.0 registers such a table as an external Delta table: that was done with a `deltalake` 0.22.3 table on the old trial install, and again with a Kernel-written table on the real deployment on ovh-files (see "Delta Kernel test"). Every volume and table is external; nothing here uses managed storage.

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
- Not tested in this section: Spark. Delta-Java with `S3SingleDriverLogStore` (plain PUT) was tested afterwards, through Delta Kernel and through Delta Spark; see the next section. Tables are registered as external only.

## Delta Kernel test

> _Byline: Claude Code · Sonnet · 2026-11-09 (Kernel tests 20:25-20:45 EST, Spark test 20:55-21:05 EST, ovh-files, throwaway prefix `s3://salem-data/consignatio/_system/_tests/delta-kernel-20261109/`; everything below was purged afterwards)._

**What Matt sent, as given to me:** at 20:19 the Delta Kernel docs (`https://docs.delta.io/delta-kernel/`); at 20:22 two more sources, `https://docs.delta.io/delta-apidoc/` (the index of Delta's libraries) and `sql-delta-import` (`https://github.com/delta-io/delta/blob/branch-3.2/connectors/sql-delta-import/readme.md`; the path he sent on `master` returns 404, the file exists on `branch-3.2`); at 20:27, relayed by the parent session: "As far as I'm concerned, Spark is fine." The Spark test and the `sql-delta-import` findings below follow from the last two.

**Which library each result is for** (names from the apidoc page):

| Library (apidoc name) | Artifact and version tested | Result on B2 |
|---|---|---|
| Delta Rust, Python bindings (`deltalake`) | `deltalake` 0.22.3 and the releases in the table above | 0.22.3 and older write with unsafe rename; 0.23.2 and newer fail (501) |
| Delta Kernel (Java) | `io.delta:delta-kernel-api` and `-defaults` 4.4.1, `delta-storage` 4.4.1 | writes and appends, one writer per table (this section) |
| Delta Spark | `io.delta:delta-spark_2.13` 4.4.1 on Apache Spark 4.2.0, local mode | writes, appends, overwrites, one writer per table (below) |
| Delta Kernel (Rust) | not tested | the docs call it work in progress |
| Delta Standalone | not tested | the apidoc page marks it deprecated in favour of Kernel |
| Delta Flink | not tested | the apidoc page says it is built on Delta Standalone |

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

### Delta Spark in local mode (second table `…/delta-kernel-20261109/spark_table`)

**Result: Delta Spark 4.4.1 on Spark 4.2.0 (`local[2]`, `-Xmx1g`, a plain `java` run with the Spark classpath, no `spark-submit`) wrote, appended to, overwrote and read a Delta table on B2. B2 accepted every commit.**

- **Log store:** Delta's own log line says `LogStore LogStoreAdapter(io.delta.storage.S3SingleDriverLogStore) is used for scheme s3`; the class-load log shows `DelegatingLogStore`, `LogStoreAdaptor` and `io.delta.storage.S3SingleDriverLogStore`. It is the same single-driver store Kernel used, through Hadoop S3A (`hadoop-aws` 3.5.0, AWS SDK bundle 2.35.4), with the same `fs.s3a.*` settings and `fs.s3.impl` mapping as the Kernel run.
- **Steps (separate JVMs):** `write` (overwrite) version 0, `append` version 1, `append` version 2, `append` version 3, all OK; read at latest returned all rows (15 after version 2; the two appends used the same ids, so they are duplicates by design); `DESCRIBE HISTORY` listed every version (0 to 4 after the overwrite step) as `WRITE`. Delta's log for version 3: `Committed delta #3 to s3://salem-data/…/spark_table/_delta_log`.
- **`sql-delta-import`'s write path:** a further step ran the two calls its `JDBCImport` makes, with `spark.range` in place of the JDBC source: `DeltaTable.forName(spark, "delta.`s3://…/spark_table`")` read the column names, then `df.write.format("delta").mode(SaveMode.Overwrite).insertInto("delta.`s3://…/spark_table`")` committed version 4. Both worked with a path identifier, so no metastore was needed for this test. The overwrite replaced the table's contents (all earlier rows gone, the 5 new rows remained).
- **Wire:** weaker evidence than for Kernel. The AWS SDK request logger printed nothing under Spark (an SLF4J provider problem I did not chase) and the S3A debug log does not print request headers, so there is no header-name list, and a search of that log for `If-None-Match` finding nothing proves nothing. What does discriminate: S3A's own counters read `conditional_create=0` and `conditional_create_failed=0`, and every commit (versions 0 to 4) succeeded with S3A limited to one attempt against a store that answers 501 to any `PUT` carrying `If-None-Match` (the probe table above). The existence check before a log write is HEAD (404) and LIST, as with Kernel.
- **Two writers:** not re-raced. Same log store and same documented limit as Kernel, whose race lost a commit.
- **Gotchas:** Spark 4.2.0 resolves Hadoop client 3.5.0, so I used `hadoop-aws` 3.5.0 to match it (3.4.2 against that client was not tried). The first run failed with `RemoteClassLoaderError … Connection refused` to the host's public address (the hostname resolves to loopback and Spark picked the public IP while the driver listened on 127.0.0.1); `spark.driver.host=127.0.0.1` fixed it (I also switched from the source launcher to a compiled class in the same step). I launched without `spark-submit` and passed Spark's usual `--add-opens` flags; a run without them was not tried.
- **Runtime cost:** JDK 21 plus about 900 MB of jars (185 files, measured on the first resolution; Spark, Delta, Hadoop client, S3A, AWS bundle), Kernel's was 692 MB. About the same size as the Kernel classpath, with far less code of our own: Spark needs configuration and the DataFrame API, Kernel needs hand-built column vectors and log actions.
- **Purge:** the Kernel table was already purged, so everything left under the prefix was `spark_table`. The S3 version listing under `consignatio/_system/_tests/` showed 21 current keys (35,909 bytes; one of them 0 bytes, its name not printed, probably the S3A `_delta_log/` marker seen in the Kernel run) and 10 hidden or older versions (18,436 bytes). The 10 hidden versions are unaccounted for: nothing in the Spark run overwrote a key on purpose; a guess is that S3A deletes or renames became B2 hide markers, and since the data is purged this was not re-run. All 31 versions were deleted by version id; recount through the S3 API and through native B2 with `--b2-versions`: 0. `/tmp/dk` and the empty S3A and JVM temp directories are gone from ovh-files. Nothing was registered in Unity for this table.

### `sql-delta-import` (read from `branch-3.2`; not run)

- **Where it lives:** `connectors/sql-delta-import` exists as source on `branch-3.2`, `branch-3.3` and `branch-4.0`. It is built by `build.sbt` (project `sqlDeltaImport`, `skipReleaseSettings`) on 3.2 and 3.3, and not mentioned in `build.sbt` on 4.0. It is absent from `master`, whose `connectors/` folder holds only `.gitignore`, `README.md`, `golden-tables` and `licenses`. The last change to the folder on the branches I checked is 2023-06-06 ("moved all connectors code to connectors dir"). A name search on Maven Central found no published artifact, so the jar has to be built from source with sbt, against that branch's Spark version, not Spark 4.2.
- **What it does** (read from `JDBCImport.scala`; the runner's command-line options are taken from the readme): reads a JDBC table in parallel and writes it into an existing Delta table. It reads the destination's column names with `DeltaTable.forName(destination)` and selects only those columns from the source, so the destination must exist first and its schema decides what is imported. The split uses a bounds query (`min` and `max` of the `--split-by` column) read as `Long`, so the split column has to be numeric. `--chunks` sets the number of JDBC partitions. The write is `format("delta").mode(SaveMode.Overwrite).insertInto(destination)`: every run replaces the destination's contents; it is a full reload, not an incremental load. The readme's `--destination` is written as a metastore name (`database.table`); my test shows the `delta.`<path>`` form also works with both calls.
- **What it needs at runtime:** Spark (`spark-submit` with `--class io.delta.connectors.spark.jdbc.ImportRunner`, or a `SparkSession` in local mode), Delta Spark on the classpath, the S3A and B2 settings used above, the PostgreSQL JDBC driver on the classpath for `jdbc:postgresql://…`, network reach from the Spark process to `casebible-pg` (tailnet, so a job on ovh-files), the destination Delta table created beforehand, and a numeric split column in each source table (the Superindex tables with uuid or text keys would need another column or a view).
- **Would it work on B2?** Its write path does: the Delta Spark write, append, `forName` and `insertInto(Overwrite)` calls above all committed on B2 through `S3SingleDriverLogStore`. Not verified: the importer jar itself (never built or run, no real table touched), and whether the Delta 3.2 or 3.3 build of it runs against Delta Spark 4.4.1 and Spark 4.2.0. The one-writer-per-table limit applies: one import job per destination at a time (Spark's executors write Parquet files only; the single driver commits the log).

### Answers

1. **Does Delta Kernel write and append on B2?** Yes: Java 4.4.1, create (v0), append (v1), read-back of 10 rows, and Unity registration with a read-back from Unity's location. Rust: not tested.
2. **Constraint.** One writer per table. `S3SingleDriverLogStore` gives mutual exclusion inside one JVM only (its documented design); the race above shows two processes lose a commit silently. Same as `deltalake` 0.22.3 unsafe rename. Differences from 0.22.3: Kernel is the current line (4.4.1, the latest on Maven Central today, not a pinned old release), and in 4.4.1 the S3 commit does not use a conditional PUT, which is what stops `deltalake` 0.23 and later. Whether a later Kernel release keeps that is not known. The Kernel Java API is lower level: the connector builds column vectors, Parquet writes and log actions itself; there is no DataFrame layer.
3. **If it had failed:** not applicable; the default path worked and there was no 501 to chase.
4. **Runtime cost of a real writer.** A JVM (tested on 21) and a classpath of the 36 jars Maven resolved (692 MB measured; Kernel, Hadoop client runtime, S3A, the AWS SDK bundle, Parquet) plus the extra jars above (a few MB). A Python caller would need that as a separate Java process or container; with 0.22.3 it is one pip package and no JVM. In either case, if two processes can ever write the same table, something outside (a lock or a single writer service) has to serialise them.
5. **Does Delta Spark write on B2?** Yes: 4.4.1 on Spark 4.2.0 in local mode (write, three appends, an overwrite through `insertInto`, read-back, history), through the same `S3SingleDriverLogStore`, with S3A reporting no conditional creates. Same one-writer constraint. Runtime: JDK 21 and about 900 MB of jars, run as a job (no service).
6. **Which route needs the least custom code on B2?** (My assessment, not a measurement.) For loading tables from a database: Delta Spark, because the load is a DataFrame write (configuration plus a `spark.read.jdbc` and a `write`, no vector or log-action code). `sql-delta-import` is only a thin wrapper over those same calls (`spark.read.jdbc` plus `insertInto`), with no published jar and a build against an older Spark, so the same load written directly in a few lines of plain Spark is probably the safer route than building the importer. Kernel Java works but is a connector library: we would write the column vectors, Parquet writes and log actions ourselves, for roughly the same jar weight. `deltalake` 0.22.3 is the lightest for small Python writers but is a pinned old release. All three share the one-writer-per-table limit.
7. **`sql-delta-import`:** see its section: not run; its write path works on B2; needs Spark, the PostgreSQL JDBC driver, an existing destination table and a numeric split column; lives on `branch-3.2` (also 3.3 and 4.0 as source) and not on `master`; no published jar.
