# Linode host storage

Drive and Linode Object Storage are the active cloud mounts. Applications use the shared storage layer. The host supplies its mounts under `/srv/openlist`. Historical provider keys remain provenance only.

| Application-facing mount | Host convenience alias | Backing storage | Service |
| --- | --- | --- | --- |
| `/data` | — | 100 GiB Linode Block Storage volume `store` (ID `19681527`), ext4 UUID `3a28121c-8c50-4ddc-9b4e-ba3ca7ffb2f1` | `data.mount`, from `/etc/fstab` |
| `/srv/openlist/gdrive` | `/mnt/gdrive` | Registered Salem85 Drive. Exclude managed blocks from intake. | [propria-gdrive.service](propria-gdrive.service) |
| `/srv/openlist/linode/main` | `/mnt/object` | `object:main` at `https://us-ord-10.linodeobjects.com` | [propria-object.service](propria-object.service) |

The `/mnt` aliases resolve to the mounted providers. The host propagates the child mounts into the existing `rslave` container binds. Bare directories on the system disk must stay empty and write-protected, including during a provider outage.

The persistent block-device path is `/dev/disk/by-id/scsi-0Linode_Volume_store`, observed as `/dev/sdc`. Application files remain under `/data/probata` and `/data/consignatio`. The live fstab entry is:

```fstab
UUID=3a28121c-8c50-4ddc-9b4e-ba3ca7ffb2f1 /data ext4 defaults,noatime,nofail,x-systemd.device-timeout=30s 0 2
```

## Native mount configuration

The two enabled provider units start after the network and require `/data`. Drive resolves its protected configuration in `/run/propria-gdrive` at startup. The object mount uses `/etc/rclone/object.conf`. Never route retired locators by replacing their bucket or path prefix. Resolve an exact version through the provider broker.

Each mount runs with `--allow-other --umask 022` and a VFS write cache under `/data/.rclone-cache/<provider>`. Each cache has a soft 2 GiB target, one-hour maximum age and 30-second eviction checks. Open files can exceed the soft limit until they close. These mounts do not copy the full corpus onto the block volume.

[The Docker drop-in](docker-requires-data.conf) requires the block mount and orders Docker after the Drive and Linode Object Storage services. Failed provider access must remain visible to its caller.

Seafile uses the external Docker volume `propria-seafile-metadata`. This volume uses the local driver as a filesystem bind of `/srv/openlist/linode/main/seafile-metadata`. Its `commits` and `fs` subdirectories are mounted into Seafile's existing metadata paths. When restoring the host, verify that the Object Storage mount and both subdirectories are present before recreating the volume or deploying Seafile. [Live cutover receipt](../../../../../../docs/handoffs/HANDOFF-2026-12-15-seafile-mounted-metadata.md)

## Verification

```bash
for path in /data /srv/openlist/gdrive /srv/openlist/linode/main; do
  findmnt -M "$path" -o TARGET,SOURCE,FSTYPE,PROPAGATION
done
systemctl is-active data.mount propria-gdrive.service propria-object.service
systemctl is-enabled propria-gdrive.service propria-object.service
sudo stat -c '%U:%G %a %n' /run/propria-gdrive/gdrive.conf /etc/rclone/object.conf
```

Before exposing the parent to applications, verify the underlying directories contain no local payloads. The protected paths are the parent, `gdrive`, `linode` and `linode/main`. Inspect the bare filesystem with a **nonrecursive bind in a private mount namespace**. Set the ext4 immutable bit only on those bare directories. Never apply attributes through a live cloud mount. Remove that attribute on the bare parent before deliberately adding a new provider. Reapply protection and verify both active mounts from the API and worker after the change.

The [December 9 receipt](../../../../../../docs/receipts/2026-12-09-linode-storage-reboot.md) and [mount-tree-verification.json](mount-tree-verification.json) describe historical topology. Use the current drop-in for startup.

The earlier Drive/Chicago acceptance wrote and removed one 64 KiB canary per provider and matched 512 range bytes at offset 4096 against the provider. Their local write caches were empty before relocating the mountpoints into the shared tree; provider credentials were unchanged. Earlier acceptance and reboot evidence remain in [verification.json](verification.json).

## Reboot and provider limitations

The first full reboot at 14:28 UTC verified the original `/mnt/gdrive` and `/mnt/object` mounts, the ext4 volume, and Docker's data ordering. After installing the shared tree and restoring the applications, a second controlled reboot around 20:22 UTC returned on kernel `7.0.0-44-generic`, boot ID `64342255-e50d-4221-8225-3d694b39c316`. The current shared tree and its application mount propagation passed the post-reboot checks above.

Google Drive previously returned intermittent `403 rateLimitExceeded` with the default rclone OAuth client. Its first FUSE directory probe after the earlier reboot took about 148 seconds, then recovered; the later 17:38 UTC root read succeeded in 1.23 seconds. The saved alternate OAuth client returns `401 deleted_client` and was not substituted.

The second reboot also had an initial cold-start delay. At 20:23:08 UTC, Docker was still starting and the first Drive root read exceeded its 20-second deadline. Docker reached active state at 20:24:46 UTC; the pending read probe exited, and the focused 20:26:59 UTC follow-up listed Drive in 0.03 seconds. No manual storage restart, remount, credential change, or timeout change was needed. The receipt retains the initial partial result and the successful follow-up without assigning an unproven provider cause.
