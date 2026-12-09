# Linode host storage

This is the storage configuration verified on `linode-propria` on December 9, 2026.

| Mount | Backing storage | Service |
| --- | --- | --- |
| `/data` | 100 GiB Linode Block Storage volume `store` (ID `19681527`). The persistent device path is `/dev/disk/by-id/scsi-0Linode_Volume_store`, observed as `/dev/sdc`. | `data.mount`, generated from `/etc/fstab` |
| `/mnt/gdrive` | `gdrive:`, My Drive for `matt.salem85@gmail.com`. Verified root ID `0AIo7sH_1WKoOUk9PVA` and quota of 5 TiB. | [`propria-gdrive.service`](propria-gdrive.service) |
| `/mnt/object` | `object:main`, Linode bucket `main` at `https://us-ord-10.linodeobjects.com`. | [`propria-object.service`](propria-object.service) |

The block device was initialized as ext4 and had 97.9 GiB available at verification. Persistent application paths are under `/data/probata` and `/data/consignatio`. The live fstab entry is:

```fstab
UUID=3a28121c-8c50-4ddc-9b4e-ba3ca7ffb2f1 /data ext4 defaults,noatime,nofail,x-systemd.device-timeout=30s 0 2
```

Both units are installed in `/etc/systemd/system`, start after `network-online.target` and depend on `/data`. The Drive remote uses `/etc/rclone/gdrive.conf`. The S3 remote uses `/etc/rclone/object.conf`, provider `Other` and `no_check_bucket = true`. Both files are owned by `root:root` with mode `0600`. Both rclone processes run as root and mount with `--allow-other --umask 022`.

Each mount uses a VFS write cache on the volume at `/data/.rclone-cache/gdrive` or `/data/.rclone-cache/object`. The 2 GiB target is soft. Open files may keep the cache above that target until the files close and eviction runs. Each cache is checked every 30 seconds with a maximum age of one hour.

SurrealDB Cell storage continues to use the `salem-data` Backblaze B2 bucket and its existing file locators.

## Verify the live mounts

```bash
for path in /data /mnt/gdrive /mnt/object; do
  findmnt -M "$path" -o TARGET,SOURCE,FSTYPE
done
systemctl is-active data.mount propria-gdrive.service propria-object.service
systemctl is-enabled propria-gdrive.service propria-object.service
sudo stat -c '%U:%G %a %n' /etc/rclone/gdrive.conf /etc/rclone/object.conf
```

Both cloud units were active and enabled. Each mount wrote a 64 KiB test file. The FUSE mount and provider returned the same 512 bytes at offset 4096. The test files were removed through the mounts, and provider listings confirmed their absence.

Google Drive returned intermittent `403 rateLimitExceeded` responses with the default rclone OAuth client. The pre-reboot Drive canary passed after retries in about 61 seconds.

## Reboot verification

On December 9, boot `d31a1f90-366b-4ca5-8107-52d805bb74d0` restored all three mounts. Docker was active with `data.mount` in both its `Requires` and `After` dependencies.

The first post-reboot direct Drive listing returned `403 rateLimitExceeded`. The first mounted directory probe remained blocked in FUSE past its requested 24-second timeout and exited after about 148 seconds. The direct provider listing succeeded at `14:35:58Z`, and a FUSE root listing succeeded at `14:36:09Z`. Both diagnostic processes exited. Google rejected the saved custom OAuth client with HTTP 401 `deleted_client`. The active mount recovered with its existing configuration. [Verification receipt](verification.json)
