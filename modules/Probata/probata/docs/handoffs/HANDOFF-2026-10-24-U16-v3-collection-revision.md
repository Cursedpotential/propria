# U16 exact collection revision contract and bounded v3 verification

Byline: Codex, U16 worker, 24 October 2026. Parent remains sole integration/release
owner. Follow-up to accepted `44a74900934a3ec59894aeb1405e86ec5da85f02` and its v2
persistence receipt. U16's independent revision checks passed; the actual U01
registry/resolver wire integration remains **unverified pending its pinned source**.

## Changed contract

`server/analysis/retained_graph.py` now requires:

```text
ResultPin(scope, collection_id, result_ref, result_version, result_sha256,
          generation, collection_revision)
```

`collection_revision` is a required canonical positive decimal **string** in the
range `1` through `9223372036854775807`. Missing values, numeric JSON values,
booleans, zero, leading zeros, signs, fractional/exponent forms, whitespace,
non-ASCII digits and overflow fail instead of being coerced. The field is validated
when constructing a pin and at the prepared-plan write boundary.

The adapter version is **`retained-graph/v3`** because exact collection revision
changes the immutable selection contract. All fields of the pin, including revision,
feed projection identity and each candidate's identity. Page and inspect compare the
entire stored pin with the requested exact selection before returning candidates.
Verification receipts include collection revision for v3. Actor, canonical-case,
registered collection/revision and result membership authorization remain upstream;
validating a string does not supply them or create an ingestion/promotion gate.

The inspector now requires both an explicit `selection: RetainedGraphSelection`
and `page.pin` with the same full selection, including adapter version and mapping.
It refuses invalid or mismatched selections before rendering candidates or source
and paging controls. Its source callback receives `(row, support, selection)` and
paging callback `(cursor, selection)`. Attribution comes from the selected pin.
Required pin fields are `scope`, `collection_id`, `collection_revision`, `result_ref`,
`result_version`, `result_sha256`, `generation`, `adapter`, and `mapping`. The mapping
contains `lane`, `database`, `extractor`, `extractor_version`, `mapping_revision`, or
is null for an explicitly unmapped selection. The host still owns actual authorized
loading and source-reader composition. U10 list/reopen and other owners' files were
not changed; only the existing U16 synthetic harness consumes this component here.

## Focused verification

Tested tree: `fe8d2ed26442c4fc155914d71f019a8d98be8fa6`.
An explicit Linux archive used `core.autocrlf=false` / `core.eol=lf`. All **1,095**
archived files matched raw Git blobs locally and their SHA-256 manifest on the VPS
before and after checks. Archive digest:
`ee84d25c2c14f0c2f0d5c6f89155c442f42c4d68a97c5091b2cf6e49ace90ad6`.
Existing ovh-files devbox root: `/home/kasm-user/wb-u16-v3-revision-20261024`.

All five focused commands exited **0**:

- **20 Python tests:** preserved exact candidates/source/coverage behavior; missing,
  wrong and invalid revisions; canonical int64 boundaries; distinct IDs above the
  JavaScript safe-integer range; cross-revision page/inspect refusal before candidate
  reads; legacy write/read refusal; existing conflict/retry checks.
- TypeScript type check and ESLint scoped to the inspector.
- Actual inspector browser check at **390px and 1440px**. Existing keyboard, source,
  paging and six unsupported-value cases passed. Exact revision string
  `9007199254740993` reached source and paging callbacks. Wrong, missing, numeric,
  leading-zero, overflowing, older-version and wrong-result selections exposed no
  candidate rows, source buttons or callback output.
- One bounded actual **v3 database probe**, described below. No whole suite, build,
  Storybook, deployment or production mapping check was run.

Receipts: `u16-v3-revision-20261024/verification.json`, `manifest.json`,
`v3-{unit,typecheck,lint,browser,graph}.log`, `browser-verification.json`, and
`synthetic-state.json`. The state records exact raw synthetic bytes and both pins.

## Actual database and cold-process proof

Only the existing authorized synthetic database `wb-graph-early-20261024` was
accessed. No DDL or other graph database access occurred. The same synthetic
collection/result/version/digest/generation was projected twice, differing **only**
in collection revision:

