# Holdings Spacedrive runtime

## Managed native runtime

Stage `sd-cli`, `sd-daemon`, and `sd-server` from the same successful `build.sh` run in a dedicated artifact directory on the deployment host. Copy this release’s `Dockerfile.runtime` and `runtime.sh` into that directory. Record `sha256sum sd-cli sd-daemon sd-server > SHA256SUMS` there and compare the hashes with the build receipt. Set `SPACEDRIVE_ARTIFACT_CONTEXT` to the directory’s absolute host path, readable by the Coolify deployment user. Set `SPACEDRIVE_RUNTIME_BASE` to a pinned Debian-compatible image that can run the compiled artifacts. Coolify builds the image as part of starting the managed service. The Dockerfile checks all three hashes and invokes each executable without opening state, including checking for the managed daemon flag.

Use `compose.yaml` in the managed deployment. Set `SPACEDRIVE_IMAGE` to a unique local tag for this release. The daemon’s build produces that tag, and the web server uses the same local image. Set `SPACEDRIVE_UID` and `SPACEDRIVE_GID` to the service’s non-root numeric state owner. Set `SPACEDRIVE_STATE_DIR` to the complete, persistent local state from the current daemon. During cutover, wait for the old daemon to shut down before making the final state copy. Preserve the device identity, device key, encrypted secrets, libraries and indexes. For mount-backed sources, supply an explicit managed Compose override with each authorized provider mount on `spacedrive-daemon`. Keep the source's saved target path and its approved access mode.

Set `SPACEDRIVE_HTTP_PORT` to the internal native HTTP port and `SPACEDRIVE_HTTP_PUBLISHED_PORT` to the host loopback admin port. The daemon RPC and mount share stay inside the shared namespace. Set `SPACEDRIVE_AUTH_FILE` to a private file readable by the native service UID with one Basic `username:password` pair. Keep managed credentials outside the image build context.

Set `SPACEDRIVE_PROXY_IMAGE` to the pinned oauth2-proxy v7.15.6 image reference. Set `SPACEDRIVE_PROXY_HTTP_PORT` to its internal HTTP port, `SPACEDRIVE_PROXY_PUBLISHED_PORT` to its host port, and `SPACEDRIVE_PROXY_BIND_IP` to the observed host binding. For node HTTPS through Tailscale Serve, bind the owner proxy to `127.0.0.1` and point Serve at that host port. The owner route serves the native UI and its RPC, event, and preview paths from one HTTPS origin.

Provide the private Logto OIDC configuration at `SPACEDRIVE_PROXY_CONFIG_FILE` and the single verified owner email in `SPACEDRIVE_PROXY_ALLOWED_EMAILS_FILE`. Use this allowlist as the only email authorization rule. Both files must be readable by the proxy image's user. The configuration uses the dedicated Logto client ID and secret, issuer URL, `openid profile email` scope, a secure cookie secret, the owner HTTPS URL with `/oauth2/callback` as the redirect URL, and `basic_auth_password`. Use the owner's exact verified Logto email and that same upstream password in `SPACEDRIVE_AUTH_FILE`. After Logto authentication, the proxy supplies native Basic credentials from the verified email and managed password. The native server retains Basic authentication on its loopback admin port.

Set `SPACEDRIVE_HOLDINGS_URL` to the existing owner gateway base, `http://100.91.190.107:9495/v1/holdings/owner-gateway` on ovh-files. Set `SPACEDRIVE_HOLDINGS_TOKEN_FILE` to the managed gateway token file, readable by the native server UID. The native server forwards Holdings search and metadata requests through its authenticated routes. The existing gateway determines the owner scope, and the token stays in the server. Daemon and native HTTP readiness continue to check Spacedrive RPC independently of catalog availability.

The daemon starts with `--no-default-sources`. The server requires that daemon to answer an authenticated ping before it binds HTTP. The server health check confirms the same ping through the protected native HTTP `/rpc` route. Verify the owner can list and open an authorized file in the native UI and that anonymous ingress is denied.

## Retained mount-backed verification

The mount-backed fixture verification used the Linux x86-64 nightly from `upstream-revision`. Verify both retained artifacts with `sha256sum -c /path/to/nightly-linux-x86_64.sha256` in their artifact directory, then install them under the binary names `sd` and `sd-daemon`. The upstream nightly tag rolls forward. An artifact downloaded from that tag must match the checksums here before use.

Launch `sd-daemon --data-dir "$state" --no-default-sources` with a persistent local state directory and private runtime access. Track each registered fixture mount with `sd --data-dir "$state" sources track "$mount" --in-library`. Use an approved read-only mount per scoped provider root. Keep directory metadata, indexes and the daemon RPC secret on local storage. Bind and authorize public access through the Holdings integration layer, with raw daemon RPC and MCP kept private.

## Live verification on the existing VPS

The fixture is the retained public `holdings-evaluation-task24-20261128-51cebd16bb/package` on B2 and Drive. Run the following with both read-only fixture directories mounted and tracked. Repeat after restarting the daemon and compare source IDs and results.

```sh
python3 verify-mounted-fixture.py \
    --cli "$sd" --data-dir "$state" --device-slug "$device_slug" \
    --b2-root "$b2_fixture_mount" --drive-root "$drive_fixture_mount"
```

