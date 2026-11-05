# Minimal durable data contract

These are execution invariants and proposed table families, not completed migrations. Implement only what the first end-to-end slice requires, then extend through versioned migrations.

## Identity

- source_occurrence_id identifies one observed copy and its history. source_version_id pins the bytes when the provider supplies a version; record observation freshness/verification separately when it does not.
- object_content_id links byte-equivalent occurrences only after a verified checksum. It does not erase their separate acquisition/location history.
- container_id identifies the logical export independently of its current path. package_id identifies a processing unit inside one container. Keep legacy/discovery IDs as aliases.
- conversation_id and message_id are scoped by provider/account identity and native IDs where trustworthy. Unknown account scope stays provisional; do not accidentally merge two accounts.
- message_version_id identifies an observed content/metadata version. The source occurrence and record pointer remain separate, so the same message/version can have multiple witnesses.
- membership_revision freezes an explicit set of members/record ranges. processing_generation records parser, policy, schema, and extraction versions.

Do not use current URI as permanent identity. Do not mint an authoritative native message ID from text similarity. Exact-text deduplication is insufficient across different conversations.

## Proposed table families

| Unity schema | Table families | Minimum purpose |
|---|---|---|
| propria.sources | occurrences, location_observations, containers, packages, memberships, identity_aliases | Source inventory and revisioned membership; provenance and legacy bridges |
| propria.normalized | conversations, message_versions, message_occurrences, message_parts, attachments, message_attachment_refs | Durable message representation with branch/part fidelity and incomplete attachment states |
| propria.normalized | batch_manifests | Publish only complete selected table generations with counts, input references and parser/schema versions |

Operational run status, attempts, worker leases, and move/verify receipts may use the existing PostgreSQL journal. They are not another canonical file/message store. Surreal's platform catalog consumes stable references; owner annotations remain a separate preserved overlay.

## Source fidelity

Keep raw role, raw timestamp, timezone/precision, native IDs, parent pointers, ordered parts, native metadata and source pointers. Preserve unknown supported bytes/fields in the retained original or raw record representation; report fields not normalized. Retain complete conversation navigation and alternate branches. Created works get their own derived records linked to their producing messages. An assistant's statement remains attributed to that assistant; extracted entities/assertions are not automatically facts.

An attachment reference can be verified, candidate, missing, or unreadable. Same basename or same image bytes alone does not establish which message used the file. Store native-reference matching basis and searched scope. Preserve orphan attachments and unfamiliar files as visible inventory.

## Batch publication and consumption

Append/version first. A batch manifest identifies the input membership revision, deterministic batch key, per-table version/generation, row counts, parser/schema/policy versions, and publication time. Publish after all required tables are read back. Consumers select only a completed manifest and its table snapshots/batch predicate. No global atomic transaction across Delta, Unity, PostgreSQL, Temporal, and Surreal is assumed.

Recover an uncertain write by reconciling the journal and table commits. Start with one writer per export revision and generation-scoped staging so repeated attempts cannot expose duplicate logical rows. Surreal records/edges have deterministic keys and a separate applied-batch cursor/receipt.

## Physical home

casevault/containers/ai-chats/<platform>/<container-folder>/ contains compressed/, uncompressed/, and .propria/. Store authoritative source versions plus the revised manifest and location history. The .propria/inventory.parquet file is a published snapshot with its generation, not the catalog. Table files are outside source volumes. A topic classification never moves one message out of its physical export.
