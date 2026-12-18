# Workbench attachment verification

Session: 01a22d7b-ddf9-7e92-aa5f-d2c962b8573b

2026-12-18 · [TASK-21](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-21) · [TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68) · Engram `conv_L6D3yBd58jdPUK0zCnNdx`

## RULINGS and objective

Matt asked to “normalize just those 13 messages and verify all 948 attachments open in both RAW and normalized in Workbench.” His storage instruction was “One fucking backup is good.” The storage chat owns transfers and retirements. This chat owns the move consumer, Platform release and scoped readback.

## DEAD

The Linode Seafile database service and its database relay are inactive. The prior data files remain in place. They predate later writes. Starting that copy as the primary would lose those updates.

## PIVOTED

The [storage cutover](HANDOFF-2026-12-17-hetzner-pgwire-vault-worker.md) colocated Seafile, its database, shared state and metadata on Hetzner with one verified SQL export. File blocks remain on Salem85 through native Filestash. Elasticsearch stays on Linode. The median database query took 0.2 ms after the move, down from 99.7 ms. [The transfer owner](HANDOFF-2026-12-17-native-filestash.md) verified all 18 source removals.

## Live readback

At Cell revision 68 the six completed move receipts matched all 966 tree entries, including 948 attachments, six originals, six Package metadata files and six manifests. Three Packages had no retained media. One staged JPEG had an extra carriage return. The storage workflow repaired that single operation and checked the new bytes. The earlier revision remains in history. See [the upstream Seafile parser change](https://github.com/haiwen/seafile-server/commit/4d5fe3f94efceaa47a4eb0316ef9af02cf5975ad). This was a file repair. It did not upgrade Seafile.

Platform deployed `fec49e939` via Coolify `mwmiljarjfovykvgmscniyng`. The [scoped workflow](https://github.com/Cursedpotential/propria/commit/4d51fcfcefe84746fab5b6442f1d052f02a9dc9e) used two matching previews, then two Temporal publications via the existing retained SMS route. No direct data edits.

| Package date | Retained files | Added messages | Files on those messages |
| --- | ---: | ---: | ---: |
| November 4, 2022 | 768 | 0 | 0 |
| November 2, 2025 | 176 | 11 | 31 |
| December 6, 2025 | 4 | 2 | 4 |
| October 21, 2025 | 0 | 0 | 0 |
| May 24, 2026 | 0 | 0 | 0 |
| September 7, 2026 | 0 | 0 | 0 |
| **Total** | **948** | **13** | **35** |

Timeline grew from 97,204 to 97,217. The prior message and thread IDs matched. Four new thread records let the reader navigate the 13 messages. Neither of the two tracked conversations changed. All 319 selection decisions and 45,535 RAW IDs for Matt matched the baseline. Do not replay the two submissions.

- **Reader pages.** All 948 links appeared under their own message IDs with matching MIME types in [Matt’s RAW](https://workbench.tilapia-skilift.ts.net/sbv/?table=sms_raw) and [Timeline](https://workbench.tilapia-skilift.ts.net/sbv/?table=message). Checks covered 863 messages in six conversations, 283 Eastern dates in each table, and 613 successful page responses. The aggregate proof starts with `0797d25810097ce6`.
- **Delivery.** Work finished at 3:44 a.m. Eastern on December 18. The two live Workbench routes served 948 of 948 in each view. All 1,896 successful checks followed a fresh redirect to Seafile, passed the browser origin check and matched the expected length and SHA-256. Each view delivered 1,984,272,752 bytes. The 948 attachment positions represent 931 distinct content hashes. Repeated content retained each message association. The aggregate delivery proof starts with `e2a60eec93122c34`. Both sets of proof keys matched a fresh lookup after completion.
- **Browser.** Opened a June 3 JPEG, three November 3 PNGs and a GIF at full size in both readers. The April 6, 2021 video and June 6, 2025 audio loaded into both players with ready state 4 and zero media errors. These were samples. The complete check used the live reader links.
- **Private receipts.** On the Hetzner block volume, the operations ledger contains `sms-retained-pages-fec49e93991247c.jsonl` and `sms-retained-media-fec49e93991247c.jsonl`. The proof keys identify the exact sets of links or the Package, operation, length, digest and link. No message bodies, signed URLs or attachment files are in those logs.

## Operational limits

Hetzner ran out of RAM repeatedly during concurrent deployments. At 06:18 UTC SurrealDB restarted and one read returned 502. The existing checks resumed at the outstanding request after the stored IDs matched. At 06:20 UTC I stopped the idle `propria-compile` builder after checking its history and active clients. The cache mount was unchanged. [Docker Buildx can start it on the next build](https://docs.docker.com/reference/cli/docker/buildx/stop/). The final check at 08:45 UTC found no further kernel memory kills, a healthy Platform API at the requested release, healthy Seafile, MariaDB, SurrealDB and LiteLLM, and zero restarts of the SMS worker and Filestash containers. Simultaneous builds on this host remain a capacity risk.

The SMS worker handles one activity at a time. During verification a worker read spent 2.19 seconds fetching the current move, 1.80 seconds reloading the manifest and 0.03 seconds obtaining the signed link. Three reader images took about 45 seconds to finish loading under audit traffic. The median request under audit load took 10.79 seconds including file delivery. A single RAW link timed out at the 90-second Temporal activity limit. The paired Timeline link had passed. An isolated read of the same RAW link returned the exact 421,174 bytes and matching hash. The cause of that individual timeout remains unconfirmed.

## UNCOMMITTED

The older nine-file Workbench patch described in the [prior handoff](HANDOFF-2026-12-17-hetzner-pgwire-vault-worker.md) remains separate from this API release. No new frontend build was deployed here.

## BLOCKED ON OWNER

None for this scope.

## Resume

The consumer hold was lifted with the sole transfer owner after both checks exited. No additional migration started from this chat. Recheck deployment activity and memory before the next separately authorized batch. Keep the distinction between link delivery, browser rendering and new processing. No new import is needed to reopen these 948 positions.
