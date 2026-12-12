# Approved ChatGPT export source recovery

Agent: `recovery_inventory`. Date: December 12, 2026. Read-only source-location and metadata inventory.

## Matched local source

The parent-designated existing read locator is:

`D:\Case_Bible\AI_Chats\ChatGPT\_TO_SORT\export_2025-12-20_hash.zip`

Its observed metadata matches the supplied archive identity:

| Property | Readback |
| --- | --- |
| Filename | `export_2025-12-20_hash.zip` |
| Size | 495,086 bytes |
| SHA-1 | `e34da9dd9868e64f2e7a64205af076fc0e739cc3` |
| SHA-256 | `ce7622e4b60bcb149f67a136623d7cd6346e881aea03fd05999cfcb9db48f2fc` |
| Last write time | 2026-06-08 20:04:22 local time |
| ZIP member metadata | `conversations.json`, 1,186,606 bytes |

The SHA-256 above is for the ZIP bytes. The separately supplied `processing_input_sha256` (`3655d7af72aadf3677d4a7d28727c1498fd1d88a19130ff8455069fc57cb653d`) identifies a member/transformed input, not the ZIP; it was not recomputed. No archive member was extracted or read.

## Other byte-matching local copies

Exact-basename search under `D:\Case_Bible` found these additional copies. Each was independently observed as 495,086 bytes with the same supplied SHA-1. They are recorded as existing locations; this report does not designate them as source of record.

```text
D:\Case_Bible\KnowledgeBase\ai-chats\chatgpt\_intake\export_2025-12-20_hash.zip
D:\Case_Bible\follder\chats\chatgpt\_TO_SORT\export_2025-12-20_hash.zip
D:\Case_Bible\.review_hold\duplicates\swept\_SWEPT\AI_Chats\chats\chatgpt\_TO_SORT\export_2025-12-20_hash.zip
D:\Case_Bible\.review_hold\duplicates\swept\_SWEPT\AI_Chats\Gemini\export_2025-12-20_hash.zip
D:\Case_Bible\.review_hold\duplicates\swept\_SWEPT\Archive\_DUPLICATES\AI_Chats\chats\chatgpt\_TO_SORT\export_2025-12-20_hash.zip
D:\Case_Bible\.review_hold\duplicates\swept\_SWEPT\Archive\_DUPLICATES\AI_Chats\Gemini\export_2025-12-20_hash.zip
D:\Case_Bible\.review_hold\duplicates\swept\_SWEPT\chats\chatgpt\_TO_SORT\export_2025-12-20_hash.zip
D:\Case_Bible\.review_hold\duplicates\swept\_SWEPT\Legal_Knowledge_Base_Obsidian\Legal_Research\Legal_Knowledge_Base_Obsidian\Reference_Materials\AI_Resources\chats\chatgpt\_TO_SORT\export_2025-12-20_hash.zip
D:\Case_Bible\.review_hold\duplicates\swept\_SWEPT\Legal_Knowledge_Base_Obsidian\Reference_Materials\AI_Resources\chats\chatgpt\_TO_SORT\export_2025-12-20_hash.zip
D:\Case_Bible\Archive\_DUPLICATES\Legal_Knowledge_Base_Obsidian\Legal_Research\Legal_Knowledge_Base_Obsidian\Reference_Materials\AI_Resources\chats\chatgpt\_TO_SORT\export_2025-12-20_hash.zip
```

The primary local locator's SHA-256 was calculated directly from its existing bytes. The other paths were checked for size and SHA-1 only. No archive copies were created, moved, renamed, or deleted.

## Google Drive and native identifiers

Google Drive metadata search was limited to the connected account `salemnet`; it is not a search of every account or shared drive. Metadata-only searches returned zero results for:

- Exact name `export_2025-12-20_hash.zip`
- Name prefix `export_2025-12-20_hash`
- Supplied ZIP SHA-1 `e34da9dd9868e64f2e7a64205af076fc0e739cc3`
- Supplied processing-input SHA-256 `3655d7af72aadf3677d4a7d28727c1498fd1d88a19130ff8455069fc57cb653d`
- Existing reference `ctr_b87840501c5a3685d6b48770`

No Google Drive file ID or Drive version was returned. The local file path and digest are the available read locator and byte identity. The existing source note [HANDOFF-2026-11-11-orchestrator.md](../../../../Propria-task22-20261208/docs/HANDOFF-2026-11-11-orchestrator.md) associates `ctr_b87840501c5a3685d6b48770` with the basename; that `ctr_` reference is not a Google Drive file ID.

The Google Drive search tool searched metadata only and did not fetch file bodies. Storage Read and Storage RW filename-index search endpoints both returned HTTP 404 during this inventory, so no indexed-storage locator or native metadata was available through those tools.

## Linode and Holdings inventory

The existing Linode volumes were checked by filename only. An exact-basename walk under `/data/probata/volumes` (maximum depth 8) found no `export_2025-12-20_hash.zip` file. Existing Holdings-related locations observed by directory metadata were:

```text
/data/probata/volumes/duckdb-elt/holdings-v7-merged-20261203
/data/probata/volumes/duckdb-elt/holdings-canary-20261128
/data/probata/volumes/devbox/home/.config/propria/holdings-ducklake
```

No Holdings index query against Tantivy, DuckLake, or Parquet rows was performed; the storage index connector was unavailable as noted above. The bounded filesystem search establishes no loose ZIP under the searched volume path, but does not establish absence from indexed rows or object-store metadata. No B2 query or access was made.

The existing devbox recovery/work trees were searched by directory name (`task22` or `chats`, maximum depth 8) and contained no matching directory. The earlier task22 checkout and main `.local` were also searched for the exact ZIP basename; neither contained it. The supplied SHA-1 and processing-input SHA-256 strings had no matches in main `.local`.

## Other local search scope

An exact-basename filename search of `C:\Users\matts\OneDrive` returned no match. `D:\Case_Bible` was searched and yielded the matching paths above. A subsequent broad search was stopped while traversing `D:\Backup`; no negative finding is claimed for that path. Recursive filename searches were not reached for `E:\AI_Workspace`, `F:\case`, `F:\Users`, `G:\Case_Bible`, `G:\Various Files`, `G:\New Folder With Items`, `P:\My Drive`, `P:\Other computers`, `R:\My Drive`, or `R:\Other computers`. No full-content scan was run.

## Boundary

This report records existing file locations and integrity metadata only. It does not choose among identical bytes, infer source-version authority from timestamps, or perform a restore or placement. The parent owns subsequent use of the named read locator. This report is the only file written for this inventory; no source or archive bytes were changed. Private chat content and credentials were not inspected or included.
