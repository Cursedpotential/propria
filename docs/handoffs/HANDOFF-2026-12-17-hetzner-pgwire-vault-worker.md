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

## Operational notes

- The worker uses the dedicated queue configured in PROPRIA_VAULT_WORKER_QUEUE. The file-host Compose project is propria-sms-vault. Its versioned release folder is under the existing SMS vault deployment directory. The image tag uses the first 15 digits of the Git tree. The Compose file, Dockerfile and shared adapter are under modules/Probata/probata. Build on the private propria-compile builder using the Dockerfile's tracked inputs. No provider token, private signed link or evidence file belongs in Git.
- API receipt lookup and recording use the worker credential file. GET and POST on /v1/studio/cells/{cell_id}/packages/{package_id}/move-receipts share one journal. The inventory query lists source versions. Use the default metadata lookup after retirement. The separate completed-move lookup checks membership, operations, file hashes, manifest and verified source absence.
- Keep the release image, worker state and journals on their approved hosts. The worker uses the block mount for cache, scratch and publication receipts. Stop the consumer before changing its queue or image. Keep receipts and any unexported cache. A rollback must preserve the admission check and use a matching worker and API.
- The original XML and each transferred resource have independent operation histories. The SMS attachment path uses the originating run's Cell and Package directory, the raw part path, size and digest, and the verified library revision. The short-lived download capability is encrypted in Temporal. Test the authenticated workstation path. The Docker bridge is outside the tailnet-only public route.
- Marmot stays last. The upstream PostgreSQL plugin could enumerate the 129 tables. Its database-size query and tuple comparison failed on PGWire. The schema view exposed only the ID on a schemaless raw table with 29 keys in a sampled row. Keep direct PGWire access distinct from acceptance of a catalog connector.

## Progress and outstanding checks

One actual completed historical run in Matt’s table matches the selected Package. Its 34 attachment positions all have distinct paths, sizes and SHA-256 values. All 34 matched verified transfer receipts. The workstation retrieved a real signed Seafile PNG with matching length and digest. This check used the storage endpoint. The Workbench attachment route correctly returned 409 during the incomplete move.

The worker keeps XML processing closed until membership and verified source retirement match the receipt. The old provider-specific in-place repair endpoint currently returns a conflict. Reimplement repair as a verified derivative without overwriting the original. The new thread list reads the saved index. The prior local SQLite preview and overlap enrichment for undecided threads still need a file-host equivalent. Preserve holder separation and the saved decisions.

## UNCOMMITTED

Only explicit paths from the current remote main were staged through a separate Git index. The shared Windows checkout remains behind main with existing local modifications. Leave unrelated files and the user's index intact.

## BLOCKED ON OWNER

No new owner authorization requested. The remaining dependencies are operational.


## Resume in order

1. Read the single live journal and coordinate with the storage owner. The 39 verified members include all 34 attachments and five metadata files. The original XML is the last outstanding item in the selected Package. Match the current Cell revision and digest to the separate .CELL inventories. Do not retire either Cell metadata set as a duplicate.
2. The storage owner verifies the final manifest against all members, reconciles exact source removal with its own receipts and publishes the completed move. No admission is allowed on a staged copy.
3. Verify the originating run and an existing message attachment from the actual reader. Check the signed download, digest, MIME type and in-browser image. Reopen the Package after refresh. Check the old metadata index against its original source version before deciding whether any extraction is necessary.
4. Continue remaining Packages through the one writer. Read the journal again to determine outstanding work. Leave search catalog deployment until storage acceptance.
