# Container Studio detector audit, 2026-11-04

> _Byline: Claude Code · Opus 5.5 · 2026-11-04. Owner request 20:04 EST: "a lot of the detectors are broke"; audit
> every detector against the real vault-v1 containers, table of expected vs actual, fix the broken ones._

Source: the 46 containers in the live workspace (`GET /api/studio/api/containers` and `/view` on rz41), read
2026-11-05 ~02:00Z. These rows were saved by scans run before today's fixes; "Fix" says what changes on a rescan.

| Detector | Container (source) | Expected | Actual (live) | Verdict | Fix |
|---|---|---|---|---|---|
| phone | +19062044529 (Evidence/Phone Records) | 1 thread package (txt, pdf, zip, folder) | 1 package, 24 files | OK | — |
| phone | +18102809875, +18106186399, +18109312190, +18108455244, +18102689630 (zip), +18103533592 (txt+zip), +18108532989 (txt), +18109199825 | 1 thread package each | 1 package each; missing attachments found elsewhere as candidates | OK | — |
| phone | +18102630686 - Mandy.pdf | 1 thread package (PDF rendering) | 0 packages, `no_thread_anchor` | Broken | bde0a558: `+number - Name.pdf/txt/zip` is the same thread |
| phone | +18102801581 - Adam/ (index.html + attachments) | 1 thread package (HTML export) | 0 packages, `no_thread_anchor` | Broken | bde0a558: an HTML export folder is a thread anchor |
| phone | Messages with Katrina/imessage exports/+18102689630, +18103533592, +18108532989 (attachments only) | Attachments of the thread in `Messages with Katrina/+number.txt/.zip` | Separate containers with 0 packages; `same_number_other_container` links them as candidates | Split by design | Not changed: grouping keys a phone set by folder + number, and merging export forms is the owner's call (candidate link stays) |
| phone | SMS-KK-3592/8103533592.csv | SMS thread for 810-353-3592 | generic, `unclassified_source` | Missing detector | None in the kit: no phone/SMS CSV or SMS Backup XML provider. Probata has SMS parsers; a kit provider is new work |
| facebook | meta-2025-Feb-21-07-10-49 | One package per Messenger thread | 16 packages, `media_only_fragment` | OK | — |
| facebook | Facebook Data | Activity pages only, no threads | 0 packages, `no_message_threads` | OK | — |
| facebook | Court & Legal Project (`source-root`) | Messenger threads | 19 packages | OK | — |
| snapchat | Snap_Export_2025-04-11 | Chats, memories | 70 packages | OK | — |
| snapchat | mydata~1756503501136 (in Court & Legal Project) | Snapchat export only | 4,257 members (1,438 PDF, 1,407 DOCX of the legal folder), 0 packages, `root_index_references_unresolved` | Broken | bde0a558: files beside the export become a generic container. The export itself lists 21 index targets that are not in the vault (`html/account.html` …): an incomplete copy, so 0 packages may stay correct |
| google_takeout | 11 rows "vault-v1 (files directly here)", "Phone backup", "Google Takeout" | One container per part set (stamp + job), services as packages | One container per folder scan, partial sets, several twice; `b2-vault-v1` / `source` keys with `takeout_index_unreadable` | Broken (scope) | 3798bca4: `/api/takeout/sets` + `/propose` build each set across all folders. Needs the Superindex login on rz41; then merge the old rows into the sets |
| google_takeout | archive_browser.html | Export index | Proposed as a service package named `archive_browser.html` | Broken | 3798bca4: a file directly under `Takeout/` is not a service |
| ai_chat | AI_Chats, chats, chats/ChatGPT_…, transcript/mattsalem85, transcript/salenma, context, context - Copy, Court/AI Chat Transcripts | AI-chat containers, one package per conversation, home `containers/ai-chats/<platform>/` | generic, `unclassified_source` (scanned before ai_chat was registered) | Missing | e13b5bf4 / 7e73fa3e: registered; auto scans sniff by content. Needs a rescan |
| generic | .claude | Unclassified (not Snapchat) | generic | OK | — |
| generic | 9 (`9.aut`, `autopsy.db`, Solr index) | An Autopsy case folder | generic | Not doing | Owner 2026-11-05: no Autopsy provider; the folder stays generic. SQLite previews in the viewer |
| generic | Court, Court/Archive | Mixed legal documents | generic | OK | — |

## Still open
- Rescan after rz41 picks up bde0a558: Phone Records, Court & Legal Project and the AI-chat folders.
- Takeout: Superindex login on rz41, then propose each set and merge the old per-folder rows.
- New providers (owner 2026-11-05): SMS Backup XML with its calls XML is built (f4e163c94). Autopsy is not being done. The Call Data CSVs and mbox are not now.

## After the rescans (2026-11-05 ~02:30Z, rz41 lvkohhak = bde0a558 + 71cd8863)

Mount rescans of Phone Records, AI_Chats, chats, context, context - Copy, transcript/mattsalem85, transcript/salenma,
Court/AI Chat Transcripts and Court & Legal Project (they write Container Studio working rows only).

