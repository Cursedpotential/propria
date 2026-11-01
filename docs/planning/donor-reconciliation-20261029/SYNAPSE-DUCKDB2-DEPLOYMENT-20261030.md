# Dedicated DuckDB 2.0 and hosted SurrealDB deployment — 2026-10-30

Owner scope: move retained DuckDB extraction out of PostgreSQL into a dedicated system, preserve parser output, orchestrate with Temporal, and persist extraction results in hosted SurrealDB rather than beside source originals.

## Released source

- Dedicated DuckDB: `a6d4c4073d0641e66190af8a06ea771d81b57ab5`, application `6xjiaoeqy5czdag6dkltdixr`, successful deployment `rwjrzpqqhxpg33jgbkw2x5ft`. Live engine 2.0.0; HTTP extraction port 9495 and native Quack port 9494 on the existing ovh-files tailnet.
- Go Temporal worker: `c6aafd0924a54a675fa022594cef04e5dadd88bd`, application `d24bb9eoo47qtw9eq1xc6u64`, successful deployment `69puakdixg6vjz1ogz68xp3h`.
- Backend storage fix: `7e82c1b36f846f49b7f1f4991e72c66e09790c09`, application `f12skzwshwp85b1k4lbgm0pp`, deployment `br8shdcumkm50mgmha8q7wdv`. Terminal deployment and full acceptance recorded below when finished. Release incorporates concurrent WebDAV changes through parent `6eaea34e224f627db81e3adcb18092258f355da7`.

## Behavior and preservation

Go `DuckDBContextWorkflow` invokes `duckdb_extract_context_activity`, then independent `duckdb_verify_context_activity` on the existing superindex queue. Workflow history carries references and receipts. The Activity opens the exact original B2 provider version, sends bytes to the dedicated retained-template service, and writes complete native output columns into hosted SurrealDB `intake/workspaces` context records. Originals remain unchanged. Derived extraction output is not written beside originals. Service-owned staging is distinct from source storage.

Eleven templates are exported from the existing Go SQL renderer without replacing parsers: ChatGPT current and legacy, Claude, CSV, NDJSON, SMS XML, iMessage text, Facebook Messenger JSON and HTML, generic HTML and plain text. DuckDB 2.0 enables the existing single-arrow lambda compatibility setting. Every raw output column survives alongside parsed convenience fields and source/version/ordinal locators.

A live Surreal roundtrip exposed SDK NONE conversion omitting explicit nested null object properties. Storage now retains canonical JSON text alongside queryable object projections; reads use the canonical encoding. Matching-digest retries may supplement a missing encoding, never overwrite conflicting immutable content. The verification digest remains strict.

## Verification receipts

- Dedicated live parser suite: all eleven variants passed. ChatGPT all-shapes fixture reconstructed the complete original JSON from eleven native rows: five envelopes, four parsed, one unknown, one malformed. Claude positive fixtures preserved native source rows; invalid generic-role/malformed-message fixtures retained their rejection behavior.
- Isolated hosted Surreal lossless readback: eleven records; exact expected digest `9d24d29a2ab8af58e6082e9b621615b8d087fe87aa77747f0fbc1a9dc291eb72` recovered from retained native output. No weakened comparisons.
- Focused regression suite: 26 tests passed across context store, source API and Synapse context, including nested null properties and exact replay.
- Earlier deployed Synapse projection/readback passed with two grounded assertions, explicit native parent, independent cold read, retry reuse, wrong-actor 404, DEV-write 409 and unauthenticated 401. This did not run model extraction.
- Machine-local test scripts and full receipts: `.local/synapse-deploy-20261030/`. Synthetic fixtures only; source/version references remain in private operational receipts.

## Scope limits

This release adds the dedicated context ELT path and hosted storage. It preserves old PostgreSQL data and compatibility call sites; it does not claim all historical PG extraction callers have been migrated. Workbench UI wiring and the full donor Synapse model/retrieval/tool suite are separate from this verified backend increment. No evidence promotion or paid model processing was performed.

Byline: Codex, 2026-10-30. Tests and live readback distinguish source readiness, deployment and user acceptance.

## Final deployed acceptance

Deployment `br8shdcumkm50mgmha8q7wdv` finished. Backend container `superindex-f12skzwshwp85b1k4lbgm0pp-20261030T142226` was healthy; its worker was running. Actual HTTP API and Temporal acceptance passed against this deployment for plain text (one record) and ChatGPT (eleven records). Both histories scheduled the extraction Activity followed by the independent verification Activity. Both cold-reopened all native columns from hosted `intake/workspaces`, preserved exact provider versions and reused repeat publication. ChatGPT reconstruction equalled the complete original JSON. No extraction sidecar output was written. The deliberately malformed native-decoder fixture retained its existing 422 behavior, while dedicated retained ELT preserved its unknown/malformed slots.

The Synapse acceptance was repeated successfully against the final backend: original bytes unchanged, two assertions, independent readback, retry reuse and actor/mode/auth checks. Full receipts are `duckdb-surreal-proof.json`, `duckdb-parser-proof.json`, and `synapse-proof.json` under the machine-local receipt directory above.
