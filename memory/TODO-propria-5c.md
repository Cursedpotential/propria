# propria-5c to-do (2026-11-04). Rolling; update on every check-in. Owner: Matt.

Lanes: CS = session_01Y32DFsMHB6HQcJKqiuoFbw (Container Studio) · BE = session_01Y32DFsWJuYzcdnP4YeiCz9 (one backend, CP)
D9 = session_01Y32DFpiZGCHqnQN7cRpG99 (/api/studio + /api/live) · CC = session_01Y32DFqp1xJXosXK3A2keuA (Catalog view)
Plan: docs/planning/container-studio-20261104/PLAN.html (D1-D11, phases, "Who builds what").

## Building now (verify live before calling done)
1. CS: Discovery shows scan results in place (containers, members tree, packages, findings); remove promo text.
2. CS: detection: Facebook gave 0 packages and a wrong anchor; .claude was labelled Snapchat. Test real phone/FB/Snapchat/Takeout/AI_Chats.
3. CS: file tree instead of dropdown; scan any folder; drop the slow /* startup.
4. CS: remove Settings safety panel and the wrong "PostgreSQL canonical" wording.
5. CS: C2 (si catalog-first proposals, reassembly), C4 (Accept).
6. BE: CP, one Probata backend (Platform API absorbs Workbench API + intake/context routers, SDK 3.0, repo-root build, SBV + /surrealfs-dav repoints).
7. D9: /api/studio mount + D10 live-query channel (+ read-only vault mount on ovh-app).
8. CC: Catalog (Dremio) mode in the Sources card.
9. After D9: retire standalone container-studio app (ftymihy3tthduonpwxsfere7) and tailscale serve :8767.
10. Then C5 (copy -> hash verify -> delete original; NO extra copy), C6, C7, C8.

## propria-5c
11. Verify /sources redirect + Sources card = Container Studio after owner hard-reload (deploy y7opfrlczqrbyt0it9xri1qf).
14. Devbox rebuild (needs owner go), then delete old 24 GB image and ~/.cache.
15. ovh-app: verify devbox-rescued 19 GB upload done, delete local copy + /root/propria/to_be_deleted.
17. Remove 3 glances services (approved).
18. LiteLLM errors; probata-tool-runtime unhealthy; temporal-workers-consolidated exited; delete surreal-docs.
19. Superindex search "doesn't work": verify and fix.
20. Workbench 403 "Untrusted proxy" from servers.
21. Stale tailscale serve entries on ovh-files (attu, fileflows...).
22. Host services into Coolify: rclone-openlist, coolify-tailnet-forward, KASM rclone mount.
23. Check OpenObserve stack dashboards in the UI.
25. SuperIndex chat: confirm it got the casebible-pg go-ahead (in HANDOVER file).

## Waiting on owner
12. Memsearch: one shared store everyone writes to (plan given; "let me think").
13. Code-search usage skill for existing CCC indexes.
16. Restore drill target for surreal-case backups.
24. b2native-full key on ovh-files; probata-db/casebible-pg merge; si snapshot tables.
26. Later: red/green test; home page stack tiles; retire worktrees.

## Control rules (systems review)
- Before asking the owner: check PLAN.html, AGENTS.md and engram for a prior decision. Don't re-ask decided things.
- No "done" without a live check. Watch each build chat's context; replace it before it dies.
- Check in every 45 min while chats run. Search wide (10+ results), never 3.
- Never build or polish retired things (PR 49 marks screens).
