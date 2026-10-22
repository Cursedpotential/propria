# Takeout archive and extracted-counterpart review — 2026-10-07

Byline: Codex · GPT-6 · 2026-10-07.

Status: one 16-part export inspected; all 102 damaged-member candidates passed byte-integrity checks, 88 passed format checks, and 14 video checks remain unresolved. A separate exact-byte renamed-file check accounts for the last unmatched member of the three historical extracted units. Source/export identity review and reviewed physical placement remain pending.

Owner requirement: preserve untouched ZIPs beside their extracted counterparts, especially Google Takeouts. Preserve separate account/export/download units and all multipart files, attachments, sidecars and relative paths. The current governed sorting decision requires supervised or small reviewed placement batches and owner confirmation before any old remote root is cleared.

The existing B2 export is `b2:salem-data/consignatio/vault/v1/Archive/Takeout Data/Google Takeout/Takeout (1)/takeout-20231119T033545Z-001.zip` through `-016.zip`: 16 original objects totaling 171,046,261,269 bytes. All sixteen central directories were read through the existing SuperIndex ranged ZIP reader. Native B2 IDs and sizes were independently listed before and after; every pin remained unchanged. Metadata reads consumed 13,443,283 bytes in 64 ranged GETs. No archive was repacked, extracted, moved or copied during this inspection.

The set contains 78,867 member occurrences and 78,867 distinct member paths. Historical `raw_duck.export_unit_members_v1` comparison preserves the source/unit boundary and only strips the ZIP `Takeout/` prefix and catalog unit-root prefix for relative-path comparison.

| Candidate extracted source | Unit | ZIP parts | Matching paths and sizes | Size conflicts |
|---|---|---|---:|---:|
| gdrive/salemnet | Takeout/Takeout 3 | 001 | 4,555 | 0 |
| gdrive/salemnet | Takeout/Takeout 4 | 002 | 3,419 | 0 |
| gdrive/salemnet | Takeout/Takeout 5 | 002, 003 | 9,178 | 0 |

These are partial counterpart candidates, not admitted complete pairs. Overlapping photographs do not establish that two exports are the same export. Historical hashes are available for these matches; the completed 102-member recovery validation below checks a bounded subset, not every matching extracted file. Other roots with weak name-only matches and size conflicts remain separate in the retained result.

The comparison also found 102 exact path/size candidates corresponding to historical zero-filled folders: 33 in `_Quarantine - zero filled/Takeout/Takeout 4`, and 69 in `_Quarantine - zero filled/Takeout/Takeout 5`, totaling 265,563,763 bytes. Each retained locator specifies archive part, member path, size, CRC32, source unit/path and historical MD5. The completed byte and format checks below qualify alternate-source candidates from these leads; same source/export identity and replacement admission remain separate.

Root proof artifacts on ovh-files:

- `/data/consignatio/archive-pairing-20261007-run01/takeout-set-members-receipt.json`, SHA256 `be77eba96dce112a5c861085a519ae60c04d2f21539b2c0d4ff88a60f91d9f98`. Contains all sixteen before/after native IDs, sizes, linked per-part member receipts and their SHA256 hashes.
- `/data/consignatio/archive-pairing-20261007-run01/takeout-set-match-result.json`, SHA256 `26bf6df5078fa29fe44a21234ee82ddbd86b7c1945d7b43e2115cb7ea60da799`. Contains separate per-unit/per-part scores and all 102 exact recovery candidate locators.
- Local independently hash-matched copies: `modules/Consignatio/docs/receipts/user-data-preservation-20261007/archive-pairing-run01/`.
- Reproducible inspection scripts: `cloud-coverage-run01/list_takeout_set.py` and `cloud-coverage-run01/match_takeout_set.py`; retained server SQL `takeout-set-match.sql`.

