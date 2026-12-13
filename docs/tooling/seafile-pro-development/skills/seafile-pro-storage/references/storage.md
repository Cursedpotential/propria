# Storage placement, consolidation and migration

| Goal | Supported approach |
| --- | --- |
| Combine capacity across endpoints | Configure Pro multiple storage backends. Each library lives wholly on one backend. The database stores the library-to-backend mapping. |
| Move an existing library or retire a backend | Use release-supported library reassignment or backend migration where documented for that layout. Confirm per-library versus whole-backend scope before invoking it. |
| Merge libraries or ingest data from B2, Drive or existing mounts | Access source files through the supported provider or existing read mount. Import them at the Seafile file/library layer via a supported workflow, recording conflicts and provenance. |
| Native S3-compatible storage | Use the Pro native object backend and separate the commit, filesystem and block stores as documented. Validate provider endpoint, Signature V4, TLS, addressing style, permissions and request behavior. |
| Existing mounted storage | Treat an existing B2, Drive or object mount as a source or exchange path. Use a supported native backend for Seafile's active object store. |

Record stable storage IDs, backend type, default class and library placement before the first import. Use filesystem or confirmed S3-compatible service for this environment. Preserve references to standalone source data. Consider cold placement by library instead of trying to stripe one library across providers. Confirm that the chosen patch supports the desired placement policy and provider capabilities.

For a backend migration, snapshot database and Seafile data/config at the same point, inventory libraries and object classes, and prepare destination configuration in a mounted persistent location accessible from the container. Use the documented `migrate.sh` sequence from the selected release. The 13.0 guide calls for stopping Seafile writes and requires SigV4 for S3 migration. Preserve existing source until counts, sampled downloads and hashes, versions, permissions, restore behavior and placement mapping pass. For a rollback restore config and database consistent with the pre-migration objects. A later rollback after writes requires a separate plan for those writes.

For file-level merging, enumerate per-source paths, size and hashes when available. Generate a read-only collision report. Resolve identical content via hashes, preserve distinct same-name versions with an explicit naming or library decision, and verify fully staged data before importing. Record what an import preserves, including whether source version history, ACLs and timestamps are transferred. Use server-to-server streaming. Keep the source authoritative until reconciliation is complete.

- [Multiple storage backends](https://manual.seafile.com/13.0/setup/setup_with_multiple_storage_backends/)
- [Data migration](https://manual.seafile.com/13.0/setup/migrate_backends_data/)
- [14.0 multiple backends](https://manual.seafile.com/14.0/setup/setup_with_multiple_storage_backends/)

## Storage class configuration and a scoped move

Set `enable_storage_classes = true` and `storage_classes_file` in `[storage]` in `seafile.conf`. Use the container path to the JSON file, typically under `/shared/seafile/conf`. Define unique `storage_id` values and the default `is_default` class, then set `ENABLE_STORAGE_CLASSES = True` in Seahub. For manual owner selection, use `STORAGE_CLASS_MAPPING_POLICY = 'USER_SELECT'`. Policy changes affect placement decisions for new libraries. They do not relocate existing libraries.

The dedicated class-to-class migration tool takes `./migrate-repo.sh LIBRARY_ID SOURCE_STORAGE_ID DESTINATION_STORAGE_ID`. Omitting the library ID expands the scope to all libraries, so keep it explicit for an individual move. Record the pre-move DB mapping and set the upstream-documented `OBJECT_LIST_FILE_PATH` when preserving resumable object manifests. Verify that every moved library can be read before considering any source cleanup. Keep bulk whole-backend `migrate.sh` separate from class consolidation.
