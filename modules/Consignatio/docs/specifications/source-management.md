# Consignatio — source management and storage boundary

**Working specification, 2026-11-28.** Apply the shared PRP-002 architecture and PRP-003 data responsibilities. This replaces the standalone Intake organizer architecture as the governing entry point; it does not retire every retained Intake capability. Actual deployment, consumer and schema cutover remain implementation verification tasks.

## Responsibilities

| Owner | Responsibility |
|---|---|
| Holdings | External inventory, native storage access, file discovery/search, deduplication candidates, quality/recovery and historical locators. Reuse existing DuckLake/PostgreSQL metadata, B2 Parquet, DuckDB, Tantivy, embedded SurrealKV and approved filesystem/provider integrations. Use one Holdings interface, not another catalog. |
| Container Studio | Bounded candidate detection/preview, grouping and package definition, owner-approved container identity and revisioned membership, approved placement and manifest/readback. |
| Intake / source processing | The functional transition between Studio adoption and Probata: existing context/reader and source-version/generation interfaces, package processing, native ChatGPT/SBV/attachment adapters and workspace/DAV. RAGFlow supplies comprehensive relevant parsing/chunk/retrieval inspection, configuration, results and diagnostics; Retab/Extend shared document capabilities. Reuse the existing Platform API and workflow; do not create an independent RAG runtime or catalog. |
| Platform index | Adopted source and container/package metadata, membership references and source locations; not an independent membership decision-maker or canonical analytical graph. |
| PostgreSQL and Temporal | Application operational state/checkpoints/receipts and workflow execution/retries respectively. |
| Probata / Brain / Analysis | Consume and reopen source-pinned Intake results and appropriate native source data. Brain extracts approved AI chunks and holds reviewed candidates; selected human native messages bypass mandatory Brain; reviewed Analysis records preserve exact source identity. Shared RAGFlow inspection/retrieval operations remain accessible in Probata. |
| Reference | Shared identities, definitions and reference knowledge. |

Google Drive is the permanent deduplicated bulk library. B2 is platform operational object storage and protected Vault, including DuckLake Parquet and critical backup objects. Keep actual provider/version locators and original occurrences even where verified duplicate content reuses bytes. A catalog entry is not a claim of local availability or evidence admission. Do not treat a migration source as the target architecture.

## Source and organizational rules

- Browsing and ordinary explicitly approved file operations do not require classification, exhaustive indexing/hashing or evidence review. The owning interface must support owner-directed copy, move, rename, grouping and deletion, including an agent acting on the owner's exact request and selected scope. Preserve access checks, collision handling, actual results, cancellation and recoverable failures. This is a product requirement, not authorization for a present operation; deduplication, similarity or synchronization must not delete sources automatically.
- Find, compare and organize through Holdings; detect candidate preservation/dependency groups in Studio. Human decisions modify proposed selection and names; approved adoption changes registered membership. Agent proposals never imply permission to place, delete, disclose or ingest.
- Never split a physical file into packages or turn a file's internal records into package members. Preserve dependent files and original directory structure within the selected package. A whole ChatGPT ZIP or SMS Backup XML is a file package (include actual dependent files). Facebook thread folders are candidate packages under the export container; Takeout ZIP parts remain intact.
- Recognize incomplete or nested structures using bounded marker/manifest/signature inspection; preserve ambiguous overlapping candidates, exact parent/child containment separately from logical associations and explicit discovery limits. Do not execute recovered repository hooks/code or follow unsafe symlink/worktree targets. A folder name alone does not establish completeness, identity or account ownership.
- Preserve native metadata, original names, size/version, known MIME, provider IDs, occurrence/locator history, unreadable/unhydrated/missing status, archive-member relationships and scope. Partial listing or failed hydration cannot establish global absence. Search and result expansion must expose the available snapshot/generation, freshness, availability and incomplete or stale projection status through the owning interface. No matches from a partial or stale index do not establish source absence; expanding neighbors or surrounding context preserves caller scope. Detection is not full body parsing, exhaustive hashing, attachment extraction or unsolicited indexing.
- Exact copies, equivalent representations, overlapping exports and independent-device occurrences are distinct relationships. Reuse verified bytes or processing where justified, preserve each occurrence and source provenance; matching basenames, sizes and ETags are not proof of byte equality. Apply original-file integrity and the approved efficient record matching policy separately. No mandatory record SHA. Deduplication is not deletion authority.

## Content assertions and relationship semantics

Import existing checksum and provenance assertions before scheduling unnecessary byte reads. Within the existing Holdings catalog, preserve provider/account/object/version, original import fields, algorithm and normalization/sampling scope, input size, observation time, origin and verification state. Unknown or incompatible algorithms remain unverified observations. A stale assertion for an earlier version cannot validate current bytes.

Storage reuse requires compatible, verified full raw-byte integrity for the exact stable source version. Imported legacy MD5 alone, sampled or normalized fingerprints, filenames, matching sizes and multipart ETags only generate candidates. Revalidate a changed or unstable input; a previous successful read does not validate later bytes. Preserve conflicting checksums and sidecars, availability changes and unresolved identity. No independent Intake hash ledger or duplicate catalog follows from these requirements.

Keep exact-byte copies, alternative document formats, overlapping exports, independent-device occurrences and near matches distinct. A screenshot and an export can support each other without becoming interchangeable originals. Near matches carry method/version and score meaning and are not transitively equivalent. Preferred display copy, verified byte reuse and authorized source disposition are separate choices.

A complete package-equivalence claim requires the original member/dependency structure and complete compatible content evidence. An incomplete manifest cannot establish whole-package equality. Retain occurrence and location history even when storage reuses a verified content object. Source-specific fingerprints and record deduplication follow PRP-003 §14 rather than a new mandatory hashing pass.

Filestash and other existing provider access components resolve native object/version identities within the caller's access scope. A signed URL or browser address is an access mechanism, not a durable object identity. Access and preview do not authorize copy, movement or deletion.

## Interfaces and next layer

Use [Studio adoption and placement](../../ContainerStudio/docs/contracts/adoption-and-placement.md) for membership and destination behavior. Use [retained Intake interfaces](../../Intake/docs/contracts/platform-interfaces.md) for backend readers, jobs, native transport and workspace. Use [ownership reconciliation plan](../planning/ownership-reconciliation.md) for remaining migration/retirement verification.

CCC remains project-local code indexing only. Docstore remains development documentation retrieval; Reference is not Docstore. Do not create an independent CocoIndex filesystem organizer, duplicate search service, or reactivate retired Weaviate/Superindex/Xplorer merely to restore an older plan. Reuse useful native implementation and verified donor capabilities through their current owning interfaces.

This is the working source-management boundary; actual Holdings cutover is TASK-24/66–69, Drive and SurrealFS TASK-25/26, Studio TASK-20, workflow TASK-27, selected native messaging TASK-21 and AI publication TASK-22. Preserve current source metadata, schema and operational history pending explicit reconciliation.
