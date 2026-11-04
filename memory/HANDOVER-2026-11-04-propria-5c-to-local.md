# HANDOFF: propria-5c (cloud) to a LOCAL chat, 2026-11-04 ~16:30 UTC

Owner (Matt) is moving orchestration to a local chat: "the cloud isn't communicating". Cloud-to-cloud and
cloud-to-local messages were unreliable: refused as an untrusted device, sessions died from context overflow,
and the owner had to relay by hand. The local chat takes over orchestration from here.

Read first: root AGENTS.md (rules below are in it), docs/planning/container-studio-20261104/PLAN.html (D1-D11, phases,
"Who builds what"), docs/DONORS.md, docs/planning/intake-to-view-20261031/SELECTION-INTERACTION-SPEC.html,
memory/TODO-propria-5c.md (older to-do; this file supersedes it).

## Hard owner rules added today (all in root AGENTS.md)
- Everything commits to and deploys from `main`. No branches, no branch deploys.
- Every chat keeps a task list (TaskCreate/TaskUpdate). Every task goes on it, including ones mentioned in passing. Done only after a live check.
- Use the search tools (propria-search semantic/structural, Docstore, memsearch, Superindex, Context7), not grep. Never cap results at 3.
- Check in on running work every 15 minutes.
- B2 moves: copy, verify hash, then the program deletes the original. No extra copy, no holding prefix, no "deleted-objects".
  A programmatic, hash-verified move is NOT an agent delete; `to_be_deleted` quarantine is only for ad-hoc agent deletes.
- Never re-ask decided things. Check PLAN.html, AGENTS.md and engram first. Never build or polish retired things (the PR 49 "marks" screens).
- Port the owner's existing logic whole; never cherry-pick or re-invent it. The owner's Container Studio desktop app
  (E:/AI_Workspace/Projects/ContainerStudio) is the reference: "same app, no difference".

## Live state (verify before trusting)
| Thing | Where | State |
|---|---|---|
| Container Studio (standalone stopgap) | Coolify app `container-studio` ftymihy3tthduonpwxsfere7, ovh-files, http://100.91.190.107:8766 (https://ovh-files.tilapia-skilift.ts.net:8767 via host tailscale serve) | Up; hosted SurrealDB 100.91.190.107:8473 ns container_studio / db workspace, login container_studio (password /data/probata/secrets/container-studio/password, set in Coolify env); vault-v1 read-only rclone mount of b2:salem-data/consignatio/vault/v1 at /mnt/b2-vault-v1. Deploy o13f8q46w1yz7zbwr4n6wn09 (detectors restore) queued ~16:20. Not yet verified. |
| Workbench | Coolify xjbuo6drbwjfby75lalk8bk7 (ovh-app :9071, svc:workbench) | /sources redirects to /workspace; the Source Package card embeds Container Studio in an IFRAME (30ccca91). Owner: the iframe "looks like shit". Replace it (see task 29). |
| One backend step 1 | c816463e | Platform API serves the Workbench (deploy/exec.yaml owns door 9071; workbench.yaml retired). Deploy state: ask the BE chat / check Coolify rz41wqhpjfh1rj796ixvjhfs. |
| /api/studio mount + /api/live | 2391eaf0, 86373f99 | Code on main; live state unverified. |
| Catalog (Dremio) mode | cbdc317f | Code on main; live state unverified. |
| surreal-case backup | Coolify uxi5cmgxztxwq3gfbse4drgv | Daily 07:15 UTC to /mnt/b2/backups/surrealdb/surreal-case/<UTC>/; run 20261104T061551Z verified (16/16 exports, sha256 readback); RUN_ON_START=false. No restore drill yet. |
| All 13 propria apps | Coolify | Build from main (PR 49 merged 492ffe2d). coolify-mcp builds from propria-plugins main (9d84ab9). |

## Build chats (cloud; all report to propria-5c, which is going away; repoint them to the local chat)
- CS session_01Y32DFsMHB6HQcJKqiuoFbw: Container Studio C2/C3/C4, detection, UI. Its messages to other sessions are refused (untrusted device); the owner relays.
  It is HOLDING edits to detectors/, grouping.py and providers/ until the owner decides on grouping.py (below).
- BE session_01Y32DFsWJuYzcdnP4YeiCz9: one Probata backend (CP steps 2-4: SDK 3.0, mount casebible_index intake routers, drop them from the Superindex, repoint SBV and /surrealfs-dav). Container_api stays until C8.
- D9 session_01Y32DFpiZGCHqnQN7cRpG99: Container Studio mounted in the Platform API at /api/studio + /api/live.
- CC session_01Y32DFqp1xJXosXK3A2keuA: Catalog (Dremio) mode of the Sources card.
- docstore/digest session_01Y32DFrT1vnWEsyh2amZXWQ (local): Docstore lane; relays to dot (Codex).
- SuperIndex chat session_01Y32DFrgazofe7G97px5Scc: inactive. Cleared (in memory/HANDOVER-2026-11-04-propria-5c.md) to retire pg_duckdb in deploy/casebible-pg.yaml on main.
- C4 Accept (owner-approved, docs/planning/container-studio-20261104/C4-ACCEPT-PROPOSAL.html): the CS chat builds it. Its Activities go in the Superindex worker
  (modules/Consignatio/Intake/backend/src/casebible_index/temporal_worker.py, queue "superindex"); si.si_intake_mark DDL additive only, cleared before live apply.