The completed validation reuses the existing ZIP reader's ranged seek semantics and full member consumption for CRC, byte hashes and nonzero/format checks. It runs through the existing HistoryWorkflow's separate scope/validate Activities. The archive driver binds native B2 file IDs and requires exact file-ID, Content-Range and HTTP 206 headers before body consumption, resolving the original reader's unversioned S3 limitation. Frozen bulk recovery inputs were not changed.

Placement is not ready for approval: source/export identity, complete extracted-unit coverage and current physical destination mapping remain unresolved. The catalog coordinator owns the exact whole-unit source-to-destination placement manifest. ZIPs and extracted data must be adjacent within the existing approved casevault hierarchy, with separate exports retained. No physical sorting or old-root clearance is claimed or authorized by this report.

Authority: Docstore `note:casebible_reviewed_sorting_units_20261007`, revision 1, independently read through `docstore_related_updates`; direct owner source `codex://threads/01a10546-e1ef-7ba2-bc6f-186ca6895247`, owner 2026-10-07 12:26–12:29 EDT. The note also distinguishes preservation/recovery verification from reviewed sorting.

## Completed member-byte checks and current physical candidates

The tracked read-only workflow `restoration-archive-members-20261007-102-run01`, run `01a11755-85f7-7491-a81f-d1cbe027cb78`, completed both existing scope and validate Activities. All 102 members (265,563,763 bytes) passed complete ZIP CRC and size checks, contain nonzero data, and have SHA256/SHA1/MD5 receipts bound to native B2 file IDs. Independently calculated MD5 of an equal-size zero payload matches the historical source MD5 for every one of the 102 damaged counterparts. This establishes the old catalog hashes describe zeros; it does not substitute for export/source identity.

Initial format checks validated 59 members: 24 JPEG, 2 PNG and 33 JSON. The separate existing-workflow runtime follow-up `restoration-archive-runtime43-20261007-run01`, run `01a1175d-2628-71dc-a4d1-e17d7f2a9b02`, reused those 59 outcomes and read only the 43 held members. Existing VPS Pillow 12.3.0, pillow-heif 1.8.0 and FFmpeg 8.0.1 validated another 25 HEIF and 3 MP4 members. Combined: 87 format-good alternate candidates and 15 MP4s with unresolved complete-decode checks. The 15 are not classified unrecoverable. Exact member bytes for the 43 are cached on the VPS for diagnostics without further B2 reads.

The additive combined packet is `/data/consignatio/restoration-audit-20261005/zero-repair-archive-runtime43-20261007-run01/additive-recovery-leads.json`, SHA256 `6096a46b1f1f541714c6884aa7f4bf91f07ffb9e2f88494c087ef29432ef9292`. Follow-up validation SHA256 `b4c376b1b1ad5f747e166517175d49242df5b909f0d1beb46886cced3b643fb0`; terminal Temporal receipt SHA256 `9cfed2fbac314e18a2a8ed5201124bec4748d0e90dffeb0c0f63d1c08f04d952`. Main independently retained metadata copies are in this receipt's `runtime43/` directory. No payload bytes were downloaded to the desktop.

Current recorded B2 member-path/size comparison finds 37,271 of the 78,867 archive members across 63 separate part/root score rows. This is candidate location evidence, not byte or package proof: `takeout-current-b2-match.json`, SHA256 `b639767f1f2f26c04897548e392cd6c917829891cc8e59c8d3a3f05aea5cd04e`.

Historical source-context comparison shows the ZIP set contains every cataloged path/size in `gdrive/salemnet` units `Takeout/Takeout 3` (4,555/4,555) and `Takeout/Takeout 4` (3,419/3,419), and 9,178/9,179 in `Takeout/Takeout 5`. Its one unmatched member is retained separately in `takeout-source-context.json`, SHA256 `9bad30562dd62b1101ef4b5f5edbc26bff718cb922f9eb922b41b42c2d4fc32c`. The same receipt retains all 37 historical archive source occurrences, including the sixteen-part series in `gdrive/salemnet` and OneDrive. Complete path/size containment is stronger counterpart discovery, while final account/export identity and byte equivalence remain unadmitted. Preserve the unmatched member and all distinct unit boundaries.