On November 28, 2026 the pinned daemon searched both real mounts and returned `docs/README.md` for the body term `indexing` with no pending files. Each mount had the same three paths and 19,454,693 verified bytes. An actual Spacedrive HTTP request returned status 206 with the expected bytes at offsets 4096–4351 on each mount. Both registered source IDs and search results survived restart. The daemon used 92.7–116.6 MiB RSS and 5.1 MiB state for the two fixture roots and one local scratch root. These measurements apply to the fixture.

## File operations and identity

| Operation | Integration evidence and boundary |
| --- | --- |
| `sources.list`, `sources.list_records`, `search.content` | Use persisted source and record IDs as vendor references. Link through the Holdings source registry to the canonical provider object and version. Scope every call to an authorized root. |
| `files.stream_url` | Can serve mounted paths with a local device slug. Keep the returned loopback URL internal and authorize any public read against the Holdings provider/version reference. |
| `files.copy` | Track the destination before planning. CLI `file copy --dry-run` returns a proposed plan with source revisions. The live mount-to-VPS copy used streaming and checksum verification, preserved all three paths, and completed job `ea86ead6-fb92-4fa8-9b76-b1e3acf8c0fd`. Full destination hashes matched both providers. |
| `jobs.info`, `jobs.get_copy_metadata`, `jobs.journal`, `jobs.resume` | Use the vendor job UUID to correlate activity with the Holdings workflow. The live directory copy journal reported the directory effect. In a second bounded run, job `171cb155-fe75-4522-b181-b56d161e03bf` acknowledged pause and then reported `completed`, even though the journal and destination were empty. Resume returned `success: false` with shell exit 0. Use the verified rclone replay path for interrupted transfers and publish package completeness from independent member verification and the existing Temporal/PG receipt path. |
| `files.duplicates` | Returned zero groups for the two providers with one copy per source. Upstream seeds candidates from duplicates inside each source. Spacedrive sampled identity is candidate evidence. The mounted fixture independently produced three cross-provider pairs with compatible full SHA-256 and byte length, supplied to Lane A for reconciliation. |

The VPS stock rclone v1.60.1 left an incomplete file at the final filename after SIGINT on a local target. The publisher-checksummed Linux x86-64 v1.70.3 package passed the same real-fixture drill with `copy --checksum --immutable` and temp-file behavior. SIGINT exited 130 and left the previously verified manifest without a final archive. Replay verified every member and retained the seed inode. A second replay kept all three inodes. A same-size conflict exited 6 and preserved the conflicting bytes. For this tested local transport, install v1.70.3 in the job runtime and retain its temporary-file behavior. The verified archive SHA-256 is `7d69057e69385f6514a9684c7eaa424d972096b130284bb34dd967c4ed4f9dad`. Provider-target replay and package publication through Holdings require their own acceptance.

## Native providers

Run `bash build.sh /path/to/isolated/pinned/upstream-checkout` on the devbox with the upstream Rust and Linux prerequisites, Node.js with `npx`, and the pinned Bun (`1.3.4`) directly on `PATH`. The recipe applies the release patches for Drive OAuth, cloud-volume retention, managed daemon startup, native cloud browsing and navigation, and authenticated Holdings search. It installs the locked JavaScript workspace and builds `sd-cli`, `sd-daemon`, and `sd-server` for Linux x86-64. The upstream server build compiles `apps/web` and embeds it into `sd-server`. The recipe prints SHA-256 hashes for all three source-built binaries. The archived nightly hashes apply to the original, unpatched binaries.

Persistent Drive attachments now take the refresh token and OAuth client credentials. The shared backend selects refresh mode for older saved records that also contain an access token. The access-token-only backend mode remains usable for ephemeral callers. Restore uses the originally saved root, including the default-root case, so the display identifier `root` does not become a folder selector. Native acceptance requires a live attach, default and explicit roots, list/range read and daemon restart with the managed provider credentials.

The combined VPS validation build passed those checks for both Drive roots. The default-root attachment received a stale cached access token alongside managed refresh credentials, while the explicit-root attachment omitted the access token. Both saved source IDs survived restart and both native grants listed the three fixture members and returned the expected 256 bytes. One immediate restart hit a local database lock. A fresh launch after the lock released restored the same saved state.

At the unpatched upstream pin, `files.directory_listing` returns an empty result for a Cloud path and the viewer's `share_path` declines that path before any OpenDAL read. On the VPS, native S3 attachment and scoped `sources.list_records` returned all three public B2 records. The existing grant-based `list_dir` and `read` tools provided the expected listing and 256 range bytes immediately after a restart. A request outside the granted prefix returned HTTP 403. The release patch uses the registered cloud backend for native directory listing and the daemon's existing DAV range transport for previews. Authenticated browser listing and file-open acceptance on the managed release remain pending.

The operating-system volume refresh then removed the restored cloud volume and the same grant read path failed. The retention patch keeps credential-backed cloud registrations through that refresh. With both patches built, the B2 grant listed the same fixture and returned the expected range after restart and 27 seconds of subsequent runtime, past the previous 22.7-second removal window. An out-of-scope path returned HTTP 403 and an unauthenticated request returned HTTP 401. The retained mount-backed verification used the existing provider gateway and read-only FUSE mounts.
