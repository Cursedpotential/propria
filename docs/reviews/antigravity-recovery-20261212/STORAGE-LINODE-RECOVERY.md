# Linode storage readiness and recovery evidence

2026-12-12 · [Infrastructure and storage restoration, TASK-308](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-308) · [SMS processing, TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21) · [Approved split storage plan](../../planning/2026-12-11-primary-storage-cutover-plan.md)

## Current state

The parent agent deployed the approved Linode operational bucket setting through the existing Coolify service. Deployment `mtsunt3h2efamlwiqgpqim6p` completed at **20:58:30 UTC**. The parent subsequently read the existing Cell through SurrealDB. The HEAD operation returned **OK with a null result** for the requested key. That establishes that the operation completed against the deployed configuration and that the requested object was absent. Successful retrieval of an existing `.CELL/` or `.PACK/` object and a write/readback of a real authorized item remain unverified.

Before deployment, Linode `main` authenticated, listed and returned exact-version metadata through the deployed Platform API's existing `configured_credentials("linode")` and `open_object_store()` path. The API and Proffer worker both configured `linode` / `main` for operational uploads. Their source profiles and the native Google Drive grant were outside the operational bucket change.

The inspected running API and worker both mounted `/data/probata/secrets/gdrive` at `/run/secrets/gdrive` read-only. The installed Python Drive adapter loaded, but `/run/secrets/gdrive/oauth.json` and the `gdrive` entry in `OBJECT_STORES_JSON` were absent. `PROPRIA_PRIMARY_STORAGE_SCHEME` was unset and the source defaults and configured roots still selected the legacy source store. The deployed credential resolver reported that the Drive binding was unavailable before making an OAuth call. Consequently the native application has no verified live Drive grant, root, or source version. The normal source listing entry is `GET /v1/sms/sources`. Earlier OAuth failures and the source package's separate placement state are recorded in the [SMS Drive cutover handoff](../../../modules/Probata/probata/docs/handoffs/HANDOFF-2026-12-12-sms-drive-cutover.md).

The operational bucket uses Linode. Source recovery uses the approved Google Drive provider and verified local copies. These paths can advance independently of access to Backblaze. This review issued no Backblaze requests.

## Operational backend configuration

The existing SurrealDB `v4.0.1` Compose service reads the private canonical environment file `/data/probata/secrets/linode-core/surreal-analysis.env`. Its database volume remains `/srv/propria/volumes/surreal-analysis:/data`, with `surrealkv:/data/analysis.db` as the store. The pre-change running configuration pointed `SURREAL_GLOBAL_BUCKET` at the Backblaze `salem-data` endpoint with enforcement enabled. The parent changed the backend through Coolify, retaining the existing service and database volume. [Linode SurrealDB Compose definition](../../../modules/Probata/probata/deploy/linode/surreal-analysis.yaml)

The approved backend settings contain no inline credentials.

```dotenv
SURREAL_GLOBAL_BUCKET=s3+https://us-ord-10.linodeobjects.com/main?region=us-ord-10
SURREAL_GLOBAL_BUCKET_ENFORCED=true
```

The existing private Linode object credential document provides the value for `AWS_ACCESS_KEY_ID` from `access_key_id` and for `AWS_SECRET_ACCESS_KEY` from `secret_access_key`. Provider inspection verified that the endpoint hostname is `us-ord-10.linodeobjects.com` and its signing region is `us-ord-10`. SurrealDB's tagged 4.0.1 implementation takes the bucket from the first URL path segment, reads `region` from the query string, loads the standard AWS environment credential chain, and sets path-style addressing for a custom host. The URL uses the supported `s3+https` scheme. Keeping credentials in the private environment also avoids embedding them in bucket metadata. [SurrealDB 4.0.1 S3 implementation](https://github.com/surrealdb/surrealdb/blob/v4.0.1/surrealdb/core/src/buc/store/cloud.rs#L185-L247) · [SurrealDB S3 and global bucket documentation](https://surrealdb.com/docs/reference/query-language/statements/define/bucket#amazon-s3-and-s3-compatible-services)

## Linode object inventory

The existing Platform API credential completely listed the current objects and retained versions in `linode://main/` before the operational backend deployment. Both listings ended after two pages with no continuation remaining. Each returned **83** entries, all under `backups/propria/`, with no delete markers returned. The current object sizes totaled **67,630,050,057 bytes**. Provider modification timestamps span December 9 from `14:49:33.207Z` to `19:47:54.297Z`. The prior restoration handoff's **67,625,541,164-byte** total covers five verified payload sets and excludes their manifests. The broader bucket total includes the additional listed artifacts. [Linode restoration handoff](../../handoffs/HANDOFF-2026-12-09-linode-restoration.md)

