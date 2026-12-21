# Wasabi and attached storage · December 21, 2026

- DEAD — The expired Google Drive grant no longer serves the active vault.
- PIVOTED — Keep the existing Seafile library and Filestash gateway alias. Use the Wasabi S3 profile behind that alias. Google Drive remains the source of the bulk transfer.
- RULINGS — Matt requested the attached volume for runtime state, Wasabi for Seafile and Filestash, a concurrent bulk transfer and byte-count verification. Google Drive mirroring is deferred.
- UNCOMMITTED — Production credentials, private inventories and the move ledger remain outside Git. The shared checkout has concurrent edits.
- BLOCKED ON OWNER — No interaction is required for the running desktop copy. A new authorization would enable direct server transfer.

## Main server

The attached volume now backs /var/lib/containerd, /var/lib/docker, /data/probata and /root/.cache/propria-build. On December 21 the final stopped sync matched 33,347,544,767, 318,962,033, 2,182,232,051 and 1,401,370,677 regular-file bytes respectively. The four bind mounts are in fstab. Install the same propria-control-storage.conf drop-in for both containerd and Docker. The Seafile metadata unit points to the existing attached metadata tree. Keep the older Docker dependency for Coolify as well.

The ledger under migration-ledger/20261221-control on the attached volume retains mount settings and before/after service names. Docker stopped at 12:21:45 UTC and all 25 containers returned by 12:25:29. The original disk paths were retired after verification. Usage fell from 64% to 14%. To move back, stop writers and copy current state to an adequately sized target before changing any mounts. The previous system directories are no longer a current copy.

## Seafile and Filestash

The live Filestash native S3 connection retains the seafile-blocks alias. Holdings exposes Wasabi through a separate studio prefix. The user-facing folder is initially empty. Coolify Holdings job ju9mchxovothzf4iw68zpksq restarted only Holdings. Authenticated listing opened all eight roots and the new folder. Broker source e3d4c846c.

The running Seafile gateway read the selected 495,086-byte block and accepted a real missing 2,512-byte block with matching readback. Workbench returned the exact 775-character quote, both neighbors and the 110-turn original on the same version. The bulk copy is independent of these checks. The initial Drive Desktop inventory contains 8,789 files and 56,190,247,199 bytes. Four native block names acquired a PDF extension in the desktop view. They have been placed under their required bare block IDs. Check the completed count and byte total by library before describing all files as available. Preserve the original Drive folder. Avoid database or package re-registration.
