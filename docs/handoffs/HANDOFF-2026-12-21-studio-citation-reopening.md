# Studio intake and source reopening · 2026-12-21

- **DEAD** — No deletion, retirement or new move.
- **PIVOTED** — Reopen a saved citation through its verified recovery. New processing still requires the completed Vault move.
- **RULINGS** — Use the existing Studio browser and the move-then-metadata workflow. No new storage decision.
- **UNCOMMITTED** — No pending source edits for this increment. Preserve other sessions' changes.
- **BLOCKED ON OWNER** — Identify the exact source and destination before any new move.

## Objective and verified result

[Original assignment](HANDOFF-2026-12-21-propria-01-studio-source.md). Main 92e071d17, release 15946335f on the active Workbench baseline 7ce817c5c, Coolify mslexoyz4yqpanhceagvzpt8. TASK-314 and TASK-68 remain open. Private selectors sent to chats 02–04.

In Workbench open the accepted candidate via the Claims review link, expand Surrounding conversation, reload and expand again. Published claim and context matched. Candidate detail and the conversation endpoint matched exact text, version and two neighbors across 110 turns. Initial startup produced transient 502 and 500 responses. Repeated reads succeeded but opening was slow.

The original registration matched the publication source and the recovered Drive revision passed size and SHA-256 checks. Membership revision 5 matched. No completed move, and neither .PACK/package.yaml nor .PACK/manifest.json resolved at the published Drive prefix. Package now reports missing metadata. Processing and index still return 409.

## Remaining work

The Files UI hides selection when can_adopt is false on all seven Filestash roots. Live default Drive and scan root showed 260 versus 75 entries. Both opened a child folder. Verify a provider ID and version mapping before connecting either listing to adoption. Do not infer identity from names.

One existing SMS move at revision 68 had package.yaml, threads.json and one processing member. Two reads returned the same 64 thread keys and version. The hash-verified XML contains 1,489 SMS/MMS opening tags versus 12,416 declared. No full-history inference. Temporal showed earlier copy and process heartbeat timeouts and later first-attempt completions. No retry changes or resume test. Next prove an authorized selection through move, interrupted resume, unique membership and metadata reuse.

## Follow-up from 03 · preserve the original

The exact adopted chat Package was authorized for placement while preserving the source. The one original is already at the intended Vault path. The current Seafile head matched the Drive receipt by SHA-256 and length. Its prior revision-5 verified copy has no Package field. Studio refused the same operation under the Package with 409 Journal identity collision. No duplicate, source removal or approval occurred. Package lookup filters out that receipt and the Cell metadata lookup only includes its own metadata prefix. The existing completed move requires proof of source removal. Processing input returned 409. Sent the blocker privately to 03. A source-preserving admission decision remains open. Do not re-copy or fabricate source removal.

## Completed move · supersedes the copy-only follow-up

03 relayed Matt's correction to complete this specific move, including reversible Drive Trash. No permanent purge or processing admission change. The prior unscoped copy receipt was archived intact with a relocation log. Studio revalidated and registered the same Vault original. Drive confirmed its exact revision in Trash and its old path absent. Studio recorded source removal, then a completed move at membership revision 5. The authoritative .PACK YAML and manifest are at the Package root. The redundant nested metadata was subsequently removed as recorded below.

On the live API, placement with head verification reported placed and processing_ready true. Package and processing input both returned 200 with one Seafile source. 03 received the exact receipt and selector privately. The pre-release reader returned 409 after relocation. Reader 059a0dd11 (merged into main via fa9c2f9ec) ran against the deployed Studio mount and Vault under normal extraction admission, matching the existing approved citation, quote, two neighbors and all 110 conversation turns. 03 owns the coordinated worker and Workbench deployment. Recheck the saved claim after that release and preserve the existing review decision.

## Live Workbench readback

Studio 01 completed the authorized move of the selected chat Package at revision 5. Verified the existing Seafile original, preserved the unscoped journal, confirmed Drive Trash and source absence, and registered the completed move with Package metadata. No purge or admission change. Live processing input and Package returned 200. The approved reader at main 059a0dd11, deployed 03537d8f6 through Coolify mngozjzrdsxtkl5gjeiu26yg, reopened the exact quote and version with both neighbors matching 110 conversation turns. Workbench displayed Claim published and expanded Surrounding conversation. 03 received the eligibility receipt and span instructions. Source opening remains slow. The registered metadata is at the Package root.

After 03 requested a reader-only rollout, 01 released the single file atop 47594f0b6 with the existing compiled pin. 03 retains the subsequent combined release. No new extraction was started by 01. See the private coordination thread for the selector and exact receipt.

## Cleanup verified · 2026-12-21

The redundant nested .PACK folder and its two generated files were removed from Seafile after verifying they were outside the move manifest. Original ZIP and registered root metadata still match their SHA-256 receipts. The cleanup journal on the Vault writer records before and after revisions. No source bytes, review decisions or historical journal entries were removed. After cleanup Workbench returned the same version and quote, two matching neighbors and 110 turns. Studio still reports placed and processing_ready with one input. Claim and conversation took 24 and 22 seconds respectively in one live check. All seven Filestash roots still disable adoption. General intake and interrupted-run recovery through the UI remain open. Existing SMS thread reuse was verified, generation during fresh intake remains unproven.

