# U01 retained-source scheduling continuation

Byline: Codex, 21 October 2026. Continues 0e4dce4817b4d49fde83b7c9b4b572aa85a08fc2.

Reserved before edits: engine/extraction/flow/conversation.go,
conversation_workflows.go, types.go, new retained_workflow.go and
retained_workflow_test.go; tests/test_retained_extraction.py; this handoff and
u01-scheduling-receipts-20261021/. Existing Python extraction internals remain
the already verified adapter. U03 compose/files/native and their consolidation
test are inspected unchanged dependencies from 5577b2eedc21e4c5a0e4c12c54870b706004017b.
All paths above are under modules/Probata/probata/ (engine under modules/engine/).
After the native-profile integration test exposed chat.node incompatibility,
server/analysis/retained_extraction.py is also reserved for that bounded adapter
fix. No U03 producer changes are made.

Current scope: distinct scheduling inside ExtractionRequestWorkflow, explicit
mode/source/selector validation, exact reference-only receipt validation, and
synthetic Temporal tests. No StageExternalPage/normalized AI storage, corpus
ingestion gates, providers, production workflow start, bucket selection or writes.
Transport/materialization requirements will be recorded against the actual
existing writers and protected Case Vault/source-placement ownership.

## Delivered and verified

The existing `extraction_request_workflow` now has a distinct versioned retained
source branch. `Starter.StartConversationExtraction` can submit its RequestInput
without new starter/registry machinery. The branch validates before scheduling,
then calls the actual `extract_retained_semantica_activity` on the existing Python
queue. It never resolves normalized generations, begins/stages external PG runs,
or invokes StageExternalPage. Existing legacy input branches remain unchanged.

RequestInput retains existing request_id, operating_mode, matter_id, court_case_id,
actor and requested_at fields. For this branch supply explicit extractors and:

```json
{
  "retained_sources": [{
    "selection_id": "stable-selection-1",
    "source": {
      "closure": "conversation-1",
      "master_id": "master:synthetic",
      "generation": 1,
      "manifest_sha256": "ee8acc19663e0673cd6dd90f01490ae7c92cb8a4c63efcd1f6adb5e9c19c7f81",
      "manifest_bytes": 2328
    },
    "unit_ids": ["unit:0", "unit:2"]
  }],
  "extractors": ["semantica"]
}
```

The example source is the committed synthetic fixture in
`u01-receipts-20261021/u01-fixture-final/`. It is not a production source or a full
start request: callers still supply the existing canonical identity and explicit
LIVE operating policy. Dev/unknown mode, alternate identity, mixed legacy sources,
automatic dispatch, missing/unknown extractors, duplicate selectors/units, unsafe
paths or invalid pins fail before Activity dispatch. Bounds are 20 selectors and
200 unique units each; these are operation limits, not context admission limits.

The Activity operation ID derives from request_id + stable selection_id + extractor,
not Temporal attempt or worker identity. Retrying reuses the same exact binding.
Changing the source/selector under a reused operation ID cannot silently replace
a committed result. Deliberate re-extraction uses a new request ID. Each selected
supported tool runs as one independent Activity, with three attempts, 10-minute
attempt timeout and 35-minute total schedule timeout. No heartbeat timeout is
required by this short non-heartbeating adapter.

Progress exposes Activity identity/type while running and retains compact
`retained_results` on completion, including failed/partial/unsupported receipts.
Before reporting completion the workflow verifies exact request/mode/source/tool,
local result URI and receipt equality, file digest/length, attribution, status and
coverage reconciliation. It does not load the full retained page into history.
Known extractors without a retained adapter are explicitly skipped/flagged; one
failure does not suppress an independent selection. All scheduled extraction
failures produce a failed Temporal outcome with bounded progress details. Partial
or unsupported coverage cannot become an unflagged completed result. Arbitrary
Activity exception messages are not copied into the progress summary.

The workflow's retained-source version marker rejects new payloads on its old
version. Existing legacy workflow tests still pass; this is not a replay of an
actual historic production Temporal history.

## U03 native-profile compatibility

Four donor files (compose.py, files.py, native.py and consolidation tests) are copied
unchanged from 5577b2eedc21e4c5a0e4c12c54870b706004017b; their Git blobs match.
This is a bounded dependency adoption. No second producer or competing schema
was introduced, and peer files/worktrees were not edited.

The integration test exposed a real mismatch: U03 emits chat.node units, while
the original bounded adapter accepted only chat.message. The adapter now accepts
single-text-block nodes from `propria.chatgpt-native:0.1` only when an
`ai-master-locator/v1` row matches master/generation/unit/branch and the exact
source-version/native-locator support. Unmapped nodes remain explicit unsupported
units. Bridge version becomes `retained-page-v2`; existing results remain readable
but re-executing this changed adapter under an old committed operation ID rejects
the changed binding. New deliberate operations get new IDs.

The actual U03 decode -> compose -> publish -> load_context -> mapped selection ->
registered extraction Activity test passed. Output support retains the actual
mapping, native branch and source locator. Mention offsets locate `/content/0/text`
in the retained projection, in Unicode code points; they are not relabeled as exact
original JSON phrase offsets. The native component and complete original fields
remain in U03's retained extension. Available context reading stays independent of
strict cold reopening. Missing or unsupported enrichment does not block storage/search.

## Verification receipts

All continuation execution ran on ovh-files in the existing devbox
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, directory
`/home/kasm-user/wb-u01-final-20261021`. No new test was launched until the earlier
U01 job had completed. Test artifacts and initial failure logs are retained.

