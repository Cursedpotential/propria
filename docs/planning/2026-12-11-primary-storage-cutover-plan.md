# Modular Primary Storage Configuration & Google Drive Cutover (2026-12-11)

## Goal

Eliminate hardcoded `"b2"` / `"salem-data"` / vault-prefix assumptions across Consignatio and Probata so **one modular environment configuration** switches the entire application cleanly between Google Drive (in-process Drive v3 adapter), Linode Object Storage, Backblaze B2, or Cloudflare R2 without code edits or extra proxy services.

## Architecture Summary

| Layer | Storage Backend | Adapter / Transport |
|---|---|---|
| **Python Platform API / Container Studio / Intake / Workbench** | Primary bulk & Vault: **Google Drive** (configurable via `PROPRIA_PRIMARY_STORAGE_SCHEME=gdrive`) | Single in-process Google Drive v3 adapter (`casebible_index/gdrive_store.py`) selected transparently via `casebible_index.object_store.configured_credentials()` and `open_object_store()` |
| **Go Proffer Worker (`engine`)** | Primary bulk & Vault: **Google Drive** (configurable via `PROPRIA_PRIMARY_STORAGE_SCHEME=gdrive`) | Single in-process Google Drive v3 client (`engine/acquisition/gdrive.go`) + shared config package (`engine/objectstores/primary.go`) |
| **Fast Operational S3 (SurrealDB `global://`, DuckLake Parquet, Browser Presigned Multipart Uploads)** | **Linode Object Storage** (`https://us-ord-10.linodeobjects.com`, bucket `main`) | Standard S3 via `OBJECT_STORES_JSON["linode"]` / `PROPRIA_UPLOAD_STORAGE_*` / `DUCKDB_ELT_B2_CREDENTIALS_FILE` |
| **Human File Manager & Universal Storage MCP** | **Filestash** (`propria-filestash:8334`, behind Logto) | Points at Google Drive + Linode Object Storage (replaces dead B2) |

---

## Modular Environment Variables (Single Source of Truth)

All variables default to legacy `b2` / `salem-data` when unset so existing tests and historical references remain backwards-compatible.

| Variable | Default | Google Drive + Linode Profile |
|---|---|---|
| `PROPRIA_PRIMARY_STORAGE_SCHEME` | `b2` | `gdrive` |
| `PROPRIA_PRIMARY_STORAGE_BUCKET` | `salem-data` (falls back to `CS_SOURCE_BUCKET`) | `<GDRIVE_BUCKET_NAME>` (e.g. `salem85-drive`) |
| `CS_SOURCE_BUCKET` | `salem-data` | `<GDRIVE_BUCKET_NAME>` |
| `PROPRIA_PRIMARY_STORAGE_HOME_PREFIX` | `vault/propria-containers/` | `vault/propria-containers/` |
| `PROPRIA_PRIMARY_STORAGE_SOURCE_PREFIXES` | `archive/,consignatio/` | `*` |
| `PROPRIA_PRIMARY_STORAGE_VOLUME_NAME` | `casevault.placement.vault` | `casevault.placement.vault` |
| `PROPRIA_PRIMARY_STORAGE_VOLUME_ROOT` | `s3://<bucket>/vault` | `s3://<GDRIVE_BUCKET_NAME>/vault` (must match Unity external volume `storage_location`) |
| `PROPRIA_UPLOAD_STORAGE_SCHEME` | falls back to `PROPRIA_PRIMARY_STORAGE_SCHEME` | `linode` (recommended for browser presigned multipart uploads) |
| `PROPRIA_UPLOAD_STORAGE_BUCKET` | falls back to `PROPRIA_PRIMARY_STORAGE_BUCKET` | `main` |

---

## Credential File Formats (Mounted Read-Only, Never Committed)

### 1. Google Drive OAuth JSON (`/data/probata/secrets/gdrive/oauth.json` → `/run/secrets/gdrive/oauth.json`)
Accepted identically by both Python (`GDriveCredentials.from_document`) and Go (`LoadGDriveConfigFile`):
```json
{
  "type": "gdrive_oauth",
  "client_id": "<GOOGLE_OAUTH_CLIENT_ID>",
  "client_secret": "<GOOGLE_OAUTH_CLIENT_SECRET>",
  "refresh_token": "<GOOGLE_OAUTH_REFRESH_TOKEN>",
  "root_folder_id": "root"
}
```
*(Note: Google Cloud nested `{"installed": {...}}` / `{"web": {...}}` client JSON and rclone token JSON formats are also supported. Use a dedicated personal Google Cloud OAuth client rather than a shared public OAuth app to avoid upload `rateLimitExceeded`.)*

### 2. Linode Object Storage S3 JSON (`/data/probata/secrets/linode-object/main.json` → `/run/secrets/linode-object/main.json`)
```json
{
  "endpoint_url": "https://us-ord-10.linodeobjects.com",
  "region": "us-ord-10",
  "access_key_id": "<LINODE_OBJECT_ACCESS_KEY>",
  "secret_access_key": "<LINODE_OBJECT_SECRET_KEY>",
  "buckets": ["main"]
}
```

---

## Linode Service Env Profiles

