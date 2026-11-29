# Engineering standards

**Scope:** all Propria engineering. Apply the relevant shared and module-specific specifications. Owner-approved requirements govern; unresolved implementation decisions remain tracked in Stele.

## Shared implementation and coordination

- Fix the underlying implementation. Define shared model, host, port, bucket, store, namespace, queue and format values once. All callers MUST use that definition. Missing configuration MUST fail explicitly rather than silently falling back to hardcoded values.
- Use the existing configuration owner: LiteLLM capability policy for model routing, the embedding registry for model/dimensions/query-versus-passage and vector compatibility, deployment profiles for addresses, logical stores and queues, and the owning domain for API/schema definitions. Same-store readers, writers and bootstraps resolve the same logical mapping while retaining independently scoped credentials. Do not introduce another registry or service to remove a duplicate literal.
- Generate actual consuming types and route tables from their authoritative contract where generation is applicable; bind callers to the generated product and keep a deterministic drift check. Preserve native format descriptors and source fields separately from the normalized wire envelope, and retain persistence constraints. Migrate actual callers before removing superseded definitions. Check durable workflow history and replay requirements before changing queue or format identities; no routine dispatch to a retired worker.
- Reuse the existing owning operation within a process instead of relaying to the same application over HTTP. Preserve equivalent authorization, validation, response/error, audit and idempotency semantics and offload blocking work appropriately. Keep necessary browser, worker, standalone deployment, DAV, MCP and desktop transports. Reuse shared client transport for equivalent behavior while preserving domain types, streaming, range and upload semantics; do not replace duplicate helpers with a new parallel client framework.
- Work in the existing main checkout. No new branches or worktrees. Coordinate one writer per affected path, inspect overlapping work, and stage only explicit reviewed paths. Preserve useful unfinished work; recover its owner and actual status before adopting it. Do not reset, clean, overwrite or broadly stage another agent's work.
- Use Stele for current decisions, tasks, claims and acceptance, Engram for original discussions and dated handoffs. Read the applicable current specifications, local contracts and original decisions before changing code. If a real conflict remains, record it and continue unaffected work.
- Inspect actual source, scope and deployment evidence. Distinguish static, test, integration and live results. Do not substitute a one-off live command, extra approval gate, flag or stub for fixing the authorized workflow.

## Source processing and integrity

- Detectors perform bounded read-only identification and propose candidates. They MUST NOT split source files into packages, perform unsolicited extraction or persist normalized messages/chunks. Preserve dependent files, relative paths and original names. See PRP-002 and PRP-003 for approved container adoption, preview, processing and matching boundaries.
- Preserve exact original-file and attachment integrity independently of record identity. Do not impose mandatory per-message cryptographic hashing or redundant full scans. Use efficient versioned record fingerprints only where useful and preserve native occurrence identity and multiplicity.
- Evaluate corpus material by content, provenance and actual quality, not by folder names or quarantine labels. This rule concerns source/case material, not the discovery policy for historical engineering documentation. The scrambled copy folder is a corrupted, unusable folder, tracked as such in the catalog (owner, 2026-11-29; PRP-003 §6).
- Preserve necessary identifying details in authorized private source records; never invent identities or conflate people with identical names. Secrets and private case corpus bytes do not belong in Git. Public disclosure and court-facing preparation require their own authorized scope.

## Execution, storage and retirement

- Use the existing VPS devbox for project execution, builds, tests and bulk processing. The workstation is for source inspection, editing, Git and orchestration. Follow approved storage paths and transfer boundaries.
- Server rollback artifacts, backups and authorized cleanup archives use the approved protected B2 retention route with verified checksums and catalog receipts; do not accumulate unnecessary server-local archive data. This does not forbid version-controlled repository documentation archives.
- Scope and verify authorized transfers before moving data. Preserve originals, unique content, provenance and dependencies. A verified move is distinct from an unauthorized deletion; no blanket data deletion, pruning, schema apply or infrastructure retirement is inferred from a documentation decision.
- When the owner explicitly says delete, confirm with him what will be deleted, then delete it; do not leave it for later (owner, 2026-11-29).
- Remove retired active implementations and callers within the authorized scope; do not revive them as fallback paths. Record supersession and verify the replacement. Historical names and records remain historical, not an instruction to run a retired service.

## Documentation discipline

Design specifications, behavioral/interface contracts, executable schemas and migrations, plans/runbooks, and historical evidence are distinct artifacts. Keep one authoritative definition near its owner. Extract current clauses from mixed documents, map each surviving obligation, and retire the mixed document from active discovery. Do not import or index archive documents as current instructions. Read [PRP-004](../PRP-004_Engineering_and_Agent_Operations.md) for progressive discovery and [PRP-005](../PRP-005_Reconciliation_and_Compliance.md) for reconciliation and acceptance.

Source basis: owner rulings Nov 5–27, original hard-rules source preserved in the verified archive manifest, current decisions in Stele. This standard consolidates those rules; it does not authorize runtime changes.
