# Workbench rebuild supervision

Byline: Codex, 21 October 2026. Owner authorization at 07:33 EDT: maintain communication with the build chats, validate finished work and move on to another task while the owner is at work.

The active heartbeat is **Supervise Probata rebuild**, ID `supervise-probata-rebuild`, attached to parent thread `01a13a49-2627-7e40-809e-7d71d43177b6`. It checks at ten-minute intervals. The app reports ACTIVE and its saved automation configuration confirms the interval and target. This is locally scheduled supervision; execution requires this Codex host to remain available.

## Operating loop

1. Refresh actual state of the registered rebuild chats using bounded reads and saved cursors. Do not rely on an old dispatch status or create duplicate retry chats.
2. Relay verified contracts and exact peer dependencies; resume recoverable failures with a specific next action. The owner directly authorizes these rebuild-chat follow-ups. Do not message unrelated chats.
3. Independently review delivered code/commit, source-byte and test receipts, donor source/license, error/retry behavior and remaining requirements. UI readiness needs authorized VPS browser evidence. Reproduce a targeted check when material uncertainty remains; avoid redundant full suites.
4. Send concrete corrections for unmet requirements. A completed turn or increment is not a completed module. Preserve implemented, tested, integrated, deployed, indexed and owner-accepted states independently.
5. Maintain a maximum of five active rebuild chats. Once a module reaches its verified assembly-ready gate, fill the slot with the next dependency-ready unit in the saved priority groups. A genuinely dependency-blocked unit may be parked with explicit status and file ownership; it is never mislabeled complete. The original 5/5/5/4 groups remain priorities, not a requirement to leave an eligible slot idle.
6. Keep dated local supervision receipts and material governed Docstore handoffs with independent readback. Report meaningful milestones, new assignments or actionable blockers. Stop or change supervision when the owner directs; continue through parent-coordinated integration, governed deployment and live verification; pause only at that verified terminal gate, leaving owner acceptance explicit.

## First supervision check

- U01 commit `0e4dce4817b4d49fde83b7c9b4b572aa85a08fc2`: parent inspected the retained adapter/handoff, matched result bytes and SHA-256 to its receipt, and checked saved logs reporting 13 execution tests, 25 master tests and 17 compatibility tests. This is a validated bounded increment. Full U01 is partial: Go scheduling, shared transport and downstream integration remain open. The chat was resumed for the owned Go scheduling branch and G19 transport reconciliation.
- U03 commit `5577b2eedc21e4c5a0e4c12c54870b706004017b`: parent matched all 36 current source/test/donor files against the server receipt and independently checked the retained log hash and its 46 passing tests. The log path is relative to the Probata module, clarified to the owner chat. Full U03 is partial: native profiles, archive/asset discovery and complete-container coverage remain open. The chat was resumed on those gaps.
- U04, U09 and U18 received the current verified U01/U03 contracts and the supervision requirements while continuing their existing turns. All five were freshly observed active. No additional chat was created in this check.

Parent checks here were read-only source/receipt/hash/log validation, not a rerun of child VPS suites or acceptance of the complete live product. Exact observations, cursors, assignments and validation detail are in `SUPERVISION-STATE.json`.

## Scope preserved

The latest root AGENTS context-first rule supersedes stale hash-first text. Keep complete source packages and native locators, AI context outside PG message normalization, separate human/AI parser contracts, one case identity, Go/Temporal authority, optional peripheral n8n and the existing selected UI stack. Fork and adapt compatible donor code. Keep as-lived controls outside intake/review. Existing custody/evidence tools remain available for the later owner-directed process.

The later owner correction requires parent-coordinated integration and governed deployment of the approved donor-backed application. Individual module agents must not independently deploy. This does not authorize real-case writes, evidence promotion, paid/expensive processing, real-export quarantine/deletion, desktop browsers, host lifecycle actions, resuming Context_Files or altering unrelated worktrees.

Current full rebuild handoff remains `document:6zgg9m8xu4r283gk2yo3`; the supervision record supplements it and does not supersede the portable-master schema or other lanes.

## Latest owner correction - 21 October 2026

See [OWNER-CORRECTIONS-20261021.md](OWNER-CORRECTIONS-20261021.md) for independently verified owner messages. Scan/tag -> split -> Chonkie chunking supersedes blanket NeuralChunker defaults. Actual app-donor adoption, integration, parent-coordinated deployment and live verification are the required outcome. D127 regl-scatterplot restores an omitted visual-map candidate; the current donor register has 127 rows. Preserve source/license/fit verification and all other owner boundaries.
