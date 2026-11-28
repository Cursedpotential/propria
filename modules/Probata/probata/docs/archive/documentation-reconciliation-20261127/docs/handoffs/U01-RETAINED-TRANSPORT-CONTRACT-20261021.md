# Retained AI transport and materialization boundary

Byline: Codex, 21 October 2026. Concrete integration contract/request; not a
configured production writer or a storage rollout. Source inspection at U01 base
0e4dce4817b4d49fde83b7c9b4b572aa85a08fc2. U03 publication contract inspected at
5577b2eedc21e4c5a0e4c12c54870b706004017b. Current root context-first rules govern.

## Inspected existing implementation and authority

The full owner-accepted G19 design is
`docs/planning/probata-remediation-01a1293c-20261011/G19-PORTABLE-ARTIFACTS-AND-REBUILD.md`
in the shared root. It explicitly directs reuse of B2Artifacts.Put/Read and
exact-version byte verification, while saying its library-validation destination
is not a global native-artifact destination. Its named G19-VERIFICATION.json was
not present at that referenced location; this receipt relies on inspected source
and current scoped authority, not on an assumed prior live storage proof.

Existing source seams, all under modules/Probata/probata/modules/engine/:

- `extraction/libraryvalidation/artifacts.go`: VersionStore requires
  PutRecoveredVersion(ctx, bucket, key, io.ReadSeeker, bytes, mediaType,
  sha256Hex, progress) -> providerVersion; OpenVersion(ctx,bucket,key,version)
  -> stream. B2Artifacts validates configured bucket/prefix, names derivative
  bytes by hash, then reads the exact returned version independently. ArtifactRef
  has uri, version_id, sha256 (`sha256:` prefixed), and bytes.
- `derive/smsthreads/store_versioned.go`: the actual S3Store implementation
  reconciles a lost PUT response by HEAD plus exact-version full-byte verification;
  mismatched content is refused. Its documentation explicitly allows concurrent
  races to create more than one version and requires an operation namespace.
  OpenVersion checks the provider's returned VersionId as well as requesting it.
- `activities/ai_workproduct_placement.go`: reuses the existing Stores("b2")
  resolver and DeriveScratchDir in independent inspection/copy/readback Activities.
  Its reviewed Markdown format and fixed `_derived/misc/` prefix are specific
  work-product placement, not authority to put portable masters there.
- `server/analysis/portable_master/files.py` in U03: publish emits package_path,
  master_id, generation, manifest_digest, created/reused counters and
  production_storage=false. It publishes record/asset members before manifest.
  This is the concrete producer boundary, not a B2 receipt.

The October 11 ownership ledger protects Case Vault/catalog/recovery and G01-G07
source placement. Current G19 authority chooses the existing transport pattern;
it does not provide this writer's configured AI bucket/prefix, catalog relationship
adapter, trusted namespace allocator or cross-worker mount binding. No inspected
production config is treated as authorization to use a test/legacy prefix.

## Required owner binding (no guessed defaults)

The parent should route the following bounded request to the existing storage/
Case Vault owner, without resuming a held corpus lane:

1. Provide the existing worker object-store resolver and separately authorized
   AI master/result derivative bucket/prefix configuration, including allowed
   operation namespace construction and required provider retention/versioning.
   Return references to mounted config, not credentials in history or chat.
2. Identify the existing Case Bible/G12 relationship registration interface for
   this generation, source members and retained results. State its idempotency
   key, exact relationship receipt and readback route. No new inventory table.
3. Supply the approved server materialization root shared by the Go materializer
   and Python evidence-pipeline worker, or worker-affinity routing that guarantees
   the selected worker owns the returned closure. A filesystem path from an
   arbitrary machine is not an adequate cross-worker transport contract.

These are missing integration bindings, not permission to block context admission,
storage or independent search. U01 can wire the transport once those exact existing
bindings are provided; no bucket or destination was selected in this increment.

## Wire boundaries and completion rules

Reuse ArtifactRef's exact shape for durable objects. Convert its `sha256:` prefix
explicitly when supplying U03's `{algorithm:"sha256",value:hex,byte_length:n}`;
never reinterpret a provider ETag or U09 index digest as a content hash.

The producer hands the retention Activity a reference to a worker-local publication
descriptor (not inline source bytes): stable operation ID, explicit operating
policy, master_id/generation, the exact U03 manifest identity, and a trusted
relative package locator. Transport computes derivative integrity as needed;
there is no original-source hash admission requirement.

The durable closure descriptor itself lives in retained storage and contains:

```text
master_id, generation, producer/schema/profile versions
manifest: ArtifactRef
members: [{relative_path, artifact: ArtifactRef, media_type}]
source/member relationships and exact relationship receipt references
operation identity and completion/readback state
```

Its manifest bytes are the U03 bytes unchanged. Member paths are exactly those
in that manifest. Preserve unresolved attachments as unresolved; do not fabricate
objects or drop their source occurrences. Retain the complete native package
membership independently of the bounded extraction selector. Publish the closure
descriptor last, after exact required object/version readback and relationship
registration; only then claim durable completion. A partial write keeps its
receipt and per-member state for recovery, without replacing the prior generation.

The materialization Activity receives the exact durable descriptor ArtifactRef,
operation identity and server-side root binding. It reads exact versions using
OpenVersion, confines relative paths, rejects links/traversal, observes U03's
16-MiB member / 64-MiB closure / 1024-file bounds, and atomically retains local
members before publishing the local manifest. It must never rewrite historical
payloads or substitute latest objects. Returned reference fields map directly:

```text
RetainedSourceRef.closure          = trusted path relative to AI_MASTER_ROOT
RetainedSourceRef.master_id        = U03 master_id
RetainedSourceRef.generation       = U03 generation
RetainedSourceRef.manifest_sha256  = exact manifest hex digest
RetainedSourceRef.manifest_bytes   = exact manifest byte length
```

The ordinary U04 reader uses U03 load_context to expose available context plus
readIssues. Exact extraction/recovery may separately use strict reopen. Neither
strict closure verification nor missing optional enrichment suppresses independent
source reading/search. U03's `ai-master-locator/v1` source-version/native-locator
rows supply exact unit/branch selectors; indexed ordinals alone cannot do so.

The execution Activity remains one tool invocation. A subsequent **separate**
retention Activity can publish its result bundle and return the exact durable
ArtifactRef. Existing file receipt bytes remain intact; an outer versioned
transport descriptor associates them with the durable object. Do not rewrite the
old bundle to replace embedded references or relabel a local result as B2-retained.
The current scheduling branch accepts its registered Activity's file receipts;
support for a durable transport receipt requires this explicit next adapter.

Each operation has its own stable receipt: materialize, extract, retain/register,
and requested per-sink projection. Exact retries reuse confirmed committed bytes;
new extractor/configuration or content creates a new generation/operation. No
distributed exactly-once, cross-worker cache availability or power-loss durability
is established merely by synthetic file publication.

Chonkie scan/tag, split, and chunk are separate enrichment operations under the
latest owner correction. Neural processing is task-specific. This contract neither
implements nor combines them; U09 reconciles the existing segment_conversations /
segment_chunks implementation at d7062f6665c48454175411aedd1b71f4eff2ce23.

## Required integration proof

With the storage owner binding in place, use synthetic objects in its explicitly
authorized namespace: publish exact members, simulate lost response, read back
versions, materialize on a different worker with no source export/DB, reopen the
same generation and receipt without rerunning extraction, and report missing or
tampered versions. Verify catalog relationships independently. No such remote
storage test or live Temporal execution was performed by this increment.
