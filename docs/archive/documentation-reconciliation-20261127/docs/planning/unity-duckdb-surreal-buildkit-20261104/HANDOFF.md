# Handoff: finish one export journey

## November 5 implementation continuation

The approved UI design kit is [docs/design/workspace-system](../../design/workspace-system/README.md); read its [approval record](../../design/workspace-system/APPROVAL.md) first. Its `1.0.0-rc.1` baseline supersedes this execution kit's older visual/shell assumptions. The original scaffold assignments below remain historical context. Reconcile them with [current implementation and acceptance receipts](COORDINATION-ACCEPTANCE-2026-11-05.md) before repeating P0, native export, membership or placement work.

The design owner implements the main shell and compact overview. Sources and reader owners adapt their existing capabilities to the approved interaction contracts; backend owners retain membership, native generation and placement boundaries. Implementation has resumed under the owner's "Begin"; production rollout and end-to-end acceptance still require the coordinated exact revision and live checks.

## Owner intent

The previous conversation concentrated on schema and did not advance execution far enough. This work supplies the missing execution plan, integration map, phase prompts, and honest scaffold. Start with one export that becomes usable; do not begin another broad memory-architecture redesign.

Target: existing detectors -> Unity source catalog -> DuckDB normalization -> durable normalized Delta tables -> Surreal message/graph consumer. Preserve originals and complete conversations. Programmatic physical organization follows an explicit versioned placement plan. Unity replaces si source authority only after a demonstrated cutover.

## What this kit supplies

- Actual source map for detector, reassembly, API mount, Workbench client, parser and Temporal placement seams.
- Concrete gaps: direct si calls, DuckDB version mismatch, path-derived IDs, large-file enumeration, attachment resolution, parser fidelity, batch publication, Surreal checkpointing, and source navigation.
- A read-only executable preview using the real detector on clearly synthetic files.
- Inert Python, Go/Temporal and TypeScript stubs that cannot report a successful ingest.
- Contracts sufficient to coordinate work, phase-specific prompts, and an end-to-end acceptance scenario.
- Local validation evidence in VERIFICATION.md. Runtime work remains open.

## Next executable assignment

Use the kickoff prompt in PROMPTS.md. Start P0: inspect the actual existing services, resolve the dependency conflict, and prove the Unity/DuckDB/B2 path in the authorized target. Then B1-B3/F1 must deliver one selected ChatGPT export into durable tables and Surreal with real source navigation. Ask only for source scope/access that cannot be obtained from authorized configuration. Do not let unknown embeddings or larger memory choices block this slice.

After that slice, B4/F2 adds verified physical placement. B5 reconciles all si consumers before authority cutover. Record exact source/version/generation IDs and receipts. Do not equate successful tests, schemas or endpoints with product acceptance.

## Retained work and boundaries

Canonical repository: E:/AI_Workspace/Projects/Propria. Kit authored in the retained isolated worktree under _worktrees/chat-ingest-coolify-20261104, then copied as an explicit new documentation/scaffold directory into main. The existing application files and unrelated dirty work are outside this change.

The earlier chat-rag-surreal-langchain experiment remains in its retained worktree/branch. The isolated merge at aba47cc8f was not a deployment or main merge of that application. Do not infer an app exists in Coolify or that chats were ingested. This kit does not depend on that old SDK combination.

No corpus scan, source move, live catalog mutation, model call, deployment, new service, or automatic cleanup is part of scaffold delivery. No handoff message has been sent to another chat; this is a self-contained file handoff.

## Completion record for the next agent

For each phase record: exact owned paths, source commit, service versions, authorized source scope, commands, observed result, counts, unresolved items, workflow/operation IDs, storage readback and source navigation. Label source-complete, test-complete, deployed, live-read-back and owner-accepted separately. Never populate a proof field from an assumed expected result.