- Go 1.27.1, repository's vendored dependencies and isolated GOCACHE:
  `GOMAXPROCS=2 GOFLAGS=-mod=vendor go test -count=1 -p 2 -json ./extraction/flow`.
  **42 top-level tests passed (63 including subtests), zero failures.** Seven
  new scheduling tests cover actual registered name/queue, no legacy staging,
  pre-dispatch rejection, unsupported adapters, lost-reply retry identity,
  selection failure isolation, receipt/coverage validation and old-version safety.
- Python 3.12.3, isolated uv environment: **15 tests passed in 1.225 seconds**.
  Exact command/dependencies are recorded in the verification JSON. The first
  14-test continuation run failed on chat.node compatibility; the failure log is
  preserved, and the corrected integration plus unmapped-node negative test pass.
- Ruff passed for the changed Python adapter/test. Go source is gofmt-formatted.
  Source/handoff whitespace checks pass.
- All **11 changed/dependency source and test files** matched the final SHA256
  manifest on the VPS. The Go suite was rerun against those final source bytes;
  the Python files are the bytes used for its final passing test. Unchanged Python
  baseline is the prior verified U01 checkout and its same isolated runner.

See [verification JSON](u01-scheduling-receipts-20261021/schedule-verification.json),
[Go output](u01-scheduling-receipts-20261021/schedule-go-final.jsonl),
[Python output](u01-scheduling-receipts-20261021/schedule-python-final.log),
[lint](u01-scheduling-receipts-20261021/schedule-lint-final.log), and
[source hashes](u01-scheduling-receipts-20261021/source-hashes-final.json).
The Go SDK tests use controlled test Activities returning the real prior Python
fixture's wire shape. The Python tests run the actual registered function and
Semantica. This is complementary contract/integration proof, not a live mixed
Go/Python Temporal cluster, object-store readback, UI journey or deployment.

## Production transport and remaining assembly requirements

The [transport contract](U01-RETAINED-TRANSPORT-CONTRACT-20261021.md) records inspected
G19 authority, B2Artifacts/VersionStore/S3Store and the AI-workproduct placement
sibling. It gives exact durable descriptor/member, materialization, result and
receipt field mappings, plus recovery rules. It names the missing existing-owner
bindings: authorized derivative destination/namespace, Case Bible/G12 relationship
registration and shared server root/worker-affinity. It neither selects the
library-validation prefix nor assumes `_derived/misc/` is the master destination.

Remaining requirements are explicit:

1. Parent/storage owner provides those existing bindings; U01 wires separate
   publish/materialize/readback and relationship receipts to the reused transport.
   File refs in the implemented branch currently require the configured local
   materialization/result roots. Cross-worker durable transport remains unbuilt.
2. The current HTTP `conversationRequest` accepts normalized conversations and
   performs legacy preflight. It cannot expose the new retained selectors as-is.
   Add the authenticated retained facade once its trusted materialization and
   source authorization binding is ready; never route it through old normalized
   preflight merely to make the existing endpoint accept AI. The Go Starter and
   workflow branch themselves are now implemented and tested.
3. U04 can consume retained progress/results and U03 native mappings, but its
   production loader/action wiring and UI journey remain distinct integration.
   U09 must retain actual source-version/native locators; existing index digests
   or turn ordinals still cannot synthesize exact master selectors.
4. U12/U14 must supply retained Go/Kimi and LangExtract adapters. Their absence is
   visible per tool; it does not prevent the existing Semantica path from working.
5. U15/U16 typed timeline/Neo4j mapping remains pending actual owned adapters.
   Selected Surreal processing remains separate. This continuation deliberately
   performs no projection or canonical-case write.
6. Latest owner correction supersedes the earlier blanket NeuralChunker wording:
   selected Chonkie, scan/tag -> split -> chunk, neural only when justified. U09
   owns recovery/adaptation from d7062f6665c48454175411aedd1b71f4eff2ce23 and its
   callers; U01 owns later Activity wrapper/registration patches. U18 reports
   bounded tagging excerpts (600 user/400 assistant characters, 40 exchanges per
   window) and combined prepare behavior. Neither full-body scanning nor separate
   stage Activities are claimed from that historical implementation. No stage
   wrapper was duplicated or altered in this extraction continuation.
7. Governed deployment is coordinated by the parent after integration/validation;
   no individual deployment, push/merge, real workflow, source placement, case
   mutation, paid provider, quarantine/delete or host lifecycle action occurred.

Verdict: this owned scheduling increment is implemented and fixture-tested; U01
is **not ready for full assembly/production** until the transport/facade and peer
contracts above are connected and accepted. Author and self-review judge: this
U01 session. Concrete attacks tested are malformed receipt pins/counts, replay
version downgrade, unsupported tools, Dev/alternate identity, and committed-effect
reply loss. The initial native-profile failure was corrected from actual U03 code.
The strongest rejection argument remains missing production transport/endpoint:
SDK and file-adapter tests cannot prove availability on another live worker.

Decision preflight re-read current shared COMMON-BRIEF/HANDOFF, BUILD-UNITS ownership,
engine contracts, complete U03 continuation and G19 design. Governed related-update
retrieval identified the recovery handoff document:6zgg9m8xu4r283gk2yo3, superseding
the prior module-first note. Parent subsequently supplied the newer current
document:n76j29ilvjllkr3dc14n and explicit stage-ownership corrections; those direct
corrections govern. No full historic session reread or new hosted-document indexing
is claimed by this local handoff.
