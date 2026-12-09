# Linode restoration handoff — December 9, 2026

[Stele TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308) · [Accepted scope](../decisions/2026-12-09-minimal-linode-restoration.md)

## Outcome and current authority

The compact Linode host and recoverable services are prepared and verified. The full Workbench restoration is blocked by the current databases on the suspended OVH files server. Public Logto cutover was rejected by automatic approval review because the reviewer requires explicit user approval for the two production DNS changes. Existing public sign-in was resumed on OVH.

| Capability | Current authoritative service | Linode state |
| --- | --- | --- |
| Logto | OVH application and PostgreSQL 14. Public DNS still resolves through Cloudflare to the OVH origin. | Final 14:46:27 UTC snapshot restored on shared PostgreSQL 18.7; issuer, signing key, RLS, DCR and HTTPS verified. Linode Logto is stopped while public cutover approval is pending. |
| LiteLLM | Linode PostgreSQL 18.7 and LiteLLM 1.111.1. | Live through the existing private Tailscale service. The original OVH LiteLLM application is stopped and its service advertisement drained. |
| Existing Platform API client | Still running on OVH, with its existing image, environment and old private LiteLLM URL. | A temporary native TLS forwarding service on OVH preserves that URL and forwards to the authoritative Linode LiteLLM service. Platform API itself is staged but not started on Linode. |
| Shared PostgreSQL | Linode for the restored LiteLLM database and staged Logto copy. | Healthy, private Docker alias `probata-db:5432`, no public database port. |
| Devbox | New persistent headless environment on Linode. | Clean private Git checkout; parser test, tools and workspace persistence verified. Older devbox home, credentials and agent sessions remain on the inaccessible source. |
| MCP runtime and Coolify MCP | Private Linode runtimes. | Real time and Coolify inventory calls passed after a host reboot. Public ContextForge routes have not been switched. |
| Workbench / Cell Studio / Dawarich / current ContextForge | Their current operational and SurrealDB state remains on suspended `ovh-files`. | Blocked on that data. No empty replacement registry or older database was promoted as current. |
| Think and other database-backed tools | Current hosted data remains on `ovh-files`. | Exact Think image and local state are preserved; local verification found six runs and one legacy graph. No live hosted Think route on Linode. |
| MemSearch / Milvus | Deferred by owner instruction. | Excluded from restoration; original data is preserved. |

**Do not replay the original paired Logto/LiteLLM restore.** LiteLLM has accepted new writes on Linode. A later Logto cutover must capture and restore **Logto only**, leaving Linode LiteLLM authoritative and running. See the [current auth acceptance](../../modules/Probata/probata/deploy/linode/auth-routing-acceptance.md) and [guarded cutover procedure](../../modules/Probata/probata/deploy/linode/auth-routing-cutover.md).

## Selected resources and access

The owner created Linode instance `113053697`, label `ubuntu-us-east`, in Newark (`us-east`). The OS hostname is `linode-propria`. It has 4 vCPUs, 8 GB RAM and 160 GB root storage. No additional instance or resize was purchased.

| Resource | Address or identity |
| --- | --- |
| SSH | `root@45.79.189.78`; existing fleet key `C:\Users\matts\.ssh\ovh` |
| Tailscale host | `100.124.0.81` |
| Coolify server | `snqgfjkhypwrseewksjhlava`, managed by existing IONOS control plane |
| PostgreSQL service | `1rwrhnojdeu8fze8b724zeze` |
| Logto / LiteLLM service | `bpjfimuqjkqmjdutksizfwfu` |
| Private model gateway | `https://litellm.tilapia-skilift.ts.net` (`svc:litellm`) |
| Private Go MCP runtime | `http://mcp-runtime-linode.tilapia-skilift.ts.net/<name>/mcp`, node `100.79.119.67` |
| Coolify MCP | Host `http://127.0.0.1:8765/mcp`; Docker network `coolify-mcp:8765` |
| Devbox workspace | `/home/kasm-user/work/Propria` inside `propria-devbox-devbox-1` |

