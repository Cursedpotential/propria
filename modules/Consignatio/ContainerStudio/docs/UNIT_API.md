# Platform Unit Interface v1

All units are **source-preserving and provider-neutral**. Container Studio produces data you can navigate in Intake and Probata without re-ingesting the original ZIP or message record. Embedded and hosted modes return the **same Unit API**.

## Stable entity paths

- `GET /api/containers` — complete logical container summaries, including provider and account-scope evidence.
- `GET /api/containers/{container_id}` — container record and original member paths.
- `GET /api/packages?container_id=...` — provider-specific inner packages with stable IDs; a package may point into JSON records.
- `GET /api/packages/{package_id}` and `/manifest` — exact package members/representation and portable JSON manifest.
- `GET /api/roster` — deduplicated counterparts for bulk triage, no message bodies.
- `GET /api/findings` — unresolved expected refs with scoped provenance.
- `POST /api/triage` — human-approved Keep/Exclude/Review/Priority/Pending changes. Package selection is independent across representations; source files are not modified.
- `GET /api/units/{container_id}/bundle?kept_only=true` — **versioned platform handoff bundle**: full container, kept package records, source member links and graph relationships, unresolved findings, original source-return pointers.
- `POST /api/platform/stage/{container_id}` — add a bundle hash + content to a local durable outbox. This **does not** publish to PostgreSQL.
- `GET /api/platform/outbox` — inspect pending/acknowledged revisions without exposing private bundle payloads.
- `GET /api/settings` — mode, namespace and safe status; credentials and on-disk paths never leave the API.
- `GET /api/scan-roots`, `POST /api/scans` — only pre-authorized local folder roots, no arbitrary file path scans from web UI.

The API is suitable for an internal Propria reader/adapter through the trusted platform network and gateway. Start on `127.0.0.1` for standalone; when exposing a remote instance, enforce the platform's access policy at the reverse proxy. Do not expose the unauthenticated API to the public internet.

## Unit bundle shape

```json
{
  "contract": "container-studio.unit/v1",
  "schema_version": "1.0.0",
  "namespace": "container_studio",
  "database": "workspace",
  "container": {"id": "container_...", "members": ["original.zip", "original.txt"]},
  "packages": [{"id": "pkg_...", "kind": "human_conversation", "group_key": "counterpart", "members": [{"uri": "...", "record_pointer": null}]}],
  "occurrences": [{"uri": "...", "role": "container_source", "path": "..."}],
  "findings": [],
  "relationships": [],
  "publication_policy": "selected_packages_only",
  "source_files_modified": false
}
```

All IDs come from local source discovery and **must be preserved when mapping into PG**. A future platform importer should maintain a mapping `(origin, source_container_id, source_package_id) <-> platform_unit_id`, retain original URI/ZIP entry/JSON pointer for source-return, and import package relationships into its navigation model. Do not coalesce HTML and JSON source occurrences simply because they overlap. The container includes unselected source occurrences; package publication filters only the *inner selected packages*.

## Platform publication

A transport plugin expects the platform owner to configure a real `CS_PLATFORM_IMPORT_URL`. Container Studio will **not guess an Intake or Probata endpoint or PostgreSQL table schema**. The plugin submits:

- HTTP `POST`, `Content-Type: application/json`
- Header `X-Unit-Contract: container-studio.unit/v1`
- Header `Idempotency-Key: <outbox_id>`
- Header `X-Unit-Bundle-SHA256: <sha256>`
- JSON body `{ "bundle_hash": "<sha256>", "bundle": <versioned_unit_bundle> }`

The receiving platform must validate provenance, preserve stable source IDs, perform an idempotent upsert against its approved PG catalog API, and return:

```json
{ "bundle_hash": "<same sha256>", "platform_record_id": "<accepted platform unit key>", "revision": "<platform version>" }
```

Only then does local state become `acknowledged`. Until the platform importer exists, use explicit JSON export and local staging; **no direct platform writes are claimed**. Example dispatch:

```shell
export CS_PLATFORM_IMPORT_URL='https://your-approved-platform-ingest-endpoint'
export CS_PLATFORM_TOKEN='secret-from-runtime'
container-studio platform publish --outbox-id <id>          # dry-run
container-studio platform publish --outbox-id <id> --apply   # explicit POST
```

Changing between embedded and hosted SurrealDB is independent of PG publication. PostgreSQL wire protocol is not a mechanism for automatically copying Surreal graph state into PostgreSQL.