No key or retained version matched `export_2025-12-20_hash.zip`, a `.PACK/` or `.CELL/` path, or the inspected `analysis/main/vault/propria-containers/`, `vault/propria-containers/` and `archive/vault/v1/chats/chatgpt/_TO_SORT/` prefixes. The listing and a HEAD against one exact listed backup version established provider read access. HEAD and checksum verification of the target ZIP were inapplicable because it was absent. The backups occupy different keys from the Cell file namespace.

### Eight compressed archives

The keys below are relative to `linode://main/backups/propria/linode-20261209/`. Their sizes matched both the complete live listing and the authenticated, digest-verified manifests. Archive SHA-256 values below come from the recorded complete December 9 authenticated payload readbacks. This review did not download the payload archives.

| Relative key | Bytes | Recorded SHA-256 | Recorded scope |
| --- | ---: | --- | --- |
| `current-core-20261209T180458Z/surreal-analysis.tar.zst` | 32,507,726,244 | `7db0dfaf981063e576a651064dde81fbbc6335f7de7b39ac1c014c9f850f7680` | Frozen Surreal database at `/data/probata/volumes/surreal-analysis/analysis.db`. Covers database state and Cell bucket definitions. External global object bytes are outside the captured directory. |
| `devbox-recovery-20261209T184129Z/historical-workspaces.tar.zst` | 23,441,321,971 | `f67cd6ea9af559873c9539fe5f9e9cae0cbbf278e541d6d796fb39cb03057d36` | Historical devbox workspaces. The separate complete historical inventory supplied the metadata search. |
| `devbox-recovery-20261209T184129Z/cli-and-worker-state.tar.zst` | 628,697,061 | `6439462636f6b6d02ae3c33641df75235220900de19d19959453d23cf4ea00` | Selected devbox CLI configuration, agent history, and worker state. |
| `devbox-recovery-20261209T184129Z/git-recovery.tar.zst` | 294,888,064 | `a307e82176e265402e7f12ed5bf0b72f09f42b4f5adb3f64204d87d39fe7ebed` | Historical Git metadata, patches, and bounded bundles. |
| `supplemental-apps-20261209T194015Z/frozen-filestash-think.tar.zst` | 114,060,067 | `1af4caf70a1024cac9b36745ede40abaa23c240f039901f4e441f3882ea6eb5c` | Frozen Filestash and Think application volumes and configuration. |
| `supplemental-apps-20261209T194015Z/frozen-holdings-exchange.tar.zst` | 362,144,782 | `b2cc0a298ecba3d91bc2da488e54166875c9066db1870b3efb09d274f02a1827` | Entire `/data/probata/exchange` tree. Its companion inventory and the already restored Linode tree yielded zero target matches. |
| `supplemental-apps-20261209T194015Z/private-migration-evidence.tar.zst` | 509,670 | `94838815d3e3218ff959a06de85e6fe0a0542675983caa43f1c4f47fdeaa3a7f` | Private migration receipts and preserved earlier Think state. |
| `large-casebible-completion-20261209T194751Z/private-migration-evidence.tar.zst` | 7,413 | `2ef045ea163779b055e5494519a367bee427202c8792878daa4f2a86294e23ea` | Casebible database restore and connection verification evidence. The immutable source PostgreSQL dump is a separate object. |

Scope and original verification are documented in the [current core backup](../../receipts/2026-12-09-linode-current-core-backup.md), [devbox recovery](../../receipts/2026-12-09-linode-devbox-restoration.md), [supplemental archive receipt](../../receipts/2026-12-09-linode-supplemental-apps-backup.md), [large Casebible source capture](../../receipts/2026-12-09-linode-casebible-capture-backup.md) and [Casebible completion evidence](../../receipts/2026-12-09-linode-casebible-completion-backup.md).

### Direct manifest readback

The seven remote documents below were read through the existing Linode adapter. Each retrieval used the version ID from its HEAD response where the provider supplied one. Each read matched the receipt's exact bytes and SHA-256. The completed manifests declared all eight archive entries and matched their live sizes. Only manifest metadata and matching-path counts were emitted.

