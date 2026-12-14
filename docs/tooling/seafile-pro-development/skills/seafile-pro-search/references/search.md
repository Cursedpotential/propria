# SeaSearch and metadata

Use matching SeaSearch and metadata-server Compose fragments from the selected manual and list them in `COMPOSE_FILE` using the active Compose separator. On 13.0 follow the Pro SeaSearch chapter to select the backend in the active configuration and provision shared authentication. Configure persistent index storage and use the internal service DNS address. On 14.0 the Docker Pro template defaults to SeaSearch and uses `ENABLE_SEARCH`, `SEARCH_ENGINE`, `SEASEARCH_URL` and `SEASEARCH_TOKEN`. Keep explicit environment settings consistent with the release-generated config. Start with one search backend. Use the release's supported full-text indexing configuration and extraction prerequisites.

Use the matching metadata-server fragment and its persistent mount, internal URL and application JWT contract. Set the release-specific metadata enablement settings. The 14.0 template documents `MD_STORAGE_TYPE` / `S3_MD_BUCKET` for metadata and `SS_STORAGE_TYPE` / `S3_SS_BUCKET` for SeaSearch. Confirm whether each service writes locally or to S3. Library object placement is a separate decision. In a sample library enable the metadata view, create a typed property, attach it to a file and verify it survives restart and can be filtered. Test index freshness after create/update/rename/delete, filename-only versus full text and permission filtering. Use a unique string inside a supported Office or text file. A scanned PDF without an OCR text layer needs a separate OCR workflow.

If indexing stalls, record the exact image, service reachability, token match, indexer status and per-file extraction result. Reindex only when the release's documented command and scope are understood. Treat the index as derived data and record the supported rebuild procedure. Retain metadata state in backups.

- [SeaSearch 13](https://manual.seafile.com/13.0/setup/use_seasearch/)
- [SeaSearch 14](https://manual.seafile.com/14.0/setup/use_seasearch/)
- [Metadata server 13](https://manual.seafile.com/13.0/extension/metadata-server/)
- [Metadata server 14](https://manual.seafile.com/14.0/extension/metadata-server/)

## 13.0 settings extracted from the manual

Use `[SEASEARCH]` with `enabled = true`, `seasearch_url = http://seasearch:4080`, `seasearch_token`, and `index_office_pdf = true` for Office/PDF full text. The token is the Base64-encoded SeaSearch admin username and password joined by a colon. Handle it like the original password. Disable the Elasticsearch indexer under `[INDEX FILES]` when switching to SeaSearch. Add `md-server.yml`, configure `ENABLE_METADATA_MANAGEMENT = True` and `METADATA_SERVER_URL = 'http://seafile-md-server:8084'` in Seahub, and enable extended properties on the test library. Retain `md-data` with other persistent state for the default local metadata layout.
