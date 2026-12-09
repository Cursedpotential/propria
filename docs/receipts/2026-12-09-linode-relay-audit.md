# Linode relay and remaining dependency audit — December 9, 2026

**Post-boot update:** NIM catalog and native Exchange browse/read passed on kernel 7.0.0-44-generic at 20:27:49 UTC. See the [post-boot acceptance receipt](2026-12-09-linode-postboot-auth-workers.md). The earlier local Exchange failure below is retained as pre-boot history.

## Completed local relay restoration

The existing NIM relay is restored inside the current devbox without an additional container or host package change. [Deployment files](../../modules/Probata/probata/deploy/linode/remote-worker/nim-relay/README.md) preserve the original launcher, credential store, upstream, selected profiles/models, and loopback-only binding.

| Check | Result |
| --- | --- |
| Runtime | codex-relay 0.6.0 |
| Exact source binary SHA-256 | `cb77793aa4380f2f1c1ca5caf77541d695a33430180cf68216e25499b09c145f` |
| Restored environment bytes | 22,807,684 |
| Listener | Devbox `127.0.0.1:4446` |
| Running upstream key versus original secret store | Equal, compared privately |
| Non-generating models request | HTTP 200, 33 models |
| Native supervision | `propria-codex-nim-relay.service`, enabled and active |

No inference request was used for acceptance.

## Generated A2A tool URL correction

The prior migration had correctly moved the native gateway, nine MCP tools, three authoritative A2A agent records, and the separate LiteLLM agent record. The final read-only audit found three generated ContextForge tool rows whose URL mirrors still referenced the old host.

At **19:28:08 UTC**, a guarded transaction corrected only those three URL fields:

| Existing tool | Preserved ID | New URL |
| --- | --- | --- |
| `a2a-devbox-worker` | `c333bdb501774a4780ec8e85edccd787` | `http://100.124.0.81:8787/a2a/` |
| `a2a-remote-codex-worker` | `ede6ee52da874225985c34fb7fdf9926` | `http://100.124.0.81:8787/a2a/codex` |
| `a2a-remote-opencode-worker` | `e60ea24fb120447bb0ba675780c60318` | `http://100.124.0.81:8787/a2a/opencode` |

The transaction checked exact names, IDs, old URLs, and a count of three. Every non-URL field compared equal before commit. The registry retained 202 tools and 217 server/tool associations. No task was invoked. Private evidence is in `/data/probata/migration-20261209/nim-relay/generated-a2a-url-receipt.json`.

## Native Holdings acceptance before reboot

Testing used the existing `holdings-read` virtual server, original stored Filestash gateway credential, and stable `svc:filestash` hostname. The verifier used supported native administrator login, then logged out; it did not alter authorization or storage configuration.

| Native tool and sanitized arguments | Observed result |
| --- | --- |
| `holdings-filestash-pwd`, `{}` | HTTP 200, no tool error, current directory `/` |
| `holdings-filestash-ls`, `{"path":"/"}` | HTTP 200, no tool error, six original virtual roots |
| `holdings-filestash-ls`, `{"path":"/B2 Holdings/"}` | HTTP 200, no tool error, 15 existing directories |
| `holdings-filestash-ls`, `{"path":"/B2 Holdings/holdings-task67-transfer-canary/"}` | HTTP 200, no tool error, existing checksum file and three other entries |
| `holdings-filestash-cat`, existing B2 canary `SHA256SUMS` | HTTP 200, no tool error, 177 bytes; exact mounted-object hash match |
| `holdings-filestash-ls`, `{"path":"/Probata exchange/"}` | HTTP 200 transport, `isError=true`, backend unavailable |

At **19:43:44 UTC**, the native file read returned the exact existing object at `/B2 Holdings/holdings-task67-transfer-canary/SHA256SUMS`. Its SHA-256 was `5ba49bd15d8e2ab42818b2ddf142f93c33d954b96ccab4382d153b8e9e438d0a`, matching all 177 bytes independently read through the restored B2 mount. Only byte count and hash were reported; no new test file was created.

