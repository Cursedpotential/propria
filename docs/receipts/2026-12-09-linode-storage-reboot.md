# Linode storage reboot verification — 2026-12-09

## Result

**Passed at 2026-12-09 20:26:59 UTC** after the coordinated host reboot. [Machine-readable receipt](2026-12-09-linode-storage-reboot.json) preserves both the initial cold-start observations and the successful focused follow-up.

- Host: `linode-propria`
- Kernel: `7.0.0-44-generic`
- Boot ID: `64342255-e50d-4221-8225-3d694b39c316`
- No mount configuration, service configuration, credentials, application data, or backup objects were changed during verification.

This completes the reboot check for the application-facing shared mount tree documented in [host storage](../../modules/Probata/probata/deploy/linode/host/README.md).

## Persistent block volume

`/data` is mounted from `/dev/sdc` as **ext4**, with the expected UUID:

```text
3a28121c-8c50-4ddc-9b4e-ba3ca7ffb2f1
```

The active mount and the persistent `/etc/fstab` entry both match that UUID and filesystem type. `data.mount` is active. At the initial 20:23:08 UTC check, the volume had **39,528,378,368 bytes available**, approximately **36.81 GiB**.

## Native cloud mounts and boot ordering

| Mount | Convenience alias | Source | Post-reboot state |
|---|---|---|---|
| `/srv/openlist/b2/salem-data` | `/mnt/b2` | `b2:salem-data` | Active, enabled, shared |
| `/srv/openlist/gdrive` | `/mnt/gdrive` | `gdrive:` | Active, enabled, shared |
| `/srv/openlist/linode/main` | `/mnt/object` | `object:main` | Active, enabled, shared |

All three mountpoints are real `fuse.rclone` filesystems under the shared tree. Their convenience symlinks point to the expected mountpoints. Each native mount unit requires and starts after `data.mount`.

Docker is active. Its effective dependencies require `/data`, request all three cloud mount units, and order Docker after the data mount and those units.

## Actual mounted reads

| Provider | Read performed | Result |
|---|---|---|
| B2 | Existing Cell manifest, read through the mounted filesystem | 1,875 bytes; expected SHA-256; 43.39 seconds on first access |
| Google Drive | Root directory listing through the mounted filesystem | 61 entries; successful follow-up took 0.03 seconds |
| Chicago object storage | Migration backup directory listing and full supplemental manifest read | Seven backup directories; 5,326-byte complete manifest; expected SHA-256; 9.95 seconds |

B2 manifest SHA-256:

```text
4a78234d1d52b9fd2e8db3316a0f3c486ceba878f1608e35bcd928a05b2ef8cb
```

Chicago supplemental manifest SHA-256:

```text
ec4ddbdccfc31b6f6370a66210b79ef7e36e0bf3ed767c71bd3203c08efb0e4c
```

The Chicago read used the existing supplemental backup prefix `backups/propria/linode-20261209/supplemental-apps-20261209T194015Z`. No canary object was written and no backup was regenerated.

## Application mount propagation

Both running consumers of the full shared tree were inspected:

- `propria-platform-api`
- `propria-proffer-worker`

Each has the expected `rslave` bind. Their live mount namespaces contain all three nested cloud filesystems with the correct source names, `fuse.rclone` type, and slave propagation master tags. The applications therefore see the actual mounted providers inside their own namespaces.

## Initial cold-start delay

The initial probe began at 20:23:08 UTC while Docker was still starting. Docker's process started at 20:21:41 UTC and reached active state at **20:24:46 UTC**.

The first Drive root read exceeded its 20-second deadline. Its probe was sent SIGKILL and initially remained pending in the FUSE request; the bounded follow-up confirmed that process had exited. The Drive unit stayed active. The later root listing completed in 0.03 seconds.

No manual storage restart, remount, credential change, or timeout change was used. The initial partial result is retained rather than discarded. These observations establish the successful final state without attributing the initial delay to an unproven provider cause.

## Private evidence

Both timestamped evidence files are retained under `/data/probata/migration-20261209/storage/`:

- `post-reboot-20261209T202400Z.json`
- `post-reboot-followup-20261209T202659Z.json`

The public JSON combines those results and records that no configuration change or new backup occurred during this acceptance check.
