# SMS backup fresh run and SBV selection

**Status at 17:13 ET, 2026-11-24.** Source placement verified. The fresh package processing run failed before the SBV selection screen.

- **DEAD:** Superindex is retired. Use the Platform API, Intake and the proffer worker along their current routes.
- **PIVOTED:** Container Studio records adoption and placement. Unity governs catalog placement. A real approved package runs through Temporal. The shared exact-source workflow supplies SBV and Messages.
- **RULINGS:** Follow the original graph and engine plans. Preserve the XML, its versions and all files. Only Matt selects whole threads for raw Analysis. Keep Messenger DDL in its consolidated review. Decoded MMS files belong under `attachments/` beside the XML in the container's B2 folder. Validate with the real file and endpoints. Review chat coordinates production deployment.
- **UNCOMMITTED:** No SMS application changes. The worker's named batch setting and failure-size logging are on `main` in `9c104bf67`. Other lanes have concurrent changes.
- **BLOCKED ON OWNER:** No SBV selection is ready for Matt. An unapproved storage or schema change would require an explicit decision. Matt's authenticated selection is required when the complete thread is visible.

## Objective and verified state

Fresh-process `sms-20251102230302.xml`, make Katrina's exact thread selectable in SBV, then follow only that whole selected thread to Messages and open its original-source links.

1. Container Studio reported the adopted SMS package `pkg_2a06134c3309f5f6e02d4290` placed at membership revision 2. The original B2 version was still readable. The original and placed XML were 987,064,739 bytes with matching B2 SHA-1. A separate read-only SBV stream counted 9,841 source records (1,799 SMS and 8,042 MMS, zero rejected). These are file counts. The exact conversation count still requires the SBV generation.
2. An initial fresh run overlapped a Platform API restart. The next run reproduced after startup. Intake logged HTTP 500 for `POST /context/sbv/batches` and the SDK's 30-second query timeout. `ContextStore.ingest_batch` sent a single transaction with a lookup and conditional insert or repair per record. A live `EXPLAIN` used `context_record_ordinal`, the unique `(generation_key, ordinal)` index. The server logs did not have timings by statement or lock diagnostics. The failing wire size and individual slow statement remain unknown.
3. Coolify reported the worker deployed at `5f8dae59a` at 17:00:13 ET and the API at `98c9838da`. The retry with 100-record batches returned HTTP 200 from the batch endpoint and reached `POST /context/attachments/begin`. The final Temporal package result was `state: failed` and the member reported `SBV source parsing or artifact publication failed`. The deployed API log identifies the immediate cause as `The table 'file' does not exist`. A read-only check from the Intake process confirmed there is no `file` table in `propria/platform`. The image has a pinned SurrealFS schema. It was inspected only.
4. The live SBV activity instantiates `NewSurrealArtifactSink` for both decoded parts and raw record artifacts. The existing `BesideSourceSink` is outside that activity. It needs a separate raw-record store, uses staged files, and delegates to a conditional create-only object-store writer. The B2 provider has previously returned HTTP 501 for S3 `If-None-Match: *` writes. Verify that constraint against any chosen existing writer. The shipped filesystem schema alone would leave the worker's MMS path out of compliance with the governing plan.
5. No handoff to Analysis occurred. Katrina's thread did not reach an owner-selectable state, and no Messages rows or original-record links for this run were verified. No files were deleted, no second move was started, and no Messenger schema was applied.

## References

- [Owner rule for the XML and its attachments](../OWNER-RULES.md#sms-xml-packages) and [E1 attachment and selection design](../planning/intermediate-intelligence-20261113/E1-ENGINE-DESIGN.md#2i-mms-attachments-and-the-sbv-viewer-owner-2026-11-15-23522354).
- [SBV extract activity](../../modules/Probata/probata/modules/engine/superindex/sbv_context.go#L221), [B2 attachment adapter](../../modules/Probata/probata/modules/engine/adapters/sbv/beside_source_sink.go), [Intake attachment endpoint](../../modules/Consignatio/Intake/backend/src/casebible_index/investigation/attachments.py#L111), [context transaction](../../modules/Consignatio/Intake/backend/src/casebible_index/context/store.py#L28) and [B2 conditional-write receipt](../receipts/2026-11-09-delta-on-b2-test.md).
- Latest run `package-process-d52e4054fdd46dc08f41534bbac4dfbd909c675b82927354fbb3d0f66714b2a6`; read the member at `/member/0`. Prior settled timeout run `package-process-f9ff06a8600f7dc92066ce6f4643f3202117a85dfcced1de9083667fbe96b5ce`.
- Review chat received the deployment correction, SQL diagnostic limits and artifact storage mismatch through A2A. It asked for exact evidence before deploying another batch-cap revision.

## Resume

1. Coordinate the SBV artifact repair with review chat. Preserve two separate identities for raw source records and decoded MMS files. Carry package, occurrence, version, generation and exact record coordinates into each reachable locator. Keep MMS writes under the approved B2 package `attachments/` folder and preserve collision safety and version readback. Confirm the storage mechanism for the exact raw MMS record and how it avoids staging on server disk before changing that contract. Preserve original and previously generated pins.
2. Verify the repair with the same placed XML once the release is live and the worker can reach Intake. A follow-up batch adjustment needs evidence from the real run. Preserve the full native source and read back the completed generation before offering selection.
3. Verify the P1 source/device binding and the authenticated SBV selection route. Open the pinned thread in SBV for Matt. When Matt selects it, reconcile the exact selected raw records with Messages and verify the actual original links, including SMS and MMS from that same source version.
