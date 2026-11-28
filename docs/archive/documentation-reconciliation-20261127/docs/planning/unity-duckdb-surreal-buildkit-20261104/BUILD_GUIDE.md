# Build guide

Extend the existing Propria intake flow so one messy AI export can become searchable context without requiring perfect organization first. Reuse Container Studio's detector library, the Platform API, the Workbench, the Go/Temporal engine, and existing storage adapters. Add Unity-backed source inventory and durable normalized Delta tables. Surreal consumes published generations for platform queries and graph processing.

```text
registered source roots -> scan/read exact objects -> existing detectors/reassembly
                                  |
                                  v
                  Unity-registered inventory + membership
                                  |
                          parser + DuckDB
                                  |
                                  v
                    published normalized Delta batch
                                  |
                    resumable Surreal projection
                                  |
               Workbench search -> conversation -> original

inventory + membership -> placement plan -> copy -> verify -> locator receipt
Go/Temporal coordinates server Activities; PostgreSQL journals operational progress.
```

## Three owner-visible outcomes

1. Find and understand an export without already knowing its path or unit ID.
2. Read its searchable conversations and available attachments, including uncertainty and exact source navigation.
3. Review a complete-container destination and later place it with verifiable byte identity and preserved historical locations.

## Scope of this scaffold

Produce a concrete handoff, an actual call into the existing detector for a synthetic example, integration interfaces, and validation. This is not authorization to ingest the owner's corpus, deploy new infrastructure, retire si, change live schemas, or move files. The next implementation assignment starts with Phase 0 and the first vertical slice; it must not stop at table definitions.

## The constraint

The immediate implementation bottleneck is proving one consistent Unity/DuckDB storage path on the actual VPS/B2 configuration. Catalog metadata access does not prove data-file access or commit compatibility. Phase 0 tests that path in a separately authorized bounded target. The remaining work can use the fixed contracts while this is resolved.

## Coherent sequence

Confirm actual service versions and storage access; adapt catalog discovery; preserve native records through normalization; publish a complete batch; consume it in Surreal; open it in the existing Workbench; then prove placement and catalog cutover. Physical placement does not block context ingestion. Missing attachments and unresolved labels become visible metadata.

## Planning estimate, not a delivery promise

Assumption: one experienced engineer with access to working existing services and one selected native export format.

| Work | Estimated focused sessions | Basis |
|---|---:|---|
| Storage preflight | 1-2 | One catalog/engine/object-store compatibility path |
| Source adapter and real detector path | 2-3 | Existing library, remaining direct si coupling |
| Streaming normalization and attachments | 3-5 | Branch/version preservation plus unresolved references |
| Surreal consumption and source navigation | 2-3 | Generation checkpoints and existing UI/API wiring |
| Placement and migration reconciliation | 2-4 | Exact-version moves and consumer census |

Base: 10-17 sessions of roughly 3-4 focused hours, or 30-68 hours. Allow a 40% buffer, roughly 42-95 hours total, for provider and legacy adapter gaps. These are unmeasured estimates, not prior throughput evidence; revise after Phase 0. Additional export formats and corpus-scale throughput are outside this estimate.

## Main failure modes

1. Stopping at contracts: require a message opened in its conversation with its source before declaring the first slice done.
2. Catalog metadata works but file reads do not: validate both from the deployed worker's network and credential context.
3. Retries create duplicate logical records: reconcile deterministic operation keys and commit receipts before writing again.
4. Placement changes identity: retain location-independent IDs and append location history.
5. Legacy state appears newly processed: distinguish imported historical observations from fresh processing generations.

Production changes and physical relocation require an explicit execution scope with concrete targets. Do not add approval or hash gates in front of normal context/search processing once that scope is authorized.
