# Filestash and Seafile migration

## DEAD
SeaSearch superseded. The former local storage class has been removed.

## PIVOTED
Elasticsearch 8 provides search. Seafile stores blocks via signed Filestash S3 on Drive. Linode stores commit and filesystem metadata. Dragonfly remains the cache.

## RULINGS
Use the existing Filestash connection for the destinations. Keep Seafile paths and revision identities usable after migration. See Engram conv_dX1MCoqI-w0gNMNwP9Isi.

## UNCOMMITTED
Shared checkout edits left intact. Published from the latest remote main with a separate index.

## BLOCKED ON OWNER
None identified.

## Objective and verified state
Seafile deploy db7c2ff24 finished. All 3 repository mappings including the system template use cells as the sole class. Retired 16 verified old objects (6,173 bytes) via native removal with per-object ledger. Post-removal readback passed for Operations including a historical revision, Filestash DAV, SeaDrive write to Drive with SHA-256 match and full text search. External Studio Packages are outside this migration. Workbench calls Package still displays Unresolved and old B2 wording. Preserve existing IDs and resolve managed reads through the shared storage adapter. Engram conv_dX1MCoqI-w0gNMNwP9Isi.

Coolify deployment nesk8iyjr2beowuel6zh7k0k. Operations retained its ID and head until the new migration receipt was added through SeaDrive. Filestash initially missed the new file during sync and subsequently returned its exact contents. Ledger in the persistent Seafile shared volume under propria-ledger. The WebDAV secret was rotated and existing DAV clients may require refresh.

## References and resumption
See [settings review](../receipts/2026-12-16-seahub-settings.md) and commits c8457eec3, 429d2fdc3 and db7c2ff24. TASK-68, TASK-327 and TASK-330. Trace Studio placement and reader resolution before any external data move. Verify an actual Package and its sidecars in Workbench and confirm the move receipt. Keep internal block paths out of source discovery.