| Relative key | Bytes | Reverified SHA-256 |
| --- | ---: | --- |
| `current-core-20261209T180458Z/manifest.json` | 15,787 | `9c00b670cf163c2d71e715ca8cf70f88cd8cee0552709b1bf9f28c846c34a063` |
| `devbox-recovery-20261209T184129Z/manifest.json` | 3,637 | `ea3ac26cb954929dc04c09548919d0bfb39f0e414d867896323c68a49fff2cad` |
| `devbox-recovery-20261209T184129Z/inventory-summary.json` | 26,228 | `d826f6a21bf3f81ebc45244942ace21f8e02beeaea08ef5fe34fb3cb0f56f2d5` |
| `large-casebible-capture-20261209T185342Z/manifest.json` | 1,544 | `ccecc5359057acf933cc377102b2db3ba2b0edbb32964a8e6f2803256fc0f310` |
| `supplemental-apps-20261209T194015Z/manifest.json` | 5,326 | `ec4ddbdccfc31b6f6370a66210b79ef7e36e0bf3ed767c71bd3203c08efb0e4c` |
| `large-casebible-completion-20261209T194751Z/manifest.json` | 3,471 | `4a76047069593a28ccfa4cb964dde634f1a7b6275adb25a9c5b77256a03d0852` |
| `large-casebible-completion-20261209T194751Z/capture-inventory.json` | 9,503 | `9d2a4079df4ff5bd8bb60a4dd2f63963714bef9ee62354b80a736ccdd06de50e` |

The documented restore procedure uses the exact manifest and archived hash, then extracts selected recovery paths into a separate empty directory. The prior cold database restoration used the frozen source tree and opened all 15 namespaces after startup. The off-host Surreal archive has a full transfer and checksum receipt. A database restore from that archive remains unverified. [Core restoration procedure and live readback](../../receipts/2026-12-09-linode-core-restoration.md) · [Supplemental recovery procedure](../../receipts/2026-12-09-linode-supplemental-apps-backup.md#privacy-and-recovery-limits)

## Exact ChatGPT source search

The original adopted ZIP is `export_2025-12-20_hash.zip`, **495,086 bytes**, in package `pkg_b0acbecdf0d6dcf6ec5f3edd`, member `fd4a30eb8d612a81ff6c74d1d`. The registered source and prior whole-file readbacks pin the original ZIP SHA-1 to `e34da9dd9868e64f2e7a64205af076fc0e739cc3` and SHA-256 to `ce7622e4b60bcb149f67a136623d7cd6346e881aea03fd05999cfcb9db48f2fc`. The separately supplied member reference `3655d7af72aadf3677d4a7d28727c1498fd1d88a19130ff8455069fc57cb653d` was included in metadata searches as a separate digest. [Whole-ZIP readback](../../receipts/2026-11-13-container-studio-live-consolidation.md#actual-source-and-placement) · [Exact package and source digest pin](../../receipts/2026-11-15-mvp-wave1-D1.md#chatgpt-record)

| Read-only scope | Coverage | Result |
| --- | --- | --- |
| Linode `/srv/propria/volumes/proffer` | 105,044 filesystem entries, 14,735 directories, ext4 | Zero matching basenames, 495,086-byte files, or `.PACK` directories. No traversal errors or truncation. |
| Linode `/data/probata/exchange` | 26,323 filesystem entries, 4,465 directories, ext4 | Zero matching basenames, 495,086-byte files, or `.PACK` directories. No traversal errors or truncation. |
| Local supplemental inventory `/data/probata/migration-20261209/supplemental-apps-backup/capture-inventory.json` | 12,362,079 bytes of existing file metadata. The published inventory digest is `db5430a939dd41d92c8030590f79ce48e5e06bb1b5d69131a340d36363bbb65b`. | Zero target basename, SHA-1, either SHA-256 reference, or `.PACK/` matches. |
| `devbox-recovery-20261209T184129Z/historical-inventory.jsonl.zst` | 20,979,279 compressed bytes. The complete frame matched the recorded SHA-256 `412956fd0934130ba254d70bff993a97e702a7fc6d61c29eb4081cb6f5830246`. Streamed 260,607,828 decoded metadata bytes across 1,617,500 records. | Zero target basename, SHA-1, either SHA-256 reference, 495,086-byte entries in the parsed size fields, `.PACK/`, `.CELL/`, or Cell root matches. |

The local scans were restricted to the two ext4 roots and followed no symlinks or nested mounts. The historical inventory was streamed through a bounded decoder. The inspection used provider metadata, manifests, and local file metadata. It preserved object, service, volume, credential, and schema state. The inspected sets establish database and infrastructure recovery coverage and leave exact source and Cell object recovery outstanding.
