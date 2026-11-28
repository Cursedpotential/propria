# Container Studio: creation, consolidation and SurrealFS check

_Codex · GPT-6 · 2026-11-13_

## Result

**Partial implementation; the requested workflow is not working end to end.** Inspection was read-only: no container creation, membership change, placement start, object copy, schema change or deletion. The deployed planner was evaluated in memory against existing live membership; no plan was saved.

## Live evidence

- Platform API on ovh-app: `platform-api-rz41wqhpjfh1rj796ixvjhfs-20261113T192411`; `SOURCE_COMMIT=562f3e18a0ec81ce130921ed6db434bae1b4ca0e`.
- Live `/v1/studio/documents/containers` and container detail returned the working `chatgpt` container `ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`, revision 3. Detail returned one adopted package, `pkg_b0acbecdf0d6dcf6ec5f3edd`, with five member associations. It is marked processable, with no Brain processing stamp.
- Its declared home is `s3://salem-data/vault/propria-containers/ctr_b13dad3e16caf1f2af7e7d6d6632b8f1/`. The deployed placement service read Unity volume `casevault.placement.vault`, external, rooted at `s3://salem-data/vault`. The shorter prefix in this chat's documentation edits was stale: the current prefix includes `vault/`.
- Using the deployed kit and its configured database credentials (never printed), read the existing membership bundle and passed it to the pure `build_plan(bundle, container_id, live_volume, [])`. It failed with `MembershipError`, code `source_unpinned`: exact B2 version and size required. The first source is a `file:///mnt/b2-vault-v1/...` URI, `provider_version=null`, size 495,086 bytes. It is a mounted source path, not a pinned object locator. Workspace initialization/schema application was deliberately not called.
- Live `container_studio.workspace` contained **zero** `placement_plan` records in `cs_meta` and **zero** `placement_publication` records in `cs_audit`. This bounds the evidence to that workspace; it does not prove no external/manual moves occurred.
- The existing container's SurrealFS rows were its `container.json`, one package directory and that package's `package.json`. No original-file or derived-content entries were returned under this container path. The deployed projection file's SHA-256 matched the local source exactly.
- Container list reported `package_count=0`; detail reported `package_count=1` and returned that package. This is a separate live read inconsistency.

## Code trace and gaps

1. **Creation and processing independence are represented.** `membership_api.py:create_flow` creates the document/revision, checks Unity, writes B2 home metadata and projects SurrealFS. `documents.py:package_summary` marks adopted packages processable independently of placement. Existing live state confirms an adopted, unprocessed package, not a successful processing run.
2. **Placement does not require closing or processing.** `propria_containerkit/placement.py:build_plan` needs saved membership, pinned B2 objects and layout; it has no closed/processed prerequisite. `server/studio/mount.py` registers `server/studio/placement.py` plan/start routes, which dispatch `ContainerPlacementWorkflow`. Configuration for Unity, Temporal and its workflow queue is present. This is implemented plumbing, not proof of a successful move.
3. **Current adopted source cannot be planned.** Resolve mount-backed occurrences to exact B2 bucket/key/version before planning, preserving identity and membership. Do not remove the version check or invent a pin. Source-prefix restrictions and destination layout must also be validated after resolution; the first error can hide subsequent errors.
4. **Placement is copy/verify/publish, with source retained.** Both the Python service and kit require `source_retained=true`; removal is a separate owner action. Thus this path alone does not finish the storage-cleanup part of consolidation. A verified copy must not be labelled a completed move.
5. **No Studio placement caller found in the checked frontend.** Searches of the Workbench and ContainerStudio frontend sources found no calls to `/placement/volume`, `/placement-plans` or `/placement/plans`. The proposal UI's “Lands at” rows are previews, not execution controls. No authenticated browser click-through was performed; protected mounted Studio HTTP reads returned 403 to the diagnostic client and were not bypassed.
6. **SurrealFS projection is metadata-only.** `surrealfs_projection.py:projection_files` writes container/package JSON documents. It does not expose each original, chunk and derived payload as a readable file. This matches the live tree and falls short of the unified document-content view.
7. **Publication is not yet proven to update all readers.** The placement publication writes receipts/overlays; listing reads membership source locators. No end-to-end evidence establishes that Unity, membership readers, processing source resolution and SurrealFS all follow the verified destination. Treat this as unverified, not completed.

## Next bounded proof

Resolve the current source-location/pinning mismatch; expose reviewed placement in Studio; verify copy and destination readback with a specifically authorized package; verify every reader follows the destination; separately complete owner-authorized source cleanup. Extend the SurrealFS view to actual content. Neither processing nor closing should become a placement prerequisite.

Search tooling note: CCC semantic search failed on its existing protected-run safety guard; it was not restarted. Source inspection used bounded filesystem searches. This receipt records an audit, not a deployment or repair.
