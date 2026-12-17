# Cell moves and SMS processing

Session: 01a22d7b-ddf9-7e92-aa5f-d2c962b8573b
2026-12-17 · Stele propria-bhian TASK-330 · comment `2f58a8c9` · Engram `conv_SUJP1Hk0KpisC1_nf9Siz`

## Objective

Matt said “Then they shouldn't be fucking processed yet.” Keep saved messages accessible while the storage owner finishes the whole Package move.

## DEAD

The Linode control worker no longer resolves SMS bytes from uploads or a primary provider. Existing placement flags and individual copies cannot authorize new processing.

## PIVOTED

The transfer stopped. One writer owns reconciliation, transfer, manifest verification and source removal in the storage session `01a23798-43c5-78d2-9253-319c9a9dbb6c`. This session owns SMS admission. See the [previous handoff](HANDOFF-2026-12-16-worker-storage-and-recovery.md).

## RULINGS

Follow [PRP-003 §7](../specifications/PRP-003_Data_Knowledge_and_Storage.md#7-storage-tiers-and-migration-direction). Keep the originals, dependencies, derivatives and manifest together. Use separate native Filestash identities for salemnet sources and the salem85 Seafile vault. Linode compute handles metadata and orchestration only.

## UNCOMMITTED

No pending edits from this slice. Preserve the shared checkout's other changes. The two deployed images use the commits below.

## BLOCKED ON OWNER

The storage session is coordinating selection of the non-Linode host. No replacement transfer path has been activated. Leave transfers stopped.

## Verified live

- Worker `b503a89b5`, deployment `0pirxtnwxpgbix5lf3qn1fol`. API and Workbench `b0df2dfc6`, deployment `einlmv8ivtjhdfrjgwpil0jz`. Checked the running image tags. The control worker has no SMS store resolver.
- Receipt tails showed 121 verified copies, one outstanding 599,424-byte intent and zero completed moves. No transfer or SMS run was active. Four PackageProcess and seven proposal workflows were running. The earlier diagnostic file read was stopped on the metadata-only direction.
- The live API reported 58 pending SMS sources, zero ready and 78 prior runs. Conversation summaries totaled 45,535 messages in Matt's raw table and 28,152 in Katrina's. Workbench listed 56 choices in Matt's backup picker, all marked **Move incomplete**. Selecting the November 4, 2022 backup showed **Cell move incomplete** and **View Package** with no **Process** button.
- November 2022, February 2025 and January 2026 backups across both Cells showed legacy placement and `processing_ready=false`. Studio processing input and SMS thread reads each returned HTTP 409 with **Cell move incomplete** for all three. No new Process or export was attempted.

## Resume in order

1. Storage owner reconciles the outstanding intent on the approved path and supplies the completed-move receipt through `CellVault.require_completed`. Verify the manifest, source disposition and exact Cell, Package and current membership revision. The reader method was absent in this release.
2. Before admitting the first completed move, bind the vault reader and derivative writer to the approved payload host. Route SMS activities exclusively to that worker. The current control worker refuses all SMS payload work. A receipt alone cannot restart processing.
3. Verify a completed Package through Workbench, Temporal, the updated manifest and the saved message with its attachment. Check that a stale revision stays blocked. The positive path is unverified.
4. Catalog integration comes last. Live Elasticsearch 8.19.26 returned four Seafile indices and no aliases or data streams through the private metadata endpoint. [Marmot supports discovery](https://github.com/marmotdata/marmot/blob/c89e639e7334bdc0673dbf148d1779efe2a66bcb/web/docs/plugin-docs/Elasticsearch.md) and [optional catalog search](https://marmotdata.io/docs/Configure/elasticsearch/). SurrealDB 4.0.1 has PGWire off. Investigate direct database selection in the [PostgreSQL plugin](https://github.com/marmotdata/marmot/blob/c89e639e7334bdc0673dbf148d1779efe2a66bcb/plugins/postgresql/postgresql/source.go#L173-L216) given the [limited database listing](https://github.com/surrealdb/surrealdb/blob/v4.0.1/surrealdb/sqlplan/src/catalog/system.rs#L1390-L1418). No connector was activated.
