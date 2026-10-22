# Workbench rebuild supervision

Byline: Codex, 21 October 2026. Owner authorization at 07:33 EDT: maintain communication with the build chats, validate finished work and move on to another task while the owner is at work.

The active heartbeat is **Supervise Probata rebuild**, ID `supervise-probata-rebuild`, attached to parent thread `01a13a49-2627-7e40-809e-7d71d43177b6`. It checks at ten-minute intervals. The app reports ACTIVE and its saved automation configuration confirms the interval and target. This is locally scheduled supervision; execution requires this Codex host to remain available.

## Operating loop

1. Refresh actual state of the registered rebuild chats using bounded reads and saved cursors. Do not rely on an old dispatch status or create duplicate retry chats.
2. Relay verified contracts and exact peer dependencies; resume recoverable failures with a specific next action. The owner directly authorizes these rebuild-chat follow-ups. Do not message unrelated chats.
3. Independently review delivered code/commit, source-byte and test receipts, donor source/license, error/retry behavior and remaining requirements. UI readiness needs authorized VPS browser evidence. Reproduce a targeted check when material uncertainty remains; avoid redundant full suites.
4. Send concrete corrections for unmet requirements. A completed turn or increment is not a completed module. Preserve implemented, tested, integrated, deployed, indexed and owner-accepted states independently.
5. Maintain a maximum of five active rebuild chats. Once a module reaches its verified assembly-ready gate, fill the slot with the next dependency-ready unit in the saved priority groups. A genuinely dependency-blocked unit may be parked with explicit status and file ownership; it is never mislabeled complete. The original 5/5/5/4 groups remain priorities, not a requirement to leave an eligible slot idle.
6. Keep dated local supervision receipts and material governed Docstore handoffs with independent readback. Report meaningful milestones, new assignments or actionable blockers. Stop or change supervision when the owner directs; pause the heartbeat when the authorized module backlog reaches its terminal gate, leaving integration/acceptance status explicit.

## First supervision check

- U01 commit `0e4dce4817b4d49fde83b7c9b4b572aa85a08fc2`: parent inspected the retained adapter/handoff, matched result bytes and SHA-256 to its receipt, and checked saved logs reporting 13 execution tests, 25 master tests and 17 compatibility tests. This is a validated bounded increment. Full U01 is partial: Go scheduling, shared transport and downstream integration remain open. The chat was resumed for the owned Go scheduling branch and G19 transport reconciliation.
- U03 commit `5577b2eedc21e4c5a0e4c12c54870b706004017b`: parent matched all 36 current source/test/donor files against the server receipt and independently checked the retained log hash and its 46 passing tests. The log path is relative to the Probata module, clarified to the owner chat. Full U03 is partial: native profiles, archive/asset discovery and complete-container coverage remain open. The chat was resumed on those gaps.
- U04, U09 and U18 received the current verified U01/U03 contracts and the supervision requirements while continuing their existing turns. All five were freshly observed active. No additional chat was created in this check.

Parent checks here were read-only source/receipt/hash/log validation, not a rerun of child VPS suites or acceptance of the complete live product. Exact observations, cursors, assignments and validation detail are in `SUPERVISION-STATE.json`.

## Scope preserved

The latest root AGENTS context-first rule supersedes stale hash-first text. Keep complete source packages and native locators, AI context outside PG message normalization, separate human/AI parser contracts, one case identity, Go/Temporal authority, optional peripheral n8n and the existing selected UI stack. Fork and adapt compatible donor code. Keep as-lived controls outside intake/review. Existing custody/evidence tools remain available for the later owner-directed process.

This supervision does not authorize production deployment, push/merge, real-case writes, evidence promotion, paid/expensive processing, real-export quarantine/deletion, desktop browsers, host lifecycle actions, resuming Context_Files or altering unrelated worktrees.

Current full rebuild handoff remains `document:6zgg9m8xu4r283gk2yo3`; the supervision record supplements it and does not supersede the portable-master schema or other lanes.

