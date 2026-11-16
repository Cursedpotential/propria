# Store shared content once; preserve each source observation

Owner steering: Matt, 2026-11-14 00:14–00:15 EST, in this chat. DuckDB handles extraction from object storage using Unity Catalog. Every result links to its original. Matt asked whether the same communication in exports from his and Katrina's phones can share one stored message/body, retaining pointers and each phone's sender/receiver information.

## Required distinction

| Identity | Storage model | Example |
|---|---|---|
| Content | One immutable exact-text payload, reused by reference | The same body occurs in both exports. |
| Message/communication | One canonical message when the cross-source match is established | Matt sends a message to Katrina. |
| Source observation | One small record for every native occurrence, with full provenance and perspective | Matt's export says sent; Katrina's export says received. |
| Original package/file | Every preserved original occurrence remains addressable in B2/catalog | Each phone's complete export and exact native locator. |

SurrealDB stores the shared normalized message text; this is not an object-storage body pointer. Message/source-observation records point to that in-database content. Attachment payloads live in B2 and can share identical bytes through separate source/association references. Preserve each original package/file relationship even when bytes can be reused; this task does not relocate or remove originals.

Sent/received is relative to the source account/device. Canonical sender/recipient describes the actual communication. The source observation retains its own account, device, direction, native message ID, timestamp/unit/zone/precision, delivery/read status, native attributes, source version, parser generation and exact XML/JSON/SQLite/archive locator. Do not make the canonical sender change when switching source perspective.

Identical content is not sufficient to merge communications. Two separate "OK" messages can share one text payload but remain two message records. Provider IDs are scoped to their account/device/export and cannot be treated as universal IDs. Cross-phone matching needs appropriate participant, time, attachment, conversation and native-identifier support, with a versioned matching basis. A plausible/near match remains a link proposal with confidence/uncertainty; preserve both observations and any differing content versions. Do not erase conflicting values to obtain a canonical row.

## Existing code status

`Intake/backend/src/casebible_index/context/store.py:190` already provides exact retry conflict checks for a pinned source/parser generation. Its record ID is generation plus ordinal. That is source-occurrence idempotency, not cross-export content/message deduplication.

The current writer stores each `ContextRecord` in `payload` and also in `payload_json` (around lines 207–222). Each includes the content body. Separate export generations keep separate records. Therefore **the current implementation does not satisfy store-shared-message-bytes-once**, even though identical retries are guarded. Do not claim a database unique index alone fixes that duplicated payload representation.

`ContainerStudio/compare.py` supplies provider-specific candidate fingerprints and overlap counts. It explicitly says they are candidate comparisons, not immutable provider identity. In particular, Snapchat's `IsSender` is perspective-specific; it cannot be part of a universal cross-phone same-message key without a perspective-aware adapter.

## Minimal integration direction

1. Retain original source/version and native occurrence identity, then let DuckDB and existing native parsers extract the selected adopted package under Temporal.
2. Reuse exact normalized text payloads by reference. Use an internal content key and collision/equality checks; exclude timestamps/direction from content identity. Do not impose an evidence hash/admission gate on context.
3. Make source-observation writes idempotent on the exact native occurrence/parser-generation contract. Preserve the current conflict checks and existing history.
4. Represent a confirmed same-message identity separately from the observations. Store matching method/version and source refs; keep uncertain links unmerged and correctable. No hard deletion is needed to link historical observations.
5. Adapt current ContextStore reads to resolve the content reference while keeping the existing API's `content` field readable for the SBV viewer. Coordinate this writer/reader delta with the active integration owner. Historical rows must remain readable without a destructive rewrite.
6. Avoid storing full bodies again in `native`, `payload_json`, event/annotation records or duplicate chunk representations. Preserve native non-content metadata and exact original B2 locators; any text transformation gets a separate version with its coordinate map.
7. Reuse existing embeddings. Vector reuse depends on identical actual model input plus model/version/preprocessing; equal short text with different contextual input does not imply interchangeable vectors.

Entities and events follow the same identity/observation separation: one resolved person can have many source mentions, and one event can have several attributed accounts. Matching a name or repeating a claim does not establish identity, event truth or independent corroboration.

## Acceptance scenarios

- The same export processed twice creates no extra source observations or content payloads.
- One confirmed communication in both phones yields one message, one shared body and two navigable source observations with sent/received perspectives intact.
- Two "OK" communications at different times yield two messages referencing one text payload.
- An edited/discrepant text retains both content versions and both exact original locators; no silent overwrite.
- Shared attachment bytes retain every message association and source occurrence.
- Search/view counts distinguish unique messages from source observations; selecting either phone reaches the correct original native record.
- The same inputs processed concurrently do not create duplicate content/message IDs; reruns preserve prior review/correction decisions.

No schema, data migration or runtime dedup implementation was changed by this design. Native record links and provenance-bearing relations are supported by SurrealDB; existence checks and uniqueness/concurrency still need explicit implementation and verification. [Official record-reference guidance](https://surrealdb.com/docs/reference/query-language/language-primitives/record-references).
