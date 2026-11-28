# Handoff — Docstore index reconciliation

## DEAD

The staged registry excludes the historical decision log, numbered legacy ADRs, and generated legacy ADRs counted in this repair. Their original files and indexed bodies remain available.

## PIVOTED

The current projection now matches the staged source list exactly. The repair used the existing Docstore database and preserved canonical document and relation identities.

## RULINGS

Find the one missing source and account for all 180 unexpected indexed documents. Verify source-to-index attribution and real search through ContextForge. Apply only changes supported by exact source and index evidence. The owner directed the repair to proceed after discussion of the one receipt’s embedding step.

## UNCOMMITTED

No application source or deployment configuration changed. Live index changes comprise 180 governed status-only retractions and one missing canonical document with four linked chunks. The temporary embedding retry cache was removed after readback.

## BLOCKED ON OWNER

None for the requested index reconciliation. The earlier timed-out ingest receipt remains the record of that earlier job.

## Exact diagnosis and repair

- Staged Docstore initially reported 1,305 expected, 1,484 observed, one missing, 180 unexpected, and zero hash mismatches. All 180 unexpected rows had retained staged copies, an explicit registry exclusion, and a matching source hash. They comprised the old Probata decision log, 62 numbered Probata ADRs, 101 generated Probata ADRs, and 16 numbered Vestigia ADRs. Before repair, 34 were active, 29 superseded and 117 unverified.
- Docstore’s retention guard holds excluded rows until their paths are explicitly supplied. The dry-run allowlist exactly matched all 180 audited paths. Under the server’s existing worker lock, the retraction changed statuses only. Readback proved that all 180 document bodies and 1,645 chunk texts remained. The reversible index status journal is `/data/probata/volumes/docstore-worker/docstore-index-reconcile-20261128-before.json` on the VPS. The path, exclusion and hash audit is `/tmp/propria-docstore-index-audit-20261128.json` on the VPS.
- The [ContextForge r8 privacy rollout source](https://github.com/Cursedpotential/propria/blob/59f11397917dc0f6ef4745f88f023c72a91608c5/docs/receipts/contextforge/2026-11-16-r8-privacy-rollout.md) was present in the staged source manifest and lacked a document row. The repair used the deployed Docstore source normalization, metadata, splitter, record IDs and relation ID logic. One exact source, comprising four chunks, was processed with the configured NVIDIA passage embedder. The document and four 2,048-dimensional chunks and source relations were written in one transaction. The source hash was `9839085b6945c26933829629d4e9109bfc6a3d443acbcea33b1f4da80e048a29`. Its source classification remains `reference`, with status `unverified`.

## Live acceptance through ContextForge

- `docstore_attribution_verify` returned `verified`, 1,305 expected, 1,305 observed, zero missing, zero unexpected and zero hash mismatches.
- Searching references across all statuses for `ContextForge r8 privacy rollout` returned `document:propria_docs_receipts_contextforge_2026_11_16_r8_privacy_rollout_md` at rank 1. Exact get returned the same source path and body. The body matched the pinned Git source byte-for-byte as UTF-8.
- Exact get for the retracted `document:docs_adr_0001_fresh_build_from_skeleton_md` retained its historical source path and body, with the new `retracted` status.
- The server’s latest full-run receipt remains unchanged. The fresh attribution proof and ContextForge search are the acceptance evidence for this focused repair.

Engram continuation `conv_xr2xK_2VbYKk5NzjNUZyn`. [Existing Docstore reconciliation task](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-65)
