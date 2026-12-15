# Linode host storage

This is the compact storage configuration verified on `linode-propria` on December 9, 2026. The application-facing mounts share `/srv/openlist`; no OpenList container is needed to read these three providers.

| Application-facing mount | Host convenience alias | Backing storage | Service |
| --- | --- | --- | --- |
| `/data` | — | 100 GiB Linode Block Storage volume `store` (ID `19681527`), ext4 UUID `3a28121c-8c50-4ddc-9b4e-ba3ca7ffb2f1` | `data.mount`, from `/etc/fstab` |
| `/srv/openlist/b2/salem-data` | `/mnt/b2` | Existing Backblaze B2 `salem-data` bucket; existing object keys and versions remain unchanged | [propria-b2.service](propria-b2.service) |
| `/srv/openlist/gdrive` | `/mnt/gdrive` | `gdrive:`, My Drive for `matt.salem85@gmail.com`; verified root `0AIo7sH_1WKoOUk9PVA`, quota 5 TiB | [propria-gdrive.service](propria-gdrive.service) |
| `/srv/openlist/linode/main` | `/mnt/object` | `object:main` at `https://us-ord-10.linodeobjects.com` | [propria-object.service](propria-object.service) |

The `/mnt` paths are persistent host symlinks to the actual mounts. Applications bind `/srv/openlist:/srv/openlist:rslave`; the actual cloud mountpoints are inside that tree, so the container does not rely on an external symlink target. All three cloud mounts have shared host propagation.

The persistent block-device path is `/dev/disk/by-id/scsi-0Linode_Volume_store`, observed as `/dev/sdc`. Application files remain under `/data/probata` and `/data/consignatio`. The live fstab entry is:

```fstab
UUID=3a28121c-8c50-4ddc-9b4e-ba3ca7ffb2f1 /data ext4 defaults,noatime,nofail,x-systemd.device-timeout=30s 0 2
```

## Native mount configuration

The three enabled units in `/etc/systemd/system` start after the network and require `/data`. Their private configurations are `/etc/rclone/b2.conf`, `gdrive.conf` and `object.conf`, owned by root with mode 0600. The B2 and Chicago S3 remotes use the established `Other` provider and `no_check_bucket = true`. B2's endpoint, region and credentials come from the existing `/data/probata/secrets/casebible-b2.json`; [configure-b2.py](configure-b2.py) generates the private rclone file without printing credentials.

Each mount runs with `--allow-other --umask 022` and a VFS write cache under `/data/.rclone-cache/<provider>`. Each cache has a soft 2 GiB target, one-hour maximum age and 30-second eviction checks. Open files can exceed the soft limit until they close. These mounts do not copy the full corpus onto the block volume.

[The Docker drop-in](docker-requires-data.conf) retains its hard `/data` dependency and orders Docker after the three requested cloud mount services at boot. Adding this ordering did not restart Docker or interrupt running databases.

Seafile uses the external Docker volume `propria-seafile-metadata`. This volume uses the local driver as a filesystem bind of `/srv/openlist/linode/main/seafile-metadata`. Its `commits` and `fs` subdirectories are mounted into Seafile's existing metadata paths. When restoring the host, verify that the Object Storage mount and both subdirectories are present before recreating the volume or deploying Seafile. [Live cutover receipt](../../../../../../docs/handoffs/HANDOFF-2026-12-15-seafile-mounted-metadata.md)

## Verification

```bash
for path in /data /srv/openlist/b2/salem-data /srv/openlist/gdrive /srv/openlist/linode/main; do
  findmnt -M "$path" -o TARGET,SOURCE,FSTYPE,PROPAGATION
done
systemctl is-active data.mount propria-b2.service propria-gdrive.service propria-object.service
systemctl is-enabled propria-b2.service propria-gdrive.service propria-object.service
sudo stat -c '%U:%G %a %n' /etc/rclone/b2.conf /etc/rclone/gdrive.conf /etc/rclone/object.conf
```

The shared tree passed post-reboot verification at **20:26:59 UTC on December 9**. The expected ext4 UUID and fstab matched, all three cloud units were active and enabled with shared host propagation, and Docker retained its required data and cloud mount ordering. Both `propria-platform-api` and `propria-proffer-worker` exposed all three nested cloud filesystems through their `rslave` bindings.

Actual mounted reads passed: B2's 1,875-byte Cell manifest retained SHA-256 `4a78234d1d52b9fd2e8db3316a0f3c486ceba878f1608e35bcd928a05b2ef8cb` (43.39 seconds on first access); Google Drive listed 61 root entries in 0.03 seconds on the successful follow-up; Chicago listed seven migration backup directories and read the complete 5,326-byte supplemental manifest with its saved SHA-256. [Post-reboot receipt and evidence](../../../../../../docs/receipts/2026-12-09-linode-storage-reboot.md). The initial 17:38 UTC shared-tree proof remains in [mount-tree-verification.json](mount-tree-verification.json).

The earlier Drive/Chicago acceptance wrote and removed one 64 KiB canary per provider and matched 512 range bytes at offset 4096 against the provider. Their local write caches were empty before relocating the mountpoints into the shared tree; provider credentials were unchanged. Earlier acceptance and reboot evidence remain in [verification.json](verification.json).

## Reboot and provider limitations

The first full reboot at 14:28 UTC verified the original `/mnt/gdrive` and `/mnt/object` mounts, the ext4 volume, and Docker's data ordering. After installing the shared tree and restoring the applications, a second controlled reboot around 20:22 UTC returned on kernel `7.0.0-44-generic`, boot ID `64342255-e50d-4221-8225-3d694b39c316`. The current shared tree and its application mount propagation passed the post-reboot checks above.

Google Drive previously returned intermittent `403 rateLimitExceeded` with the default rclone OAuth client. Its first FUSE directory probe after the earlier reboot took about 148 seconds, then recovered; the later 17:38 UTC root read succeeded in 1.23 seconds. The saved alternate OAuth client returns `401 deleted_client` and was not substituted.

The second reboot also had an initial cold-start delay. At 20:23:08 UTC, Docker was still starting and the first Drive root read exceeded its 20-second deadline. Docker reached active state at 20:24:46 UTC; the pending read probe exited, and the focused 20:26:59 UTC follow-up listed Drive in 0.03 seconds. No manual storage restart, remount, credential change, or timeout change was needed. The receipt retains the initial partial result and the successful follow-up without assigning an unproven provider cause.
