# Verified source-pattern catalog — no rediscovery required for these shapes

**Basis:** Prior read-only Google Drive metadata/folder listings, fetched source text/indexes, and source ZIP header inspection, Oct 31, 2026. This is a bounded source inventory, not a claim of globally exhaustive search. Real source contents and private messages are not embedded in the buildkit. All test fixtures are synthetic reproductions of the structural patterns below.

## Phone Records — `My Drive/Court & Legal Project/Communication Data/Phone Records`

Verified parent folder: https://drive.google.com/drive/folders/1U1Af71pGsbwVYy0prtCDZv0iwgE76mRN . Additional same-named `Phone Records` folders exist in different parent paths; never treat name equality as proof of same source.

Target group: `+19062044529` (the +number is an identity signal, not proof of the physical owner's legal identity).

| Source | Drive URL | Observed role |
|---|---|---|
| `+19062044529.zip` | https://drive.google.com/file/d/10p5wtBwyKKDbPJMJysTTaywISMenRHYN/view | ~12.95MB original source ZIP; index.html and 19 PNG ZIP members |
| `+19062044529.txt` | https://drive.google.com/file/d/1QZZw31_TV4KXMqexT4eO29bJwnKEKgQY/view | 6,389B text transcript, includes an `[Attachment(s): ...]` listing 19 PNG names |
| `+19062044529.pdf` | https://drive.google.com/file/d/1FOsUFBeTya2FiC0XM7AwTUXruM_9StCG/view | 8,395B PDF of the same conversation, linked rendering, separate version |
| `+19062044529 - Jake/` | https://drive.google.com/drive/folders/1tzbwGQZQlMBp8Pl_TFovPcswUo6iIXUi | Companion extracted tree with 19 PNGs, `.trash/index.html`, `BooBoo.pdf` candidate companion |

The 19 named extracted PNGs matched the ZIP's member **filenames and reported uncompressed sizes**, not yet SHA-256; the index was relocated to `.trash/index.html` in the extracted tree while ZIP root contains `index.html`. The alternate contact-named folder in another same-named Phone Records folder contains six filename/size candidates, NOT confirmed duplicates. `BooBoo.pdf` has unproven conversation membership and must not automatically enter the package. Other sibling files include a 2.8GB SMS XML and unrelated legal PDFs; *same parent folder alone is not a container-membership signal*.

**LOCKED PATTERN:** one logical container groups all confirmed related ZIP/TXT/PDF/extracted folder files; inside it one `human_conversation` package can use the ZIP and/or TXT as primary anchors, and references PDF and attachments. Package is registered ONLY on Keep. No ZIP-only container.

## Snapchat — `My Drive/snapdata`

Source root: https://drive.google.com/drive/folders/1p3IPtwVGLzj1E6fIq7b5_85MqtIJPIcv . Its top level contained 66 direct entries (17 folders, 5 ZIPs, 8 HTML files, 26 JPG, 8 PNG, 2 MP4). Renamed copies, `mydata~timestamp` ZIP/extracted pairs, `Snap_Export_*`, `Snapchat_Merged` and loose media coexist. `Snapchat_Merged` is a derivative *candidate*, not automatically an original export.

### Four separate index roles

| Index | Actual meaning | Detection rule |
|---|---|---|
| `index.html` | links export section documents | parse relative `href` and resolve to `html/...` within same export |
| `html/chat_history.html` | per-user Chat subpages | `chat_history/subpage_<username>.html` expected inventory |
| `html/snap_history.html` | per-user Snap activity subpages (NOT chat transcript) | `snap_history/subpage_<username>.html` expected inventory |
| `memories/memories.html` | media inventory, including image and video references | **both `<img src>` AND `<video src>`**; date UUID filenames, main/overlay variants |

Two manually inspected JSON exports from different generations: Apr-2025 `chat_history.json` 41 username keys and 170 record objects; Jun-2025 10 keys and 89 records; ten usernames overlap; 68 matching record candidate fingerprints, 102 left-only, 21 right-only under selected message fields. Do not infer deletion merely from differences, and do not conflate the export account with a counterpart. Key JSON fields `From`, `Media Type`, `Created`, `Content`, `Conversation Title`, `IsSender`, `Created(microseconds)`, `IsSaved`, `Media IDs`. A **single JSON file stores many users**; that file is one package, never cut into per-user record ranges, and the detector reads no record (HARD RULES, Matt 2026-11-16 02:05: never split a file; dependent files stay with their file). Per-user groups and the HTML/JSON comparison belong to processing.

Apr-2025 chat history index (https://drive.google.com/file/d/1bLxpLveq6kmyya6lwrVPoKDjkoTjJp8A/view): **41** distinct subpage references, only **16** in the bounded corresponding extracted page folder, **25 unresolved in that folder** (preliminary 40 was corrected to 41). Jun-2025 index (https://drive.google.com/file/d/1zZvhhUasaWflI60EzrU0svOeAloEmjeQ/view): **10** references, **8** corresponding pages, **2 unresolved in that folder**. Missing in folder is NOT globally missing; archive members/other copies may fill gaps.

Memories index A https://drive.google.com/file/d/1Mg7WFk3M93QBgoW9CdZ-UNkCHhWGzixy/view : **671 IMG + 25 VIDEO = 696 unique** expected targets (653 JPEG/18 PNG/25 MP4), across 2020–2025. Index B https://drive.google.com/file/d/1gk6f-GgsawFTYxlthURwLVepYvtUf6ZP/view (if URL fails, search exact 1gk6f-GgsawFTYxlthURwLVepYvtUf6ZP ID): 601 IMG + 25 VIDEO = **626**, strict subset of A. Index C https://drive.google.com/file/d/1tCvN6uNCGc1yi9lb_63WjlONabKZhTe2/view : 425 IMG + 22 VIDEO = **447**, also subset of A. Across five inspected media locations, filename matching found **673/696**, leaving **23 unresolved in those locations**. A single A-related folder had only 65/696 while B-related folder had 614/626. Some returned HTML contents were NUL-filled despite nonzero Drive size. Mark as unreadable and preserve original; do not assume the index's absence or damage authorizes media deletion.

`friends.json` supplies `Username`, `Display Name`, and source status; it is an identity signal, NOT proof that messaging occurred. `account.json` Basic Information supplies account username/name. `snap_history.json` is distinct from `chat_history.json`; `chat_media/` and loose media may be linked by Media IDs but not simply by date.

## Facebook / Messenger

Source examples: https://drive.google.com/drive/folders/1BBHcceYBYxrs0eKhFTqv3P54PwVWUOJB ; a detached GIF-only thread fragment: https://drive.google.com/drive/folders/1OgyiM1_irNQrH10vf5SU1fInektHfjT2 .

One 2024 conversation directory had **nine JSON message segments and five HTML segments**, with directories for photos, videos, audio, GIFs and files. Segment counts can differ due pagination/format coverage; this mismatch **does not** prove four missing HTML pages. JSON messages may be large: two observed segments held about 10,000 message records *each*. Normalized member pointers must preserve source export/representation, native thread path and participants including reactions/edits/deletions where present.

Fragment under `messages.bak.<timestamp>/archived_threads/miguelgibson_1866165093468038/gifs/`: three GIFs, no transcript in inspected branch. Other folders had same thread identifier and matching two filenames/sizes, with a separate HTML `message_1.html` observed elsewhere. Candidate SAME_CONVERSATION/FOUND_ELSEWHERE links, **not** proof of byte identity or an excuse to delete/merge. Different Facebook accounts MUST stay distinct even if contact names match.

User confirmed: human conversations first, atomic groups, bulk Keep, person roster with group override, separate HTML and JSON variants linked for comparison, never split attachments away. No handoff should claim a verified identity match based only on name.

## Google Takeout

Critical user correction: **`archive_browser.html` indexes the entire export across ALL ZIP parts**, not merely the volume containing the index. Read its export ID/UUID/account email/product counts/relative links as expected inventory, then compare to ZIP central directories across all related physical archive volumes and extracted counterparts. Some browser versions have only product counts and no individually accessible link enumeration.

Source series often `takeout-<UTC timestamp>-<series>-<part>.zip`, but observed files also have concatenated numeric suffixes, copy suffixes, changing MIME types and zero-byte placeholders. Filename grouping alone produces candidate associations. Google Account `ChangeHistory.html` and `SubscriberInfo.html` can identify stable account ID/email; `Profile.json` is another signal. Two copy-named extracted folders were found to carry **different Google account IDs**; never merge by folder number/name. One index (~192KB, Jan-2026) exposed a single Google Fi category/10 files and no parsed relative links; another (~468KB, Feb-2025) listed 16 product categories/165 relative links. Large Drive folder listing over 500 entries was incomplete; do not assert missing files based on first-page counts.

The prior instruction to ignore a Google Photos directory applied to one bounded Drive inventory task; this is not a global provider exclusion.

## Confidence, missingness and original source policy

- A confirmed `SHA256` is evidence of byte equality. A matching name or reported size is only a **candidate**.
- A human-centered display name may change; preserve native IDs and source account/participant relations.
- `unresolved_in_scoped_inventory` is *not* `globally_missing`.
- An older export can be more complete in some threads than a newer one.
- Data extraction / repair should remain outside recognition and should never alter immutable original files.
- The module presently implements a bounded subset of this complete desired behavior; see `CAPABILITIES.md` before claiming a provider is fully comprehensive.
