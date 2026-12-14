# Pro feature register

| Feature | Phase-one development coverage |
| --- | --- |
| SeaSearch and Elasticsearch | SeaSearch production design and full text; Elasticsearch remains an upstream-supported alternative when verified with matching templates |
| Metadata and expanded file properties | Native metadata server, persistence, library enablement, filters |
| Office | ONLYOFFICE default; WOPI integration options checked per release; SeaDoc is separate |
| Preview, thumbnail and notification | Purpose-specific routing, optional video preview, verification of queue and real-time updates |
| Native storage | Local and S3-compatible guidance, classification of Ceph/Swift, multiple backends and data movement |
| Server interfaces | Browser/admin, API, WebDAV, SeaDrive, server read-only FUSE |
| Pro safeguards and operations | Access/audit logging, admin permissions, file locking, quotas, history/trash, backup, integrity, GC and patch planning |
| Malware scanning | Upstream Pro topic includes ClamAV integration. For a later enablement, verify virus engine connectivity, scan mode, test signatures in disposable files and the defined detection process. |
| Optional Pro features | Select and explicitly verify library permissions, SSO, notifications, SeaDoc, object storage, archives and webhooks against the chosen version when needed. Archive and webhook additions in the 14.0 beta are references for future upgrade planning. |

- [Auditing](https://manual.seafile.com/13.0/administration/auditing/)
- [Antivirus](https://manual.seafile.com/13.0/extension/virus_scan/)
- [GC](https://manual.seafile.com/13.0/administration/seafile_gc/)
- [Setup](https://manual.seafile.com/13.0/setup/setup_pro_by_docker/)