{
  "updated_at": "2026-10-21T11:38:49.791Z",
  "authority": "Owner 2026-10-21 07:33 EDT: maintain communication, validate completion and move to the next task while owner is at work.",
  "automation": {
    "id": "supervise-probata-rebuild",
    "status": "ACTIVE",
    "kind": "heartbeat",
    "interval_minutes": 10,
    "target_thread_id": "01a13a49-2627-7e40-809e-7d71d43177b6",
    "verified_from": "C:/Users/matts/.codex/automations/supervise-probata-rebuild/automation.toml"
  },
  "maximum_active_build_chats": 5,
  "advancement": "Rolling slots in documented priority order after module-readiness validation; record dependency-blocked work explicitly without marking it complete.",
  "threads": [
    {
      "unit": "U01",
      "thread_id": "01a157d2-5171-7b52-87b0-ff6f6f19991c",
      "host_id": "local",
      "turn_id": "01a15e40-6a67-7740-9fc0-425d1fd95bef",
      "status": "active",
      "turn_status": "inProgress",
      "cursor": "6efbcd43-16cd-4104-8e92-739ac599bff7:5",
      "latest_message": "I’ll add the retained-source scheduling branch to the existing Go workflow, reconcile U03’s new locator contract, and inspect G19’s storage interfaces before specifying the transport dependency. Verification will stay on the VPS with synthetic inputs."
    },
    {
      "unit": "U03",
      "thread_id": "01a157d3-1775-7821-bfdd-ccfd7f0001bd",
      "host_id": "local",
      "turn_id": "01a15e40-7110-7382-bf9b-c78b52791b16",
      "status": "active",
      "turn_status": "inProgress",
      "cursor": "1e3248dd-6098-4284-957a-3588e21cfa57:5",
      "latest_message": "The coordinator has validated the committed increment. I’ll continue with U03’s archive handling: discover attachments from native exports, retain package membership, and check coverage independently. Missing bytes will remain visible as context issues; they won’t block reading available content."
    },
    {
      "unit": "U04",
      "thread_id": "01a157d4-d69a-7ee1-8aab-37a5beddded4",
      "host_id": "local",
      "turn_id": "01a15e2a-e2ff-7591-92a2-f133b8bcca48",
      "status": "active",
      "turn_status": "inProgress",
      "cursor": "0f2cb392-3910-4c2b-b033-ae9c54a052bc:4",
      "latest_message": "The final browser checks passed, including cancellation, late responses, later-page opening, Unicode highlighting and full-text preservation. An accessibility check initially collided with Storybook’s own audit; the harness now retries that specific busy condition, and the rerun passed. I’m collecting the receipts, comparing the tested source hashes, and committing this increment in the existing U04 worktree."
    },
    {
      "unit": "U09",
      "thread_id": "01a157d8-9bcf-7241-8b1e-e175afcdb246",
      "host_id": "local",
      "turn_id": "01a15e2b-0aa6-7151-8148-b5aa2141cdad",
      "status": "active",
      "turn_status": "inProgress",
      "cursor": "43f78637-93f3-4356-86c0-3788838c93a7:6",
      "latest_message": "The isolated Weaviate check passed: the repeated phrase returned one topic result with both turn locators, replay reused existing objects, complementary references added no duplicate hit, and one changed chunk required one new vector. The TypeScript callback also returned the expected U04 pin and full native unit from the Python-generated fixture. Before checkpointing, I’m tightening the Activity boundary: publishing will accept precomputed vectors, so embedding stays a separate operation and cannot run inside the storage adapter."
    },
    {
      "unit": "U18",
      "thread_id": "01a157e0-348c-79b2-919a-ed69802e12da",
      "host_id": "local",
      "turn_id": "01a15e2b-34da-7191-9ca9-626aa030d542",
      "status": "active",
      "turn_status": "inProgress",
      "cursor": "4d3121a1-02c8-4641-a7d5-d81fc60b1fbc:4",
      "latest_message": "/result inspection code that fits our existing readers The existing message-browser comment explicitly says no RAGFlow source was copied . That is inspiration, not completed code adoption. Chunk-boundary preview The recorded goin18 reference Non-persisting previews with source offsets and chunk boundaries The reference exists, but its exact repository and license are still unresolved. It cannot honestly be marked adopted. Vector inspection and navigation Weavit UI and MrPeker/turbopuffer-gui Collection browsing, record/vector inspection, filtering, query controls and navigation back to source U09’s current handoff explicitly says it copied no third-party runtime code from them. It implemented inspection patterns. Actual donor-code reuse remains unfinished. Visual vector exploration regl-sc"
    }
  ],
  "parent_validation": {
    "checked_at": "2026-10-21T11:36:32.015687+00:00",
    "scope": "Parent read-only source/receipt/byte/log inspection; child VPS tests not rerun",
    "U01": {
      "head": "0e4dce4817b4d49fde83b7c9b4b572aa85a08fc2",
      "tracked_status": "",
      "result_hash_matches_receipt": true,
      "result_bytes_matches_receipt": true,
      "test_logs": {
        "retained-mode.log": "ter_preserves_typed_nested_reference (test_retained_extraction.RetainedExecutionTests.test_temporal_converter_preserves_typed_nested_reference) ... ok\n\n----------------------------------------------------------------------\nRan 13 tests in 0.817s\n\nOK\n",
        "master.log": "_zip_cannot_qualify_from_one_conversation (test_portable_master_reopen.PortableMasterTests.test_whole_zip_cannot_qualify_from_one_conversation) ... ok\n\n----------------------------------------------------------------------\nRan 25 tests in 0.675s\n\nOK\n",
        "legacy-final.log": "Downloading openai (1.6MiB)\n Downloaded openai\nInstalled 72 packages in 85ms\n.................                                                        [100%]\n17 passed in 7.85s\n"
      },
      "module_complete": false,
      "remaining": "Go workflow scheduling, shared transport and production reader/projection integration"
    },
    "U03": {
      "head": "5577b2eedc21e4c5a0e4c12c54870b706004017b",
      "tracked_status": "",
      "checked_files": 36,
      "source_hash_mismatches": [],
      "retained_logs": [
        {
          "path": "E:\\AI_Workspace\\Projects\\Propria\\_worktrees\\wb-ai-master-20261020\\modules\\Probata\\probata\\.local\\u03-vps-20261021\\final-tests.log",
          "hash_matches": true,
          "tail": "ter_reopen.PortableMasterTests.test_unknown_inventory_component_cannot_be_omitted) ... ok\ntest_whole_zip_cannot_qualify_from_one_conversation (test_portable_master_reopen.PortableMasterTests.test_whole_zip_cannot_qualify_from_one_conversation) ... ok\n\n----------------------------------------------------------------------\nRan 46 tests in 3.134s\n\nOK\n"
        }
      ],
      "module_complete": false,
      "remaining": "Native profiles, asset discovery/whole-export coverage; shared storage/Temporal and reader/search integration"
    }
  },
  "next_work": {
    "U01": "I independently inspected commit 0e4dce4817b4d49fde83b7c9b4b572aa85a08fc2, the retained adapter and handoff, matched result.json hash and length to its receipt, and read the 13/25/17 passing test logs. This validates the bounded increment; full U01 is partial. Continue with the distinct retained-source scheduling branch in the existing Go workflow, using the actual registered Activity, explicit mode/source selection, reference-only history and receipt-safe retry. Do not reuse StageExternalPage for the incompatible receipt. Reconcile U03's new commit 5577b2eedc21e4c5a0e4c12c54870b706004017b and ai-master-locator/v1 mapping; its available-context loader is separate from strict cold-reopen. Produce a concrete production transport/materialization contract by inspecting the existing G19 writer and current lane authority; do not choose a bucket or destination from an old test prefix. If the transport depends on another owner, record the exact interface/request and finish independent scheduling work. Keep projection adapter dependencies explicit for later U15/U16, without treating those queued owners as an excuse to leave owned code unfinished. Use synthetic VPS tests; no real workflow/case writes.",
    "U03": "I independently checked commit 5577b2eedc21e4c5a0e4c12c54870b706004017b: all 36 current files match your server receipt, and the retained log hash matches and reports 46 passing tests. The log is module-relative at modules/Probata/probata/.local/u03-vps-20261021/final-tests.log; clarify that base in the next receipt. Your increment is validated, but U03 remains partial. Continue the owned native profiles and automatic attachment discovery/independent complete-container inventory, reusing licensed existing parser code and preserving native payloads, repeated/variant turns and uncertain identities. Prioritize actual archive/package closure rather than adding more fixture-only publication. Keep context available when bytes are missing; strict coverage/quarantine eligibility stays a separate operation. U01 0e4dce4817b4d49fde83b7c9b4b572aa85a08fc2 is now implementing Go dispatch and reconciling the shared retention transport. Your new mapping is being relayed to U04/U09; retain its contract and provide any versioned changes. Do not implement their writers or quarantine real exports.",
    "U04": "Verified peer deliveries are now available: U03 commit 5577b2eedc21e4c5a0e4c12c54870b706004017b with HANDOFF-2026-10-21-U03-consolidation.md (module docs/handoffs), files.load_context plus extensions[\"propria.locators\"] ai-master-locator/v1; U01 commit 0e4dce4817b4d49fde83b7c9b4b572aa85a08fc2 with HANDOFF-2026-10-21-U01-retained-execution.md and concrete request/result/receipt fixtures. Parent independently matched U03's 36 source hashes and both deliveries' saved test evidence; these are component gates, not live acceptance. Read the exact contracts as you continue: branch_id may be derived, mapping precision is native_component, Markdown offsets are Unicode code points, and missing assets must not hide readable context. U01's current file receipt still needs the shared transport and Go dispatch; expose truthful availability rather than inventing a production endpoint. No duplicate task or restart is needed.",
    "U09": "U03 delivered verified commit 5577b2eedc21e4c5a0e4c12c54870b706004017b. Parent matched all 36 source hashes and the retained 46-test log. Read HANDOFF-2026-10-21-U03-consolidation.md in its module docs/handoffs and its actual extensions[\"propria.locators\"] ai-master-locator/v1 contract. Rows retain source_version_id, native_locator, master_id, generation, unit_id and derived branch_id, precision native_component; don't claim phrase precision or convert old index digests/ordinals into exact master identities. files.load_context remains available-context loading distinct from strict integrity reopen. Continue your current adapter/indexing task and relay required contract changes in your handoff. U04 is receiving this same current mapping; U01 0e4dce4817b4d49fde83b7c9b4b572aa85a08fc2 is extending Go dispatch. Do not restart finished search work or touch the real corpus.",
    "U18": "Continue your current donor coverage and Leave/Set/Clear increment. At completion provide a precise module-ready assessment against your U18 brief, including actual reusable APIs, copied-source pins/licenses, browser receipts and any missing owned controls. Do not keep starting speculative donor widgets just to remain busy: once the required shared primitives/compositions are verified, identify U04/U10 integration dependencies and release the slot for the next queued unit. Component readiness is separate from persistent review semantics and product acceptance. U04 remains the reader owner, U10 the queued bulk mutation owner. The parent will inspect your actual code and evidence before advancing."
  },
  "no_new_chats_created": true,
  "deployment_authorized": false
}