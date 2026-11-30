# Holdings provider identity and local access — 2026-11-29

## DEAD

Superindex, Agno, AgentOS and Neo4j are retired. Do not reintroduce them.

## PIVOTED

Holdings replaces the old search interface. Filestash is the requested file surface; the current unified broker tree does not establish that the vendor native virtual-filesystem plugin is installed.

## RULINGS

- The owner authorized read/write access for both previously identified local directories through the existing Holdings broker. Preserve the existing owner boundary and the three cloud roots. The exact previously approved paths remain in their protected operational context.
- The owner requested native Filestash plugins in one image, including native virtual filesystem and the dedicated Backblaze connector. Do not call a broker-backed substitute the requested native plugin.
- Existing provider files and revisions retain their identity; a matching name alone is insufficient to identify a Google Drive file.

## UNCOMMITTED

The shared checkout contains unrelated changes. The duplicate-leaf source change was independently published as `f194a9057c9140fe93f47ca78f0b7566d7e56770`. Local storage work remains in source investigation; no local directory mounts, permissions, broker deployment or provider data changes were made in this increment.

## BLOCKED ON OWNER

No additional owner authorization is required for the two already selected local roots. The desktop share's effective write access and durable mount identity must be verified before enabling it; do not silently expose a fallback directory if the share is absent. The owner previously said they do not possess a separate vendor VFS source bundle or license; the supplied plugin archive still lacks its required enterprise utility dependency.

## Objective and evidenced state

TASK-68 remains open. The actual owner-facing service, broad plugin acceptance, full search coverage, native VFS, and local storage still require completion. Do not equate source compilation with deployment or real user acceptance.

Lane A verified two distinct same-name Drive files in private receipt `task66-native-drive-duplicates-20261129T081553181596Z-254`. It checked each native ID, head revision, parent and root ancestry before and after an immutable whole-file read, and retained full byte lengths and SHA-256 values privately. They remain outside the catalog because the live exact reader rejects same-name leaves.

Commit `f194a9057c9140fe93f47ca78f0b7566d7e56770` changes the provider source so explicit native-ID reads can select a duplicate leaf by ID while path lookup and duplicate ancestor names remain fail-closed. VPS Python compilation and an independent source review passed. The live managed broker and ELT run source `877d7476c`, including this change. Lane A's independent live run `task66-managed-dupe-preflight-20261129T091513569992Z` verified both distinct native IDs and current revisions through the broker, including whole lengths and SHA-256, path-only ambiguity 409, and anonymous/ungranted/fixture denials. Both were then registered as distinct occurrences and indexed. Full live run `task66-salemnma-dupe-publish-20261129T091932108528Z-572` verified each body-only search hit opened its own exact revision and full SHA-256, fixture 404, ungranted search/read 403, anonymous search/read 401, and path-only 409. Existing ancestry checks occur before media consumption and do not establish uninterrupted membership throughout the read.

The coordinator committed an independent 14-file catalog batch, preserving the previous 1,020 rows with replay zero. Lane A reports all 14 projected, replay zero, and live owner body-only hits opening the exact pinned versions with full SHA-256 matches (173,360 bytes total). Each returned fixture 404, ungranted search/read 403, and anonymous search/read 401. After the two duplicate-name items were added, the independently reopened index had 1,036 documents and 30 production bodies. These counts cover bounded work, not the full estate.

## References and resumption

- [TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68) and [TASK-69](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-69) hold current coordination and release receipts.
- Continue shared-search coverage beyond the measured folders and verify actual exact-version search-hit opens and authorization with TASK-69 and Lane A.
- Finish a reviewed, contained integration of the two approved local directories into the existing owner service. Verify the actual desktop mount and write permission, all requested file operations through Filestash and its native MCP, isolation from other grants, restart and failure behavior. Do not install another service or expose local roots before these checks.
- Continue the native Backblaze, vendor VFS, all requested plugin, Logto/admin, and complete shared-search work with their existing owners. Record actual tests and blockers separately from source-only progress.

## Subsequent review

Lane D verified the existing Filestash owner browser through the native Proxy callback behind Logto, all three cloud roots, the native MCP root listing, and a separate successful admin-password login. The canonical receipt is `82ad263a6781f75711fe162371c5464680dcdbd1`, `docs/handoffs/HANDOFF-2026-11-28-filestash-ingress.md#live-owner-logto-to-native-proxy-storage-login`. Native storage SSO does not imply native admin SSO.

A local-root source candidate compiled on the existing VPS with Go 1.26.6 and its Python files passed syntax checks. It is not deployed. Independent review identified unsafe gateway MOVE/COPY behavior and mount-replacement and nested-mount hazards. The candidate cannot be treated as complete until those are resolved and actual owner browser/MCP operations pass. A later bounded read-only probe resolved the desktop target to the intended CIFS filesystem and verified that the broker account can read and traverse it, but its effective write check returned denied. No file or ACL was modified. A direct local route and filesystem-bound no-replace operations are under investigation, not an accepted or deployed design.

Native Backblaze review found a five-minute credential-cache renewal gap and unsafe prefix-based deletion in the pinned connector; the reviewed scoped-auth patches are not yet wired into the current image. The source-only keyless managed-profile candidate `backblaze-b2-managed-profile.patch` SHA-256 `3db4a6a8955e7482994c1aab9ce1d0733d4bf076b43c32b08bb5e10ec2ef7dd7` uses Lane D's authenticated native Proxy callback and explicitly denies sharing and mutations. It compiled with the affected Filestash, Proxy and MCP packages on the VPS using exact image Go 1.26.11 (`GOTOOLCHAIN=go1.26.11`), and was independently re-reviewed. Ingress spoof/duplicate-header tests, actual profile permissions, and browser/MCP renewal across cache expiry and restart remain open. This read-only source increment does not satisfy the owner's requested native read/write/delete. Native provider writes and delete have not been activated.

