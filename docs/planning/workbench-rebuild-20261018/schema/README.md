# Portable content master template, version 0.1.0

Owner request, 19 October 2026: create one complete AI-chat master, store attachments once, verify completeness, quarantine redundant exports, and make the schema transferable across platforms, media and formats. This is a proposed interchange and durable-file contract, with synthetic fixtures and an offline checker. It is not a deployed importer or a replacement for existing platform schemas.

The master exists as files in the existing durable object-storage/Case Vault route. Database records point to it and serve search, graph, timeline and review projections. A database outage or replacement must not erase the content or require the retired exports to reconstruct it. The exact production path/writer is an implementation mapping to the existing G19 artifact and placement contracts, not a new storage service.

## Start here

- [Schema](portable-master.schema.json): JSON Schema Draft 2020-12, local definitions, versioned identifier `urn:propria:portable-master:0.1.0`.
- [Blank package](examples/starter/manifest.json): the copyable starting manifest, with an empty [units file](examples/starter/records/units.jsonl). Its unknowns and pending checks are intentional. Set real IDs; do not import the sample IDs into production.
- [AI conversation](examples/ai-chat/manifest.json): two source occurrences contribute two turns and two attachment occurrences pointing to one actual stored attachment object. Source-specific metadata and a Hindsight mark remain present. Inventory mappings are illustrative and verification remains pending.
- [Human messages](examples/human-messages/manifest.json): a third-party device, an imported contact observation and an unresolved relative-time pointer; the observed name is not silently mapped to the device owner or speaker identity.
- [Documents, media and records](examples/documents-media-records/manifest.json): page text, audio offsets, image regions, structured rows, a planned event account and a candidate relation. Missing original binaries are explicitly unresolved, not replaced by OCR or transcripts.
- [Offline validator](validate_template.py) and [results](VALIDATION.json): schema, byte, path, reference and boundary checks. The checker never authorizes quarantine or claims semantic completeness.

## The shared structure

| Part | Necessary or useful information | What must survive transfer |
|---|---|---|
| Manifest | Stable master ID, generation, title, profiles, classification, file list, checks | Reopen a particular generation; preserve historical targets and distinguish draft from complete |
| Sources | Platform, format, native IDs, package membership, original name/hash when known, availability, separate clocks | Every content contribution traces to a source occurrence and exact native locator; hashes do not replace purged bytes |
| Actors | People, agents, accounts, devices, organizations and unresolved contact observations | Source-specific labels and identifiers; explicit device/account/address-book/provider roles; no inferred identity merge |
| Units | Ordered content blocks, native roles, parent/branch/revision, speaker/recipients, native fields | A turn stays a turn, a page stays a page, and a recording segment retains offsets; all can share the same envelope |
| Time | Exact point, bounded interval, relative phrase/pointer or unknown | Original wording, timezone basis and precision; independently retain source creation/export/import/discovery/revision/event clocks when actually known |
| Assets | Verified byte digest/length, media type, stable object version or portable path, occurrences | One stored object reused by many references; distinct filenames/captions/roles survive; different bytes remain different assets |
| Relations | Predicate, typed endpoints, status, sources, time | Existing vocabulary mapping, distinct accounts and disputed assertions; no new global edge taxonomy |
| Annotations | Subject and generation, author, time, notes and independent review marks | Known original, Evidence candidate, Hindsight and Send to Surreal; a selected checkbox never claims completed publication |
| Inventory and coverage | Every independently inventoried input component and its destination or unresolved state | Missing metadata, tool results, attachments, branches or native fields cannot disappear behind matching counts |
| Extensions | Namespaced provider/profile fields and typed payloads | Retain information the common fields cannot express; new platforms need adapters, not destructive flattening |

`kind`, `profiles`, named clocks and relation predicates are extensible. Example names are illustrative mappings, not additions to the canonical Propria taxonomy. A profile documents parser/version, native locator grammar, coordinate units, role/direction semantics, format-specific fields and correspondence rules. Validate profile fields as well as the common schema before promoting a complete package.

Ordered `content` blocks contain text, structured values or asset references. This supports email headers/recipients, tool-call arguments/results, table cells with exact values, PDF pages, audio/video segments, images and future types without making them all conversations. New tool/agent actors and native roles are retained. Unknown native fields go into a namespaced extension or retained payload object; they are not dropped to make validation pass.

## Files, shared bytes and versions

A logical package has `manifest.json`, `records/*.jsonl`, verification receipts and references to the shared asset pool. The examples put their one small asset under `assets/` to work offline. Production assets use the existing durable, versioned object route. No signed URL, temporary workstation path or database-only blob may be the sole durable locator. A portable download resolves and includes the needed asset closure once.

