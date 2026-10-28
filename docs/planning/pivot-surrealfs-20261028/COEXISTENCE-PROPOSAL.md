# Real-component coexistence proposal — 2026-10-28

Status: prepared source, not a launch approval or deployment receipt. H04 owns this
isolated implementation; the existing Workbench release coordinator assigns the
collision-free runtime slot. Shared production starter/worker registration stays
parent-owned. The production image release also has the unresolved upstream
SurrealFS permission-notice finding recorded in backend/third_party/surrealfs.

Application correction source: `e279e4f6e` after `b27111c32` and preserved receipt
`23f0c3aef`. The harness is a separate additive commit following that correction.
Its Go command compiles; neither its seed command nor its runtime has executed.

## Exact source composition

- `modules/Probata/probata/modules/engine/tools/pivot-workspace-proof`: real
  sourceplacementconfig, PG repository, placementio B2 provider, authenticated
  runtimeapi handler, placement Go workflow/Activities and new workspace Go workflow.
  Seed creates two small synthetic originals using the actual sourceidentity signer.
- `modules/Consignatio/Intake/backend/tests/manual/workspace_coexistence.py`:
  actual workspace router and actual Python Activity on dedicated queues. This
  explicit test composition is not a deployed full Superindex image.
- `workspace_journey.py` beside it: real Workbench BFF calls for registration,
  placement, completion receipt, workspace prepare/retry/reopen, both original
  downloads and exact range bytes. It reserves a unique success/failure receipt
  before authentication or mutation. No HTTP responses or product components are replaced.
- Workbench actual `api/main.py`, reviewed API source and actual compiled full web
  application, using existing runtime image
  `sha256:fe6c3254ccd1b7fec58993ed1fc0fbd015f3a1bd962675dc3bbf833d8ab70d09`.
  Candidate API/static mounts are read-only. This combination proves those source
  components, not a new release image. The image currently exists only on ovh-app;
  transport to ovh-files must retain digest equality and is not yet performed.

## Retained fixture authority

All runtime components would run on ovh-files. Existing PostgreSQL 18 at
100.91.190.107:5432 uses only database `probata_placement_test_20261011_01a12983`,
login `placement_fixture_writer_20261028` and NOLOGIN API role
`source_placement_writer`. The writer has no direct table privileges. This is
the existing retained test DB, not CaseBible. No DDL is in the harness.

Private credential directory:
`/data/probata/secrets/workspace-placement-test-20261028/`.
Existing `writer-dsn`, `surreal-password` and `workspace-service-token` were
provisioned by the infrastructure owner. New fixture-only `fixture-placement-token`
and binary 32-byte `fixture-acquisition-key` would be exclusive-created there;
no production token/signing key is reused. No values enter logs or Temporal.

Surreal uses only `intake/workspaces_fixture_20261028`, DB editor `workspace_fixture`,
on the existing 3.3.4 server. All publishers use one endpoint spelling and shared
lock directory `/var/tmp/propria-pivot-20261028/coexistence-locks`.

B2 bucket `salem-data`, sole write prefix
`validation/propria-pivot-20261028/SourceCorpus/`. Existing B2 credentials at
`/data/probata/secrets/casebible-b2.json` are read-only configuration inputs, not
claimed prefix-restricted credentials. Real provider conditional writes and PG
reservations enforce the configured destination. Each synthetic member is below
1 MiB. Originals, every B2 version, DB rows, receipts and logs are retained.

Local fixture root `/var/tmp/propria-pivot-20261028/coexistence`, distinct uploads,
scratch, BFF state and receipt directories. No fixture from another lane is used.
Read-only BFF secret copies must be limited to its fixture service token and object
reader credentials, readable by the production image's UID10001. Existing secret
file ownership/modes remain unchanged. No production database credentials mount.

## Authentication and source entitlement

Existing machine credential input, never printed:
`/data/probata/secrets/devbox/authentik-machine.env`. Its established client
credentials grant uses `openid profile`. Keep existing exact issuer allowlist,
audience `propria-workbench-api`, group `propria-machines` and signature/expiry checks.
Reachable HTTPS JWKS endpoint:
`https://authentik.tilapia-skilift.ts.net/application/o/workbench-api/jwks/`.
Infrastructure independently compared its keys with the live BFF internal JWKS.
The configured machine door is fixture loopback only; no fabricated identity headers,
tailnet bypass, fabricated subject or alternate matter identity is introduced.

