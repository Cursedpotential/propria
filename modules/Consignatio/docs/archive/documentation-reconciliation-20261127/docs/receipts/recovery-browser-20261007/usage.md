# Recovery database usage

Byline: Codex / GPT-6 / 2026-10-07.

Open recovery-browser.html for a portable searchable table: default is only 8,472 still-searching files. Filter directory/source/type/extension/size; click column headings to sort, click a row for source/quarantine/candidate locations, download filtered CSV or copy the filter summary.

Open recovery.sqlite in a SQLite database browser. The `missing` view contains only the 8,472 still-searching rows. `candidates` is a physical table of linked healthy copies. `candidate_files` shows the 11,454 locations with found replacements or competing alternatives. `restored` contains 91 verified repairs. `files` retains all 20,017 original locations so history and candidate links survive status changes. `missing_by_directory`, `missing_by_type`, and `counts_by_status` provide summaries.

```sql
SELECT * FROM missing WHERE extension = '.jpg' ORDER BY directory,filename;
SELECT * FROM missing WHERE directory LIKE '%Takeout%' ORDER BY source,directory;
SELECT f.filename,f.directory,c.provider,c.bucket,c.object_key,c.sha256
FROM candidate_files f JOIN candidates c USING(file_id);
SELECT * FROM counts_by_status;
```

New candidate inserts automatically move the linked file out of `missing` and into the found/alternative status; distinct candidate hashes produce the multiple-alternatives status. A completed restoration can be marked by updating `files.status` to `RESTORED_VERIFIED` and storing its actual readback evidence in `repair_evidence_json`. The status-change trigger records history. Never mark a copy restored merely because a candidate exists. No rows need deletion or physical movement between tables.

The SQLite file is an editable dated export, not another canonical catalog. Editing it does not change PostgreSQL or source files. The HTML is a separate snapshot and does not write into SQLite. Types are extension-derived; source paths and raw quarantine locations are retained. `source_location` is reconstructed by removing the recorded quarantine path component where available; otherwise it retains source plus relative path. Hashes on `files` describe damaged bytes, not original identity. Healthy hashes belong to `candidates`.