Store verified identical attachment bytes once within the applicable access domain, with one asset ID and multiple source occurrences. Content hashes identify bytes, not people, conversation identity or corroboration. Same-name/different-byte files remain distinct. Preserve an original PDF, image, audio or video file as an asset; its OCR/transcript is a separate derived unit. Do not count copying an entire original ZIP into the master as successful storage deduplication.

One logical conversation has one current master generation. A new generation references unchanged immutable record shards/assets instead of copying every full file. Keep the metadata needed to reopen generations referenced by notes, timeline/graph findings and selections. The minimal offline examples use relative paths; production-to-portable packaging must resolve shared references and produce a self-contained closure. A ZIP is an optional on-demand transfer container, not another permanent full copy beside permanent JSON, HTML and Markdown copies. Preview/render caches are disposable and should have bounded retention.

Portable content consolidation does **not** mean universal database normalization. AI conversation bodies remain outside PostgreSQL and the human-message schema, enter Weaviate as context, and remain ineligible for evidence. The portable record envelope can travel among adapters while PG retains the permitted metadata/receipts and selected structured records. Full custody stays after analysis and explicit owner approval for eligible sources. Hashes used to verify stored package bytes do not start that workflow or become a pre-search gate.

## Completeness and safe export retirement

1. Inventory each actual source package independently before creating the master, including every conversation, branch, field, attachment, tool call/result, created work, sidecar and unparsed member. Preserve native metadata and ambiguous identity rather than inventing joins.
2. Build the union of reliably matched components. Map each inventory item to exact retained units/assets or mark it unresolved. Compare content and structure, not only message counts, file counts or hashes. Conflicting versions remain variants; repeated text in different positions remains separate.
3. Verify actual object bytes, all source-to-master references, metadata/annotation continuity and the complete shared-asset dependency closure. A missing, truncated or unparsed unique component blocks retirement of its contributing export. Retained opaque content requires explicit interpretation/review; the template does not automatically declare it complete.
4. Reopen in a clean reader using **only the master files and their asset closure**, with databases and original exports unavailable. Inspect all supported content classes, branches, files and locators. Separately prove that search/extraction projections can rebuild; do not confuse reconstruction with rerunning expensive extraction.
5. Only after independent receipts pass may the existing Go/Temporal route mark redundant **AI export containers** eligible for reversible quarantine. Whole ZIPs may contain other conversations or shared attachments; every member and every dependent reference must be accounted for before the container qualifies. A transcript alone does not prove that.
6. Quarantine under the owning retention contract/`to_be_deleted` area, or by an explicit reversible catalog designation when an object-store move would imply deletion. Preserve exact before/after locators and availability states. No new permanent-delete operation is authorized. Only the owner permanently deletes quarantined files.

Quarantine still consumes storage. Report active, quarantine and temporary/cache bytes separately; do not advertise physical savings until redundant bytes have actually been removed by the owner. Do not leave an active full export and create a second unnecessary quarantine copy. After owner deletion, source receipts/hashes survive, but exact original-wrapper bytes may no longer be recoverable. A source link must say this rather than silently substitute the master as the original.

This retirement permission is specific to redundant AI exports. Reusing the schema for other sources does not authorize discarding documents, recordings, images, evidence originals or unrelated atomic packages.

## Validation and implementation boundary

Run `python validate_template.py --self-test` from this directory, or pass a package directory. Python `jsonschema` is already available in this workspace; no dependency installation was performed. The checker uses local schema definitions, explicit timestamp validation, safe relative paths, exact byte checks, ID/reference checks, AI boundaries and bounded negative fixtures. It performs no network calls and cannot make corpus or database changes. `--report` writes only the requested report path.

Structural validity allows honestly incomplete packages: unknown dates, missing binaries and pending verification remain visible and searchable. It never changes a pending check to passed. The existing environment lacked the optional default date-time checker, so this validator explicitly checks supported offset-bearing ISO timestamps; unsupported native time representations remain in `original_text` for profile handling.

Neither JSON Schema nor this offline checker proves authentic source identity, semantic completeness, OCR/transcript fidelity, all cross-conversation dependencies, safe source retirement, authorization or a deployed application. Production verification must be a separately owned bounded tool with independently read-back receipts. Adapt this template to current writers before implementation; reuse G19 artifacts, existing source/catalog identity, Go, Temporal and existing viewers. Do not delay the AI-first usable slice behind a universal schema migration.

Relevant design: [AI consolidation](../AI-EXPORT-CONSOLIDATION.md), [G19 portable artifacts](../../probata-remediation-01a1293c-20261011/G19-PORTABLE-ARTIFACTS-AND-REBUILD.md). Format references: [JSON Schema 2020-12 validation](https://json-schema.org/draft/2020-12/json-schema-validation) and [Python jsonschema validation API](https://github.com/python-jsonschema/jsonschema/blob/main/docs/validate.rst). These establish the validation mechanism, not Propria implementation status.
