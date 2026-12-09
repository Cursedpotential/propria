# Linode host and kernel acceptance — December 9, 2026

[Stele TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308) · [Machine-readable host evidence](2026-12-09-linode-host-postboot.json) · [Proxy repair evidence](2026-12-09-linode-proxy-address-repair.json)

## Supported kernel and preserved isolation

The existing Ubuntu 24.04 host was upgraded through its normal updates/security repositories using `linux-generic-hwe-24.04=7.0.0-44.44~24.04.1`. The package transaction added 14 packages, upgraded two libraries and removed none. The previous 6.8 kernel remains available. The provider already booted through GRUB2; no Linode boot-profile change, resize, or new instance was required.

The controlled reboot was scheduled at 20:19:48 UTC. The first successful SSH boot check arrived about 139 seconds later. The actual boot ID changed from `d31a1f90-366b-4ca5-8107-52d805bb74d0` to `64342255-e50d-4221-8225-3d694b39c316`.

At 20:30:10 UTC, the running kernel was `7.0.0-44-generic`. Native syscall checks returned Landlock ABI 8 and errata 15, including the required erratum 3 bit. The previous kernel exposed ABI 4. This satisfies the existing local-folder admission; no security check was disabled.

The Holdings broker retained user 10001:10001, `cap_drop: ALL`, and `privileged: false`. Actual native Exchange browse/read passed through the original stored gateway credential after this boot.

## Restart findings and resolution

Docker became active at 20:24:46 UTC. The first Drive read exceeded its bounded deadline, then the pending read exited and the follow-up returned all 61 root entries in 0.03 seconds. B2 and Chicago actual mounted reads also passed. No storage restart, remount, or credential change was needed. [Storage reboot receipt](2026-12-09-linode-storage-reboot.md).

The proxy initially could not start because a dynamically allocated SurrealDB address occupied its old explicit `172.19.0.8` peer. The existing proxy Compose was changed to the verified-free `172.19.255.254`; the API's exact trusted proxy entry changed to `172.19.255.254/32`. Both native Tailscale trust values remain `100.124.0.81/32`. No subnet-wide trust was added and SurrealDB was not interrupted.

The proxy restarted at 20:29:58 with the identical image `sha256:e7db1d52872c35deece0a5094549bd49ff8f63f940b88b92b9fc6a48a80c729a`. Its live configuration is `/data/coolify/proxy/docker-compose.yml`; the original is preserved privately alongside the repair receipt. Keep the exact proxy address and API trust entry aligned during future deployment.

The worker's three automatic cold-boot exits were dependency readiness: PostgreSQL unavailable, Temporal refused connection, then Temporal frontend not ready. It subsequently registered and completed schema setup. The counter was preserved; no OOM was reported. Final poller and data acceptance is recorded in the [core restoration receipt](2026-12-09-linode-core-restoration.md).

## Observed capacity and services

At 20:30:10 UTC:

| Resource | Available |
| --- | ---: |
| Root filesystem |33,128,349,696 bytes |
| 100GB data filesystem |39,525,023,744 bytes |
| Memory reported available |3,338,048 KiB |
| Swap free / total |496,648 / 507,900 KiB |

Twenty-one containers were running. The prepared Logto target was intentionally stopped, since source Logto remains authoritative pending its public DNS approval. Every running container with an explicit Docker healthcheck was healthy; no container reported an OOM kill. Runtime and native-service receipts remain necessary for containers without Docker healthchecks.

Private Filestash HTTPS returned 302 to the original Logto issuer with valid TLS; public-origin access returned 403. Think's post-boot protected MCP returned 25 tools, two hosted graphs and six run graphs, including the saved four-entry/two-edge graph. NIM returned 33 models without inference. The current host is the already-existing 4 vCPU/8 GB Linode; no additional paid resources were purchased.

## Evidence and limits

Private package, boot and original configuration evidence is under `/data/probata/migration-20261209/kernel-hwe/`. Sanitized receipts are committed here. Public Logto and public MCP DNS remain unchanged at their separate automatic approval-review gates. This receipt establishes the private host's observed restart outcome, not those unapproved public cutovers.
