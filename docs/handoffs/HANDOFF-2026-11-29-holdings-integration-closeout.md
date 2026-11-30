# Holdings integration session closeout

Date: 2026-11-29 Eastern. Stele: TASK-69, TASK-68, TASK-66 and TASK-265.
Engram: `conv_sRSSy_YUXAZJB8mGMSoN5` (this closeout), `conv_wRWLFU4WPYmyinOE-Av3J`
(integration evidence) and `conv_0vJmrj0toHs9M5QK5e0ic` (current owner ruling).

## DEAD

SuperIndex is retired. OpenList is historical evidence for this Holdings
integration. The unshipped provider-write journal and duplicate read-only DAV
listener were removed in `b0ae7fa55` under TASK-265.

## PIVOTED

Holdings owns the external inventory and searchable exact-version references.
The present storage contract is one writable Holdings deployment. The read
and read-write tool servers define the tool boundary. TASK-265 owns the broker
simplification and release verification.

## RULINGS

- Use the existing service, single Filestash image, existing catalog and shared
  Tantivy publication path. The owner uses the read tool server by default and
  switches to the read-write server for mutations.
- Keep browser file management available to the owner on the three approved
  cloud roots and the two approved local folders. The current owner instruction
  removes the extra write journal, receipts and approval steps from the
  application path.
- Keep historical access limited to the authorized owner identities. The
  fixture and ungranted controls remain separate test subjects.

## UNCOMMITTED

Lane D's scoped source and handoff paths had no staged or unstaged changes
relative to the current checkout. The initial coordination plan, release and
rollback evidence, database audit, and Filestash build and readback commits
were confirmed in GitHub main ancestry. The new closeout is committed separately
using an isolated Git index. The earlier fresh worktree gained another lane’s
local commit while main advanced. Both worktrees were preserved.

## BLOCKED ON OWNER

No owner action is needed to close this conversation. Incomplete delivery gates
are tracked on the existing tasks below.

## Objective

Integrate the Holdings catalog, shared search, owner access and existing apps,
ship through the managed VPS services, and keep exact source/version and
authorization evidence that the next coordinator can replay.

## Evidenced state

| Area | Verified result |
| --- | --- |
| Scoped Holdings release | The earlier owner Workbench and ContextForge checks, owner-only historical scope, fixture and ungranted controls, exact B2 catalog and Tantivy restore and managed rollback/recovery are recorded at `25d066eec`. The existing release preserved its verified transfer evidence. That scoped acceptance preceded the broader reopened TASK-69. |
| Provider census and body opens | `448765bc7` records terminal enumeration of 1,210,830 current files across B2 salem-data, Drive salemnet and Drive salemnma. Provider listings had 1,209,278 downloadable exact identity/version pairs. The existing writer registered twelve further versions at snapshot 12, including five repaired HTML files. All twelve body-only hits opened the exact native versions with matching SHA-256. Authenticated ungranted search/read returned 403 and anonymous search/read returned 401. |
| Filestash owner tree | `c1ae159bd` records the actual owner Logto browser opening the five roots and each listing. On the VPS, native Filestash MCP initialized, exposed nine tools and listed the same five roots and both local folders. Missing/ungranted native Proxy callbacks issued no storage session. Anonymous native SSE returned 401 and anonymous canonical SSE redirected to Logto. |
| Local operations | The provider lane reported successful Exchange operations through the managed broker. Its last accepted Desktop result in the linked receipt was HTTP 502 on PUT after `2cf074602`, even though the folder listed through browser and MCP and the approved SMB identity passed direct operations. |
| Native VFS | The reviewed wrappers and child map fix are at `aff18961a`. The existing single-image recipe `ebf34c96b` built on the VPS with the VFS notice and existing plugins. The last verified browser/MCP results used the prior managed Filestash image. Native VFS activation and functional live acceptance remain pending. |
| Sustained extraction | `a435a9313` records the live read-only database audit. It found no compatible deployed extraction-sweep checkpoint in the worker's operational database. The bounded catalog writer and Tantivy projector were exercised. The audit is evidence only and did not establish a new state store, schedule or journal. |
| Current storage change | `b0ae7fa55` is the canonical source change for one writable WebDAV tree. TASK-265 carries its current rollout and end-user acceptance. The scoped browser/MCP results above precede this source change. |

## References

- [Holdings release and recovery](HANDOFF-2026-11-28-holdings-task69-release.md)
- [Filestash image and browser/MCP receipt](HANDOFF-2026-11-28-filestash-ingress.md#verified-vfs-image-build-and-five-root-owner-access)
- [Existing writer and operational database audit](HANDOFF-2026-11-29-holdings-elt-registration-dispatch.md#live-checkpoint-storage-audit)
- [Shared search and terminal provider census](../../modules/Probata/probata/docs/handoffs/HANDOFF-2026-11-29-holdings-shared-body-pilot.md)
- [Provider and local-drive checkpoint](../../modules/Probata/probata/docs/handoffs/HANDOFF-2026-11-29-holdings-provider-identity-local.md)
- [Current single-deployment source](https://github.com/Cursedpotential/propria/commit/b0ae7fa55)

## Blockers and resumption

1. TASK-265 continues the single existing broker rollout and real browser/native
   MCP read/write verification, including the separation of the two tool servers.
   Reuse that result as the baseline for the remaining acceptance.
2. TASK-68 carries Desktop file management over the actual Filestash path and
   native VFS activation and permission behavior in the existing image. Retest
   both local folders and the three cloud roots in the same owner tree.
3. TASK-66 carries remaining production body coverage. Use the existing
   sanctioned registration and projection path for authorized batches and
   distinguish census coverage from searchable body coverage.
4. TASK-69 stays open for the broader native Filestash and Spacedrive acceptance,
   shared exact-version search and observed cross-app propagation under the current
   storage ruling. The separate TASK-35 owns its Logto authentication follow-up.
