# Hetzner file worker, PGWire and Studio receipts

Session: 01a22d7b-ddf9-7e92-aa5f-d2c962b8573b

2026-12-17 · Stele propria-bhian TASK-68 and TASK-330 · Engram conv_SUJP1Hk0KpisC1_nf9Siz

## Objective

Resume the approved move to the dedicated Seafile vault and keep the existing SMS reader and processing workflows on the same verified Package. This updates [the admission handoff](HANDOFF-2026-12-17-cell-processing-admission.md). See [PRP-003 §7](../specifications/PRP-003_Data_Knowledge_and_Storage.md#7-storage-tiers-and-migration-direction) for storage authority.

## DEAD

The previous Linode file transfer is stopped. Do not restart it. Neither an uploaded file nor a legacy placement flag proves a completed move. A file stored under the same name can have different contents. The two inventories for the SMS Cell demonstrate this.

## PIVOTED

The hosting decision is settled. The storage chat runs the only transfer writer. The Platform API reads the Studio catalog and records metadata on Linode. The Hetzner file host retrieves and verifies bytes with the shared Seafile client. The browser retrieves media from the file host. The old SMS run fields remain readable for lineage.

## RULINGS

Matt approved “Yes, use Hetzner for file traffic. Keep Linode compute metadata-only.” and “Yes, coordinate directly with the storage chat.” Session 01a23798-43c5-78d2-9253-319c9a9dbb6c owns the Seafile service, Filestash gateway, transfer, manifest reconciliation and source retirement. Coordinate a quiet period before rolling the API. This session owns the private metadata relays, journal routes and SMS consumer. No new storage purchase.

## Verified deployment

| Component | Receipt | Verification |
| --- | --- | --- |
| Private PGWire on Hetzner | 380b9e6bc · 0bjeec1eaxyn1vtggtlyj0zp | Matched the 129 tables in analysis/main and 51,311 iMessage rows. Workbench conversations returned three threads. |
| Seafile metadata relays | 3a94e9732 | After replacement, Hetzner received the MariaDB greeting and Elasticsearch returned four open indexes. Check both relay targets against the current Compose networks after a replacement. |
| Platform worker lookup | 0c2c99912 · nlyzvoaomupqutrardaolv1v | Missing worker credential rejected. Both incomplete real Packages returned 409. |
| Package inventory and receipt recording | 0559f0d32 · aq0tgplcwam49wswautqgs8i | Authenticated request returned ten items for a real single-member Package. Replaying an existing event returned the same operation and replayed=true. Both unauthenticated methods returned 401. |
| SMS worker on Hetzner | adb452283 · tree 374285c34279a12c179cc96565727c7bd6ec8972 | The single Compose service read four library directories, connected to Temporal, read 319 real thread decisions and verified its block-mounted directories. One poller each for workflows and activities. |
| Platform SMS binding | d6459480a · k8qz2ioncdfkqh8yr7rju8n2 | The live API ran a cache listing through Temporal and got an empty list. Saved raw row totals were 45,535 for Matt, 28,152 for Katrina and 51,311 iMessages. No new import was started by this session. |
| Cell inventory and operation journal | 78524ee56 · v7d4q0x4ghczguqy0ssjqqvg | From Hetzner, unauthenticated GET returned 401. Studio reported 73 Packages at revision 68, a revision ID and digest, three Google Drive versions and three Linode object versions. The 39 staged files stayed visible. |
| File host and Studio reader | 1e1ae7183 · 09b8d4e71 · crvvhoodec26bcp3sboupv9z | Hetzner reads the Seafile tree, returns an encrypted capability to the API and serves signed file redirects. The API rejected anonymous journal access. A staged Package could neither open nor process. |
| Manifest and queue | 5df7b1377 · b8ad20c28 · zuncbwgmji0gyhjjoirthbj6 | The hosted queue calls the existing processing input reader before writing a queue mark. During the move the reader returned 409, the queue returned 200 with no entries, and authenticated journal access returned 200. The first request while Studio connected returned 503. The previous image is retained as `platform-api:rollback-5cb6b6406a21`. |

| First completed move | `90fc51c3ee65f15cd0b0679f9359b332` | Revision 68. Forty unique vault paths, forty old paths verified absent. One XML, 34 attachments, four supporting files and one manifest. The logical alias of the XML is a second view of the same operation. |
| Signed browser reads | 336dacbfc | Before the change Chrome rejected both successful file responses with WildcardOriginNotAllowed. After the change both images loaded in Matt's reader. The same 1080 × 2400 image opened full size from both the raw conversation and the normalized Timeline. A separate request via the normalized record matched the raw PNG byte count and SHA-256. |
| Studio and saved-message API | 94f9d78e2 · 587311eed · 7kzngb0v2sxlmha0zwnlocg5 | Placement and processing input each returned 200. The 40 unique vault operations had types and Seafile references. Using a different file's operation with the manifest path returned 409. Anonymous receipt lookup returned 401 and the worker received the current receipt. Rollback tag `platform-api:rollback-b90450acf75d` is on Linode. |
| Second completed move | `7bfefa36e276e21fe21f201d536e6daa` | The four prior paths were verified absent. The replacement manifest shares the old manifest path. The vault has four unique files. The original is 3,852,202 bytes at revision `b323439579`. Workbench opened the XML and displayed two November pages with 25 timestamps each. |

## Operational notes

- The signed-read router is in `modules/Probata/probata/deploy/hetzner/proxy/propria-seafile-workbench.yaml.in`. Render with the Seafile hostname and the exact Workbench origins from the deployment configuration. This installation used the existing Seafile and Workbench router hosts and the configured tailnet Workbench URL. Install beside the existing dynamic Seafile route. Preserve tailnet-only middleware. Roll back only this additional route if necessary. The signed resource path stays private. Anonymous downloads and public wildcards do not establish a working browser preview.


- The worker uses the dedicated queue configured in PROPRIA_VAULT_WORKER_QUEUE. The file-host Compose project is propria-sms-vault. Its versioned release folder is under the existing SMS vault deployment directory. The image tag uses the first 15 digits of the Git tree. The Compose file, Dockerfile and shared adapter are under modules/Probata/probata. Build on the private propria-compile builder using the Dockerfile's tracked inputs. No provider token, private signed link or evidence file belongs in Git.
- API receipt lookup and recording use the worker credential file. GET and POST on /v1/studio/cells/{cell_id}/packages/{package_id}/move-receipts share one journal. The inventory query lists source versions. Use the default metadata lookup after retirement. The separate completed-move lookup checks membership, operations, file hashes, manifest and verified source absence.
- Keep the release image, worker state and journals on their approved hosts. The worker uses the block mount for cache, scratch and publication receipts. Stop the consumer before changing its queue or image. Keep receipts and any unexported cache. A rollback must preserve the admission check and use a matching worker and API.
- The original XML and each transferred resource have independent operation histories. The SMS attachment path uses the originating run's Cell and Package directory, the raw part path, size and digest, and the verified library revision. For normalized media, find the original part by path. The normalized slot was zero and the raw slot was one. The short-lived download capability is encrypted in Temporal. Test the authenticated workstation path. The Docker bridge is outside the tailnet-only public route.
- Marmot stays last. The upstream PostgreSQL plugin could enumerate the 129 tables. Its database-size query and tuple comparison failed on PGWire. The schema view exposed only the ID on a schemaless raw table with 29 keys in a sampled row. Keep direct PGWire access distinct from acceptance of a catalog connector.

## Progress and outstanding checks

The file host reopened the original thread index. One completed Matt run matched the old version, source, size, device lines and Package folder. The active XML was verified at 2,827,693,694 bytes. The first generated manifest still exposed Drive as the original's location. It was superseded before removal. Independent readback of revision `21d0a220bc` confirmed the Seafile URI, library, path, operation, commit, size and SHA-256 against the XML receipt. The historical source pin remains in provenance. All 38 derivatives and metadata entries matched the journal including all 34 attachments. Older manifest revisions share one path and do not increase the file count.

After deployment I opened the 2.6 GB original in Studio. Pages one and two each returned 25 distinct saved messages. Both reported zero XML bytes scanned. The API identified the 28 incoming senders from their MMS From addresses and matching XML contact names. There were 22 outgoing messages. The UI still displays the legacy sender fallback because the new Workbench assets have not been built. Its queue control can still appear enabled during a move. The server checks processing readiness before saving a queue entry.

For the first Package, placement status, Package tree and API returned the same XML revision and size. The source-specific saved run was completed and the saved index had two threads. Both Temporal pollers had zero backlog. The hosted queue was empty. The unchanged raw counts were 45,535, 28,152 and 51,311. No new extraction or raw copy was initiated. The November Package returned 409 on processing input, tree and completion while its four files were staged.

The November 2022 Package was checked again after completion. The original, role, hash, size, processing input and active library revision matched. Its saved run was already completed. The API returned one saved thread with 231 records. The five read-only preview pages held 50, 50, 50, 50 and 31 distinct messages. Their sorted ID digest matched the independently read raw ID digest before and after the move. All five pages matched the XML hash and version and reported zero XML bytes scanned. The reader showed November 3 and the full linked set spans November 3–4 Eastern.

At the earlier two-move checkpoint the SMS Cell had 73 Packages and two ready for processing. The SMS sources endpoint listed 58 sources across its scope, two ready. These counts have different denominators. The [storage handoff](HANDOFF-2026-12-17-native-filestash.md) covers transfer status. The two completed moves came from the hosted migration writer. A new Studio Apply through the same workflow remains unverified. Both moves are at membership revision 68. An unrelated membership change currently invalidates an older receipt. Coordinate rollover before changing that Cell.

The running SMS vault worker had no legacy provider credentials in its environment. Historical run fields such as `source_b2_version_id` preserve old version identity. The lint JSON still carries a field named `b2_version_id` whose current value is the vault commit. This compatibility field carries no storage credentials.

Latency is unresolved. The source listing took 44–55 seconds. The first two preview pages took 9 and 12 seconds. During one cold reader check the second image redirect took 47 seconds. A separate worker measurement recorded 1.94 seconds for the receipt, 5.62 seconds for the manifest and 3.93 seconds to sign a file. An independent head and tree check took 10.15 seconds. These timings describe different requests. The file worker runs one activity at a time.

The API and worker are separate from the Workbench web build. When a file is still moving, metadata can be listed, but the only processing input comes from an accepted current move. Do not enqueue, trigger Process or replay raw copy to test a preview. Keep Linode out of the file path. Validate exact redirects from a workstation with no token logging. Confirm the no-store response, private file host, expected media type, bytes and SHA-256. Check the actual Messages reader and the Package preview separately.

The worker keeps XML processing closed until membership and verified source retirement match the receipt. The old provider-specific in-place repair endpoint currently returns a conflict. Reimplement repair as a verified derivative without overwriting the original. The new thread list reads the saved index. The prior local SQLite preview and overlap enrichment for undecided threads still need a file-host equivalent. Preserve holder separation and the saved decisions.

## More live checks on December 17

The existing Cell stayed at membership revision 68. The June 25 Package had six completed runs, each pointing to the same 211 distinct retained message IDs. All 211 IDs returned across five preview pages with the same sorted ID digest as the independent raw query. The 11 stored attachment hashes also matched the 11 retained hashes. Studio displayed the correct 58 MB XML revision and 25 messages each on pages one and two. The May 24 morning backup returned all 300 expected IDs on six pages. None of those rows were first written by that run. The June 9 evening backup returned exactly 25, five first written by that run. Each preview reported zero scanned XML bytes. These counts describe overlapping sets.

For the Linode inventory, only three additional folders owned retained paths in Matt's raw table. They had 60, 26 and 28 file paths. A separate scan of the seven Drive recoveries matched each audit entry to an exact previous publication and saved run by Cell, Package, association, old key, version and size. The old publications had no independent whole-file digest. The current Drive versions were checked against their own saved sizes and SHA-256 digests before and after reading on Hetzner.

| Backup | Matched XML elements with retained parts | Verified files | Missing payloads in original | Decoded bytes |
| --- | ---: | ---: | ---: | ---: |
| November 10, 2022 | 11 | 18 | 0 | 5,886,926 |
| November 4, 2022, larger backup | 782 | 768 | 16 | 1,765,974,986 |
| November 2, 2025 | 175 | 176 | 0 | 215,513,484 |
| December 6, 2025 | 4 | 4 | 0 | 2,784,282 |
| **Total** | **972** | **966** | **16** | **1,990,159,678** |

The other three Drive originals had no attachment paths owned by their runs in the current RAW table. The 16 missing parts had no embedded bytes. Preserve them as source-reported gaps. Do not generate empty files. Of the 966 verified parts, 180 came from secondary MMS elements. SBV can merge multiple elements into one RAW row. A merged array index cannot identify a native part. Resolve the XML sequence and native slot from the stored relative path, check the part's record hash in the owning row and check its per-element slot. Require the XML element hash, MIME, length and decoded digest. Keep separate paths even if content hashes repeat.

### Recovery command and API

The Hetzner [reader recipe](../../modules/Probata/probata/deploy/hetzner/sms-retained/Dockerfile) in 7a13d47e5 builds the two files from 83cdb12db alongside the SBV fork only in the tool image. Build from the repo root using the existing Hetzner builder. The exported executable is /sms-retained. It is 6,491,792 bytes with SHA-256 b7d751af7a46125530a3bb54b0c3a979c76fcfa8d93b772b560e35c47868a135. For 7a13d47e5 the API and worker compiler inputs match 587311eed exactly. The four source checks ran in memory before formatting. The exact formatted binary independently passed the 18-file round trip on the original November 10 version. No RAW import, new SQLite cache or extracted file write occurred during these checks.

Use the existing authenticated worker GET for a Package move journal with inventory=true and retained_sms=true during an active move. The recovery lookup in eff15af4d requires the current Cell and single corresponding RAW table, the original publication and the audited replacement. Conflicting holders fail. For preview only, the completed vault receipt lets an older run reopen through its exact historical version. Processing eligibility remains unchanged.

The storage writer owns publication through [vault_retained.py](../../modules/Probata/probata/server/studio/vault_retained.py). Use PROPRIA_SBV_RETAINED_COMMAND for the installed executable. Send one compact JSON records line followed by the exact original XML. With -emit, validate every sequence and slot, read the exact framed bytes, independently verify their digest, check the summary and require successful exit. Check the entire pinned XML checksum and read back each published Seafile revision. A valid stream alone does not complete a move. Require the manifest, verified retirement and completed journal before use.

### Release and live results

Coolify deployment `nfeahbsb1o8qao1arn0tiinx` ran `7a13d47e5` with the original compiler inputs. The previous runtime was tagged `platform-api:rollback-47eb5a6bb420`. The API reported healthy before Studio finished loading. The authenticated journal returned 503 during that interval, then 200 with the actual completed move. The new projection rejected an unauthenticated request with 401 and a completed Package or an absent inventory flag with 409. All seven live pending inventories matched the independent checks in the table, including 16 unavailable payloads.

The July 3 early backup opened with the correct revision and 3,541 selected RAW IDs. The first and last pages in chronological order matched the independent set of 50 and 41 IDs respectively. Use the same numeric cast of the native message date as the preview when checking ordering. Neither read rescanned the XML.

The 966 recovered file paths belonged to 874 RAW messages. Of those paths, 931 already had the same RAW reference, size and SHA-256 in the normalized table. The other 35 belonged to 13 RAW messages without a normalized row. Keep them all in the vault. A separate review must determine which of these messages should normalize. The projection and recovery checks made no changes to message tables.

### November 10 reader acceptance

The November 10, 2022 Package completed at 19:32 UTC on December 17 with operation `74a29a59261bd7e4e8ed8ba4363f2e0d`. The worker read the exact Seafile manifest before retirement. Its 20 members were one XML, one Package metadata file and 18 restored attachments. The journal matched all 18 paths, original XML positions, hashes, sizes and retained run identity for 5,886,926 bytes. The pinned and current Seafile trees matched for all 21 files including the manifest. All three prior Drive objects had verified removals. The Cell filesystem lists the XML twice using its two supported names for one operation.

The public placement check, processing input, Package tree and preview lookup passed for the new revision. One saved run linked 18,301 RAW records. Of those, it first wrote 1,786. The first and last 50-row pages returned 50 and one respectively, matching the independently sorted RAW IDs with zero XML bytes scanned. Workbench displayed the 797 MiB XML and 25 timestamps each on the first two pages. Some sender labels were unavailable. No new import ran.

The RAW and normalized attachment routes each returned a redirect to the private file host. Both JPEG responses matched the expected SHA-256 and 135,833 bytes, with the Workbench origin allowed. I opened that same image full size from the message in both production views. Both rendered at 2,048 × 946. Other nearby attachments were still loading. This verifies one image in both views. It does not establish that every image is available.

The original recovery writer retained about one extra 16 MiB allocation for every range. The storage lane changed the next reader in `f4acd09c2` to stream into a bounded buffer instead of caching response bodies, and added bounded parallel uploads in `947e7b79e`. Record live memory use during a larger recovery before relying on it. Keep file reads and writes on Hetzner.

### SMS reader checkpoint at 20:11 UTC

The authenticated move journal and public SMS source list agreed on all ten ready Package IDs, with no extras or omissions. All ten belong to Matt's SMS Cell at membership revision 68. The ready moves account for 10 originals, 35 metadata files, 63 derivatives and 10 manifests totaling 6,037,567,054 bytes. There were 100 verified source removals. The 18 rebuilt attachments account for the difference. In Matt's Cell 10 of 56 SMS sources were ready. The two sources outside that Cell were pending. The 73 Packages displayed by the Cell include other material.

Three more backups passed the public placement, processing input, Package tree, filesystem, locate and saved-message preview checks. For each preview the first and last page IDs matched the independent RAW ordering by numeric message date and ID. There were zero XML bytes scanned and no new processing requests.

| Backup in 2026 | Completed move | Linked RAW rows | First written here | Page sizes checked |
| --- | --- | ---: | ---: | --- |
| March 10 | `830b4f2db80eb7af99bb5e6363490535` | 3,886 | 0 | 50 on 1, 36 on 78 |
| March 12 | `eecb7236ae3d8a23a8a814a789b24ada` | 4,092 | 0 | 50 on 1, 42 on 82 |
| July 9 evening | `f39ef1679516ca49b8bea0a9de5b7c95` | 25 | 0 | All 25 on 1 |

The next 29 backups passed a metadata check before being queued by the storage writer. These 33,810,088,978 source bytes are outside the ten completed moves above. Each folder has one matching completed run, the expected holder and Cell, the correct RAW table and a source version and size. All 29 reference retained messages. Their combined set has 4,279 distinct RAW IDs. Only the November 22 backup originally wrote any of those rows, six MMS with text and SMIL parts. Neither RAW table nor the normalized attachment list showed file paths owned by those 29. A message shared by multiple backups does not establish that the XML files are identical. Preserve each source association.

The transfer writer is active. Coordinate any release with the storage chat. Recheck the journal and the live SMS list at the next quiet window. The worker and API can refuse processing while the old web build still shows the queue action. At 20:09 UTC Hetzner had 1,923 MiB available. No services were paused.

### Staged batch at 20:24 UTC

The storage writer completed the first three of the 29 queued Packages. The live API returned exactly the 13 Package IDs with completed receipts in Matt's Cell and no others. Of his 56 listed SMS sources, 43 remained pending. Both sources outside the Cell remained pending. The 13 completed moves contain 136 current files totaling 9,672,994,425 bytes, including the 18 restored attachments. The journal showed 118 verified source removals.

| Backup in 2026 | Completed move | Matched saved messages |
| --- | --- | --- |
| August 11 morning | `81c3c118791aef18ca1ff1146f6bc715` | All 25 |
| January 29 | `508e6104131718616848a355cbee81d4` | First 50 and last 34 of 4,134 |
| November 22 | `2551337cb19f1531684b980793d07038` | All 31 including six primary rows |

Each passed placement verification, processing input, Package tree, Cell filesystem, original revision lookup and the saved preview. Each page matched independently ordered RAW IDs without reading XML bytes. No new import or selection change. The storage writer retains the remaining 26 in this batch. Leave the API running during the transfers.

### Six pending Drive Packages - read-only audit at 22:38 UTC

The production authenticated worker inventory and current RAW table matched across all six exact recoveries. I sorted relative path, XML record hash, file SHA-256, bytes and MIME and compared the full set for each Package. A second pass checked the RAW source ID, Cell, file path, digest, byte length, MIME and actual link builder for both message tables.

| Backup | RAW messages with files | Unique RAW paths | Exact normalized links | Paths without a normalized message |
| --- | ---: | ---: | ---: | ---: |
| November 4, 2022 | 757 | 768 | 768 | 0 |
| November 2, 2025 | 104 | 176 | 145 | 31 |
| December 6, 2025 | 2 | 4 | 0 | 4 |
| **Total** | **863** | **948** | **913** | **35** |

The other three own no retained paths. In 415 matches the attachment index differs between the two views. Resolve the exact RAW part by Package path. The 16 known empty XML parts are excluded from the 948. The five available sample links across those three Packages correctly returned 409 before completion. The separate November 10 completed Package passed the same worker receipt check, pinned manifest and current tree read.

Thirteen RAW messages account for the 35 gaps. All four affected conversations have Keep decisions. None is a tracked SMS thread or an alternate line for a tracked person under [the worker rule](../../modules/Probata/probata/modules/engine/smsraw/thread_selection.go). Both original runs resolve to the same single device owner. The read-only database conversion of these 13 messages returned the expected 35 paths, MIME values, byte counts and hashes, with dates and sender references. No normalized IDs collided. This check wrote nothing.

The current named-run operation would cover 247 messages across those two runs. The full four conversations contain 282 retained messages. Creating ordinary non-group SMS threads would also change ongoing normalization. Preserve the owner's thread scope. Do not use an unrestricted import or call the write function simply to verify delivery.

Retest against the completed move after publication. Compare every retained path and digest to its XML operation, the journal, manifest and current Seafile revision. Exercise the real Workbench table route for each view using its own slot. Check the private no-store redirect and the signed revision on Hetzner, then open the actual image in each Workbench view. Keep credentials, signed URLs, private content and record identifiers out of logs and source control.

### SMS worker deployed with API release and normalization on hold

Source commit `4d51fcfcefe84746fab5b6442f1d052f02a9dc9e` built on Hetzner from Git tree `a7accb97a391da8ef0a86509989782b4d9579d28`. Only the dedicated Hetzner SMS worker was released. No API deployment, live normalization, DDL, RAW writes, file transfers or changes to decisions by the consumer lane. The storage chat remains the sole writer. At 23:04 UTC the journal showed 22 completed moves at SMS revision 68. None of the six pending Drive Packages had completed. Linode handles metadata only.

The [worker contract](../../modules/Probata/probata/docs/contracts/sms-raw-copy.md#recover-normalized-attachment-links) describes the authenticated preview and apply requests. The [worker](../../modules/Probata/probata/modules/engine/smsraw/retained.go) calls the existing converter in the normal SMS task queue. Its single transaction creates only the missing messages, their navigation threads and the owning run receipt. Both SMS and native import selection queries exclude receipt-only threads before alias matching. No ongoing tracking is requested. On retry the worker checks previously saved links.

The installed SurrealDB parser accepted the write transaction. Only the read queries ran against production. Against both authenticated inventories and the live analysis database the new queries reproduced the exact 11 and 2 rows, 31 and 4 parts, and the same selection digests on independent reads. The readback comparison also passed against 93 existing normalized messages with 145 attachments in the November 2 backup. There were two tracked conversations and one distinct counterpart. On the earlier completed November 10 Package the worker checked the manifest and retirement snapshot against the current library head for 18 parts totaling 5,886,926 bytes. That check took 17.64 seconds. The snapshot comes from the [writer's full per-revision check](../../modules/Probata/probata/server/studio/vault_retire.py). Recheck live delivery independently.

The dedicated service started at 23:00:21 UTC. Its Compose project is `propria-sms-vault`, image `propria-sms-vault:a7accb97a391da8`, and unchanged settings and mounts were compared with the old service before stopping it. The prior image and its matching configuration remain under release `d2b6664d883a839`. There were no active SMS workflows or queued activities at the switch. The new worker answered a Temporal library check, and Filestash and Seafile kept their prior start times.

The real Workbench attachment routes for the November 10 Package both redirected to Seafile, which returned HTTP 200 and the same 135,833 bytes and SHA-256. Both full-size previews opened in fresh Workbench tabs at 2,048 by 946 pixels. Several image requests were slow to appear. This was an earlier completed Package, outside the six in the queue. The new normalization activity has not run. No further user decision is required for the agreed two sets.

Release and verification order

1. Confirm the sole writer is idle and has granted a window. Verify the shared main revision, build inputs, active images and rollback tags. Confirm the dedicated worker still has this release. Deploy the matching Platform API after the transfer hold lifts. Verify one active worker, the authenticated Studio journal and the new route before proceeding.
2. Require current completed moves and exact manifest matches. After the coordinated go-ahead, preview November 2 and December 6 individually. Compare the operation, counts and exact digest with the read-only audit saved privately under `.git/vault-sms-1217/retained-scope-20261217.json` in the owner checkout. Engram redacts the digest strings. Apply only those approved digests. Stop on drift. Do not submit any of the other four Packages for normalization.
3. Read back each run receipt, exact RAW parents, thread membership and attachment paths. Confirm +13 normalized messages, +4 navigation threads, unchanged automatic selection and Keep decisions, and no RAW changes. Reopen the signed media in Workbench under each table using the correct slot. Verify 948 distinct matched paths without counting any of the 16 empty parts. Report inaccessible files separately.

## December 17 storage investigation and stop order

Matt directed a stop on a broken transfer and asked for a documentation, repository and live implementation check before further moves. The writer and follow-up launcher were suspended on Hetzner. The API rollout, source retirement, normalization and the six queued moves remain on hold. Recheck both processes and the journal with the storage owner before any new operation. A suspended process retains old code and its former resolved service address. Do not send SIGCONT to either job.

### What the live evidence says

The last large completed XML before the pause was 1,071,629,307 bytes. The Seafile access log measured 438.3 s to upload and 297.2 s to read back. The previous November 10 XML was 836,030,908 bytes. Its single full read took 242.475 s. Its separate recovery read issued 50 successive ranges. The first 16 MiB completed in 3.839 s and the last full range took 53.669 s. The last partial range completed 26 min 58 s after the first range finished. This measures the observed read phase and excludes publication of the retained media.

The live listener was seaf-server on port 8082. The [tagged C range reader](https://github.com/haiwen/seafile-server/blob/v13.0.32-server/server/access-file.c#L693-L719) walks block sizes from zero every time. The [former recovery loop](https://github.com/Cursedpotential/propria/blob/74e1881c4/modules/Probata/probata/server/studio/vault_retained.py#L83-L127) took 16 MiB windows over 8 MiB blocks. On that XML the source predicts 2,500 block position checks for 100 data blocks. This is a calculation from the code and block sizes. Cache behavior can change actual provider requests. The [Filestash gateway](https://github.com/Cursedpotential/propria/blob/74e1881c4/modules/Probata/probata/deploy/filestash/gateway_seafile_s3/native.go#L127-L154) calls Drive for each path component. The pinned [upstream Drive plugin](https://github.com/mickael-kerjean/filestash/blob/8a85e85bf2afa4007b62a53cbe2b57e4c3bb1551/server/plugin/plg_backend_gdrive/index.go#L146-L150) leaves Stat unimplemented. Our gateway implements that lookup.

Context7 returned current admin material without a version 13 index. Cross-checked the [13.0 manual](https://manual.seafile.com/13.0/config/seafile-conf/), the [13.0.32 indexing implementation](https://github.com/haiwen/seafile-server/blob/v13.0.32-server/common/fs-mgr.c#L691-L724), the installed Seahub code, and the actual running configuration. Nginx already disables request and response buffering. The live file server had one indexing thread per upload. Temporary HTTP uploads landed on root. The library uses the existing Drive block gateway and mounted metadata, which are distinct from temporary upload files.

### Read correction

Commit a28f62e4e adds a bounded Seafile block reader to the existing shared adapter. Check the requested revision's file ID against the current block list before allowing a read. Require plain blocks and verify each block identity, length budget, total bytes and the independently recorded whole-file SHA-256. Failure closes the reader and prevents completion. The file host used three concurrent signed reads. The original straight checksum path stays single pass.

On Dec 17 at 23:38 UTC the corrected reader completed a read-only check of all 100 blocks of the previously completed Nov 10 Package. The byte count and SHA-256 matched its receipt. The read took 298.2 seconds and the process peaked at 75,548 KiB of resident memory. The corrected read took about 18% of the time observed for the earlier range loop. The measurements used different runs. Retain it for straight verification. This comparison measures reading only. It excludes SBV extraction and publication. The two updated files were installed in the paused writer's directory and their Git blobs and import were checked. The process in memory predates them.

### Costs still to address

The older serial publication of 18 parts had median 44.1 s from intent to verification. It made 18 uploads, 18 upload link requests, 18 library-head reads and 18 revision requests. Five trivial SQL reads on one live Seafile connection took 99.3 to 100.3 ms each. SQL time alone does not explain all endpoint latency. Seafile runs on Hetzner and connects to the existing metadata service on Linode. Keep the current host split unless separately changed. Time the existing bounded publisher before changing concurrency or storage engines. The [tagged uploader](https://github.com/haiwen/seafile-server/blob/v13.0.32-server/server/upload-file.c#L568-L614) supports multiple files in one call. A future bounded same-folder upload must preserve each part's independent intent, hash, current revision, replay behavior and failure reporting.

### Decision on keeping Seafile

Keep Seafile for the next controlled measurement. The same stored file passed the faster read through supported Seafile links. Replacing the file server would still leave the cost of resolving Drive names, remote SQL and repeated per-part work. Avoid sending the whole batch to measure these issues. A decision to replace the storage backend or change where database services run needs a separate owner decision.

| Route | Observed behavior | Use |
| --- | --- | --- |
| Standard exact revision stream | Fastest observed full read, 242.475 seconds | Whole-file verification when the consumer can keep reading |
| Repeated HTTP ranges | Growing delay with offset | Retired from retained XML recovery |
| Ordered signed Seafile blocks | Read and verified in 298.2 seconds with bounded memory | Recovery where the parser can pause during publication |
| Alternate provider or new service | No equivalent end-to-end measurement | No change |

Do not compare the original ingest time directly with the duration of relocation. A move transfers the original, verifies a stored revision, repairs any missing retained media, publishes and checks the manifest, then verifies source disposition. Log durations by stage and distinguish files already stored from bytes sent. Preserve the exact source checks. Keep provider verification independent of any local cache.

### Deployment and verification

- The gateway and database stayed in place. No new credentials, providers or servers. The effective application is the existing Coolify Seafile service on Hetzner. Commit 93003dca9 adds the configurable per-upload indexing setting in the existing host-mounted initializer and binds the temporary upload area to separate storage. Coolify rejected a variable mount source before replacing the service. Commit 9e374d626 uses the stable host path. The provisional Coolify variable was removed.
- The host entry `/data/probata/volumes/seafile/upload-temp` resolves to a private directory on the attached volume beside the SMS worker state. Verify the block device at that path and inside the container before any future move. Preserve `create_host_path: false`. On host recreation, provision the private directory and stable host link first. Keep the mounted initializer aligned with the tracked script in `deploy/linode/storage_classes.py` even though this instance runs on Hetzner.
- Coolify deployment `ngpor8lbimvgorqbrghrlbf7` finished at 23:44:07 UTC on 9e374d626. The running service logged four indexing threads per file, 8 MiB blocks, block hashing enabled and client block verification enabled. Inside the container, `/shared/seafile/seafile-data/httptemp` resolves to the attached disk. The parent configuration and logs are still on root. The active commit and FS mount remains separate. No uploads were sent through this setting, so upload speed is unverified. Set `SEAFILE_INDEX_THREADS` to 1 in the existing service and redeploy through Coolify to revert the tuning while retaining block storage.
- A 634,780-byte attachment reopened via the private vault client at its verified commit. Both live Workbench media routes for the previously completed November 10 JPEG returned signed redirects to Seafile, HTTP 200, matching CORS, 135,833 bytes and matching SHA-256. This was an HTTP readback of a prior completed Package. The 948 requested attachments remain outside that result.
- The journal showed 23 completed moves in the SMS Cell at membership revision 68. Zero of the six requested Packages had completed. One interrupted upload with operation prefix `b098bd65602b` already exists as a 128-block revision. Check the operation in the authorized journal. The post-deployment check read all 1,073,449,651 bytes in 324.3 seconds and matched the SHA-256 recorded on the intent. The library head remained stable throughout (prefix `25222d663452`, file ID prefix `c9a0c8e90af5`). The check was read-only. No journal write or source retirement followed. Reconcile the existing file instead of uploading it again.

The Stele updates were read back on TASK-68 (21f94d96) and TASK-21 (48ab516f).

### Resume boundary

Leave the transfer paused during the storage review. The thread tool accepted the hold and service messages. A reply from the storage owner is still pending. The Hetzner writer and queued launcher were independently checked in stopped state. Use one fresh writer process when cleared. Check current identity, holder, original version, live revision and digest against the open intent through the existing adapter before considering a further write. Do not resubmit an existing upload. Verify a single real upload with the new settings before scheduling a batch. Compare end-to-end upload, readback, recovery and publishing separately, including memory and service errors. Keep the check of current membership, manifest, source disposition and completed move ahead of SMS admission. The API release, 13-message workflow and 948 paired reads remain conditional on those six receipts.

### December 18 UTC · Consumer verification during the approved restart

This supersedes the transfer pause above. Matt authorized the storage chat to continue. It started a fresh process and remains the sole writer. I did not move files, release the API, reimport messages or change selections. Keep the release window closed until the six Drive moves are complete and the writer confirms an idle boundary.

- **November 11, 2025.** I independently checked move `ae6e014bf0320d1ca4363abec6907483` at Cell revision 68. The six source removals, complete inventory and processing input agree. The original has 1,073,449,651 bytes. The run recorded 4,174 already present messages and zero new rows. Today's 4,153 distinct rows cover 16 Keep threads. Six absent threads all have Always Remove decisions and account for exactly 21 native messages. Preserve those decisions.
- **December 6, 2025.** Move `3708fd2e8b5149a7da5d1ad35f661ef0` passed the authenticated completed-move check. The manifest covers six members including four generated parts. Three old source removals were verified. I matched all four parts by original XML operation, owner run, relative path, source record hash, file digest and size. Workbench RAW returned four signed redirects from the actual conversation. Hetzner verified each response against the receipt, totaling 2,784,282 bytes. One 502 overlapped a separate Coolify replacement. Only the interrupted request was retried after service recovery and receipt readback. In a fresh Workbench tab I opened all four full-size previews. Three PNGs rendered at 1080 × 2400 and one GIF at 220 × 278. One preview took tens of seconds. These four have no normalized parents yet.
- **All six.** I rechecked current message identities and the deployed link builder. The 948 paths cover 863 RAW parents and 1,984,272,752 bytes. Of 913 paired paths, 415 use different positions in RAW and normalized. Compare each path and digest, never infer correspondence from slot number alone. November 2 has 31 gaps on 11 messages and December 6 has four on two. The other four Packages need no additional normalization. Only December 6 had a completed receipt at 00:49 UTC. The writer had started November 2.
- **Release identity.** Coolify replaced the API twice during the read checks. Application files after the second deployment match `c1bf8c718`, whose SMS routes still predate `4d51fcfce`. Image labels alone were stale. Recheck current main, include both changes, and use the release order above after all six moves. No full-batch browser or normalized verification has passed.

### Catalog and shared search check · December 17 Eastern

The private Marmot 0.14.0 installation on Linode had a healthy local endpoint and rejected anonymous asset search with HTTP 401. Its configured private address on port 8446 refused connections from the workstation and host. Its actual PostgreSQL database had zero assets, ingestion runs, schedules and lineage edges. [TASK-330](../planning/TASK-330-unified-search-and-marmot-20261216.md) leaves publication until last. A prior PGWire table listing did not prove the connector. The owner requires Elasticsearch across Propria, including the Holdings scope. I observed 366 Seafile file documents, six with indexed content, and 3,204,071 records still in the separate Holdings index. Reassess the shared search capacity and deployment before expansion. No host change or new spending was approved by this check.


### Storage pause and journal release · Dec 17, 8:34 PM Eastern

Stop the writer until the storage fixes pass. The existing suspended process predates the batch endpoint. Do not continue that process. The sole transfer owner must reconcile open intents, check the current original and destination revisions and start fresh only after the stack is ready. November 2 had 90 verified retained attachments, 18 pending intents and no completed move. The December 6 Package was the only completed move of the six. Processing and the 13-message workflow remain held.

The interrupted writes overlapped unrelated API replacements. After startup, the same three operations advanced from intent to verification. Single-event recording built Cell membership and scanned the ledger twice per event. The first 21 verified events took a median 10.8 seconds from event timestamp to journal modification. A local traversal of 348 journals took 27 ms. Do not attribute the whole delay to the disk.

- Coolify release ggahdmsldl6gjnzoxxywa5vd deployed only f4b3383e5 on the existing API, merged at 29e8c6dc5. The application revision setting was restored to HEAD. The live API does not include the pending normalization route. Check the running files before any future release.
- The authenticated Package move-receipts endpoint now accepts /batch for one retained-media phase at a time. Existing lineages and checksums must match. Each file still has a durable journal. An interrupted group may have a recorded prefix. Read the journal and replay only the exact event bodies or reconcile the missing operations. The original single-event contract remains.
- Read-only checks matched 130 existing events against the real 176-part selection. From Hetzner, the deployed endpoint replayed 18 real intents in 1.095 s and 27 real verifications in 1.077 s. All 432 journal files hashed identically before and after. A new batch write and a completed Package still require the controlled restart.
- Seafile's shared search previously inherited the SQL host. Its existing search relay returned HTTP 200, green and four open indices from the actual Seafile container. The separate SEAFILE_ES_HOST setting has the same verified target. Install the matching storage_classes.py initializer on Hetzner with the service change. Changing search configuration does not move the database or its files.

### Worker and storage check · Dec 17, 8:50 PM Eastern

- Both processes remained stopped at 01:49 UTC. The [native Filestash handoff](HANDOFF-2026-12-17-native-filestash.md) records the source checks. On Hetzner I matched the deployed vault_transfer.py, vault_retained.py and filestash_source.py by SHA-256 to 37cea10a4. These files include /batch. The suspended process still holds older code in memory.
- After the Filestash change, the actual Hetzner SMS worker used the authenticated current receipt for the completed December 6 Package and VaultClient to read its pinned manifest. The 3,637 bytes matched the recorded length and SHA-256. A timed read took 5.88 seconds, including 3.03 seconds for the revision link. This is a baseline for comparison after maintenance.
- Five Branch count queries from Seafile to MariaDB took a median 99.7 ms per query. The three Seafile schemas have 13, 46 and 127 tables, all InnoDB. The Hetzner attached volume had 149.84 GiB free. The upload directory is there. The shared directory is on the root disk. The separate managed-metadata mount is remote. Its 491 commit objects and 2,264 filesystem objects are distinct from the native Drive blocks. Four sampled metadata reads took 253 to 290 ms each. The independent search initializer from 4e633b6d4 is installed on Hetzner for the next start. The current process still uses the prior settings.
- For the planned outage, verify the writer hold and Coolify queue, quiesce Seafile, verify a consistent database backup and a matching copy of shared state, then switch to the attached volume. Keep the old database stopped and the previous state available for rollback. Preserve the library ID and check all three schema inventories, live Branch, existing search target, current head, reader and worker visibility and the same signed revision hash and timing. Check both readers before any mount change. If validation fails, leave the writer stopped.
- Only after the storage checks pass should the transfer owner reconcile all 18 open intents against the exact current destination and source pins and start a fresh writer. Measure new writes at that point. No processing until all six moves verify. Then release the scoped API during a quiet window, normalize only the 13 missing parents and compare all 948 paths and hashes in both Workbench views.

### Seafile moved to Hetzner · Dec 17, 9:47 PM Eastern

This supersedes the database maintenance hold. Matt approved the move and requested one backup. Operation `seafile-locality-20261218T0224Z` is recorded in the private operations ledger on Hetzner block storage. The database, Seafile configuration and commit and filesystem indexes now share that volume. The file blocks still use the native Drive gateway. Elasticsearch stays on Linode.

- Coolify applied `256e3bc2e` to Linode in `1zirhkeqejoq4djnrytdmw9i` and Hetzner in `l9whsapnt60xruek8ghjewmo`. The old database service is scaled to zero. Its files remain in place for rollback. Its relay is inactive and disabled. Search was restarted by the Linode deployment and returned green with all four indexes open. The SMS reader briefly retried its startup check while Seafile was down.
- One verified SQL backup covered the three schemas. The transfer matched 576 stopped database files byte for byte. All 2,260 original rows were accounted for. Counts and checksums matched in 184 tables. All 117 original rows of the two remaining statistics tables matched by value and Seafile had added three rows. All 37 shared files and 2,755 metadata objects matched before cutover.
- Seafile creates some private files with mode 0600. `e596d751c` adds a read-only view of the same files for worker UID 10001. The worker's Compose settings now use `/mnt/propria-seafile-metadata-ro`. The writer retains `/mnt/propria-seafile-metadata`. The worker matched 2,756 hashes after login, then 2,791 after new writes. Both paths share the same underlying files. Mount persistence across host startup remains untested.
- After login, the same query from Seafile measured 0.2 ms median versus 99.7 ms across hosts. The December 6 manifest reopened through the worker in 1.65 seconds versus 5.88 before maintenance with the same digest. The revision link portion took 49 ms versus 3.03 seconds.
- The storage owner terminated both suspended processes without resuming them. One fresh writer began November 2 after verifying the original and 18 absent destinations. The first 18 retained parts passed, advancing 90 to 108. The transfer POST took 51.6 seconds. Journal recording took about seven seconds for that group. Use current receipts for remaining progress.

The original database is a snapshot of the switch. Once new writes occur, reconcile everything since that snapshot before any rollback. A direct switch to the old database would discard later revisions. Keep the Platform deployment on hold until the six moves and an idle window are confirmed. Include `880e2bbed` and `4d51fcfce` in the next coordinated Platform release.

## UNCOMMITTED

Only explicit paths from the current remote main were staged through a separate Git index. The shared Windows checkout remains behind main with existing local modifications. Leave unrelated files and the user's index intact.

Nine Workbench files are staged outside the shared checkout and index in `.git/vault-sms-1217/modules/workbench/web/src/`. The private patch `.git/vault-sms-1217/workbench.patch` is relative to 587311eed. It includes pending queue controls, a move recheck, sender labels, the saved-message title and attachment links, bounded text reads and the Cell file browser. It is uncompiled and unpublished. The saved patch hash is `1f3e346302ebba0a44004fa28d5bec1b4e78f1fd`. Review the live filesystem fields before release. Keep the existing image pin paired with its matching web inputs until a coordinated build is available.

## BLOCKED ON OWNER

The Hetzner build plan requires 3,000 MiB available to compile the web inputs with the existing 2 GiB cap. The capacity check at 20:09 UTC showed 1,923 MiB available. A question about pausing LiteLLM and ContextForge is pending. Both remained online. Check current capacity and deployment activity first. The existing builder can run when its headroom has returned without a service interruption.

## Resume in order

1. Ask the storage thread for current progress before touching a running service. That thread owns all remaining transfers and removals. Confirm a current move receipt and exact saved source identity before testing reads. Preserve the current holder and the selection decisions.
2. For a browser build, check Hetzner memory and Coolify activity first. Use the [compiler runbook](../../modules/Probata/probata/deploy/builds/README.md) and current main. Recheck the nine patch paths against upstream. Keep the existing production assets paired to their compile pin. Never include the unrelated shared checkout in the release.
3. After the new build, test a pending Package and a completed Package in Workbench. Confirm the queue is disabled while pending and rechecking updates the state. Check Cell file count, manifest and attachment links, a bounded text page and two pages with the real sender names. Reopen the same image from raw and normalized views. Compare hashes and verify row counts remain unchanged.
4. Measure source discovery separately from a single reader request and worker queue delay before changing concurrency. Keep every run, holder, revision and manifest check. Do not turn successful preview into an import.
