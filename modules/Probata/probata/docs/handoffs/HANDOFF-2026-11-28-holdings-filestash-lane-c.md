# Holdings Filestash access — 2026-11-28

- **DEAD** — SuperIndex is retired. Body search uses the shared Holdings backend.
- **PIVOTED** — Holdings uses Filestash for storage access, native provider reads for exact media and the existing shared search API/MCP for full-text. OpenList DAV supplies the Drive browse connection while Filestash native Drive OAuth remains outside the canary.
- **RULINGS** — Canonical plan at `ab0137ebd`. Lead allocated `deploy/filestash/` to TASK-68. TASK-69 owns managed deployment, route changes, ContextForge and integrated release. Provider checks used only the retained owner-approved public scratch.
- **UNCOMMITTED** — Lane commits use explicit paths. Use `git log -- modules/Probata/probata/deploy/filestash/` for the implementation revision.
- **BLOCKED ON OWNER** — No lane C design decision pending. Live release depends on lane D's managed ingress and read-only provider entitlements.

## Objective and verified state

Ship a digest-pinned free Filestash component and a narrowly scoped storage adapter. The package contains the image pin, example configuration and integration contract. The adapter obtains a gateway session rooted at a trusted provider path, checks principal and registered root before browsing and opens source media by a resolved provider-native identity. It returns the provider status, content range, content length and catalog observation with the stream.

The existing VPS devbox ran the retained Filestash binary from Linux amd64 image manifest `sha256:7399a133945f6f9bc3ff797d23ff81d0a4da96b66355dfbd67293e376ce9f8e9`. The live API reported upstream `f8b026614643161be867838fe4dee4e1a797c8e4` and AGPL. The fixture ID was `holdings-evaluation-task24-20261128-51cebd16bb`.

| Check | Observed in the VPS devbox |
| --- | --- |
| B2 Filestash REST | Authenticated package and nested README listing, exact 177-byte manifest and HTTP 206 with the expected 256 bytes at offsets 4096–4351. |
| Drive Filestash REST through OpenList DAV | Authenticated package and nested README listing, exact manifest and identical HTTP 206 range. |
| Exact native media | B2 file ID and expected object key returned the expected range. Drive file ID and head revision returned the same bytes. Adapter refused the B2 version mismatch and a mismatched object key. |
| Authenticated MCP | OAuth exchange and SSE initialization succeeded on both providers. Each session discovered nine tools. `ls` returned the public archive and `cat` returned the exact manifest. |
| Access denial | Unauthenticated REST and enabled MCP returned HTTP 401. Both browse scopes rejected mismatched principal, absent grant and parent traversal. |
| Shared body search | The read-only VPS catalog `holdings_task66_parquet_20261128` and its actual Tantivy index returned two README hits for the body term `indexing`. Each authorized root returned its own hit and no grants returned zero. The exact catalog observations led to HTTP 200 with all 14,854 expected bytes and HTTP 206 with the correct 256 bytes on both providers. Wrong-root and stale-version requests were denied. The catalog's Drive provider key is `gdrive` and the fixture's native version is its head revision. |
| Mount and limits | Keep native rclone FUSE for parser seek. Filestash's range handler can spool a full non-seekable object on cold cache, so Holdings resolves bounded reads via provider-native APIs. Free-stock kernel mounting and production entitlements still require proof. |

The VPS probe used existing server-side credentials in memory for scoped
fixture reads. The temporary process and cache were removed after the probe.
Deploy the production broker with storage-side read-only credentials for each
registered root. G1/G6/G7 in the pinned plan and the G4 shared search
round-trip remain subject to lane D's integrated acceptance on TASK-69.

## Resume

Wire `connect`, `browse` and `open_occurrence` from the lane C package into
the existing Holdings caller using trusted principal/root grants and lane A's
catalog result. Preserve the Drive revision and B2 native key separately from
the display path. Verify the scoped broker and the search-hit-to-exact-stream
journey over the one managed canary. Record the deployment and actual results
in Stele before completing TASK-68.

[Lane C TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68) · [Integration TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69) · [Implementation plan](../../../../../docs/handoffs/HANDOFF-2026-11-28-holdings-development-plan.md) · [Runtime and adapter](../../deploy/filestash/README.md)