## Studio follow-up · 2026-12-21

- DEAD — Leave the discarded backup in Drive Trash per Matt. Nothing was restored or moved. A recorded hash difference alone does not establish different messages.
- PIVOTED — The earlier historical chat repair stands. Selection, automatic SMS indexing and opening speed each require separate end-user checks.
- RULINGS — Preserve exact version and membership checks. No additional source move is authorized by this note.
- UNCOMMITTED — The shared checkout includes changes from multiple sessions. Compare individual blobs against main before staging.
- BLOCKED ON OWNER — None for readback. Coordinate Workbench restart with 03 while extraction is active. 05 is locating the owner-designated build server.

### Results and remaining work

- The existing SMS move endpoint gained automatic thread indexing in 352ea7499. The installed handler returned published for the same verified backup. The second pending-move activation route gained the same trigger in 6a7bb7346, awaiting release. The deployed process workflow generated the first index on one previously placed backup. It counted 525 of 525 messages across 102 threads. Two Workbench thread reads agreed on version and content, with one publication in the worker journal. Eight previous failed operations resumed into completed SMS moves with unique operation IDs and paths. A retried XML returned one processing member. A fresh automatic intake through the UI and a controlled interruption remain unverified.
- One other selected SMS run returned 211 distinct rows over five pages of 50 using the hex cursor, including 7 SMS and 204 MMS. All 211 were reused. The date field had 13 digits for both message types. The run counts 19 import attachment entries. Eleven images have stored paths and one JPEG returned 200 and exactly 2,605,690 bytes. Reconcile the other eight against native source parts before claiming complete attachment coverage. Neither normalization nor the entire Workbench click path was verified.
- Studio selection UI 0158fbd78 and server 6a7bb7346 separate draft preview from versioned Apply. The live Filestash connection maps Google Drive salem85 to google-drive. All 67 visible top-level names existed on the mount. Other providers still need explicit versioned bindings. Check Studio → Files → select file and folder → Package preview → prepare exact native selection. Verify unsupported sources fail clearly and do not move files.
- Reader 2e992d5b1 was deployed. On fa8cf8b4 the accepted claim and conversation reopened with the exact quote, version and two neighbors across 110 turns, taking 13 and 25 seconds. The subsequent 84e657984 overlapped independent reads. Source execution against the live backend took 3.59 seconds for approval, 5.46 for the quote, and 4.95 for the conversation reusing approval. Measure independent clicks on release. Do not infer admission from a historical read.
- The web inputs at 6ab09985b preserve af8384df9 and include only the checkbox and the three TASK-316 frontend files. Check the latest release tip before assembly. The seven-part Messenger import has a separate active placement owner. Verify the current receipt and raw and normalized counts before any replay. Keep private selectors in the original coordination thread.
- Combined release candidate 967d0a58a based on 3364afcda matches all compiler inputs in 6ab09985b. No cutover. Stele TASK-68 comment 50cfe160-d70f-4ad4-88e3-4318c9154e7b and Engram continuation recorded.

### December 21 live readback after the Intel release

Workbench 9f6ff4353 served the corrected Filestash controls. In Studio > Browse files > Google Drive salem85 a file yielded 1 proposed member (2.8 KB) and a folder yielded 2 (105 B). Cleared each draft. No apply or move. Native placement mapping is limited to the validated account. The accepted quote, version, both neighbors and 110 turns matched via live HTTP. Claim 14.26 s and conversation 26.59 s remain too slow. A timed in-process read spent 3.61 s in approval, 0.66 s resolving spans, 2.58 s obtaining a verified vault link and 2.72 s fetching the original. The selected SMS run exposed 8 JPEG and 3 PNG parts, all with paths. The import count of 19 remains unreconciled. No duplicate Messenger ingest or Platform restart.

The selected run's verified 60,866,577-byte XML has 217 source records across 211 distinct native timestamps. All timestamps were present in the 211 RAW rows. The native MMS payloads include 12 JPEG and 7 PNG files with 19 distinct SHA-256 values. All 11 stored hashes matched the original. Eight distinct images (4 JPEG and 4 PNG) are missing from the run's attachment list. The original is intact. SBV sms_cache.go skips picture extraction for previously present rows. Reconcile the per-run parts by native record and position before any repair, preserving the first run's paths. No additional import was performed.

The Messenger owner confirmed 65,426 current records after seven commits. Temporal progress returned seven committed members. The unsupported AI chat chunking step is an expected skip for messaging. Downstream Messenger selection failed separately and remains with the owner. No replay. The owner released the API and Proffer hold and 03 was notified.

The follow-up to the infrastructure request is TASK-348. The ContextForge Web UI serves from ARM over the original control ingress. The old application stopped with its rollback configuration retained. Intel builder transfer and recovery are recorded in e6ba4263f. The ARM LiteLLM image is present. The existing control-only Postgres connection and local consumer alias remain dependencies. No database exposure or inference cutover.

Messenger publication succeeded at 11:24 UTC. Temporal package_selected_messages_workflow returned published with 65,426 RAW and 63,737 normalized. A live facebook_raw query for the receipt run returned 63,737 messages and 1,689 calls. Coolify mczusoakwwiook2oejhatgh6 finished at e08ac3bf0. Messenger released its hold. The separate chat_semantic.py change da2bc08cc was absent from this worker.
