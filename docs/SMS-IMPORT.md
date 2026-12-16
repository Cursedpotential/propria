# Import your SMS backups in Workbench

This path uses the server's Drive connection, the XML parser and the workflow worker. You can leave Agent Chat closed. Connect to your Workbench network first.

## Start where the backup is

- **Already waiting for review** — Go straight to **SMS review** (`/sms`). Go to step 3. The page combines open reviews.
- **Already placed in your SMS Cell** — Start at step 2.
- **New SMS Backup & Restore XML on Drive** — Start at step 1. If the XML is only on your computer, put it in a connected Drive folder first. Keep other device holders separate. Call logs, PDFs, ZIPs and iMessage exports use different readers.

## 1. Place one backup

In **Browse files** (`/workspace?view=units&src_data=browse`), expand **google-drive** and the folder containing the XML. Use **Type → XML**. Check the file itself. Check the membership list and name the Package. Choose **sms** under **Destination Cell** for your own device. Use **Review placement**, check the source and destination, then **Apply**. Placement can move the file. Check **Activity** (`/activity`) for completed placement. If you see “added” with a failed move, stop here. Do not add the Package again.

## 2. Read the backup

Open **SMS review** (`/sms`) → **Process a placed backup**. Match the filename and path. If **View last export** appears, inspect it first. Leave the number blank to reuse saved lines, or enter your own line from that device. Choose **Process backup** once. Saved choices apply automatically. If every thread is decided the worker can start exporting immediately.

## 3. Decide only what remains

Read the previews. Each undecided thread appears once with matching filenames. Expand **Check new messages by backup** for per-file counts. Counts can overlap across backups. **Keep** selects the whole thread for RAW. **Drop** excludes it. Decisions carry across backups. If unsure, leave it undecided and use **Save progress** after making any other choices. Fully decided backups can finish while undecided ones stay open. Check the new-message count before finishing. **Save and export** starts the copy. **Save and clear cache** means the ready selections show zero new messages. The worker verifies that against RAW before clearing temporary data.

## 4. Verify the result

Watch the bottom line while you continue reviewing. Use **Refresh** or select the backup again under **Process a placed backup** and open **View last export**. The bottom line shows new messages, existing rows, cache status and workflow outcome. Use the receipt selector when several jobs are running. Open **RAW messages** (`/sbv/?table=sms_raw`) and look up a kept conversation by number and date. Check **Timeline** under **Normalized** (`/sbv/`) for tracked conversations. Other kept threads can remain in RAW. The table sidebar shows full counts. For RAW, select a conversation. In either view, enter search words or Eastern dates and press **Apply**. Use **First**, **Previous**, **Next**, **Last** or **Clear**. On a normalized message open **Source** for provenance or **Note / Flag** to add your assessment. Temporary SQLite cleanup happens after RAW succeeds and can precede normalization.

If the browser closes, reopen SMS review and check both the queue and last export before starting again. For a failed or unverified workflow, record the filename, time, error and Activity entry. Preserve the original and any remaining cache. A selected count alone tells you nothing about new rows.
