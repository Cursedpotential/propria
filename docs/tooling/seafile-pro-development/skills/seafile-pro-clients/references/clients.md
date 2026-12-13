# FUSE, WebDAV and sync clients

## FUSE choices

Use Seaf-FUSE for server-side read-only traversal on Linux. Start with the FUSE extension chapter for the pinned release. The host must provide FUSE, the container must see /dev/fuse and have the capabilities specified in the vendor's Docker example, and the target path and mount propagation must match how the host will consume it. Put this in the controlled Seafile deployment only when server-side traversal is required. Inspect the exact flags and mountpoint before running the release-provided seaf-fuse script. Check with findmnt and a read/hash of a representative file. Verify which libraries are exposed, whether encrypted libraries are omitted, and whether the host sees the mount after a container restart. Use the documented unmount before stopping or relocating it. For general account-scoped remote filesystem access use SeaDrive, including the vendor's Linux CLI where appropriate. Document client cache, read/write semantics and permissions separately. Test a small sync against a disposable library before attaching production files.

## WebDAV

Edit persistent `seafdav.conf` per the Docker guide. For the usual /seafdav endpoint validate DAV enablement, the configured share name and the release's forwarding path and port. Restart the affected service when required. Connect by HTTPS with a supported DAV credential for the account. For accounts using SSO or 2FA check the release's DAV secret option. Keep credentials in the client secret store. Test PROPFIND Depth 0 and 1, upload, download and rename in a test library, then verify a denied path. A successful browser GET does not test DAV verbs. Diagnose 401 from the auth layer, 405 from routing or verb handling and 413/timeout from proxy limits. Use the web UI or sync/Drive clients for workflows better served by native history and sync semantics.

- [Seaf-FUSE](https://manual.seafile.com/13.0/extension/fuse/)
- [SeafDAV](https://manual.seafile.com/13.0/extension/webdav/)
- [SeaDrive and sync clients](https://www.seafile.com/en/download/)

## Docker FUSE settings extracted from the manual

The vendor example binds host `/opt/seafile-fuse` to `/seafile-fuse` with `rshared` propagation, and runs the Seafile service with privileged mode plus `SYS_ADMIN`. Review that privilege change before applying this variant. From the installed Seafile server directory, use `./seaf-fuse.sh start /seafile-fuse` and verify both container and host views. Keep FUSE optional when using exclusively account-scoped clients.

For a shared application filesystem path, configure [host mounts on the tailnet](tailnet-mounts.md).