After connecting by SSH, open the development shell with:

```sh
docker exec -it --user 1000:1000 \
  --workdir /home/kasm-user/work/Propria \
  propria-devbox-devbox-1 bash
```

The devbox is capped at 2 CPUs and 3 GiB RAM. The new checkout was verified clean on `main` tracking `origin/main` at `d96558fde2f168613399743ec38ca52199b7c400`. It does not contain the canonical workstation's uncommitted changes. The GitHub credential used to fetch was transient and is not stored in the devbox. Agent CLI binaries are installed; the inaccessible old agent sign-in sessions were not recovered.

## Storage

| Mount or storage | Verified configuration |
| --- | --- |
| `/data` | 100 GB volume `19681527`, label `store`, ext4 UUID `3a28121c-8c50-4ddc-9b4e-ba3ca7ffb2f1`. Persistent provider path `/dev/disk/by-id/scsi-0Linode_Volume_store`. |
| `/mnt/gdrive` | Existing `matt.salem85@gmail.com` My Drive root `0AIo7sH_1WKoOUk9PVA`. |
| `/mnt/object` | Bucket `main`, Chicago endpoint `https://us-ord-10.linodeobjects.com`. |
| B2 Cell objects | Existing `salem-data` bucket and locators retained. Authenticated list, HEAD and full 1,875-byte read passed for the existing SMS Cell manifest. |

Application data belongs under `/data/probata` and `/data/consignatio`. Both cloud mounts are native systemd services with small VFS write caches on `/data`. The 2 GiB cache setting per mount is a soft target.

A real host reboot verified that all three mounts return and Docker starts after `data.mount`. Both MCP services completed actual calls after reboot, and the development checkout remained clean. See the [host receipt](../../modules/Probata/probata/deploy/linode/host/verification.json).

Google Drive intermittently returns `403 rateLimitExceeded` through the shared OAuth client. The first post-reboot FUSE probe blocked for about 148 seconds, then exited; direct provider listing and mounted browsing subsequently succeeded. The saved dedicated-client candidate is invalid (`401 deleted_client`). No replacement OAuth client or cloud project was created. Avoid repeated filesystem probes while Google is throttling. The object-storage mount passed independently.

The sealed authentication snapshot was copied directly to private object storage at:

`main/backups/propria/linode-20261209/auth-routing-final-20261209T144600Z/`

All 21 objects (3,203,615 bytes) were read back and verified by SHA-256. Anonymous access to the manifest and dumps was denied. This is a point-in-time recovery copy, with source cutoff `2026-12-09T14:46:27Z`; no scheduled backup or retention deletion was added. [Backup receipt](../receipts/2026-12-09-linode-auth-backup.md)

## Verified service behavior

Logto retained the issuer `https://login.mitechconsult.com/oidc` and the exact public signing key. Tenant roles retained row-level security: each saw its own user and zero cross-tenant rows. DCR rejected malformed input and accepted a valid test client; the test client was removed. Both original TLS certificates and the three additional OAuth discovery paths were preserved.

LiteLLM retained 80 database-managed model entries and six virtual keys; the authenticated model list exposes 802 configured aliases. The untouched OVH Platform API successfully used its existing credential and old URL through the temporary bridge. A free Nemotron inference returned a nonempty final answer with `finish_reason=stop`, zero gateway cost and no retries or fallbacks. An earlier 32-token test exhausted its allowance on reasoning; the corrected 256-token test established final-answer behavior.

The temporary OVH bridge uses the existing `socat` binary, binds only the existing private `100.72.169.40:4110` address, and verifies TLS and SNI for the stable private model gateway. It adds no container. It is needed until the old caller is migrated. Its [unit](../../modules/Probata/probata/deploy/linode/propria-litellm-ovh-bridge.service) and rollback ordering are recorded with the auth deployment.

