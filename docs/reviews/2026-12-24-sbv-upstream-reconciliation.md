# SBV upstream reconciliation (2026-12-24)

## Verified source baseline

- Original: [lowcarbdev/sbv](https://github.com/lowcarbdev/sbv), MIT.
- Recorded donor baseline: [v0.1.11](https://github.com/lowcarbdev/sbv/tree/v0.1.11),
  commit `ddf6a37a7d77717793f6150cebf9341964968f5e`, per
  [vendored UPSTREAM.md](../../modules/Probata/probata/modules/forks/sbv/UPSTREAM.md).
- Latest published tag at the check: [v0.1.13](https://github.com/lowcarbdev/sbv/tree/v0.1.13),
  `ca67d657dea586156e781cecfb5a71b59bca9efb`.
- Fresh isolated upstream main source:
  [5f899f461759e340c5aa59b358271aee99738372](https://github.com/lowcarbdev/sbv/tree/5f899f461759e340c5aa59b358271aee99738372).
  Official GitHub revision lookup and complete source archive fetched on the
  remote builder; a separate fresh shallow Git clone confirmed the same HEAD
  and clean worktree, retained in isolated scratch, never installed.
  Official [compare](https://github.com/lowcarbdev/sbv/compare/v0.1.11...5f899f461759e340c5aa59b358271aee99738372)
  reported main 53 commits ahead and zero behind the recorded tag.

The original, latest release and vendored pre-change
`internal/utils.go` phone normalizer have the same SHA256
`c83906717fe7e98ad8844cc18e59f40fa502d78f132d2a6d157f6db9745b0619`
after CRLF normalization. Upstream parser calls this helper for SMS, MMS
addresses and calls; upstream current internal/frontend source contains no
explicit *67 caller-ID normalization. It strips nondigits, so a dial prefix
becomes digits 67. The fork did not introduce this specific upstream behavior.

## What differs and where the error starts

The worker's Go module resolves SBV to the vendored module. Worker
`smsraw.Service.acquireCache` calls SBV `rawcopy.Cache`, which invokes
`BuildSMSCache`. The parser reduces the source address, and the fork's
`surrealSink.threadOf` groups it with `smsaddress.ConversationKey`.
`cache_row.thread_key` therefore already contains the split key before
`PublishSMSThreads` copies it to SurrealDB. Raw source bytes and attributes
remain separate; hashes are not computed from the derived phone address.

The fresh upstream comparison shows fork-only `internal/sms_cache.go`,
`internal/surreal_sink.go`, `pkg/rawcopy`, `pkg/parseonly`, custody/source
and platform bridge paths. Representative source diffs (upstream main to
vendored pre-change; whitespace-at-EOL ignored) are:

| File | Fork additions | Fork deletions |
|---|---:|---:|
| internal/parser.go | 335 | 255 |
| internal/database.go | 113 | 147 |
| frontend/src/components/MessageThread.jsx | 418 | 89 |
| frontend/src/components/LazyMedia.jsx | 42 | 15 |
| frontend/src/components/ConversationList.jsx | 30 | 40 |

The fork parser adds custom XML unmarshalling and retains original attributes,
raw hashes/source positions and attachment references; it uses a separate
SQLite staging/copy path with pinned source ranges and artifact placement.
Upstream main has its own native SQLite import/attachment-rendering path.
A wholesale replacement would risk dropping provenance, raw records, source
pinning, the approved print/selection integration and original attachment paths.

## Upstream improvements worth adopting separately

The official compare includes inline PDF preview/rendering, improved
upload progress/timeouts and staging on the data volume, SQLite WAL,
per-database import locks/concurrent reads, batched transactions and indexed
conversation queries; OIDC, hardened cookies/registration/rate limits and
profiler binding; and dependency/security updates. These are useful candidates,
not proof that every change applies cleanly to the fork's worker.

Recommended merge sequence: inventory which native SBV consumers still use the
upstream SQLite database; cherry-pick compatible importer/SQLite lock and
transaction improvements with source-count and hash regression checks; reconcile
PDF/attachment preview with existing exact original source links and the native
viewer; review relevant auth/security/dependency changes against Propria's
existing auth/configuration; run pinned synthetic SMS/MMS/calls/attachments
fixtures and browser parity before a merge. Keep the fork's original chain-of-
custody, rawcopy/cache/export and existing platform readers. No whole-donor sync
or production-version upgrade is claimed by this review.

## Narrow current behavior correction

Explicit *67 before a valid 10-digit NANP phone number, with optional 1/+1
country code and normal punctuation, is a dialing modifier in the derived
party key. Strip it before the upstream digit-only reduction loses the star.
A generic bare 67 digit prefix is NOT enough provenance to reclassify a number;
international, short, malformed and group strings are not silently rewritten.
Existing raw bytes, attributes, H2 and record identity stay intact.

The SBV parser, B0 helper, worker derived-thread naming and Python preview
mirror now apply the same explicit-prefix rule. The canonical Surreal function definition follows the
same rule for raw explicit-star inputs. Its proposed expression was tested
read-only; no live DDL or existing-case data update was performed. New source
caches use the corrected parser. The derived SBV cache build
version advances from 3 to 4 under its existing versioning contract: a prior
cache is marked stale on the next authorized processing request for its
exact source version, and then rebuilt from that source. No live cache or
original/raw record is immediately changed, and replayed old thread keys
may need explicit re-review. Existing verified historical aliases are a
separate viewer/identity concern.

Remote verification used the existing devbox Go 1.26.6 runtime: the shared
normalizer, SBV internal parser/raw H2 tests and actual SQLite cache fixture,
worker derived thread naming and Python preview parity all passed. The cache
fixture grouped three synthetic dial variants into one canonical key while
preserving each verbatim raw address and exact source-element H2; a prior
synthetic build marker was correctly rejected as stale.
