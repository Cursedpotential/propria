# Linode authentication recovery backup

2026-12-09 UTC · [Stele TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308)

The sealed Logto and LiteLLM recovery bundle with source cutoff `2026-12-09T14:46:27Z` has one verified off-host copy. It was copied directly from Linode to the existing private Chicago Object Storage bucket.

| Field | Verified value |
|---|---|
| Linode source | `/data/probata/migration/linode-20261209/auth-routing-final-20261209T144600Z/` |
| S3 endpoint | `https://us-ord-10.linodeobjects.com` |
| Bucket and prefix | `main/backups/propria/linode-20261209/auth-routing-final-20261209T144600Z/` |
| Final inventory | 21 objects, including `SHA256SUMS`, totaling 3,203,615 bytes |
| SHA-256 of `SHA256SUMS` | `6a7e179e3e6ccd21aa476966275c34350b784b092943ab977420ea3e2305e5bd` |

Before the copy, the bucket ACL granted only its owner full control. The bucket had no bucket policy, denied anonymous listing, and the authenticated check found zero objects at the exact destination prefix. The copy requested private object ACLs and preserved existing objects.

Each of the 20 payload objects was read back with a size limit and verified against the sealed manifest before uploading `SHA256SUMS`. A second verification matched the final 21-object inventory, lengths and SHA-256 digests. Anonymous object requests for `SHA256SUMS` and both database dumps returned HTTP 403.

For recovery, retrieve only the recorded prefix with an authorized credential, verify the manifest digest above, and run `sha256sum -c SHA256SUMS` from the recovered bundle directory before using any file.
