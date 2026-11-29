# Holdings second-batch catalog dispatch

November 29, 2026 · Propria TASK-69 / TASK-66

- **DEAD** — The retired Superindex is outside this workflow.
- **PIVOTED** — Holdings serves the active DuckLake/Tantivy workflow. The Filestash SQLite index is separate.
- **RULINGS** — Use the existing catalog writer and active scope for the three approved versions. The TASK-69 coordinator controls writer dispatch and the managed restart. Lane A owns projection and exact readback.
- **UNCOMMITTED** — The VPS readiness check made no catalog, provider, Filestash, or deployment changes.
- **BLOCKED ON OWNER** — None for the completed second batch.

Lane A prepared one exact version per admitted production root. Its root-only normalized receipt is
`task66-batch2-sealed-20261129T065729467637Z-465`. The three source versions matched live exact
provider reads and were absent from the serving catalog. The previous three retained body hits
survived the managed ELT restart and opened byte-exactly after it. [First batch verification](../../modules/Probata/probata/docs/handoffs/HANDOFF-2026-11-29-holdings-shared-body-pilot.md)

Before dispatch, D independently read the running ELT source on ovh-files at startup
`2026-11-29T06:54:41.533013231Z`. The serving catalog attaches with `read_only=True`; the live
Holdings HTTP dispatcher has no import action. `HoldingsCatalog.import_observations` is present in
the installed library. The known registration path uses the dedicated existing devbox writer role
`holdings_ducklake` and metadata schema `holdings_task69_canary_20261128`. A callable write session
was not established in this check. The reserved writer window awaits explicit dispatch of that
sanctioned invocation or its already-open write session. The staged Go mutation producer is a separate
integration path.

For this batch, dispatch only the sealed inputs, then confirm three inserts and zero inserts on exact
replay. Lane A will read each exact current observation through the running owner HTTP route, compare
the sealed provider version and complete source bytes, and project through the existing Tantivy
`project_batch` during the exclusive slot. This projection path needs no additional PostgreSQL
attachment. After projection and readiness, the TASK-69 coordinator performs one managed ELT restart.
Lane A then repeats authenticated body-only search, exact full-byte opens, and fixture, ungranted and
anonymous denial checks.

Stele coordination receipt `63f41275-5bb3-4ef6-a54d-8364a8d1c6dd`.
[TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69)

## Completed second-batch release

The owner explicitly directed dispatch of the existing writer. The sanctioned VPS devbox
invoked the deployed `HoldingsCatalog.import_observations` against the existing operational
catalog. Registration run `task69-batch2-register-20261129T070958843794Z` appended exactly
three observations from the sealed inputs, one per authorized root. DuckLake advanced from
snapshot 5 to 6 and the total from 1,009 to 1,012. All 1,009 prior decoded rows matched their
pre-write fingerprint `3cd5f1d4924d89700ca287b39ab05ab122220480d9592c647d73245bce170975`.
An exact replay inserted zero and matched three, with snapshot 6 unchanged.

Lane A projection run `task66-next-body-publish-20261129T071031523093Z-775` used registered
owner-scoped metadata and exact verified provider media. It added three Tantivy documents
and bodies, raising the totals to 1,012 documents and eight bodies. All prior identity
and body hashes matched. Exact projection replay added zero. Committed generation
`61dcb32b700590fc9318e3bc5ad97934026b6e9b6624685fff84f70187811d97`.

TASK-69 sent one managed Coolify restart to the existing `duckdb-elt` application. Coolify
job `gl5tt8pxke4qcko70w8o5sze` finished on revision `d867461e1c6e3f084522a48b1988d6469073df`.
The VPS confirmed ELT startup at `2026-11-29T07:13:39.788000673Z` and health HTTP 200.

An independent check ran on that exact restarted managed ELT. The authenticated owner gateway
and named Workbench routes returned each exact observation in body-only search. The same
query in filename-only mode omitted it. Workbench opened the returned observation and
matched native file ID, immutable provider version, complete byte count and SHA-256.