Lane D wired all three reviewed Backblaze patches into the existing one-image recipe and deployed image `sha256:f68540921d03fd2225c82f197ea01b0d58bfd265454a23ba733591e75475855e` from `3844fbf0424633e791c8d08ebd9e04bec55eb754`, started 2026-11-29 09:04:33 UTC. The image includes native Proxy, MCP, SQLite FTS and both viewer bundles. The owner browser opened the existing three-root tree and admin console; authenticated storage and denial checks passed. A previously disabled SQLite content-search switch was restored for its existing scope; body and filename hits for all three roots opened exact bytes through REST and native MCP. Each root also passed disposable create/edit/read/rename/delete through both surfaces, with broker readback and post-delete 404. The managed native Backblaze read profile remains unmounted and inactive; the working cloud tree remains on its existing writable broker.

The unfinished local DAV candidate is retained, uncommitted, in `.local/holdings-local-dav-source-20261129/candidate`. Its final scratch source compiled with VPS Go 1.26.6, passed gofmt and Python syntax checks, and has not been tested through the owner application. Review still found unresolved confinement and source-identity races when independent processes reparent or replace objects, plus incomplete cross-root transfers. The Desktop CIFS mount is readable but broker UID 10001 cannot write; POSIX ACLs are unsupported and a broker-only mapping to the same approved share is under consideration, with actual SMB effective write rights unverified. Do not deploy the draft or change a broad shared group to resolve it. Recursive delete can partly succeed and must be reported accurately.

TASK-69 verified the live operation journal is not enabled: the existing starter and Temporal worker do not have their operation/publication configurations, and production migration `0101` has not been independently read back. The live broker still exposes its existing DAV writer. The source-only native B2 PUT adapter does not establish a deployed, journaled native writer; authenticated producer, durable evidence and allocation, request framing, and replay must be composed and accepted under TASK-69 before native B2 writes are enabled.

The B2 PUT adapter was corrected in source so replay of a verified terminal destination-collision rejection returns the original conflict without a new claim or provider call. It checks the frozen intent, journal result and durable collision evidence, including the producer completion digest. The exact candidate SHA-256 `5b54dd6a98b605640dc99031051176f26d65ec61fea1b60dc0555ef154ccfc83` passed VPS Python compilation, imports, static checks and independent source review. No live journal replay or end-to-end write was tested.

Lane A's subsequent bounded format-and-folder batch added seven verified production bodies, including a native-text PDF and a DOCX, plus larger and additional-folder text. Live acceptance `task66-native-format-project-20261129T093142535149Z` opened all seven exact originals from owner body-only hits across every required range, matching 492,294 total bytes and full SHA-256; fixture/ungranted/anonymous checks denied access. The fresh shared index had 1,043 documents and 37 production bodies. Remaining folders, media, archives and document candidates are not covered by this bounded batch.

## Current release and workspace checkpoint

The reviewed local broker source reached canonical main at `7f3d8c9be`. The
dedicated Desktop mount and approved broker identity passed disposable native
SMB create, edit, file and folder copy, and cleanup checks. The existing
Filestash browser and native MCP listed both local folders alongside the three
cloud roots. Exchange owner operations passed through the managed broker.
Desktop writes through the managed broker returned HTTP 502 in the last
reported test, including after the Python shared-library correction
`2cf074602`. Continue the existing worker repair and repeat owner application
and MCP write acceptance before closing TASK-68.

The owner-supplied VFS archive is available for personal noncommercial use
under its CC BY-NC 4.0 terms. The application-local compatibility and child
parameter patches are committed at `aff18961a`. The single-image build and
actual five-root listing evidence are recorded in the [Filestash ingress
handoff](../../../../../docs/handoffs/HANDOFF-2026-11-28-filestash-ingress.md#verified-vfs-image-build-and-five-root-owner-access).
Native VFS activation, the Desktop write repair, and copy-backed cross-root
moves remain separate acceptance items.

The owner requested a fresh synchronized checkout. The previous shared
checkout retains pending paths from other lanes, so those lanes should
attribute and publish their own reviewed changes. The new checkout tracks
canonical `origin/main`. No old working files or staging entries were moved
into the new checkout.

## Conversation closeout — 2026-11-29

The owner asked to commit completed work, update Stele and Engram, and end this
conversation. The latest owner decision supersedes the earlier split broker
and journal proposals above. Holdings uses one writable storage deployment,
with separate read and read/write tool servers. [TASK-265](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-265)
owns that change. Canonical `b0ae7fa55` implements the consolidation in source
and removes the unshipped operation-journal modules. Continue from that source
and verify the managed runtime before relying on the new layout.

At the last verified Filestash release, the owner browser and native MCP listed
all five roots. Exchange passed managed broker file operations. Desktop native
SMB probes passed but managed PUT still returned HTTP 502 after `2cf074602`.
The native VFS image built from `ebf34c96b`, with acceptance still pending
through the real owner browser and MCP. These are last verified results, not a
fresh runtime status check. [TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68)
remains in progress. Coordinate actual Desktop write and native VFS acceptance
with TASK-265 and TASK-69 in the existing deployment.

All completed Lane C source and handoff commits were verified in GitHub main.
The fresh checkout was fast-forwarded to the remote before publishing this
checkpoint. TASK-74 separately reconciled the shared checkout and preserved the
original broad local checkpoint in a recovery reference.