This verifies the native remote-storage browse/read path in addition to the earlier catalog API checks. At this pre-boot check, the local exchange path was separately blocked: the primary deployment owner found source data/root-identity restoration work and a host Landlock capability mismatch. Its ABI 8 and erratum 3 requirements were retained. The existing six virtual roots and stored credentials were preserved.

The sanitized receipt is `/data/probata/migration-20261209/nim-relay/native-holdings-acceptance.json`. Reusable native verification scripts are Windows Temp `task308-native-holdings-b2-read.py` and `task308-native-holdings-exchange.py`; they do not contain credentials.

## Read-only kernel compatibility preflight

The target was Ubuntu 24.04.5 running `6.8.0-149-generic`, with only that kernel installed and present in `/boot`. Its observed Landlock ABI was 4. The reported errata mask 13 already includes erratum 3; ABI 8 is the missing capability.

The cached normal `linux-generic-hwe-24.04` candidate was **7.0.0-44.44~24.04.1**, from `noble-updates` and `noble-security`. Ubuntu's [official HWE documentation](https://ubuntu.com/kernel/docs/reference/hwe-kernels/) identifies 7.0 as the supported Ubuntu 24.04.5 HWE kernel. The [Landlock ABI reference](https://landlock.io/rust-landlock/landlock/enum.ABI.html#variant.V8) identifies ABI 8 with Linux 7.0; the [kernel documentation](https://www.kernel.org/doc/html/v7.0/userspace-api/landlock.html#thread-synchronization-abi-8) explains its support for applying policy across existing threads.

The requested `apt-get -s install linux-generic-hwe-24.04` simulation reported **14 additions, 2 upgrades, 0 removals, 84 packages unchanged**. Additions comprised the HWE image/header meta packages, 7.0.0-44 image/modules/headers/tools, ZFS and v4l2loopback modules, `libdebuginfod-common`, `libdebuginfod1t64`, and `libllvm19`. The only upgrades were `libdw1t64` and `libelf1t64`, to `0.190-1.1ubuntu0.2`. Existing 6.8 remained installed. The root filesystem, which also contains `/boot`, had 36 GiB available.

A read-only Linode API check found one existing boot profile, ID `116112086`, using `linode/grub2` and root device `/dev/sda` for instance `113053697`. No provider boot-profile change was needed. This lane did not install or boot a kernel; the deployment owner controls that separate action after active database/archive work finishes. Runtime ABI/errata and native local-file acceptance must be verified after the new kernel is actually booted.

## Read-only audit findings

At the initial audit, Think was a real active OVH-app dependency: `thinking-mcp-scxvgdkfpaf9tqq2nzh5aypv`, image `propria-think:23baf472a2d9`. Its embedded private service host was `think-mcp`, node `n5kBFkWGpC21CNTRL`, address `100.95.85.44`; the protected MCP route responded HTTP 401 without credentials. Its current `/data` and read-only legacy volume were identified. Its exact migration is owned by the primary deployment record; this audit did not mutate Think.

Filestash was also a required backend, rather than merely a UI: the native `/sse` and `/messages` routes on source port 8334 back the existing Holdings tool surface. Its app/auth/private-route migration is recorded separately.

Seven old OpenList REST registrations retain `100.91.190.107:5244`. The later owner ruling uses the direct B2/Drive Holdings broker, so these are stale legacy consumers; incompatible APIs were not silently substituted and OpenList was not resurrected. Two old model-probe tools on port 8030 and one saved Temporal UI canary-status tool on port 8233 are outside the compact restored path.

