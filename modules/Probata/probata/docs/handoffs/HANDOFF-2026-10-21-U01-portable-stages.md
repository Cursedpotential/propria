# U01 separate portable AI stages and live storage binding discovery

Byline: Codex, 21 October 2026. Continues committed U01 scheduling at
68d42cc45589187bc28386af61b5a190452fbe71. Source/synthetic proof only;
no production workflow, model call, deployment or source movement.

## Implemented and tested

Pinned U09 3958189107988a9ac7500412187f201489e941ce supplies unchanged
ai_context.py, ai_context_segments.py, ai_context_native.py and portable_ai.py.
Read its full U09-MASTER-SEARCH-20261021.md and current governed parent handoff
document:n76j29ilvjllkr3dc14n. U09 remains sole owner of those implementations.
U01 adds three separately named Python Activities: scan/tag, split and chunk.
The actual worker registers each; no combined prepare, embedding or publication
is invoked by these wrappers. Source bodies, prompts and vectors remain in files.
Errors are sanitized before entering history, invalid contracts fail permanently,
and missing tagging or companion data remains explicit partial coverage.

An additive portable_ai_context_workflow_v1 is registered with the existing Go
extraction workflow registrar. Its version marker is portable-ai-independent-stages-v1.
StartPortableAIContext validates trusted internal references and explicit policy;
it exposes no new public file-URI endpoint. Existing ingestion and entity-extraction
workflows retain their historical paths and histories. The new workflow is optional
enrichment of already available context, not a storage/search gate.

Each selected master schedules scan/tag -> split -> chunk, one Activity per stage,
on evidence-pipeline. That existing queue name does not invoke evidence processing.
Each stage has a stable Activity ID, 10-minute attempt, 35-minute total, one-minute
heartbeat and at most three attempts. At most 20 selections execute sequentially.
Receipt identity, generation, stage, file reference, predecessor directory, counters
and actual excerpt coverage are checked before scheduling the next stage. A failure
skips only its dependent stages; another selection continues. Earlier valid receipts
remain queryable. Partial coverage cannot silently become complete downstream.
The receipt preserves full_body_scan:false, 600 user/400 assistant characters and
40 exchanges/window. No source hash, normalization, approval or custody is added.

VPS checks in /home/kasm-user/wb-u01-portable-20261021 on the existing ovh-files
devbox passed: six Python wrapper tests, all 47 top-level / 76 total Go flow tests,
and focused Ruff. Python uses actual pinned Chonkie 1.7.0; tagging is disabled in
the synthetic run. The pipeline exercised a corrupt synthetic companion while
retaining available text, exact byte-for-byte replay, separate stage boundaries,
typed Temporal payload conversion, invalid policy/contracts/refs, sanitized errors
and rejection of unexpected receipt bodies. Go consumed the actual Python receipts
and tested separate dispatch, lost-reply retry, independent selection failure,
unsupported version/no dispatch and mismatched identity/coverage/count/status.

u01-portable-stages-20261021/verification.json pins exact tested source bytes and
logs; actual-receipts.json records each retained bundle's length/hash outside the
Activity payload. These checks use SDK test workflows, not a live Temporal service.
The first runner copy encountered unreadable old synthetic scratch files; the old
runner and partial new scratch remain intact. Required source copied successfully
and was independently hash-checked. Initial three lint findings and the corrected
passing log are retained. No failed evidence was deleted.

## Explicit integration reconciliation

The U01 base lacks U09's four new dependency files. They are copied byte-for-byte
from the pin, not from a peer's changing working tree. dependency-pins.json records
U09 hashes and comparison with shared main a9ea6be43936bdea9c75df32c8dca03f7dcb8286.
ai_context_native.py matches shared main; ai_context.py differs because U09 recovered
the sentence pipeline and new portable stages. The other two are absent there.
Integration must retain U09's reconciled ai_context.py rather than blindly resolving
an add/add conflict to older main. This task changed neither main nor U09's worktree.
Current U03 contribution-v2 compatibility is the next focused adapter increment;
this stage receipt does not claim that newer cross-format source opening is complete.

## Verified live binding, read-only at 13:01 UTC

live-bindings.json and inspect-binding.py preserve the allowlisted readback. No
credential file or secret value was read. Docker's container Env is insufficient
for the consolidated worker: the launcher injects per-process environments.

- Existing resolver: objectstores.StoresFromEnv reads OBJECT_STORES_JSON;
  profferworker.derivationStores opens the configured S3Store lazily. The running
  Go proffer-v1 process maps b2 to /run/secrets/casebible-b2.json.
- Go and Python evidence-pipeline run in proffer-evidence-f6kiic6d1upammgioqqz2q3h,
  image local/proffer-evidence-consolidated:20261020. Both see the existing bind
  /data/probata/volumes/proffer/derive-scratch/ai-content ->
  /data/proffer/derive-scratch/ai-content. AI_CONTEXT_ROOT is its context child.
  This establishes shared filesystem topology for these processes, not a tested
  portable materialization or a guarantee for additional queue pollers.
- AI_MASTER_ROOT and AI_CONTEXT_MASTER_ROOT are absent. The starter's inspected
  mounts contain source-objects and human-context but no AI-content directory.
  No root was provisioned or configured by this task.
