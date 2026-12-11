# Google Drive source recovery and live Workbench access

Session: 01a23798-43c5-78d2-9253-319c9a9dbb6c · 2026-12-11

- **DEAD** — Existing retirements in [DEAD-PIVOTED](../DEAD-PIVOTED.md) still apply.
- **PIVOTED** — [Google Drive source recovery](../decisions/2026-12-11-google-drive-source-recovery.md). B2 and R2 objects remain unverified while access is denied.
- **RULINGS** — Use the established private `salem85` Drive and preserve exact source history. Owner words and operations record in Engram `conv__D0Ae2L3RiePumbZ9pULD`.
- **UNCOMMITTED** — Recovery application changes are committed at `b82244267`. Other working-tree changes are outside this lane.
- **BLOCKED ON OWNER** — The primary Drive needs a usable OAuth client because the existing mounted grant uses a shared project that returned quota errors. The other registered Drive accounts need fresh grants.

## Live Workbench

Revision `b82244267` on main is live in `platform-api:drive-browse-20261211`. `GET /api/studio/api/scan-roots` returns 200, identifies `google-drive` as available and reports `casevault` and `vault-v1` unavailable. In the private production Workbench, the browser opened `Browse → google-drive → Propria Recovery → 2026-12-11 → SMS`, selected `sms-2024-11-24.xml`, and received a 200 text preview for the selected file. This is a mounted-path preview.

The production Messages browser also returned HTTP 200 for the real SMS tables, the conversation list, and a stored message page. Two sampled existing attachments returned HTTP 502. Preserving and relinking these media bytes is still part of recovery.

[Open the verified Workbench folder](https://workbench.tilapia-skilift.ts.net/workspace?view=units&src_data=browse&source_mode=intake&studio_view=containers&studio_root=google-drive&studio_path=Propria%20Recovery%2F2026-12-11%2FSMS)

## Source recovery evidence

| Source | Verified result |
|---|---|
| 2024 native SMS | Full read and SHA-256 match on original and private recovery copy. 973,786 bytes, 525 native rows dated January 12 through April 24, 2024, Eastern. SHA-256 `9b3af830e674d638ec2b651a6a85ec955b56326e3a86a205d70d931c5abc4804`. [Recovery copy](https://drive.google.com/file/d/1zittm5g7shcmlELNBcZ4RCTuAVa5sgMD/view) |
| Two November 2022 native call exports | Both local XMLs parsed independently to their declared 2,000 rows each. Full recovery-copy readbacks matched the originals. These exports can overlap. [First copy](https://drive.google.com/file/d/1ztCkMPlAogfBN5M71YwRdR2MNK2OepWZ/view) · [Second copy](https://drive.google.com/file/d/1wLC-bNgDccFdMsXvNVk9u1Bd9vW4pGqQ/view) |
| November 2022 native SMS | Exact unnumbered original on OneDrive, 2,414,160,243 bytes. Native header read by range declares 39,259 rows. Separate Drive copies are listed; three numbered occurrences share the same provider MD5 and size. Full equivalence audit remains open. |
| February 2025 native SMS | Exact original on OneDrive, 1,775,320,597 bytes, native header declares 28,179 rows. The complete byte stream reached the upload client, but Google rejected finalization with `rateLimitExceeded` for the shared OAuth project's requests-per-minute quota. The target was absent in the Drive mount after the attempt. The original remains readable on OneDrive. |
| December 2025 native SMS | Drive lists the 1,327,221,655-byte original-format XML and reports a SHA-256 matching the retained placement hash prefix. [Drive object](https://drive.google.com/file/d/1GMPtyHDG8aZdhpMjaeVl8paRWw5lkv61/view) |
| Later call history | Fully read 191,426 bytes and parsed 610 native calls covering October 9, 2025 through December 4, 2026 UTC. [Drive original](https://drive.google.com/file/d/1AOktpZIfVhiveNqc6HcD0HxLbbnnaN0G/view) |
| Other platforms | An actual Messenger thread HTML was read from Drive. Search also found Takeout ZIP parts and court PDFs. Independent local AI chat and WhatsApp exports survive. Full archive groups and cross-platform coverage remain open. |
| B2 and R2 | Configured B2 and R2 credentials received provider-level 403 responses on object data operations. Account responses did not establish whether bytes still exist. |

This is a bounded source inventory. Event-date coverage, including 2023, remains open across platforms, accounts and devices.

## Resume

1. Finish checking the prioritized source copies and record verified provider identities and checksums in the existing recovery inventory. Preserve vendor and local originals. The recovery folder chosen for this pass is `Propria Recovery/2026-12-11` in the established private Drive.
2. Restore the existing Holdings broker’s exact Drive reads and catalog access. Live service OAuth refresh rejected the old secret for each of the three registered accounts. A direct read using the mounted `salem85` grant retrieved the complete saved Drive revision of the recovered 2024 file with matching SHA-256. Subsequent requests using the same grant hit the shared OAuth project quota, so the broker credential was left in place. The live Holdings catalog path still uses B2-backed `s3://salem-data`.
3. Trace and implement the existing Studio Apply and Process path for a verified Google Drive pin. Current pin construction, placement receipts and downstream processing expect B2. Acceptance is one real exact Drive source through saved occurrence, Apply, Cell/Package metadata and native Process, read back through the live app.

[TASK-25 recovery](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-25) · [TASK-24 source search](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-24) · [TASK-20 placement](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-20)
