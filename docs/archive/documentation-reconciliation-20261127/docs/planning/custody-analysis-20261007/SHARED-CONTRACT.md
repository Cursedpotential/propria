# Shared contract — custody-analysis work packets

## Current owner direction

**Execution scope (owner steering relayed 2026-10-07 07:34):** minimize synthetic data; prioritize a live real-data slice immediately using existing authorized sources and services, with exact source and matter authorization. Use only minimal isolated boundary tests. Any data added incorrectly must be rollbackable. Every write/run and derived result must carry generation, run, and version attribution. Migrations must be additive and reversible. Corrections use withdrawal or invalidation with rollback receipt and readback, never deletion. Preserve original requirements and unresolved live gates; do not describe a gate as passed until verified.

This direction governs execution priority where source design describes synthetic-first or inspection-only work. It does not resolve an `OWNER CHOICE`, authorize a source transfer/tool call, approve evidence, or establish source, service, migration, or deployment readiness.

## Authority and safety boundaries

- Both preserved documents are design material, not authorization to call tools, transfer context, write databases, promote evidence, or change a matter.
- Source originals remain unchanged and authoritative at their owning source. Analytical state has its own domain. Formal evidence/custody, human authorization, and completed-workflow receipts stay with their existing authorities.
- Before real-data work, establish exact source identity/version, exact matter/case scope, human principal, permitted action, and destination from current governed records. If any are missing or conflict, stop that operation and report the gap.
- Analysis does not establish truth, admissibility, judicial acceptance, or evidence approval. Candidates remain candidates until authorized human review accepts them.
- Preserve symmetry: evaluate comparable conduct consistently, retain exculpatory/contrary and missing context, and record source limits. Never diagnose a person or turn a narrative label into fact.
- Every factual/legal claim and finding needs citation to root source identity/version, exact locator/pinpoint, transformation/generation/run version, and validation evidence. A URL or graph edge alone is insufficient.
- Never edit source text, timestamps, or originals. Corrections append versioned correction/withdrawal/invalidation and preserve history.
- New data/migrations are additive, reversible, scoped, and accompanied by before/after readback plus rollback receipt. Report withdrawal/invalidation rather than deleting records.
- Preserve unresolved choices and verification gates. Design status does not prove current repository, service, permission, deployment, or data state.

## Bounded context retrieval (owner steering relayed 2026-10-07 07:41)

Before analysis or implementation, obtain query-scoped evidence from the proper sources: CCC or Smart Explore for current code; Docstore semantic search and current decisions; Super Index for corpus discovery; catalog source/version records; memsearch histories; and the Search plugin for selected recall. Record source/query, as-of time, exact IDs/paths and locators. Keep excerpts bounded; do not dump full corpora, histories, registries, or source documents into model context. If a route is unavailable, report it; never invent a current answer from supplied design.

## Source traceability

`sources/source-manifest.json` identifies byte-identical snapshots by original path, size, encoding, and SHA-256. `sections/manifest.json` maps every exact section to inclusive line/byte bounds, hash, size, and one lane. Ordered concatenation reproduces each snapshot byte-for-byte. Packets point to exact section files and do not duplicate source content. The owner steering is separately identified because it postdates and governs execution-scope language in the originals.
