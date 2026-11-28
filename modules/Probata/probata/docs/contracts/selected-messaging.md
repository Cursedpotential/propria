# Selected native messaging — contract

**Scope:** source selection, native rows, normalized message projection and exact-source retrieval. Read the [Analysis graph design](../specifications/analysis-graph.md) for meaning and ownership, and the [schema index](analysis-schema.md) for versioned executable definitions. Existing writer/schema implementation remains subject to TASK-18/19/21; no migration is authorized here.

## Selection and durable review

The owner selects the complete native conversation from an adopted, pinned source. Retain the existing review decision contract: `surface = 'sbv_preview'`, `target_field = 'selection'`, verdict `select` or `noise`, stable thread identity scoped to device/source format/native conversation key. For the SMS route the existing target is `thread:[device, 'sms', conversation_key]`. Pin package, generation, generation key, source occurrence/version and native conversation. Retry the same decision with its original request key and decided_at; a changed selection is a new decision. Resolve latest selection within its exact source/review scope. Retain immutable review history and protect referenced decisions.

## Native record fidelity

Preserve native format-specific attributes, nesting, root/envelope metadata and independent occurrences; write raw native observations before normalized messages. SMS/MMS capture uses the provider field definitions and native parse keys, including unlisted fields, parts and addresses. Source identity and format are explicit. Retain selected transcript parts and attached files; exclude neighboring conversations from Analysis while leaving them accessible through source preview.

Use source occurrence/version, package, generation and generation key, native record position and storage ordinal as separate coordinates. Where a single file content identity references multiple occurrences, keep every occurrence's pins and envelope. Preserve exact raw byte range or original record location and recoverable original bytes. Do not require a cryptographic hash per native record or normalized body. Use the owner-approved file/attachment integrity and efficient matching rules in PRP-003; actual collision/retry recipe is pending verified implementation. Native duplicate text is not proof of same record.

For existing SMS/MMS mappings, retain the semantics of `kept_in.*.file`, `package_id`, `b2_version_id`, `generation`, `generation_key`, `positions` and per-occurrence coordinates. Use the existing normalized `message` linkage to the selected thread and native SMS/MMS observations, with direction, address roles, holder, dates and attachments preserved. The current physical field names and keys must be reconciled rather than silently rewritten. Preserve all observed source-side numbers; resolve the primary number only when the source is missing an address and the applicable selection establishes it.

## Multipart native messaging

For Messenger JSON/HTML, retain all selected parts of the native conversation, complete source envelope, original member/version, half-open byte bounds, native source row/block and parser status. Preserve native call and system records and unresolved identities; unknown group status stays unknown. Preserve optional normalized-message backlinks and one native observation per native generation/ordinal occurrence, without conflating equal text at different positions. Reuse the existing native parser and exact source slice when supported; a reserialized representation alone cannot prove original-byte fidelity. Current candidate field inventory is in the executable schema index, not an approval of its obsolete per-record SHA requirement.

## Acceptance

- Case API resolves known identifiers, time-scoped alias, unknown number and device holder; Analysis copies match stable IDs and Reference revisions.
- Actual adopted whole-thread selection, reloading the same decision and generation, verifies raw root/element counts, all native attributes, source link, one SMS, one MMS and attachment readback. Verify unselected threads remain available in Intake.
- Retrying selection/copy preserves row and occurrence counts, distinct equal-text messages, multipart coverage and normalized-to-raw reverse links.
- Use parameterized queries and inspect relevant indexes; do not claim live acceptance from parser-only checks. Keep case excerpts out of operational logs.