SOURCE_ROOTS_JSON contains only the synthetic B2 prefix. The BFF applies the existing
canonical configured-root/key/version predicate to the exact current unit/receipt
before either read or dispatch. Its verified middleware subject alone becomes the
private workspace actor. Dedicated BFF-to-Superindex credentials authorize that
internal relay to assert the verified subject; they are not browser credentials.
Temporal workers trust the private workflow invocation boundary. The service token
and Temporal access are therefore privileged internal boundaries, not per-user ACLs.

Required shell/context reads for the full Sources screen are being mapped with
the UI owner; no placeholder case will be invented. If actual shell readiness
requires additional configuration, it must enter the concrete runner review first.

## Queues, ports and resource ownership

Temporal existing namespace `default` at100.91.190.107:7233; Go queue
`pivot-surrealfs-proof-20261028-689b-go`, Python queue
`pivot-surrealfs-proof-20261028-689b-python`. Workspace Activity queue comes only
from server configuration, never browser input. No pollers on shared proffer-v1
or superindex queues. Workflow execution deadlines are four minutes.

Candidate listeners on ovh-files only: Go100.91.190.107:18791,
Python127.0.0.1:18765, actual BFF/static127.0.0.1:18800. Read-only socket inventory
found all three absent on28October; repeat immediately before a run. Refuse occupied
ports, reused container/systemd names, existing outcome files, unexpected source
hashes, changed fixture DB principal or any conflicting parent-assigned job.

The Go listener and both placement clients use the exact assigned tailnet address,
because the unchanged `servicepeer.FromEnvironment` policy admits tailnet direct
peers and rejects loopback. No peer-policy override, fake peer or widened CIDR is
used. Bind collision/readiness checks use that same address; the earlier loopback
Go proposal at1217544da is superseded and was never run.

One finite owned transient cgroup should cap the full run at3GiB, CPU200%,
TasksMax256 and20minutes. Go/ Python self-expire at15minutes; driver deadline10minutes.
Suggested sublimits: Go768MiB, Python512MiB, BFF768MiB, browser512MiB. No dependency
install during the run. Compile/build are separate and serialized with H06's devbox
slot; no compiler/browser overlaps the parent job.

The final launcher must retain exact PID/start-time or container ID/systemd invocation
IDs and file/secret mount metadata before use, redirect logs to new retained files,
handle failure in finally, request termination only of its owned children, wait and
verify absence. Never kill by process name, stop shared services, delete profiles or
remove containers. Go/Python gracefully close owned listeners/pollers; Temporal runs
remain durable until their own bounded timeout/completion. Preserve unfinished states
for the same-operation recovery test. No host restart/power action.

The launcher now captures container ownership only from this invocation's successful
Docker create response, exact creation timestamp and unique owner label. Its retained
cidfile is output only. Rejected preflight cannot adopt or stop an older container.
Each child cleanup is independent; repeated TERM/INT is deferred during bounded
finally cleanup. Four Linux unit checks passed against command/signal doubles,
covering retained-CID refusal, changed creation identity, sibling cleanup after one
signal failure, and repeated signal deferral. These checks started no container,
listener, worker or workflow and are not a live stop receipt.

The launcher and browser driver are still pending source review. No launch is implied
by this document or by successful compilation of the two command entrypoints.

## Acceptance and rollback evidence

First checkpoint: registration and final receipt through actual BFF/Go/PG/Temporal/B2;
workspace POST/GET/repeated POST equality through real SurrealFS; both unchanged
original hashes and range responses; DEV write refusal. Record exact source/tree
hashes, image ID, configuration-name manifest, workflow/run IDs, receipt IDs, B2
versions and output hashes. Failed checks remain explicit outcomes.

Second checkpoint requires the actual browser on VPS: exact package selected,
prepare/open, both original previews/downloads, real backend outage/failure retaining
last verified view/member, retry, page reload/reopen and unit/revision reset. Any
controlled service interruption may stop only this harness's owned process and must
preserve store state. No browser starts before the concrete driver is reviewed.

Rollback is stopping only these temporary listeners/workers and preserving every
fixture and receipt. No source object, PG row or Surreal node is deleted; no production
route/config changes need reversal. Backups and readback of the fixture are retained
by the infrastructure lane. This workspace slice does not establish conversation
extraction, comprehensive created-work extraction, investigation, legal adoption,
all-data migration, production cutover or owner acceptance.
