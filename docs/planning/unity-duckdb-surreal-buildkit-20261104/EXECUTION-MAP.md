# Execution map: one export must finish

Read SOURCE-MAP.md for actual files. Proposed new paths below do not exist in the production application yet. Do not mistake the inert scaffold functions for working adapters.

| Step | Trigger and existing seam | Missing implementation | Required observable result |
|---|---|---|---|
| 1. Select source | Workbench intake-mode.tsx -> studio-client.ts -> current Platform mount | Add Unity source-root/query selection through existing configuration; preserve authorized scope | Owner can browse/select the export without entering a unit ID |
| 2. Discover | CatalogIndex / CatalogStorage / reassemble / detector_for | Unity/DuckDB reader, paginated coverage, source-version opener, call-site replacement of direct SuperindexCatalog | Persisted inventory and explained detector findings, including all unclassified occurrences |
| 3. Establish identity | Existing detector IDs, native IDs, member pointers | Durable aliases, membership revisions, occurrence/version separation | Same message from two exports remains one logical message with two occurrences; move leaves identity intact |
| 4. Normalize | Existing parser registry and ChatGPT wrapper | Streaming native parser adapter, branches/parts, attachments, loss accounting, DuckDB transforms | Available content published with exact original pointers, even when an attachment is unresolved |
| 5. Publish | Existing operational journal patterns | Serialized writer lease, deterministic batch key, table commit reconciliation, completed manifest | Only complete batches visible to consumers; lost acknowledgement does not republish a logical batch |
| 6. Project | Existing Surreal service/client contract | Replayable batch reader, deterministic message/edge keys, cursor/receipt, source links | Real Surreal readback matches batch counts and record identities |
| 7. Use | Existing Workbench catalog and conversation reader | Wire status, source opening, branch display, unresolved attachment display | Search -> selected conversation/message -> exact original works in the real UI |
| 8. Place | OrdinarySourcePlacementWorkflow | Unity authority adapter, whole-container manifest, version guard, verify/readback, location history | Final compressed/uncompressed/.propria layout verified without losing previous locators |

## First vertical slice

Phase 0 plus B1-B3 and F1 must complete one native ChatGPT export through real services and the Workbench when implementation is authorized. Begin with exact/full-text retrieval; embeddings are not a prerequisite. Missing classification or attachment links must not create an approval-before-context gate. Keep bytes and unresolved references, then improve extraction incrementally.

Normalize per package within a container; do not require the whole corpus to be categorized first. A large export can use bounded workflow children or continue-as-new with external cursors. Paging limits control memory, not silent omission. Record whether scanning is complete and where the next page starts.

## Temporal control flow

One run carries references to source scope, immutable source versions where available, membership revision, parser policy, and normalization schema version. Workflows schedule Activities; they never fetch files, call databases, or invoke models directly.

```text
resolve_scope -> scan_pages -> detect_and_reassemble -> record_membership
     -> parse_pages -> publish_normalization -> project_surreal_pages
     -> verify_source_navigation -> complete_context_receipt

separate owner-selected placement operation:
resolve_plan_revision -> copy_member -> verify_member [repeat]
     -> publish_location_revision -> finalize_receipt -> independent_readback
```

Activities heartbeat bounded progress. Workflows retain IDs and cursors, not exports or transcripts. Permanent malformed inputs produce scoped findings; transient network failures retry. A failure in one export does not stop unrelated exports. The existing placement workflow's serial loop is a reference, not proof that large-export paging and heartbeats are implemented.

## Idempotency and publication

Use a stable run/batch key derived from source membership revision plus parser, policy, and output-schema versions. Use deterministic row/edge keys. Initially serialize normalized publication per export revision. After a timeout, reconcile existing table commits and publication receipts before another append. A table batch may have staging rows before its completion manifest exists; consumers read only the manifest's selected generation/table snapshots. A uniqueness check in process memory alone is insufficient.

Surreal has its own projection receipt and resumable cursor. Neither a successful Delta write nor a Temporal task acknowledgement proves Surreal completion. Rebuilding machine-derived graph output must preserve separately durable owner annotations.

## Failures the first slice must exercise

| Fault | Recovery / result |
|---|---|
| Byte read fails although catalog entry exists | Visible locator-specific error; unrelated available content remains usable |
| Worker stops after table commit but before acknowledgement | Reconcile commit/manifest; no duplicate logical publication |
| One normalized table is incomplete | No completed batch manifest; consumers cannot read a mixed generation |
| Surreal fails partway through a batch | Resume from durable cursor with deterministic upserts/edges |
| Duplicate/overlapping export arrives | Preserve occurrences; add changed message versions instead of erasing them |
| Referenced attachment is missing | Explicit missing reference with searched scope; message/context remains available |
| Source changes after placement planning | Reject stale plan/source version; retain originals and surface a revised plan |
| Copy succeeds and receipt is lost | Verify destination exact version before another copy |
| Destination already contains a different object | Visible collision; never overwrite it |

## Completion evidence

Every runtime phase returns a receipt with source IDs/versions, membership revision, batch and table generations, workflow ID, deployed source revision, observed counts, unresolved count, and independent readback results. Do not put credentials or transcript text in operational logs. No receipt in this kit is a fabricated live result.