The enabled `contextforge-docs-mcp`, `surreal-cloud-db`, and `surreal-agent-memory` service registrations still advertise OVH-files backends on ports 8190, 8191, and 8192. Direct read-only connection attempts to all three returned connection refused. They were not classified as verified migrated services or silently retargeted. MemSearch/Milvus remain explicitly deferred.

## Existing Desktop SMB dependency — unavailable at source

A final scoped inspection found the OVH-files Desktop mount absent and its original native mount unit in a failed state (`Result=exit-code`, last inactive December 9 at 16:39:04 UTC). No matching `/etc/fstab` entry exists. This is an existing unavailable capability, not a successful native Desktop restoration.

| Original configuration | Preserved value |
| --- | --- |
| Source unit | `/etc/systemd/system/mnt-holdings\x2ddesktop\x2dbroker.mount` |
| SMB source | `//100.65.61.2/platform-workspace` |
| Mountpoint | `/mnt/holdings-desktop-broker` |
| Filesystem | `cifs` |
| Source credential file | `/root/.smb-desktop` |
| Copied target provider credential | `/data/probata/secrets/holdings/provider/desktop-smb.json`, mode 0400, UID/GID 10001 |
| Ordering | After `network-online.target tailscaled.service`; before `docker.service` |
| Enablement target / timeout | `remote-fs.target` / 15 seconds |

The exact source options are `credentials=/root/.smb-desktop,vers=3.1.1,seal,rw,nodfs,nosuid,nodev,noexec,uid=10001,gid=10001,forceuid,forcegid,file_mode=0600,dir_mode=0700`.

TCP port 445 was reachable from both OVH-files and Linode. The target credential's username, password, and domain matched the original source credential file, compared privately without printing values. This establishes network reachability and preserved credentials; authenticated mount success was not tested.

Linode has no `mount.cifs` helper or installed `cifs-utils`. Restoring this same mount would require the client package, successful authenticated mounting, and validation of the original Desktop root guard/state against the actual SMB mount. A local directory is not a substitute. Per the deployment owner's minimum-restoration decision, no package, mount, workstation share/firewall/ACL, or Desktop guard change was made.

## Resource snapshot

At **18:58 UTC**, before the later Filestash additions, 17 target containers were running. The snapshot included active restoration/archive work and is not a steady-state idle measurement. Host memory available was approximately 1.91 GiB of 7.76 GiB; the roughly 496 MiB swap was almost fully occupied. Load averages were 7.79, 6.10, and 6.06.

| Container purpose | Observed memory | Observed CPU |
| --- | ---: | ---: |
| Platform API / Workbench | 262.4 MiB | 0.22% |
| Existing headless devbox | 379.1 MiB | 0.18% |
| Holdings catalog | 333.6 MiB | 0.02% |
| Holdings provider broker | 55.02 MiB | 0.03% |
| Unity Catalog | 276.7 MiB | 0.37% |
| Docstore | 199 MiB | 0.52% |
| Coolify host agent | 19.56 MiB | 0.04% |
| Shared Traefik ingress | 44.95 MiB | 0.03% |
| Temporal | 94.21 MiB | 2.37% |
| Consolidated SurrealDB | 988.6 MiB | 0.08% |
| Dawarich app | 266.8 MiB | 0.01% |
| Dawarich Dragonfly dependency | 52.79 MiB | 2.48% |
| ContextForge | 839.6 MiB | 0.23% |
| LiteLLM | 796.1 MiB | 98.62% |
| Consolidated MCP runtime | 177.5 MiB | 0% |
| Coolify MCP | 36.22 MiB | 0.21% |
| Shared PostgreSQL 18, including active restore work | 834.3 MiB | 57.09% |

A later count after Filestash app/auth startup was 19. Further Think/worker startup can change that count; the primary deployment owner records the final total. Native mount processes, worker supervisors, and the devbox recovery archive job run outside these container counts. No extra monitoring stack was deployed for this audit.

Both public Logto and MCP DNS approval gates remain unresolved. The audit and private backend work do not bypass them.