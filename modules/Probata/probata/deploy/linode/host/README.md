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

## Verification

```bash
for path in /data /srv/openlist/b2/salem-data /srv/openlist/gdrive /srv/openlist/linode/main; do
  findmnt -M "$path" -o TARGET,SOURCE,FSTYPE,PROPAGATION
done
systemctl is-active data.mount propria-b2.service propria-gdrive.service propria-object.service
systemctl is-enabled propria-b2.service propria-gdrive.service propria-object.service
sudo stat -c '%U:%G %a %n' /etc/rclone/b2.conf /etc/rclone/gdrive.conf /etc/rclone/object.conf
```

At 17:38 UTC on December 9, all three cloud units were active and enabled under the shared tree. B2's real 1,875-byte Cell manifest matched the direct provider read byte-for-byte, SHA-256 `4a78234d1d52b9fd2e8db3316a0f3c486ceba878f1608e35bcd928a05b2ef8cb`. Google Drive listed 61 root entries in 1.23 seconds. The Chicago mount listed the verified auth backup directory. [Current tree verification](mount-tree-verification.json).

The earlier Drive/Chicago acceptance wrote and removed one 64 KiB canary per provider and matched 512 range bytes at offset 4096 against the provider. Their local write caches were empty before relocating the mountpoints into the shared tree; provider credentials were unchanged. Earlier acceptance and reboot evidence remain in [verification.json](verification.json).

## Reboot and provider limitations

A full reboot at 14:28 UTC verified the original `/mnt/gdrive` and `/mnt/object` mounts, the ext4 volume, and Docker's data ordering. The current tree was installed afterward and verified through native service stop/start, actual mounted reads and effective systemd ordering; no second host reboot was performed during application migration.

Google Drive previously returned intermittent `403 rateLimitExceeded` with the default rclone OAuth client. Its first post-reboot FUSE directory probe took about 148 seconds, then recovered. The current tree's root read succeeded in 1.23 seconds. The saved alternate OAuth client returns `401 deleted_client` and was not substituted.
