# U16 v2 persistence readback and writer release

Byline: Codex, U16 worker, 24 October 2026. Parent remains sole integration and
release owner. This closes the parent's bounded follow-up to accepted source
`bf80cbf71f16c3a9e98aea1934306fcf2289affb`; it does not establish module completion,
deployment, production mapping, indexing or user-facing acceptance.

## Actual v2 verification

Ran only `tests/probe_retained_graph_v2_live.py` in the existing ovh-files devbox,
in `/home/kasm-user/wb-u16-v2-readback-20261024`. Every database session names the
already authorized synthetic database `wb-graph-early-20261024`. No other graph
database was accessed; no DDL, production writes or broad test suite was run.
Previous v1 sources, receipts and records remain intact. Synthetic data is retained.

The probe derives a new synthetic result from the exact U12 fixture, leaving the
fixture file unchanged. A fresh UUID gives it a new result reference, version and
generation. It deliberately retains `status=partial`, `reason=result_support_budget`,
`attempts=2`, `ungrounded=1`, exact model attribution and family coverage. Its three
outcomes are processed 114/114 codepoints, partial 12/32 with `prefix_only`, and
failed 0/31 with `provider_failed`. This tests metadata preservation, not the
semantic validity of an actual model extraction; the retained candidates are
synthetic fixture candidates. Candidate counts do not imply extraction completeness.

Passed against the actual Neo4j service using the corrected v2 adapter and actual
vendored Semantica wrapper:

- New projection `f858bf45e6a4cb8a4b981b537f765b03e3ec399e5f509a2351ac450e82833877`:
  eight retained candidates and six literal relationship endpoints; exact retry
  returns the verified existing projection without duplicate records.
- A second generation, projection
  `322a5ab2e9dcbae843b76b189d6437fdb96c4703fdbb354574b30aea04971d1b`, exercised lost
  acknowledgment after a real commit. Exactly one managed write and one injected
  acknowledgment loss occurred. Independent verification reconciled it; retry
  returned the existing result without a second managed write.
- The writer closed its driver. A separate Python process loaded synthetic
  expectations from disk, opened a fresh driver, paged each projection in three
  pages, inspected all eight candidates and six endpoints, and verified exact
  batch/candidate/endpoint payloads. Each page's complete noncandidate metadata
  matched the serialized synthetic result, including all three outcomes and
  partial coverage. Writer PID 613389; cold-reader PID 613391.

Tested Git tree: `c1d154da60bc969ebf022d5713eda450655f09a9`.
The explicit Linux archive used `core.autocrlf=false` and `core.eol=lf`; all **618**
regular files matched their raw Git blobs locally and their SHA-256 manifest on
the VPS before and after the probe. Archive SHA-256:
`21644a2aff98043f4b1ae6e6c0dbd5f7586efe1b43ab0164286c0f9d21ed4e09`.
Probe exit code: **0**. No application source changed after the accepted checkpoint;
this follow-up adds the bounded probe and its evidence.

Receipts in `u16-v2-readback-20261024/`: `verification.json`, `manifest.json`,
`v2-live.log` and `synthetic-state.json`. The state records exact synthetic result
bytes and pins; the log records separate-process metadata and persistence readback.

## Explicit older-version behavior

The original v1 projection
`3f6fb182b7050dc5882a1fea930eec1ef00f6cc3385a02a6682d7ccbe614de5d` was read only in
the same synthetic database. Its exact serialized payload digest remained
`432543da96c9878e0146d4b2f423fc746bc9006dfd34468f3c2599af4b943c55` before and after.
Its candidate and endpoint payloads also passed exact verification against that
unchanged retained v1 plan.

The current v2 `page` and `inspect` methods both reject this original v1 selection
with `projection does not match the authorized immutable selection`. The host
must explicitly route an older selection to a supported legacy read contract or
report the unsupported adapter version. It must not relabel a v1 payload as v2,
invent metadata missing from v1, silently overwrite it or claim automatic migration.

## Exact remaining integration interfaces

The consumer is `server/analysis/retained_graph.py`:

```text
ResultPin(scope, collection_id, result_ref, result_version, result_sha256, generation)
LaneMapping(lane, database, extractor, extractor_version, mapping_revision)
prepare(pin, raw: bytes, mapping: LaneMapping | None)
RetainedGraph(wrap_driver(configured_driver), mapping)
project(plan), verify(plan)
page(pin, projection_id, after="", limit=25, family=None)
inspect(pin, projection_id, candidate_id)
```

1. **U01/parent authorized collection and immutable result opener.** Resolve actor,
   registered logical collection/revision and selected-unit membership through
   authoritative application state. Open the exact retained extraction bytes inside
   the worker with trusted reference/version/SHA-256/byte limit and generation/source
   support. The consumer enforces a 4 MiB result and 1,000 candidates, but those bounds
   and caller-supplied strings do not establish authorization. `ResultPin` has no
   separate collection-revision field; the composition must establish revision and
   membership explicitly rather than assume `collection_id` proves them. No durable
   authoritative collection resolver/owner implementation has been verified here.
   Source-package handles and `retained_extraction._read_result` remain primitives.
   Bodies stay inside the worker; Go/Temporal composition owns bounded receipts,
   Activity/API registration and dispatch. No new workflow identities are inferred.
2. **Verified deployment mapping.** Supply configured driver and explicit mapping of
   the existing logical lane (`evidence` or `sat-temporal`) to the actual database,
   extractor/version and mapping revision. This check used only `go-kimi-k3`,
   `retained-window/v2`, `synthetic-only-v1` and the synthetic database. The logical
   lane name does not promote this AI context to evidence. Production routing,
   credentials, required constraint provisioning and SAT composition remain the
   owning integration task; no default in `semantica_wiring.py` proves that mapping.
3. **Host read and downstream composition.** Mount authenticated bounded page/inspect
   reads, connect the U04/U09 exact source reader callback, U10 typed selection and
   U15 working-interpretation writer, and independently compose U17 closure
   materialization. These remain separate owners; this adapter does not write
   PostgreSQL/Surreal, resolve identities or select/adjudicate assertions.

## Writer release

**U16 explicitly releases writer ownership and parks on the dependencies above.**
The two review corrections and this bounded v2 persistence verification are complete;
no independently actionable task remains in the assigned U16 scope. There is no
claim that the graph module or Workbench is complete. Parent may integrate/reassign
work and move to U15. The worktree, source checkpoints and all old/new receipts remain
preserved; no cleanup or deployment was performed.

Docstore preflight: discovered `docstore_related_updates` through capabilities and
attempted a read-mode `retained-graph` lookup before this receipt. The service returned
HTTP 403. This local source handoff is not claimed to be registered, indexed or read
back through Docstore; no alternate database route or governance write was attempted.