| Root | Exact bytes opened | Fixture exact read | Ungranted search/read | Anonymous search/read |
| --- | ---: | ---: | ---: | ---: |
| B2 salem-data | 312 | 404 | 403/403 | 401/401 |
| Google Drive salemnet | 3,790 | 404 | 403/403 | 401/401 |
| Google Drive salemnma | 3,048 | 404 | 403/403 | 401/401 |

This completes the requested three-file batch, restart, and post-restart access acceptance.
TASK-69's broader integrated acceptance still requires successful native mutations to
reconcile into the catalog and index and propagate across both graphical applications.

## Next bounded production coverage window

TASK-69 reserved the next existing catalog and active Tantivy writer window for Lane A's
TASK-66 measurement. Lane A is using one previously measured folder per approved root and
will report up to three additional current UTF-8 versions per root, the measured format
counts, and a private receipt before dispatch. The previous batch remains the baseline
at snapshot 6, 1,012 indexed identities, and eight bodies.

Live VPS inspection found the existing Go starter and proffer worker running with their
Holdings operation and publication descriptors unset. The reservation is recorded in
TASK-69 comment `1dbbc655`. It holds the slot idle for the exact verified set. TASK-69
retains registration in the existing operational catalog, followed by Lane A's exclusive
projection and verifier. No import, projection, provider write, or managed restart occurred.

## Eight-file measured batch complete

Lane A measured one existing folder per root. The sampled direct-file and bounded-text
counts were 19/14 for B2 salem-data, 63/8 for Drive salemnet, and 498/5 for Drive
salemnma. There was one previously registered file per root, one stale candidate in
salemnma, and zero provider-read or text-decoding failures in the selected batch.
The source receipt is `task66-measured-next-20261129T075850379048Z-1406`.

The existing devbox writer registered exactly eight observations in run
`task69-measured3-register-20261129T080233520438Z`, moving DuckLake from snapshot 6 to 7.
The prior 1,012 rows matched their pre-write fingerprint, and exact replay inserted zero
and matched all eight. Lane A projected all eight bodies through the existing Tantivy
writer in `task66-next-body-publish-20261129T080306546014Z-1525`. Projection replay wrote
zero. The fresh index reopen confirmed 1,020 distinct identities, 16 searchable bodies
(14 production and two fixtures), and preservation of every prior identity and body hash.
The active generation is
`ebe1d386a0f6b155fea54bf198ac0d0ceaaa4152c256bfc1aeab18ab3d23fbdf`.

| Scope | New exact owner body hits and opens | Bytes matched by SHA-256 |
| --- | ---: | ---: |
| B2 salem-data | 3 | 2,298 |
| Google Drive salemnet | 3 | 28,349 |
| Google Drive salemnma | 2 | 19,638 |

The live owner body-only searches returned the exact new versions. Each
Workbench open matched its immutable provider ID, version, whole-byte length, and SHA-256.
For every file, fixture reads returned 404, authenticated ungranted search and read returned
403, and anonymous search and read returned 401. D independently sampled one exact hit
through both owner gateway and Workbench search and the same denials per root on the serving ELT. The ELT stayed online at the prior
`2026-11-29T07:13:39.788000673Z` start. Both writer slots are released.
Whole-provider corpus coverage and broader TASK-69 mutation reconciliation remain open.

## Fourteen-file bounded-text completion

Lane A processed every bounded-text candidate in the same three measured direct folders.
Sealed run `task66-live-smalltext-20261129T080817239569Z-1881` identified 14 newly
eligible exact versions, ten in B2 salem-data and four in Google Drive salemnet.
The two same-name salemnma candidates remained excluded from this transaction pending
live exact-native-ID handling.

The existing writer registered all 14 in `task66-batch4-register-20261129T082044919679Z-144504`,
advanced DuckLake from snapshot 7 to 8, preserved all 1,020 prior rows, and inserted zero
on exact replay. Existing Tantivy projection run `task66-next-body-publish-20261129T082102156687Z-2191`
added 14 bodies and wrote zero on replay. A fresh index reopen found 1,034 distinct
observations and 30 searchable bodies, of which 28 are production. The live generation
was `36875d93b88ccbb5305a9e5f8c7af0eb0fb1bd2d90e6c4994080537772fdca74`. Earlier identities
and body hashes remained equal.

