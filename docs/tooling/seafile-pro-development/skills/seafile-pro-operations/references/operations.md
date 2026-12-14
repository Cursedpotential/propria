# Server management and acceptance

| Stage | Acceptance evidence |
| --- | --- |
| Core | Actual Pro version, HTTPS login, browser and API upload/download, range and large upload, correct file hash, restart reaches the same library. |
| Search | Filename and indexed content can be distinguished, index catches changes, unauthorized results are excluded, state or rebuild demonstrated. |
| Metadata | Property persists and filters, object and DB state are included in restore design. |
| Office | DOCX, XLSX and PPTX edit and reopen with latest contents. Read-only access cannot edit. |
| Previews | Representative image, PDF and video succeed through HTTPS. |
| Storage | Each test library resolves to intended backend, hash downloads match and existing source remains reconciled. |
| Clients | DAV property/read/write and restart checks, SeaDrive or Seaf-FUSE visibility and read-only mount behavior as applicable. |
| Recovery | Consistent backup inventory and documented, verified restore, with health checks after restart. |

On the host inspect `docker compose ps`, per-service recent logs and filesystem capacity. Correlate the browser or client request with proxy and component logs. Record patch, component, route, elapsed time, request ID when available and file/library test ID. Use the vendor admin API for supported user, library and share management. Use system admin UI to corroborate settings and service state. Separate library trash, history retention, quota, antivirus and audit settings from physical garbage collection. Apply retention only after checking intended recovery. Read the version's GC dry-run and offline/online rules before scheduling maintenance. Run integrity check mode before considering repair and record affected repositories.

Back up the three application databases defined by the active deployment plus relevant add-on data, persistent configuration and the complete object layout at a consistent point. Include metadata store, Office/SeaDoc state when applicable and the search rebuild plan. Preserve secrets by reference to the existing secret store. Document the order for quiescing writes, capturing DB and object state, verifying backup health and restoring configuration and app services. Validate in the authorized recovery workflow before relying on backups. An image rollback alone cannot undo schema migrations.

Use patch notes before every upgrade. Verify prerequisites and sequence by major version, preserve a rollback point, apply vendor migration steps and rerun acceptance. Treat 14.0 migration as a separate planned upgrade from 13.0. Check release notes for archive, webhook, SSO, full-text, permissions and observed security fixes before enabling version-specific behavior. Document available optional Pro features in the feature register with deployment, deferred or unsupported status and a corresponding source.

- [Administration](https://manual.seafile.com/13.0/administration/)
- [Pro upgrade changelog](https://plus.seafile.com/wiki/publish/seafile-wiki/v5D5/)
