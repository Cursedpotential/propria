# Seafile metadata on the Linode Object Storage mount

Session: `01a1e504-2443-74e2-bf4c-3c57a81257b0`. [TASK-327](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-327).

| Field | State |
|---|---|
| DEAD | Coolify rejected the attempted environment substitution in a Compose volume source. The deployed configuration references a named Docker volume. |
| PIVOTED | Seafile's commits and filesystem objects use the existing Linode Object Storage drive. |
| RULINGS | [Use the mounted filesystem and preserve local capacity](../decisions/2026-12-11-google-drive-source-recovery.md). |
| UNCOMMITTED | No remaining changes from the metadata cutover. The primary checkout has concurrent changes outside this scope. |
| BLOCKED ON OWNER | None for the deployed metadata cutover. |

## Deployment and verification

- Coolify deployment `djn2iahlirfw5wppji6whbrd` finished at `ad307efd9` on the existing Seafile Pro 13.0.32 app. The container mounts `commits` and `fs` from two subpaths of the named volume `propria-seafile-metadata`. Its host device is `/srv/openlist/linode/main/seafile-metadata`. Inside the container, both metadata paths report a FUSE filesystem. The file-block path reports the local filesystem.
- Copied all five original commit and filesystem metadata objects without overwriting local contents. The final check ran with Seafile stopped. Direct reads from Linode Object Storage matched all 1,794 bytes. Local originals are still available at their previous host paths.
- The authenticated Seafile API returned the same library inventory before and after deployment. It listed and downloaded the existing 188-byte deployment receipt. SHA-256 matched before and after, `39a8d7278209ccdf12de62a0eca1429a873a644bb197546c3487b3f051a1d92b`.

## Remaining work

The Linux SeaDrive host mounts and the real file reopen from inside the MCP runtime remain queued. The Filestash gateway and Seafile file-block placement are separate pending checks. [Storage and mount queue](../URGENT-TODO.md)
