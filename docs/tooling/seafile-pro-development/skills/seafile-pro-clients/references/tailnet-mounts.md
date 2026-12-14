# Seafile access from Hetzner and Linode

Run one Seafile Pro origin. Point both VPS hosts to the same origin over Tailscale. Use an existing internal hostname with working TLS and Seafile client auth. Use the origin URL both hosts actually resolve. A browser login proxy that presents an HTML sign-in to a service client is the wrong path for its Seafile credentials. Verify that API-issued upload/download links use an address both VPS hosts can reach.

| App needs | Connection |
| --- | --- |
| A path for documents, media or batch jobs | Mount on the VPS with rclone's native Seafile backend, then bind-mount the host path into the container |
| Search, metadata, shares or intentional writes | Direct Seafile API using its existing access model |
| The app has built-in WebDAV | Configure its tailnet HTTPS URL ending in /seafdav/ |
| Server-local inspection of libraries | Seaf-FUSE on the Seafile server, where its read-only behavior fits |

## Host mount

Use a host mount on each VPS with path-based consumers. Suggested common path is `/mnt/seafile` on each host with its own local cache. Select a library or subfolder appropriate for the apps. Use the same Seafile access rights the consumers need. Use `rclone config` with the `seafile` remote type, or WebDAV if the app or selected authentication calls for it. Verify `rclone lsf seafile:<library>` against the actual Seafile endpoint before starting the mount. Keep the actual remote configuration managed as a host secret.

Example layout for a root-owned host service. Substitute the existing config, binary path and actual approved library name. The standard FUSE `--allow-other` option lets app container UIDs access the host mount through Docker. Set Linux directory permissions and Docker mount placement to match the intended app access.

```ini
[Unit]
Description=Seafile application mount
Wants=network-online.target tailscaled.service
After=network-online.target tailscaled.service

[Service]
Type=notify
ExecStart=/usr/bin/rclone mount seafile:LIBRARY /mnt/seafile --config=/etc/rclone/seafile.conf --cache-dir=/var/cache/rclone/seafile --vfs-cache-mode=full --allow-other
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Create the mountpoint and cache on each host and run the service there. Size the VFS cache to the app's file and write volume. Wait for `findmnt --mountpoint /mnt/seafile` before starting apps that need the mount. Bind `/mnt/seafile` to the actual container path. If the app must see a host mount that is reattached without restarting the container, configure propagation on the host parent and use an `rslave` bind, then test remount visibility. A container started before the host mount can otherwise see an empty directory. Use each VPS's local cache directory, with no shared cache between simultaneous mounts.

With a writable mount, rclone uploads buffered changes after close and the write-back interval. Confirm output through the other VPS or the API. For applications that need atomic publishing or routinely write the same files from both VPS hosts, use explicit Seafile uploads and app-level coordination. Keep databases, indexes that require POSIX locking, and hot scratch on local storage. Bind the mounted Seafile file view, never the underlying internal storage object tree.

## Acceptance

1. On each host, resolve the tailnet route and verify TLS, library listing and a representative download.
2. Confirm the bind mount inside an actual consumer container on each VPS.
3. Run create/read/rename through a writable consumer in a test folder. Confirm the result from the other VPS and through Seafile. Repeat in the other direction with a different file.
4. Restart the mount and consumer to verify boot ordering and directory visibility. Check recovery from a brief backend outage with the cache intact.
5. Record the origin hostname, library, consumer mount paths and result. ContextForge remains the AI MCP entry point. The data mount goes directly over the tailnet.

- [rclone Seafile backend](https://rclone.org/seafile/)
- [rclone mount and systemd](https://rclone.org/commands/rclone_mount/)
- [Seafile WebDAV](https://manual.seafile.com/13.0/extension/webdav/)
- [Seafile server-side FUSE](https://manual.seafile.com/13.0/extension/fuse/)
- [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
