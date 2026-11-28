# Decisions and authority reconciliation

The owner's current chat governs this proposed lane. Source findings describe what exists; they do not certify deployed behavior.

| ID | Decision | Status / authority |
|---|---|---|
| D1 | Unity replaces si as source catalog authority. | Explicit owner answer in this chat. Not a completed cutover. |
| D2 | Preserve durable normalized message tables that Surreal consumes. | Owner's selected direction, followed by explicit request to assemble this plan and scaffold. |
| D3 | Reuse Container Studio detectors and templates. | Explicit owner instruction; source inspected. |
| D4 | Identify/group first; programmatically relocate later from a reviewed plan. | Explicit owner instruction; physical placement is independent of parsing. |
| D5 | Preserve originals, occurrences, versions, and source pointers. | Current request plus existing storage contract. |
| D6 | Go/Temporal coordinates execution; existing Platform API and Workbench host the flow. | Root instructions and actual mount/client source. |
| D7 | AI chats are searchable context; uncertainty does not block all context; evidence promotion is separate. | Root instructions and detector flags. No per-message review queue. |
| D8 | Create scaffold and handoff now; execution must be specified and proved later. | Latest owner request and correction that prior work over-focused on schema. |

## Reconcile older instructions without erasing them

Root AGENTS.md and the November 4 Container Studio plan currently describe si outside the platform and Surreal as platform catalog/data authority. This kit proposes D1/D2 for the new lane. Do not pretend those live stores or all consumers have already changed. Keep si identifiers as migration aliases and reconcile consumer parity before cutover. Existing Surreal unit/catalog views become consumers of the agreed source identity contract; owner-authored platform annotations remain durable platform data.

ADR-0101 originally specified AI conversations without per-turn relational rows. This chat requests durable normalized message tables feeding Surreal. The proposed implementation preserves complete conversation aggregates AND addressable message/version records. Retain native parent/branch structure; do not flatten away the conversation.

The November 4 placement amendment supplies the final layout: casevault/containers/<type>/<subtype>/<container-folder>/ with compressed/, uncompressed/, and .propria/. This replaces the earlier chat's illustrative originals/ path. Container manifests remain next to the preserved members under .propria/; inventory.parquet there is a published snapshot, not an independent authority.

The workspace's current no-permanent-deletion instruction governs this scaffold. No removal implementation is included. A future placement scope must state how obsolete source occurrences are retained or quarantined. Nothing in this kit authorizes deleting data or changing retention.

## Boundaries that must survive handoff

- Container is the whole logical export; package is a bounded processing unit inside it. A package never spans containers. Multiple representations remain individually traceable even if normalized content overlaps.
- Topics/domains are graph associations, not reasons to tear apart a physical export.
- Hashes may be pending during discovery/context ingestion; hashes are required when asserting byte equivalence or completing verified placement.
- Source account/person labels retain their basis and uncertainty. A directory name alone does not verify identity.
- PostgreSQL may hold service metadata and operational journals; it does not become a competing source inventory or canonical message store for this target design.
- No new global admission gate, evidence namespace, local model install, recurring worker, or corpus sweep is implied.

## History coverage

The current chat and its prior scoped source review are the primary handoff. Root/module instructions, built-in memory, the CNF recall supplied in this chat, shared memsearch, and supported Docstore related-update retrieval were consulted. Docstore's Unity search reported partial/truncated coverage and mostly older records; it did not establish a completed current Unity integration. Recent memory mentions were treated as leads, not deployment proof. No exhaustive re-audit of every Codex/Claude transcript or .remember store is claimed in this scaffold pass. Prompt Perfect was not exposed by tool or plugin discovery.
