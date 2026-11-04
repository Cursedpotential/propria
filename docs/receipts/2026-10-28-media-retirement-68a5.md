# Immich, PhotoPrism and Dawarich — verified backup and reclamation inventory

Byline: Codex, 2026-10-28. Source: direct owner request in chat 01a18259-68a5-7103-b6ea-730084727724; live Coolify and SSH inspection, immutable B2 archive readback.

**Verified application-data candidates: 16,434,597,888 bytes (16.43 GB / 15.31 GiB). Actual reclaimed: 0 bytes.**

| Host | Exact path | Allocated bytes |
|---|---|---:|
| ovh-files | `/data/probata/volumes/immich` | 1,988,308,992 |
| ovh-files | `/data/probata/volumes/photoprism` | 13,458,944,000 |
| ovh-files | `/data/dawarich` | 163,352,576 |
| ovh-app | `/data/probata/volumes/immich/model-cache` | 823,992,320 |

Docker additionally reports 4,090,068,669 unique logical bytes across unused PhotoPrism and MariaDB images on ovh-files; zero container references at inventory. These are not physical filesystem byte guarantees and are excluded from the exact directory total. See docker-images.json for IDs and digests.

Backup: `salem-data/propria/service-retirement/20261028-68a5/`. Main encrypted archive SHA256 `2d8bccd3e79f2c0e4f09820f2e52021a1307672222d761b77c149ef33c705852`. All 173,578 regular files match downloaded/decrypted contents, sizes, modes, uid and gid; no missing members. ovh-app: 55 model-cache files match and 2 service configuration files are preserved; full tar SHA256 matches. B2 receipt/manifest readback also passed.

Source databases are cold filesystem backups. Database startup, application login and library restoration have not been exercised. ACLs/xattrs are archived but not independently compared. The original photos remain in the B2 source mount and are not part of the local removal candidates.

Configuration, secrets, small deployment/recovery records, existing quarantine and the 15,138,816-byte immich-go tool directory are retained and excluded from the stated candidate total. Recovery instructions: RESTORE.md. The decryption key is retained separately in the private Windows .secrets folder and on ovh-files, not in B2.

No removal, relocation, image prune, service restart or production cutover was performed. Same-filesystem quarantine frees no disk space; the report identifies space available for a later owner-controlled removal step.
