# Export Plan (Breakdown)

## 1️⃣ Locate platform API data tables
- Search for `sms_raw`, `normalized`, `attachments` tables in SurrealDB/PostgreSQL.
- Record table names and column structures.

## 2️⃣ Query tables via RPC/SQL
- Extract: message text, participants, timestamps, source type, attachment IDs.
- Store query in `query_extract.sql`.

## 3️⃣ Transform fields
- Convert timestamps → ISO‑8601.
- Resolve numeric IDs → textual representation (use `normalize` logic).
- Map attachment IDs → B2 file paths.

## 4️⃣ Create SQLite DB
- Script: `create_export_db.py`
- Writes transformed rows to `export_export.db`.
- Adds `conversation_key` column.

## 5️⃣ Render print view from SQLite
- Extend `PrintView` to read `export_export.db`.
- Verify selection, attachment inclusion, formatting.

## 6️⃣ Export to PDF / print
- Use existing `handleExportPDF` button.
- Test full flow: select → preview → export → print.

## 7️⃣ Validate against SBV defect
- Ensure pinned selections are not dropped.
- Adjust if needed.

## 8️⃣ Document and commit
- Write ADR (`docs/ADR-001-SBV-Export.pdf`).
- Commit, update Stele task, link Engram.