All 14 authenticated owner body-only hits opened the exact provider version and matched
full SHA-256 over 173,360 bytes. Each fixture exact read returned 404, authenticated
ungranted search/read returned 403, and anonymous search/read returned 401. The existing
ELT stayed online. Both shared writer slots were released. Across the three sampled
folders, 25 of 27 bounded-text entries have verified current shared bodies. The two
same-name exceptions, other formats and provider-wide coverage remain open.

## Current native inventory coordination

The existing TASK-69 writer slot is free after the accepted nine-file batch at
DuckLake snapshot 11. Its VPS receipt is in the
[shared body handoff](../../modules/Probata/probata/docs/handoffs/HANDOFF-2026-11-29-holdings-shared-body-pilot.md#further-folders-and-image-ocr).

I checked the canonical handoffs, Stele, Engram, and the VPS receipt and process
names. The two current census receipts cover measured direct folders. The larger
TASK-24 index measured retained Unity v7 metadata. No current complete three-root
inventory or competing named process surfaced. Lane A owns the one read-only
resumable census of the three approved cloud roots and the five exact HTML
diagnostics. TASK-69 retains sole dispatch of any subsequent verified catalog
and Tantivy batch. Stele coordination comment `1cc23d00`.

## Existing runtime audit for sustained body indexing

Lane A asked whether the production census can feed a deployed extraction
dispatcher. I checked the live Temporal namespace used by the existing Proffer
worker. Its two schedules were paused. `CaseBibleInventoryRefreshV1` is the
retained inventory refresh and the other schedule is the general agent queue.
The three running executions had no Holdings, inventory, extraction or
projection workflow type. The running Proffer starter and worker lacked
Holdings operations, publication and extraction descriptors.

The canonical `native_extraction_workflow_v1` validator admits native AI
collection selections. The Holdings Go source at `4897ff1e0` composes the
publication of committed provider mutation events. The existing live workflow
for sealed body batches is the sanctioned TASK-69 catalog writer and
`HoldingsCatalog.project_batch`. A reusable scheduled provider-read-to-body
dispatcher did not surface in the live or source checks.

The terminal census receipt retains counts and bounded samples. B2 stores no
full candidate manifest and Drive's visited-file sets contain native ID strings.
A proposed continuation is to reuse the native enumerator and exact readers,
checkpoint private pages of exact version references and extraction outcomes,
and submit verified sealed results to the current catalog writer and projector.
A future schedule could use the existing Temporal runtime and pass only opaque
references. This is a design candidate. Lane A continues its read-only 21-file
timing pass. The audit created no schedule or deployment.

### Live checkpoint storage audit

On ovh-files, the managed Proffer worker's existing platform connection ran
a PostgreSQL read-only transaction as `platform_runtime`. The audit queried
relation names, columns, role privileges, and constraint metadata. It read no
table rows. The earlier Lane A probe used the separate DuckLake catalog
connection and found only DuckLake metadata in the active catalog schema.

The platform connection can read and insert the existing
`intake.holdings_transfer_write_attempt` and `intake.holdings_transfer_publication`.
The first binds a destination key to a workflow ID, digest and byte length.
The second stores the final transfer receipt by workflow ID. The other live
`intake` relations cover package process, review and purge receipts. The
canonical `0101_holdings_operations.sql` defines an intent and immutable event
contract for provider mutations. Its two operation relations were absent from
the live intake schema checked here.

The context hash manifest requires raw or normalized record generations, and
`working.extraction_run` describes an extractor pass without inventory
pages, per-version outcomes or publication progress. The production worker
role lacks SELECT and INSERT on the generic-looking `analysis` and `ops`
workflow run/stage tables. No compatible live Holdings sweep relation or
checkpoint routine surfaced.

The recommended design is dedicated sweep state in the existing operational
PostgreSQL, with the existing Temporal worker and one catalog writer/Tantivy
projector. The state must make each provider page and its next cursor durable
together and retain exact version references, extraction results and published
batch identities. A restart and replay must resume the same page or batch
without duplicate publication. The persistence change is pending owner
approval. The audit made no schema, runtime or writer change. The completed
three-root census, verified HTML repair and exact twelve-file search/open
acceptance are recorded in `448765bc7`.