| Collection revision string | Projection ID |
| --- | --- |
| `9007199254740992` | `aa29a876812b05216f391de0f5ea8307c758b1678d30ddde9c418de85fd0ff90` |
| `9007199254740993` | `94318be75bf1b1beafe8777b6d2f54f6373c0ac8618884f3606a71c7f98877a8` |

Each saved eight candidates and six literal endpoints with disjoint candidate IDs.
The writer closed its driver. Separate process PID **628627** (writer **628626**)
loaded expectations from disk, opened a fresh driver, read three pages per revision,
inspected every candidate and endpoint, and verified exact payloads. Cross-revision
page, inspect and candidate-ID requests failed in both directions.

The second revision exercised acknowledgment loss after a real commit. One managed
write and one injected acknowledgment loss were counted; verification reconciled
the completed commit, and retry performed no second managed write. The first
revision's exact retry also returned the existing verified result.

All per-unit outcomes, partial coverage, qualifiers and source support were
preserved exactly. This deliberately synthetic partial fixture tests preservation;
its existing candidates paired with modified failed/partial outcomes do **not**
claim to be a valid real extraction or a compatible U01 profile-validation fixture.
No actual registry authority was involved in these isolation tests.

## Legacy preservation and refusal

Both old versions retained their exact payloads, candidates and endpoints:

| Version | Projection ID | Unchanged payload SHA-256 |
| --- | --- | --- |
| v1 | `3f6fb182b7050dc5882a1fea930eec1ef00f6cc3385a02a6682d7ccbe614de5d` | `432543da96c9878e0146d4b2f423fc746bc9006dfd34468f3c2599af4b943c55` |
| v2 | `f858bf45e6a4cb8a4b981b537f765b03e3ec399e5f509a2351ac450e82833877` | `0990549c3dcec56b17502eea0710f17972edee29eca524991217d35c23e2000d` |

Old pins lack a collection revision and cannot construct a v3 ResultPin. Injecting
a revision into a request still does not make either old stored pin match: v3 page
and inspect explicitly refuse them. Prepared-plan writes also refuse missing
revision or unsupported adapter version before I/O. The lower-level exact `verify`
method can still audit an explicitly supplied legacy plan, as this preservation
probe did; it is not an authorized host selection opener. Existing v1/v2 probe
scripts and receipts stay preserved and are reproducible at their original source
checkpoints, not as probes for the new contract. No relabeling, migration, inferred
historical revision or cleanup occurred.

## Upstream confirmation and remaining seams

Parent's current approved wire rule is implemented, but U01's collection registry
and resolver revision contract was not yet committed at the final source inspection.
Its latest inspected committed checkpoint was
`9ad4eb6f5b14f8b9a4655411561ddd7e2f5e287c`, which adds result I/O and profile code,
not the new collection registry. No dirty peer bytes were copied or treated as a
pinned contract. Confirm the actual collection/result binding fields and revision
serialization against U01's eventual committed contract before claiming integration.

At that pinned checkpoint, `server/analysis/retained_graph_profile.py` separately
returns canonical `payload` / `payload_sha256` and original `raw_sha256` /
`raw_bytes`. U16 verifies the digest of the bytes actually passed to `prepare`.
The host must preserve authoritative original-result linkage and bind the correct
payload digest; it must not silently use a raw digest with different canonical bytes.
This seam is documented, not implemented or verified here.

Remaining owned integration work: U01 actor/canonical case + registered exact
collection revision and Unit/source/result membership resolver; worker-side immutable
result opening and profile composition; verified deployment LaneMapping; authenticated
page/inspect mounting; U04/U09 exact source-reader binding; U10 selection; U15 working
interpretation and U17 closure. No new source, case or result identities were minted
outside synthetic tests, and source ingestion remains independent of graph review.

U16's independent implementation and verification are complete. Writer ownership is
released pending the pinned upstream contract confirmation or a concrete mismatch
reported by parent. This is a dependency park, **not module completion, connected
registry acceptance or deployment**. Preserve this worktree and all receipts.

Docstore related-update preflight for `collection_revision` returned HTTP 403 through
the supported read-mode operation. This local handoff is not claimed to be registered,
indexed or read back through Docstore; no direct database bypass was used.
