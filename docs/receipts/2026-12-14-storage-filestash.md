# Storage Read and Storage Write switched to Filestash

[Routing task](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-293) · [One-deployment storage ruling](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-265) · [OpenList baseline](2026-12-14-dns-mcp-reads.md) · [Prior native file verification](2026-12-09-linode-postboot-auth-workers.md)

The two existing ContextForge virtual servers now use native Filestash tools from the existing private `holdings-filestash` gateway. The old seven REST registrations targeted the stopped OpenList origin. Their associations were removed from these two virtual servers. The Filestash MCP serves the existing private Holdings WebDAV tree.

| Named route | ContextForge server ID | Catalog | Owner-authenticated live result from Hetzner |
| --- | --- | --- | --- |
| [Storage Read](https://storage-read.mcp.mitechconsult.com/mcp) | `c83487af917a423b96aa2e8c601a5605` | `ls`, `cat`, `pwd`, `cd` | Native tree browse and exact file reads passed. A call to `holdings-filestash-rm` returned `Unknown tool`. |
| [Storage Write](https://storage-write.mcp.mitechconsult.com/mcp) | `e97971505cba4833ab5c1149f233c323` | The four read tools plus `save`, `mkdir`, `touch`, `mv`, `rm` | Native tree browse, exact file reads, and creation and removal of the authorized disposable file passed. |

The wire names have the `holdings-filestash-` prefix. Both named endpoints returned HTTP 401 to anonymous and invalid-bearer initialization. Their discovery documents advertise their exact named URLs, the existing Logto issuer and their respective `storage:read` and `storage:write` scopes. All 4 and 9 tools matched the original owner and remained private. The server team has one active member, its owner. The server IDs, personal team, enabled OAuth status, OAuth approval and stored OAuth configuration hashes matched the before-state.

## File access

The initial native probes returned `Service Unavailable` for Exchange and an empty list for Salem85. After the existing Holdings broker was repaired and restarted, both named routes listed five configured roots. `Desktop share`, `Google Drive salem85`, and `Probata exchange` passed actual file reads. `Google Drive salemnet` and `Google Drive salemnma` still have invalid provider grants. The unavailable B2 mount was removed from the active tree. [Provider repair and independent file verification](2026-12-14-filestash-drives.md)

At 19:54 Eastern, both named endpoints listed 63 actual entries in Salem85 and 21 entries in the Exchange README's parent directory. Both returned the following existing files with HTTP 200, no tool error, and SHA-256 matching an independent storage read.

| Existing file | Bytes | SHA-256 |
| --- | ---: | --- |
| Google Drive Salem85 Markdown | 4,850 | `01d216ed345c3544ce1e15449f957160851947614eb898e18346dda1c00bc97e` |
| Probata Exchange API README | 1,383 | `8af5c2358689238ce8147aacc56bb11556d1c4735066eff64b884210dd5b4a5e` |
| Desktop share README | 2,512 | `4a975e118b0f93dd2588226a977867903f8335e68fc7542c49ca20c42671ac43` |

Storage Write saved one authorized disposable file under `/Probata exchange/` after both endpoints confirmed the path was absent. Both endpoints read back the exact 91 bytes with SHA-256 `e150d7f2e3d17394aab83254299ded2811c336f499f512291f957c0e0ff951d6`. Storage Write removed the file, and both endpoints confirmed that `_task293-storage-mcp-check-24eeeed82b9546d0b388f9d1585c8911.txt` was absent.

## Installed connectors

Both installed Storage connectors still advertise the old OpenList tool inventory. Using either installed `storage_stat` tool on its formerly valid `/exchange` path reached ContextForge and returned `Unknown tool: storage-stat`. Plugin Management showed the existing connections still hold `storage:read` and `storage:write`, respectively. Plugin Creator readback showed both private plugin releases contain only an App binding and plugin manifest. Their tool schemas belong to the hosted Apps. ContextForge already advertises the replacement tool names and schemas through both named URLs. The available plugin tools cannot refresh the hosted App action catalogs.

The old tool signatures use OpenList mount paths, paging and request shapes. Filestash's native tools use the displayed tree paths and expose a different catalog. For example, legacy `storage_stat` returns metadata and a retrieval locator, while native `cat` reads file contents. Native Filestash has no equivalents for legacy indexed `storage_search` or `storage_copy` in the live catalog. Keeping the old signatures would require an adapter. Reusing the existing native tool IDs leaves the sibling Holdings catalog available to callers that already use those names.

## Rollback

ContextForge's supported `PUT /servers/{server_id}` replaced the tool associations and updated the descriptions and tags. The before-state snapshot is `/var/tmp/propria-storage-filestash.c3Ao7ATh/previous.json` on the Hetzner controller with mode `0600`. It records both previous tool ID lists, descriptions and tags, and the OAuth configuration fingerprints. To restore the previous catalog, send each saved tool ID list as `associated_tools` together with its saved description and tags through the same server update operation. This restores the OpenList catalog, whose backend was unavailable at the time of the switch.