There is one Traefik on Linode. Its unused error-pages sidecar was removed through Coolify's supported setting. Coolify's required health reporter remains; metrics, traffic analytics and debug reporting are disabled. No chat UI, extra monitoring stack, separate ContextForge UI/Redis, Temporal UI or devbox desktop was installed.

## Current data recovery blocker

OVH suspended `ovh-files` for an unpaid invoice on December 9. Its current PostgreSQL, SurrealDB, Temporal and SSH endpoints remain inaccessible. The original application data is on the additional 500 GB disk; a provider root-disk backup cannot be assumed to cover it.

The November 20 broad SurrealDB export and November 24 partial export predate the December state. They remain recovery material and were not substituted for current Workbench metadata, identities, memberships, workflow state or the ContextForge registry. The separate Casebible PostgreSQL cluster also requires recovery; both source clusters contain a database called `casebible`, so they must not be merged by name.

The exact running Platform API image from commit `29c52ba24b27fecd9e79d4787cb2211ff45a9c64` is staged on Linode as `platform-api:ovh-20261209-29c52ba`. Effective configuration and 13 individual read-only configuration files are preserved privately at `/data/probata/migration-20261209/platform-api/`. No blocked OpenList tree was traversed or copied. [MCP, devbox and Platform preservation receipt](../receipts/2026-12-09-linode-mcp-devbox.md)

Once access returns, take current database and volume snapshots before changing the source, reconcile source counts/roles/identities, restore current operational PostgreSQL and SurrealDB state, and then exercise Workbench, Dawarich, ContextForge and processing against that state. Preserve the existing B2 object locators. Size the recovered data against the remaining local capacity before copying the full Casebible cluster.

## Remaining approval and cost decisions

The public DNS records are still proxied A records pointing to `40.160.5.19`:

- `login.mitechconsult.com`: record `eeb32c15867b6c622b673e6f1db49e2c`
- `logto.mitechconsult.com`: record `9004203afb80128d2757c1c4eb101407`

The prepared destination is `45.79.189.78`. Automatic approval review explicitly rejected that production change pending user-authored approval. No alternate tool or origin-forwarding workaround was used. Source Logto was resumed, so approval must be followed by a fresh **Logto-only** snapshot. Preserve Cloudflare proxying, the issuer, key material and metadata routes. The original DNS records are captured privately on Linode under `/data/probata/migration/linode-20261209/ingress/`.

The unused Hetzner server `179740440` at `5.222.78.62` and its 250 GB volume `107813685` remain allocated. Read-only provider and SSH checks found zero containers, including stopped ones, and an empty volume except for empty `lost+found`. A request for explicit authorization to permanently delete that unused setup is pending. No source OVH server or volume is a retirement candidate yet.

Published Linode rates for this selected configuration are $48/month compute plus $10/month for the 100 GB volume. Object Storage has a $5/month base covering 250 GB stored, then $0.02/GB-month. The separate 1 TB allowance is outbound transfer. The selected Linode configuration therefore starts around $63/month before tax and overages, or about $78/month with 1,000 GB actually stored. These figures exclude the retained old providers. Sources: [CPU pricing](https://www.akamai.com/cloud/pricing/cpu), [volume pricing](https://www.akamai.com/cloud/pricing/block-storage), [object pricing](https://www.akamai.com/cloud/pricing/object-storage).

The owner's later larger-machine request remains deferred. No upgrade or new instance was purchased.

## Continuation discipline

Keep the canonical checkout at `E:\AI_Workspace\Projects\Propria` and its unrelated dirty changes intact. The restoration's committed files are explicit-path changes on existing `main`; builds, database work and data transfers ran on the servers. Credentials are outside Git. Read current auth authority and TASK-308 before resuming. The task remains incomplete until the current-data applications are recovered and verified.