The catalog coordinator received the additive packet and owns source-bound recovery selection and reviewed whole-unit placement. Replacement-qualified count in this packet is zero until that identity review. The remaining video class has a durable repair queue with owner, cached repro, exact decoder exits and retry condition. Source is committed on `codex/restoration-report-20261005`: `ffefbfd9` (member reader and seven guard tests) and `c3a9181f` (43-member runtime follow-up). These worktree commits are not claims of shared-main integration or deployment.

## Diagnostic delta, held-class gate and renamed-file proof

The two-cache diagnostic workflow `restoration-archive-video-diag-20261007-run01`, run `01a1176a-1f22-707d-a6d9-815c418b8edb`, completed with zero B2 reads. One video passed the unchanged complete FFmpeg check (326 decoded frames, 5,607,021 microseconds); the other showed `pthread_create() failed: Resource temporarily unavailable`. The actual full-check result, rather than the initial conservative diagnostic cause label, raises the combined format-good candidate count to 88 and leaves 14 video checks held. The additive interpretation packet is SHA256 `e0059f9e8b3084d95314b4a634dd63130b381a7df6517f9d74486f43a635c3da`; original as-run receipts were retained unchanged.

The coordinator authorized an isolated filter-thread correction pilot with every existing full-decode, error, map, progress and resource-budget check retained. Workflow `restoration-archive-filter-pilot-20261007-run01`, run `01a11771-9eb6-7130-a5a1-c4ec298c9246`, completed both Activities and its fixture checks, but the full decoder still returned exit 245 with the same thread-resource failure. Validation SHA256 `36e1be3f913c92e8136da664c213834e4d95cfc80b321e2a036a4b0a8c641789`; terminal receipt SHA256 `4e533c45c8b54b0ae599ac5dc637b86744fb6764406dfad0e41be71a0a6e4d01`. The success gate prevented the class workflow from launching. No shared/global checker or frozen bulk run was changed. The owner queue retains the exact cached repro and requires runtime/resource cause resolution before another retry; no corruption or unrecoverability finding is inferred.

The single unmatched extracted file was a renamed candidate: the historical `Photos from 2022/20221024_143854 2.jpg` and original ZIP part 003 member `Takeout/Google Photos/Photos from 2022/20221024_143854.jpg`, both 22,719,395 bytes. Separate workflow `restoration-archive-alias-20261007-run01`, run `01a11776-57b6-7d33-a2b2-8eb570f00969`, proved exact native-file-ID member CRC/size, full JPEG decoding at 9,248 by 6,936 pixels, and matching historical MD5 `0710b98a2accd28be45e0f46f0eb632e`. Member SHA256 `ffd4ca51c647161089f269df3b7fd1fbb1d9d914f5e882a4894a0c011f1a57eb`; validation receipt SHA256 `ff25c068ac4c2b47916a4475bac34e6c73a95d2aaf339c4d334aa18c40692d31`; terminal receipt SHA256 `66386863a4c490faf037b243b73a4748094f04c96cec9080eec1431ab631f89d`. This good historical file is an identity anchor, not an additional zero-file repair.

All 4,555, 3,419 and 9,179 indexed members of the three separate historical extracted units are now accounted for by exact path/size matching plus that one confirmed renamed-file counterpart. This is cataloged-unit containment with an exact-byte alias anchor, not proof every extracted member has identical bytes or that the units constitute complete extractions of all 78,867 ZIP members. Preserve each extracted unit and the entire sixteen-part ZIP set separately in the reviewed placement manifest.

An existing full-ZIP hash-cache lookup by all sixteen exact native file IDs found no matching records; SHA256 `b28c37f21b6239b7a735c9da9b9a79bb4659ae6b4271919b22eb0614eab99f94`. The directory and bounded member checks do not claim whole-container CRC validation or a full 171-GB ZIP hash pass. No full archive download was triggered to fill this separate coverage gap.


