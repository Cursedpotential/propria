# Copy quality in Unity's file catalog: proposal for Matt (2026-11-23)

> Byline: Claude Code · Opus 5.5 · 2026-11-23. Nothing has been written to any catalog; all counts below come from read-only queries.

## 1. Where the old index recorded copy quality

| Quality | Where it lives now | Rows |
|---|---|---|
| Scrambled (random head, no format marker) | The `si_scrambled_objects_20261002` / `raw_duck.scrambled_objects_20261002` tables are **gone** from PG and are not in the si archive. The surviving record is the CSV `b2:salem-data/propria/repo-archive/run-output-20261112/modules/Consignatio/docs/receipts/2026-10-02-scrambled-files-all.csv` | 16,812 rows. Category A (intact twin known) 13,142 rows / 3,393 sha1. Category B (no twin) 3,607 / 918. Category C (suspect: encrypted or signature types) 63 / 31 |
| Scrambled, folder | `archive/_quarantine/scrambled-20261002/` on B2 | 4,227 live objects. Every indexed one matches the CSV by sha1 |
| Zero-filled | `si.si_copy.exclude_reason` (live PG) | `all_zero` 50,691 rows / 7,705 sha1; `zero_byte` 70,755 |
| Zero hash per size | archive `server-archives/casebible-pg-si/si_zero_hash` | 196,344 sizes |
| Integrity findings | archive `si_integrity`, already ported to Unity `casevault.index.integrity` | all_zero 107,311; zero_byte 70,756; verified_good 137. Keyed by file_id: only 41,081 of the all_zero rows still match a current file |
| Other | `si_integrity_hold` (53,840), `si_corrupt_recovery` (47,058: name+size good-copy search) | Both are derived from the zero-filled findings above |
| Not quality | `junk_excluded` (56,839) is a path regex (node_modules, .venv…), so it is not brought over. `quality_flags` hold metadata review flags only. `si_evidence_quality_20260920` covers 4 SMS/call sources | — |

## 2. Design: extend `unity_files_refresh_b2.py`, the one writer

New columns on `casevault.index.files`, applied to every provider and keyed by **content** (sha1+size, or md5 for rows without a sha1), so key moves never lose them:

- `copy_quality`, with these values:
  - `scrambled`: categories A and B, plus any sha1 found under the scrambled folder (Matt's one accurate folder).
  - `scrambled_suspect`: category C. Flagged, never excluded.
  - `zero_filled`: the hash equals the all-zero hash for its size.
  - `empty`: size 0.
  - `verified_good`
  - null = **unchecked, not proven good**.
- `quality_basis`: which record said so.
- `good_copy_sha1`: the intact twin, for category A.

Inputs read on every run: the scrambled CSV, `si_zero_hash` (the 53,572 sizes it lacks are computed in-run), and the scrambled folder.

What it matches in index v5 (stale, see §3):

| Value | Rows |
|---|---|
| scrambled | A 13,536 · B 4,020 (b2 4,410) |
| suspect | 92 |
| zero_filled | 21,096 (b2 10,012) |
| empty | 57,256 |

- 99 keys outside the scrambled folder share a scrambled sha1.
- 3,193 of 3,393 intact twins are in the index.

## 3. Refresh first (from the parent session)

- The index is stale: v5 holds 1,544,121 B2 rows, and live B2 has 1,053,767.
- Dry run of the repo writer on ovh-files: 7 min 46 s, peak 2.98 GB, about 1,100 B2 list calls (Class C, under a cent).
- Run the refresh and the quality stamp as **one** writer run.

Before the write:

- Deploy the repo version; the host copy is older.
- The writer must re-register the columns in Unity.
- `unity_index_port.py providers` also rewrites `files`, with a fixed 16-column schema. It must carry the new columns or be retired.
- Test the schema change of the Delta overwrite on the devbox first.

## 4. Where copies get chosen, and the change

| Site | Change |
|---|---|
| Search `search_cache.copies` / `search_catalog.copies_sync` | Return `copy_quality`; leave known-bad out unless asked |
| Container Studio rescan `propria_containerkit/locations.py` `refind_in_unity` | Drop known-bad copies before choosing |
| Placement `Probata/server/studio/source_index.py` `_match` | Refuse a known-bad source and name `good_copy_sha1`'s key |
| `propria_containerkit/reassembly.py:91` | Ranks by folder names today, which breaks the folders rule; replace with `copy_quality` |
| Dedup keeper `b2_dedup_plan_20261113.py` | Duplicate sets are byte-identical, so quality cannot differ inside one. Drop or flag sets whose content is bad, and point to the twin |
| Container Studio mount scan | Look up members' quality by key |

## Decisions for Matt (my additions, not his)

1. Flag `empty` separately from `zero_filled`?
2. Category C: flag only, never exclude?
3. `junk_excluded`: leave it out (it is a path rule)?
4. Let `verified_good` override a zero match, as the old index did?
