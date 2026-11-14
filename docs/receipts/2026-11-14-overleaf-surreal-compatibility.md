# Overleaf and existing SurrealDB 4 compatibility check

Date: November 14, 2026. Responsible agent: Codex /root, owner chat
`01a1d764-0e25-7de1-92e6-1b57078cbaf9`. This is platform development, not casework.

Matt supplied the [Overleaf organization](https://github.com/overleaf) and
[Toolkit](https://github.com/overleaf/toolkit) for a working-document pane on the
right of expanded Agent Chat. He directed reuse of SurrealDB 4 instead of MongoDB.
The prompt word-cloud UI was a separate completed increment; this receipt does
not establish that an Overleaf editor has been integrated or deployed.

## Finding

The direct Node.js compatibility route exists: `@surrealdb/mql` translates MongoDB
driver operations to SurrealDB. It is distinct from Surreal Sync's migration/CDC
connector, which needs a MongoDB source. MQL does not provide a Mongo wire-protocol
server. The bounded real-server test below passes create/read, ObjectId mapping,
revision-safe standard updates and actual session transactions. Several required
Overleaf operation shapes are refused explicitly, so a stock Toolkit deployment
with only a different database URL is insufficient.

Primary contracts: [pinned MQL README](https://github.com/surrealdb/mql.js/blob/839f549476c13ecfc68742eacaf65aea3ff50f04/README.md),
[MQL package](https://github.com/surrealdb/mql.js/blob/839f549476c13ecfc68742eacaf65aea3ff50f04/package.json),
[Surreal Sync MongoDB connector](https://github.com/surrealdb/surreal-sync/blob/main/docs/mongodb.md),
[Toolkit external Mongo setting](https://github.com/overleaf/toolkit/blob/b0cad2a20a8f1d0080ca5c50e4adfc802cddb659/doc/overleaf-rc.md#mongo_enabled).

## Source and runtime identity

- Toolkit source: `b0cad2a20a8f1d0080ca5c50e4adfc802cddb659`; its version seed is
  6.3.3, and its shared-functions code selects `sharelatex/sharelatex:6.3.3` for CE.
  [Version seed](https://github.com/overleaf/toolkit/blob/b0cad2a20a8f1d0080ca5c50e4adfc802cddb659/lib/config-seed/version).
- Docker Hub tag metadata identifies OCI index
  `sha256:fcdae66d4b642537d4f5ca8c814b9b2c7771395de5d5c51d14b52c4f542e5712`
  and linux/amd64 manifest
  `sha256:cc99312bdb2e3b5e9bf771c1fed919773e4f6ca30e2899c07750c26cd8a38b4a`.
  No exact Overleaf source revision was established from its published tag/layer
  metadata or official Git refs. No image was pulled or run.
  [Exact amd64 image metadata](https://hub.docker.com/layers/sharelatex/sharelatex/6.3.3/images/sha256-cc99312bdb2e3b5e9bf771c1fed919773e4f6ca30e2899c07750c26cd8a38b4a).
- The operation shapes inspected here come from **current-main sample**
  `e039ad26c5bf5422eb57b89fc7e57c75055e631d`. This is not a verified mapping to
  the CE 6.3.3 image. Full Overleaf compatibility remains unproven.
- Published MQL: exact `@surrealdb/mql@0.6.0`, source
  `839f549476c13ecfc68742eacaf65aea3ff50f04`. The registry's current artifact
  differs from the announcement's advertised mql.js 1.0; 1.0 availability was not
  established. [Published manifest](https://registry.npmjs.org/@surrealdb%2Fmql/latest),
  [SurrealDB 4 announcement](https://surrealdb.com/blog/surrealdb-4-the-database-and-memory-for-every-agent).
- Final checked native SDK: exact `surrealdb@2.2.2`, deduplicated for MQL and the
  native preflight. Its accepted server range includes 4.x, and its public APIs
  preserve the transaction methods MQL uses.
  [SDK release](https://github.com/surrealdb/surrealdb.js/releases/tag/v2.2.2),
  [version range](https://github.com/surrealdb/surrealdb.js/blob/v2.2.2/packages/sdk/src/utils/is-version-supported.ts).
- Existing server: actual RPC/version readback `surrealdb-4.0.1` / `4.0.1`,
  existing `surreal-analysis` service, namespace `propria`, database `platform`.
  Existing platform worker's explicit ANALYSIS binding and mounted database-scoped
  credentials were used. The legacy `fct` scope, Docstore and agent-memory scopes
  were not used.
- Execution: VPS `ovh-files` (`100.91.190.107`), existing devbox
  `devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913`, hostname `6a54ca90b877`,
  user `kasm-user`. Runtime directory:
  `/home/kasm-user/workbench-audit/overleaf-surreal-20261114/sdk2.2.2`.
  No project runtime command was executed on the Windows workstation.

## Exact-source checks and real-server results

The source manifest and probe copied into the devbox matched SHA-256 values:

| File | SHA-256 |
| --- | --- |
| package.json | `516c5fa089d99666bab30861f43146abd23e38d10eca0225924cd896ff2da21a` |
| mql-probe.mjs | `f9d826f1db970b0d7b8851c1565de22de3d8aefdf31a9ba3c170edc5792c000b` |
| probe-result.json | `9140526511750bc84d16c2a270e3e157b2d0bd7e293fd515ff6e31500d7787e7` |
| readback-result.json | `60991d1542477f4ed43d9dfe1f1df3fa62b20bc3323fbde32bffeec634baf98a` |

Install used only the isolated devbox directory, with lifecycle scripts disabled;
the resolved lockfile is retained. Dependency inventory and `node --check` passed.
The final real run began at 13:05:59.997 UTC and completed at 13:06:00.407 UTC,
run ID `74f91e7f184b44a1aa4e2358fe08f8d6`.

| Capability | Actual result |
| --- | --- |
| Native existing-scope authentication and metadata | Passed, database-scoped, actual major version 4 verified before MQL connected. |
| Create/read, document and nested ObjectIds | Passed independent insert/find readback. |
| Standard revision-CAS update | Passed literal dollar-prefixed text, field removal, saved revision 2 and stale revision 1 rejection. Competing writers were not tested. |
| Exact Overleaf docstore pipeline array | Refused with MongoInvalidArgumentError; original fixture was independently confirmed unchanged. |
| Two-record session transaction commit | Passed: own writes visible, outside reads empty before commit, both records present afterward. |
| Two-record session transaction rollback | Passed: own writes visible before abort, outside reads empty, both records absent afterward. |
| TTL declaration and exact OAuth expiry index | Explicit MongoCompatibilityError refusals. Actual expiry was not attempted. |
| Exact conditional unique history index | Explicit MongoCompatibilityError refusal; conditional uniqueness was not silently replaced with unconditional uniqueness. |
| Mongo getParameter startup command | Refused with MongoServerError code 59. No fabricated feature-compatibility reply was supplied. |
| Persisted compatibility receipt | Passed insert/readback, then passed a second fresh-connection readback. |

Relevant sampled Overleaf sources:
[docstore save pipeline](https://github.com/overleaf/overleaf/blob/e039ad26c5bf5422eb57b89fc7e57c75055e631d/services/docstore/app/js/MongoManager.js#L99),
[OAuth expiry migration](https://github.com/overleaf/overleaf/blob/e039ad26c5bf5422eb57b89fc7e57c75055e631d/tools/migrations/20260511104500_expire_oauthAccessTokens.mjs),
[history partial uniqueness](https://github.com/overleaf/overleaf/blob/e039ad26c5bf5422eb57b89fc7e57c75055e631d/tools/migrations/20250411200550_active_chunk_index_update.mjs),
[startup check](https://github.com/overleaf/overleaf/blob/e039ad26c5bf5422eb57b89fc7e57c75055e631d/services/web/modules/server-ce-scripts/scripts/check-mongodb.mjs).
Corresponding MQL implementations:
[update translator](https://github.com/surrealdb/mql.js/blob/839f549476c13ecfc68742eacaf65aea3ff50f04/src/translators/update/index.ts),
[index options](https://github.com/surrealdb/mql.js/blob/839f549476c13ecfc68742eacaf65aea3ff50f04/src/collection/index-definition.ts),
[command router](https://github.com/surrealdb/mql.js/blob/839f549476c13ecfc68742eacaf65aea3ff50f04/src/db/run-command.ts),
[sessions](https://github.com/surrealdb/mql.js/blob/839f549476c13ecfc68742eacaf65aea3ff50f04/src/session/client-session.ts).

Final result is **completed_with_compatibility_gaps**, probe exit 2. This is not a
whole-Overleaf success. Fresh-connection readback at 13:07:58.890 UTC passed saved
revision/literals/unset, unchanged refused-pipeline data, two committed transaction
rows, zero aborted rows and the persisted nine-capability summary. Its exit was 0.

An earlier run forced SDK 2.0.3, whose exclusive 4.0.0 upper bound refused MQL
transactions before a transactional insert. That was an agent-selected stale pin,
not a server deficiency. Current registry SDK 2.2.2 satisfies MQL's declared
`^2.0.3` dependency and corrected this gate without bypassing it or spoofing a
version. The earlier run and its two small committed fixtures are retained under
`/home/kasm-user/workbench-audit/overleaf-surreal-20261114`; fresh readback confirmed
its planned transaction table has zero rows.

## Retention and integration limits

The successful run uses only fresh names beginning
`overleaf_probe_20261114_74f91e7f184b44a1aa4e2358fe08f8d6_` and fixed suffixes.
Its retained row counts are docs 1, pipeline 1, commit 2, abort 0, ttl 1, partial 2,
receipts 1. The receipt ObjectId is `6af85cb8e57369da560c0bc7`. No records were
deleted or dropped; no new database, namespace, case, container or account was
created. The TTL fixture is future-dated to 2099; no scheduled deletion was added.
No original or derived source-file bytes were introduced.

Credentials travelled from the existing mounted files through host memory and a
direct pipe to the devbox, never through workspace files, shell arguments or logs.
The producer rejects terminal/file output before credential access. Probe errors
use allowlisted static metadata; raw messages and stacks are not logged. The
library internally attempts DEFINE NAMESPACE/DATABASE IF NOT EXISTS and suppresses
those errors; database-scoped authentication remained in place, its outcome is
not observable through the public API, and no elevation or replacement schema
statement was used. Connection, session close and operation budgets remain bounded.

Remaining integration work is a real Overleaf adapter and service slice: preserve
revision conflicts while translating its save pipeline; preserve expiry and
conditional history uniqueness; use real Surreal startup/capability checks;
adapt the sampled MongoDB 6 / legacy callback / Mongoose 8 boundaries; establish
exact runtime source identity; connect authentication, framing, Redis/history,
compilation, B2 file storage and the one Platform API. No change-stream dependency
was established in the bounded source search, so unsupported watch() is not
presented as a blocker. No editor, collaborative session, compiled preview or
right-side pane has been implemented or deployed in this increment.

Shared topic: Engram `conv_zEjtwPgVpZ4byL9BDld9h`. Source commit, governed Docstore
capture/readback, indexing and owner acceptance are separate states. This receipt
records observed compatibility and remaining work; it does not claim approval or
completion of the Overleaf integration.