### A. `platform-api` (`/data/probata/secrets/platform-api/runtime.env`)
```dotenv
PROPRIA_PRIMARY_STORAGE_SCHEME=gdrive
PROPRIA_PRIMARY_STORAGE_BUCKET=salem85-drive
CS_SOURCE_BUCKET=salem85-drive
PROPRIA_PRIMARY_STORAGE_HOME_PREFIX=vault/propria-containers/
PROPRIA_PRIMARY_STORAGE_SOURCE_PREFIXES=*
PROPRIA_PRIMARY_STORAGE_VOLUME_NAME=casevault.placement.vault
PROPRIA_PRIMARY_STORAGE_VOLUME_ROOT=s3://salem85-drive/vault

# Browser presigned multipart uploads land on fast Linode Object Storage
PROPRIA_UPLOAD_STORAGE_SCHEME=linode
PROPRIA_UPLOAD_STORAGE_BUCKET=main

# Keep INTAKE_OBJECT_STORE_CREDENTIALS unset so OBJECT_STORES_JSON routes per scheme
OBJECT_STORES_JSON={"gdrive":"/run/secrets/gdrive/oauth.json","linode":"/run/secrets/linode-object/main.json"}
SOURCE_ROOTS_JSON=[{"id":"gdrive-vault","label":"Google Drive / Vault","url":"gdrive://salem85-drive/"},{"id":"linode-main","label":"Linode Object Storage / main","url":"linode://main/"}]

CS_SCAN_ROOTS_JSON={"gdrive":"/srv/openlist/gdrive/*","linode":"/srv/openlist/linode/main/*","openlist":"/srv/openlist/*"}
CS_SUPERINDEX_PREFIXES_JSON={"gdrive":"","linode":""}
CS_MOUNT_ALIASES_JSON={}
CS_RETIRED_KEY_PREFIXES_JSON={}

PROPRIA_PLACEMENT_UNITY_URL=http://unitycatalog:8080
SEARCH_UNITY_URL=http://unitycatalog:8080/api/2.1/unity-catalog
SEARCH_B2_KEY_FILE=/run/secrets/linode-object/main.json
```

### B. `proffer-worker` (`/data/probata/secrets/linode-core/proffer-worker.env`)
```dotenv
PROPRIA_PRIMARY_STORAGE_SCHEME=gdrive
PROPRIA_PRIMARY_STORAGE_BUCKET=salem85-drive
CS_SOURCE_BUCKET=salem85-drive
PROPRIA_PRIMARY_STORAGE_HOME_PREFIX=vault/propria-containers/
PROPRIA_PRIMARY_STORAGE_SOURCE_PREFIXES=*
PROPRIA_PRIMARY_STORAGE_VOLUME_NAME=casevault.placement.vault
PROPRIA_PRIMARY_STORAGE_VOLUME_ROOT=s3://salem85-drive/vault

PROPRIA_UPLOAD_STORAGE_SCHEME=linode
PROPRIA_UPLOAD_STORAGE_BUCKET=main

OBJECT_STORES_JSON={"gdrive":"/run/secrets/gdrive/oauth.json","linode":"/run/secrets/linode-object/main.json"}
SOURCE_ROOTS_JSON=[{"id":"gdrive-vault","label":"Google Drive / Vault","url":"gdrive://salem85-drive/"},{"id":"linode-main","label":"Linode Object Storage / main","url":"linode://main/"}]
INTAKE_DISCOVERY_OBJECT_STORE=gdrive://salem85-drive

CS_SCAN_ROOTS_JSON={"gdrive":"/srv/openlist/gdrive/*","linode":"/srv/openlist/linode/main/*","openlist":"/srv/openlist/*"}
CS_SUPERINDEX_PREFIXES_JSON={"gdrive":"","linode":""}
CS_MOUNT_ALIASES_JSON={}
CS_RETIRED_KEY_PREFIXES_JSON={}
PROPRIA_PLACEMENT_UNITY_URL=http://unitycatalog:8080

SMSRAW_BUCKET=salem85-drive
SOURCE_PLACEMENT_BUCKET=salem85-drive
SOURCE_PLACEMENT_PREFIX=archive/casevault/SourceCorpus

# Entrypoint S3 fallback creds (used for Linode S3 operational tasks)
PRIMARY_STORAGE_ENDPOINT=https://us-ord-10.linodeobjects.com
PRIMARY_STORAGE_REGION=us-ord-10
PRIMARY_STORAGE_ACCESS_KEY_ID=<LINODE_OBJECT_ACCESS_KEY>
PRIMARY_STORAGE_SECRET_ACCESS_KEY=<LINODE_OBJECT_SECRET_KEY>
```

### C. `holdings` (`/data/probata/secrets/linode-holdings/holdings.env`)
```dotenv
# Mount /data/probata/secrets/linode-object/main.json -> /run/secrets/duckdb-elt-object.json
DUCKDB_ELT_B2_CREDENTIALS_FILE=/run/secrets/duckdb-elt-object.json
DUCKDB_ELT_B2_BUCKETS=main
HOLDINGS_DATA_PATH=s3://main/holdings/ducklake
```

---

## Verification Checklist (VPS Devbox Only)

1. `ContainerStudio`: `pytest tests/test_primary_storage_config.py tests/test_locations.py tests/test_placement_plan.py tests/test_placement_engine.py`
2. `Intake`: `pytest tests/test_gdrive_store.py tests/test_elt_rows_gdrive.py tests/test_streaming_and_object_store.py tests/test_shared_placement.py`
3. `Workbench API`: `pytest tests/test_analysis_read.py`
4. `Probata Engine (Go)`: `go test ./objectstores/... ./acquisition/... ./sourceplacementconfig/... ./studioproposal/... ./approvedgraphqueryflow/... ./proffer/...`
5. Live Linode verification after rebuilding `platform-api` and `proffer-worker`:
   - `GET /api/analysis/projections` returns HTTP 200 (`available: false` or populated projections, zero 502)
   - `GET /api/intermediate/containers/<chats_id>/overview` returns HTTP 200 (zero 503)
   - Container Studio pin → Apply (`.PACK/` created on Drive with exact `<fileId>:<headRevisionId>`) → Proffer readback verified.
