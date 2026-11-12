---
name: fct-case-store
description: "Use the shared Family Court SurrealDB case and reference library through hosted ContextForge tools: full private case context, exact revisions, source provenance, citation validation and separate timeline lanes."
---

# Shared Family Court case store

> Byline: Codex, 2026-10-04. Operational guidance for the owner's approved convergence. Check actual deployment before claiming a new operation is live.
> Byline: Claude Code · Opus 5.5 · 2026-11-12. B2 prefix consignatio/ -> archive/ (owner 2026-11-12, "archive = consignatio").

## One shared store

The working case and reference library is hosted surreal-case, namespace fct, database case. The phone surface, native Family Court Workbench and Advocatio Workdesk consume that same store. Claude and Codex use the existing hosted ContextForge family-court-console server. Do not launch another local MCP server, RocksDB store or SQLite reference library per session.

Canonical plugin source: E:/AI_Workspace/plugins/plugins/family-court-toolkit. Propria vendors its console application for deployment. Private case corpora, exports, tokens and runtime state remain outside Git. Hosted transport configuration lives in .mcp.json.

## Complete private case context

Retain full names, child names, aliases, narratives, custom fields and source context in private records and local material. Do not redact names, reduce children to initials, discard unknown fields or summarize away details during import or editing. Initials and ages may remain additional fields. Private case content must never enter Git or public artifacts.

## Exact record revisions

Discover the live tool schema before calling it. Match exact canonical tool names or their family-court prefix, not arbitrary similar suffixes. Tool contracts come from registered schemas and docstrings in mcp-app/src/store-tools.ts and server.ts; do not maintain a conflicting hand-written tool catalog.

Read case_record and retain its complete body and returned version. Personal edits use case_put with exact expected_version; new records use absent. Send changed fields, preserving unknown fields and complete nested values. Use explicit null to clear a field. On conflict, reload and compare; never remove the guard. Prior personal revisions are retained.

Personal source documents have kind case_document. Legal authorities and reference material use the library revision lifecycle instead. Do not convert a legal source into a personal document to bypass validation.

case_query is SELECT-only. No write flag, schema mutation, custom function or external HTTP call bypass is available. Governed tools and explicitly authorized maintenance own writes.

## Legal and reference revisions

Use library_propose with exact expected target version, complete retained changes, citation source versions, claims and pinpoints. Uncited retained imports remain visible as citation-required drafts. Full imported content is not discarded.

Use the full returned library_proposal:UUID. Its validator receipt is a separate library_validation:UUID. Queue success is not validation success. Report dispatch failures and retry only when explicitly retryable. Publication requires the unchanged proposal and a trusted matching receipt with source and currency checks. Ordinary clients cannot grant verification or currency clearance.

Read back publication and retained revisions. File arrival, an HTTP 200, embeddings and record counts do not establish legal accuracy. Report concrete missing source, pinpoint or currency checks without blanket warnings across the surfaces.

## Case Bible originals

Permanent legal home: b2://salem-data/archive/casevault/KnowledgeBase/legal/. Final case law, benchbooks and reference data belong beneath that home as complete units with sidecars and working internal links. ZIP recovery originals are preserved separately. Every local iteration remains unchanged; compare actual content before selecting working versions.

Direct links must identify provider, bucket, object key, provider version, source-byte SHA-256 and placement receipt. A physical file hash differs from the complete shared-record version. Legacy source.path and r2_path alone do not prove the B2 original exists or opens.

Two-way synchronization is owner-approved: Case Bible file additions and changes update the shared library, and Family Court/Workdesk edits write back to the permanent B2 file. Implementation is underway and not yet deployed. Reuse the existing catalog, version-pinned acquisition and tracked Temporal Activities. Never present a scoped legal-prefix listing as a complete whole-bucket generation. Changes require citation revalidation; conflicts retain both versions.

## Timeline and graph context

Keep court-set hearings, deadlines, orders and court events distinct from narrated master events, messages and exhibits. Tag lanes in court/master/merged views. Events, messages and exhibits retain both occurred_at and known_at; never collapse the knowledge horizon into event time. Reuse shared graph/factor links instead of duplicating records.

## Imports, exports and tests

Inspect imports, retain originals and export affected records before bulk changes. Idempotence requires exact IDs and versions, not unconditional UPSERT. Never run the legacy packaged-content loader over current edited references; its writes can bypass the revision lifecycle.

Bulk hashing, extraction, transfer, import and database tests run on the VPS with tracked workflows or explicitly isolated test stores. Source bytes and private payloads stay out of Temporal history and Git. Parse secrets with a regex; never source a secrets file or print credentials. Tests never write production case records.

Read mcp-app/README-store.md for native module/build details, and verify operational claims against current source. Historical embedded-store or child-redaction instructions there are superseded by the owner-approved shared-store and full-private-context behavior above. Check actual availability and read back results before claiming any surface is updated.
