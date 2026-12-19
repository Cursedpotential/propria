# Hosted connection registry — dynamic database scope

The private hosted adapter reads the operator-managed JSON file named by `GEO_CONNECTIONS_FILE` (or the standard `connections.json` in the service home) on every operation. Do not put secrets or deployed values into distributed packages. The file contains `connections`, `gateway_key_file`, `allowed_hosts`, and `allowed_origins`. Each connection has `profile`, `engine` (surrealdb or dawarich), `endpoint`, `credential_file`, optional `credential_prefix` and, for SurrealDB, `username` plus optional `auth_namespace` and `auth_database`. Secrets remain in protected credential files. For a database-authenticated service configure both auth fields; for an authorized namespace operator configure namespace only; root authentication uses neither. The database server, rather than a plugin allowlist, controls access. No credentials appear in discovery.

`deployments` lists available explicit target names as profile/namespace/database. Use the returned name in connect, query and verify_writes. Do not use the illustrative names from the operation schemas in live calls. Namespace/root operators can create and retire selected databases via database_create and database_retire, using profile, namespace and database. Discover again after creation; no rebuild is required. Ordinary database-scoped credentials cannot create or retire databases. Query writes persist; the selected context is verified and explicit context changes belong to lifecycle operations. A Dawarich endpoint is separate from SurrealDB.

Before replacing a live release, configure this file using the existing managed service credentials and transport settings, run the synthetic regression in qa/test_dynamic_scope.py, run the existing configuration checker regression, and test with a dedicated authenticated isolated namespace and disposable databases. Do not deploy against an unconfigured service or change existing production datasets as part of acceptance. The portable stdio package has no private registry.

## Validation receipt

- Remote runtime Python: 4 synthetic dynamic-scope regression tests passed.
- Existing configuration audit: both historical fixed-target definitions detected; dynamic text schema accepted.
- Disposable SurrealDB 4.0.1 on an isolated Docker network: newly created targets alpha and beta discovered, independently written and read; gamma discovered and written without a rebuild; exact namespace/database readback; all three retired. Disposable instance removed. No production database used.
