# Native Filestash storage | 2026-12-17

DEAD — Using a local Drive mount as the managed gateway backend is superseded in source. The previous gateway remains deployed. The transfer is stopped.

PIVOTED — Read the current routing decision in [PRP-003 §7](../specifications/PRP-003_Data_Knowledge_and_Storage.md). The storage host must carry the worker, Seafile file service and gateway traffic together.

RULINGS — Source and destination are distinct. See the routing decision and TASK-68. SMS processing admission remains with the other chat.

UNCOMMITTED — No live storage cutover. The completion receipt, verified retirement and non-Linode worker adapter remain outstanding.

BLOCKED ON OWNER — Deployment host selection for file traffic. Existing OVH Files and Hetzner were reachable.

## Objective and evidence

Use the [native storage gateway](../../modules/Probata/probata/deploy/filestash/README.md). The VPS build and root checks used real configured Google and S3 credentials, with no data content transferred by the checks. Verify service-level WebDAV and signed S3 on the selected host before using the gateway. No write or removal has been proven.

## Resume

The stopped SMS job recorded 121 verified copies across Cells with sources present. One subsequent 599424-byte Drive intent needs reconciliation against the vault and ledger before another write. Reconcile the failed Package resume separately. Keep original paths and identities in private receipts. Check that the existing Seafile library sees the same committed bytes, verify the full Package with derivatives and metadata, then perform and verify source retirement through Studio. Do not admit staged files to processing. No second writer.
