# Container Studio move verification, 2026-12-16

- DEAD — Reporting copy and membership alone as a completed move.
- PIVOTED — Review checks the active Drive account's removal rights. An inaccessible original stops the operation before adoption.
- RULINGS — See [Studio placement](../../modules/Consignatio/ContainerStudio/docs/contracts/adoption-and-placement.md) step 4.
- UNCOMMITTED — The shared checkout has unrelated work and is behind origin/main. Publish reviewed paths from the remote main tree without resetting the checkout.
- BLOCKED ON OWNER — None for the verified move. The current Drive grant cannot trash other owners' copies.

## Objective and evidence

TASK-20. Run Browse → Review → Apply in Workbench. Verify source and destination versions, metadata and audit independently.

Workbench f7bc00350 and API f4e2aeb58, deployment z3ebdrrmlm0eocgqfebjxx5o. A shared XML failed permission review before Apply. An owned XML went into a new Cell from the same Workbench draft. Receipt 60026df80a0b13cb4816bde42fa39ee8. One source-removal record, exact version in Trash, previous path absent, streamed SHA-256 equal, package.yaml and manifest.json readable. The unselected shared copy was still active. A concurrent Surreal forwarder cutover briefly interrupted the Cell list. The eight previous Cells and Package counts matched before Apply.

## Limits and resumption

The live exercise covers managed Drive. Linode and interrupted multi-member recovery were not exercised. Historical retained sources have not been swept. Inspect Studio placement_publication, placement_relocation and placement_source_removal by plan before considering any historic reconciliation. Processing records from backups is a separate workflow.

Engram conv_8WsEOqP2kbxAcPgyGbFx-

## Second transfer and Browse

Workbench 5f8501ac2, deployment ekki5bbrsuedaaki2ai8mlpf. Release 3f41acfb6 interrupted the second request. The Cell still held only the first Package. Resume Apply on the preserved draft completed exactly once with receipt de59d4c99338fd617d42e73a7c75759f. One removal audit entry verified, exact original in Trash, old path absent, independently streamed destination SHA-256 matched. Workbench displayed both 1-of-1 confirmations. The second UI requested fresh folder data, but Studio returned a stale file for an empty mount. Commit 0b667fd89 removes the five-minute cache and connects managed Drive listing to the same provider as placement.

## Final readback

Deployment wkua1npy5jqicnufkwviz7d9 at 0b667fd89. Studio returned zero entries for the previous folder, two Packages plus .CELL in the Cell home and both unselected shared files in their original folder. Fresh Workbench Browse showed the expanded source empty. Open Package showed two Packages and two files. The XML preview reopened on page 1 of 7 from its new revision. The manual Package viewer title still uses the membership kind "unresolved", separate from its chosen format and verified placement. No third transfer was made after the folder-reader deployment.