## Decisions waiting on the owner
1. grouping.py (blocks the CS chat): A = the owner's desktop version exactly, with only a pass-through for the newer `root_name` argument so the catalog/folder-tree callers don't crash.
   That brings back two reported problems: Takeout parts in different folders split (the desktop key includes the parent folder), and .claude reads as Snapchat.
   B = keep the CS chat's rewritten version, which fixes both but isn't his code. Detectors are already restored byte-for-byte (7f8c5519).
2. Individual-item intake (D12 draft, task 28): (a) loose files grouped into automatic containers by type, or one container each? (b) a single chat inside an export: accept the export record and process only the picked package, or cut it out?
3. Memsearch writes: one shared store everyone writes to (B2 note files + Milvus, write tools on memsearch-mcp via ContextForge; desktop hooks write through it). The owner was "thinking".
4. Devbox rebuild (drops PyPI memsearch/ccc; 5de71683): restarts the workspace; needs his go.
5. Restore-drill target for the surreal-case backups (no new test databases allowed).
6. b2native-full key on ovh-files; probata-db/casebible-pg merge (dot has the inventory); si snapshot tables.

## Owner feedback on Container Studio still open (verify each live)
- Phone-set click gave "Unknown container". The CS chat says 1512a3b5 fixes merged/old links. Verify.
- Google Takeout: one container = the whole part set (takeout-<stamp>-<job>-001..NNN), services = packages. The owner's logic is in
  detectors/takeout.py + grouping.py + modules/Probata/probata/docs/decisions/2026-09-20-bulk-intake-owner-requirements.md
  (54 sets / 350 parts / 609 GB, 16 with gaps; account confirmed per set; atomic). Depends on decision 1.
- Facebook Data gave 0 packages; re-test after the restore.
- A package click must open a member file tree + preview pane. The CS chat shipped the API in 096766f9; the UI is unverified.
- AI-chat detection: there is NO AI-chat provider yet. Build it from the existing templates: case-bible chat-format schemas,
  the 16 Probata transcript parsers, the corpus patterns in consignatio/docs/LOG.md (2026-09-18). AI chats = containers/ai-chats/<platform>/, one package per conversation, context never evidence.
- The Sources card must follow the reference: compact card + expanded Dremio three-pane module in the dark shell (charcoal/blue-slate tokens),
  Container Studio as the backend, no iframe. Mockup: https://claude.ai/artifact/SevzNQcEtoMs9drhenE7gN (artboards Main = Intake container page with Accept tray, Package = file tree + preview).
  Waiting on owner feedback, then build (C3).

## Other open tasks (from propria-5c's list)
- After D9 answers live: retire the standalone container-studio app and `tailscale serve --https=8767 off` on ovh-files.
- C5 move, C6 process, C7 desktop build, C8 retire the old marks.
- Remove 3 glances services: deletion queued 14:05Z for nbfudtnxm0vnhxle5emupm8z, ltunvwojshzjxrk1uhmry3l2, ushia8mhyy5hehtpetskluvu. Confirm they're gone.
- Live breakage: LiteLLM errors (1,434 lines/15 min earlier), probata-tool-runtime unhealthy, temporal-workers-consolidated exited, delete surreal-docs.
- Superindex search "doesn't work" (owner): verify and fix.
- Workbench 403 "Untrusted proxy" when called from the servers themselves (only real tailnet clients get 200).
- Stale tailscale serve entries on ovh-files (attu, fileflows...).
- Host services still outside Coolify: rclone-openlist, coolify-tailnet-forward, KASM rclone mount.
- devbox-rescued 19 GB upload (ovh-app /root/archive-push.sh, log /root/archive-push.log): verify, then delete the local copy and /root/propria/to_be_deleted. Delete the old 24 GB devbox image.
- Check the OpenObserve "Stacks" and "Stack detail" dashboards in the UI.
- Code-search usage skill for the existing CCC indexes (owner timing).
- Later: red/green test, home page with stack tiles, retire worktrees.

## How propria-5c did ops (from the owner's desktop via Remote Desktop Commander)
- Script to a server: `Get-Content -Raw script.sh | ssh -i ~/.ssh/ovh root@<ip> "tr -d '\r' | bash -s"`. ion-control (Coolify) = debian@100.98.98.38 with sudo.
- Coolify deploy: `sudo docker exec -i coolify php artisan tinker --execute='$a = App\Models\Application::where("uuid","<uuid>")->first(); queue_application_deployment(application: $a, deployment_uuid: (string) new Visus\Cuid2\Cuid2(), force_rebuild: false);'`
- A secret into Coolify env without echoing it: pipe the file from ovh-files into a tinker script on ion-control; docker cp; `chmod 644` inside the coolify container, because the php user must read it.
- Never PATCH a compose read back through the Coolify MCP (it masks secrets).