- DERIVED_ROOTS_JSON is empty. The configured library-validation bucket salem-data
  and DerivedKnowledge/family-court/library-validation prefix remain that family's
  destination. G19 explicitly says they are not authority for native AI artifacts.
- AI_CONTEXT_CATALOG_DATABASE_URL_FILE points to the existing mounted credential
  path. Source nativeContextCatalog opens OpenToolkitRecoveryCatalogFromFile;
  the existing adapter calls source_occurrence_api.register_ai_context_package
  and independently source_occurrence_api.read_ai_context_package. Its idempotency
  is operation plus canonical payload digest under ai-context-catalog/v1, not
  U03 master_id/generation. No database connection/schema probe ran here.

## Ownership and precise remaining transport blocker

Read current owner threads and full scoped documents before configuration search:
Create Case Vault package (01a1292f-a498-7f32-83cc-aff992aeaa72), Plan Propria
remediation (01a1293c-7a38-7ff2-bba6-393c0474b034), and code- Implement Probata
source placement (01a12983-e4c1-7cb3-934b-f3247e6225e6). The placement owner's latest
turn explicitly stops work and hands remaining rollout to the continuing Workbench
chat. Its G01-G07 handoff leaves native AI compatibility open. Case Vault v1.2.2 is
policy, explicitly not provisioned storage. Full G12 and G19 retain schema/activation
reconciliation; latest G23 approval corrects future recovery writes only.

The existing catalog v1 requires assembled prepared/work_products/package manifest
and original files, 13 exact root fields, fixed historical _Incoming reconstruction
and bounded member counts. It cannot accept a portable closure by adding fields or
substituting a new prefix. No implemented authorized G12 portable generation
registration/readback interface or portable derivative namespace was established.
The exact remaining decisions are that compatible relationship contract and AI
derivative destination, plus an explicit shared portable-master root/queue binding.
Parent owns that coordination. This is not authority to resume held catalog/corpus
work, invent a store/inventory, choose a test prefix or gate context availability.

Reuse the existing VersionStore PutRecoveredVersion/OpenVersion and the documented
U01-RETAINED-TRANSPORT-CONTRACT-20261021.md once those bindings are reconciled.
Source authorization, verified transfer, catalog readback and per-sink publication
remain separate. No production durability, clean-worker B2 reopening, authenticated
facade journey, deployment, indexing or owner acceptance is claimed.

Related Docstore G12 retrieval was partial/truncated; the current parent handoff was
read in full. Earlier history-provider coverage remains incomplete. This scoped
receipt supplements current authority, without claiming a globally clean preflight.

## Concrete parent integration change proposal (not applied)

| Binding | Established | Required change |
|---|---|---|
| Materialized master root | Existing shared derive-scratch volume; both portable root variables absent | Parent selects one confined directory on that existing volume and sets AI_MASTER_ROOT and AI_CONTEXT_MASTER_ROOT to the same selected container path. Validate producer, retained extractor and stage reader on that exact path. No path is allocated here. |
| Stage output root | Python AI_CONTENT_ROOT and Go/Python AI_CONTEXT_ROOT present | Preserve those bindings; keep distinct stage files and exact saved generation IDs. |
| Starter viewing | Starter has no AI-content mount | If the selected authenticated facade reads master/results there, add the same existing host directory at the same container path read-only and give its reader the identical root; otherwise keep viewing on an authorized worker-side reader. Parent chooses the facade topology before rollout. |
| Durable objects | Existing b2 resolver works by configured credential path; provider credentials not probed | Supply the separately approved AI derivative bucket/prefix and operation namespace to the existing VersionStore adapter. Library-validation and historical _Incoming must not be borrowed as defaults. |
| Relationship metadata | Existing ai-context-catalog/v1 registration and independent readback | Add a version-dispatched sibling contract under the existing catalog authority for master/generation, exact source contributions, manifest/member ArtifactRefs and operation digest. Preserve v1 payloads/readers. Exact SQL/API names and grants require the G12 owner contract; no function name is invented here. |

The catalog adapter gap is specifically between U03 publish's master_id/generation/
manifest_digest/complete member closure and ContextPackageCatalog's existing raw
v1 payload, operation=context-<manifest digest> and assembled-file validation.
Mapping only IDs or changing the v1 prefix would not bridge it. The proposed
relationship result needs an exact operation receipt plus independent reconstruction
of every required source/member/output relation before durable completion.

For U03 bulk streaming, VersionStore.OpenVersion already supplies an exact-version
io.ReadCloser, while PutRecoveredVersion requires an io.ReadSeeker, explicit size
and digest. No range/seek or append/manifest-CAS capability is promised by that
interface. A bounded disk materialization lease over OpenVersion can supply ZIP
random access without a new storage backend, but its byte/spool policy and restart
ownership remain to set. Segmented immutable member objects and a final manifest
can reuse PutRecoveredVersion; continuation must bind exact package version,
ordinal and read policy, keeping duplicate member names distinct. Concurrent
manifest publication/CAS and relationship commit/reconciliation require the
existing ownership/operation mechanism to be specified and tested; the interface
alone supplies neither. Current U03 16-MiB member/64-MiB aggregate limits stay intact.
This proposal creates no dummy streaming API and no claim of bulk readiness.
