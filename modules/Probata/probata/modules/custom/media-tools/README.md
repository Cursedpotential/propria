# media-tools

> _Byline: Claude Code · Sonnet · 2026-11-12_

Run output and one script from the 2026-10 surveillance-video work, moved here from the repo root (cleanup 2026-11-12). Content judged by what it is, not by its old folder name.

- `twelvelabs-search/`: TwelveLabs search results (`*_search0N_pN.json`), the video index dump (`index_videos_raw.json`) and `drive_map.tsv` (clip name, Drive file ID, size, kind), 2026-10-14 and 2026-10-15.
- `video-sweep/`: surveillance clip inventory and zero-byte sweep lists (csv, txt, json) and `casevault_move.py`, which copies clips into `b2:salem-data/consignatio/casevault/SourceCorpus/media/surveillance` and verifies by MD5. It runs on ovh-files, in the folder that holds its manifest.

These are run outputs, not application code. The repo cleanup proposal (Tier 2a) plans to move run output to B2 with a catalog manifest; until then they live here.