| Container | Before | After | Verdict |
|---|---|---|---|
| +18102630686 - Mandy.pdf | 0 packages | 1 package | Fixed |
| +18102801581 - Adam/ | 0 packages | 1 package | Fixed |
| iMessage attachment folders (+18102689630, +18103533592, +18108532989) | 0 packages, same-number candidates | unchanged | As designed (owner's call to merge) |
| transcript/mattsalem85 | generic, 0 | ai_chat, 66 conversations, home `containers/ai-chats/mixed/` | Fixed |
| transcript/salenma | generic, 0 | ai_chat, 21 conversations, home `containers/ai-chats/mixed/` | Fixed |
| Court/AI Chat Transcripts | generic, 0 | ai_chat, 2 conversations, home `containers/ai-chats/chatgpt/` | Fixed |
| AI_Chats | generic, 0 | generic + 4 conversations; `ai_chats_in_mixed_folder` (8 work-product files, 12 sidecars without a conversation) | Mixed folder, as designed |
| chats | generic, 0 | generic + 62 conversations; 32 work-product files | Mixed folder, as designed |
| Court & Legal Project | 4,257 files under the Snapchat container | generic container (4,254 files, 12 conversations, 1,441 work-product findings), Snapchat container 3 files, Facebook 19 threads | Fixed |
| context, context - Copy | generic, 0 | generic, 0 (no chat signature in the files) | OK |
| meta-2025-Feb-21 file tree | timed out at 180 s | 2,007 entries in 2 s | Fixed (71cd8863) |

Found during the rescan: a rescan added to the old rows instead of replacing them, so old findings
(`no_thread_anchor` beside the new package) and the Snapchat container's 7,265 old file rows stayed. Fixed in
b4a8483d (a rescan replaces a container's rows and keeps triage selections); the same rescans are repeated after
it is deployed.

## Second rescan (2026-11-05 ~05:55Z, rz41 cmsfeumc = b4a8483d + 87c7a1a1 + ee93fa23 + 6d728324)

- Rescans now replace a container's rows (b4a8483d) in bounded, retried batches (87c7a1a1, ee93fa23).
- Court & Legal Project: 363 s, 3 containers, 31 packages. The Snapchat mydata~ container's file tree lists 3 files
  (it listed 7,265 stale rows before).
- chats: 62 conversations, no error (it answered 500 on the 30 s delete timeout before).
- Takeout set 20250821T181249Z-1 container view: 149 KB in 4.5 s (15.5 MB in 9 s before); 500 of 53,547 Google
  Photos members inline, the rest on the package tree (6d728324).
- Takeout: 8 sets proposed as one container each across folders. The 11 old per-folder rows were merged into them
  2026-11-05 ~07:25Z with the owner's OK (delete_container(old, merged_into=set) in the live container; each old ID
  opens its set with `merged_from`). Left as they are: "Takeout - matt.salemnet" (extracted folder, not a part set)
  and the mixed "b2-vault-v1" / "source" rows. Workspace now 45 containers.

## Sample check, two folders per detector (owner 2026-11-05: "make sure each thing can be detected")

| Detector | Sample folder | Result | Verdict |
|---|---|---|---|
| facebook | meta-2024-Apr-30-22-04-48 | 18 Messenger threads | OK |
| facebook | social backup (fb) | 30 threads | OK |
| snapchat | social backup (snap data) | 20 packages (10 chats, 9 snap activity, memories) | OK |
| snapchat | Snap_Export_2024-11-24 | 1 memories collection (no chat history in this export) | OK |
| snapchat | Snap_Export_2025-04-25 | Before: 0 packages (the 2025 layout links chats from onclick buttons). After 4f433e45: 61 packages (36 chats, 25 snap activity), no findings | Fixed, live |
| ai_chat | Raw AI Chats | 8 conversations, mixed-folder finding | OK |
| ai_chat | Google AI Studio | Before: 0 packages (extensionless AI Studio prompt JSON). After 4f433e45: mixed folder, 10 Gemini conversations; 14 more app-builder / code-assistant histories open with `chunkedPrompt.chunks` and keep `runSettings` past the 16 KiB head, so they were missed. After 3d6003be4: 24 Gemini conversations; the rest are AI Studio app folders, two `applet_access_history*.json`, a dupeGuru HTML export (`export.htm`, `exportHead.html`) and two `.json.txt` work-product files | Fixed, live |
| phone | Call Data | Before: generic ("+1 (810) 353-3592 2.pdf" not read as a number). After 4f433e45: phone container +18103533592, 1 thread package, no findings | Fixed, live |
| google_takeout | set 20250302T161649Z | 27 service packages | OK |
| google_takeout | set 20250209T092609Z | 0 packages: both copies are invalid ZIPs (one a stub) | OK (data) |
| sms_backup | sms (4 sms-*.xml, 6 calls-*.xml, 708 files with the engine's .derived output) | Before: generic, 0 packages. After f4e163c94 (rescan 2026-11-05 ~15:18Z, 111 s): one sms_backup container ctr_3be472f478cb10c49af0959c, home `containers/messaging/sms-backups/`, 298 packages (154 conversations, 144 call-only numbers, 11 MMS groups), 25,953 distinct records across the 10 backups; the first backup's 12,389 records equal the engine's derived manifest; 112 packages link the engine's derived thread NDJSON. Largest: +18103919475 (Jennifer Symons), 9,855 records. The old generic row ctr_1278ed6f0c9d40b3804a1ad5 is still in the workspace | Fixed, live |
| none | Call Data conversation CSVs, mbox (8 .mbox) | generic | Not now (owner 2026-11-05: the CSVs are not the real call data) |

The SMS Backup detector counts the SMS, the 1:1 MMS and the calls with one number as one package: the owner's own number (+18102594380, the FROM of a sent MMS) is dropped from the key, where the engine's thread keys keep it (`2152850413` and `2152850413_8102594380`). Each package lists the engine keys.

Rescans of the three fixed samples ran 2026-11-05 ~10:05Z on rz41 iy0u0h8m (4f433e45); Google AI Studio again
~10:20Z on rz41 s0frxmfk (3d6003be4).

