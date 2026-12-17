# Cell vault migration and reader cutover

## DEAD
A successful Seafile server migration is insufficient evidence of Studio placement. Treat a verified copy as a copy until readers are switched and source retirement is verified and recorded.

## PIVOTED
[PRP-003 §5](../specifications/PRP-003_Data_Knowledge_and_Storage.md#5-catalog-holdings-and-duckdb) records the four scopes. Follow TASK-330 for Elasticsearch and Marmot. Engram conv_dX1MCoqI-w0gNMNwP9Isi.

## RULINGS
The managed reader gets only the dedicated Cell library. Studio source discovery has a different root. Preserve collection membership, versions and original receipts. No credential rotation.

## UNCOMMITTED
This checkout is shared and behind main. Preserve unrelated edits. Reader integration is pending in the main checkout Git directory under routing19/preview29 and routing19/fs30. These are proposed replacements for server/studio/placed_preview.py and filesystem.py in Probata, based on dc9314428. Reconcile the later 10380b7d4 filesystem error message before publishing. Do not roll a second API concurrently with SMS recovery.

## BLOCKED ON OWNER
None.

## Objective and verified state
Use the existing Platform API to resolve current Cell membership to exact managed bytes after consolidation. 677c8789d, 724b33353, 8258da157 and 7ad2ba880 implement transfer, library mount, batch selection, shared read boundary and reconciliation. The live API received the dedicated read-only vault and receipts mounts in m8grisbl68srrftc4fkt2c0o. Operations was outside the mount. Verified 28 files including sidecars by independent SeaDrive readback. Verified a calls XML download and rejected a real different Cell path with 404 in the proposed reader using the live service. The public browser previously opened the XML through Drive.

First nine-Cell coverage query across 162 current associations found seven with matching vault receipts, 56 active with transfers outstanding, 98 needing recovery and one unplaced. Refresh with python -m server.tools.repair.studio_vault_coverage in the API environment. This counts membership against matching receipts, not final byte verification. The SMS writer is separately recovering nine historical XMLs. No Studio membership writes or source deletions in this lane.

## Resumption
Use server.tools.repair.studio_seafile with --placed-packages --resume and the existing connection on stdin. Keep the transfer ledger on the persistent ingest receipts volume. Never start two writers for the same batch. Verify complete Package sidecars and the Cell manifest, including mixed-provider cells. Before activation compare current membership and repair versions, preserve controlled missing-file responses, and verify all preview, archive, download, intake and placement readers. Confirm a real Workbench open and source retirement log. No external recovery by name alone.

## Batch continuation
The coordinated API release oxw2fs4sid7abol18iiazdiz finished on the 10380b7d4 compiled image. A single background operator resumed with 7ad2ba880 using the reviewed stage31.py on the Studio operations mount. Check the persistent ingest receipts directory under seafile-moves for sms-7ad2ba880.log and individual ledgers. It verified the seven previously copied objects on resume. Process IDs are ephemeral. Check the running process and latest log before any rollout. The API container restarting interrupts this operator. Resume from the matching receipt after restart. Pending historical repairs and sidecars need independent readback. Do not use file counts as normalized message counts.
