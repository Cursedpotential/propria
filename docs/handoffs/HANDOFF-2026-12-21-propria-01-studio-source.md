# 1 of 5 · Studio intake and source reopening

Session: 01a296d6-98c0-70d3-b8b0-16a217638e15 · Codex · December 21, 2026

## Assignment for the next chat

Select a file or folder, place it in a Cell and Package, then reopen the exact conversation from Workbench. Start with the existing broken claim for a quick reproduction.

**Plan first.** Read this handoff, check current main and the matching Stele work in propria-bhian, then follow the real request from UI to storage. Research the current framework docs only where the implementation needs it. Give Matt a short plan with the first reproducible gap, files to change, steps and live proof before coding. Flag any design decision that needs him. Proceed with already approved work without reopening settled choices.

Use an existing adopted package. Give chats 02 and 03 the verified selection and instructions to reopen it. Use what is already available while another chat finishes its part.

**Starting point.** E:/AI_Workspace/Projects/Propria on main. Read the root and relevant module AGENTS.md. Paths in the task lists below are relative to modules/Probata/probata/. Reference snapshot 3013e5b12. The observations below are from Dec 20–21 and need a fresh check. [Live Workbench](https://workbench.tilapia-skilift.ts.net/) exposes /openapi.json.

Use the current Studio file browser. Do not rebuild the superseded screen.

## 1A · Reopen an accepted claim

Related Stele work [TASK-314](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-314), [TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68). Check current scope and owner.

The accepted AI-chat candidate listed successfully. Its detail, processing input and chat index returned 409. The package route twice returned 502 from Drive verification. A claim and its quote survived in the graph. Loss of original bytes was never established.

**Trace first.** Follow the same accepted ID from GET /v1/review/candidates through detail. Compare its pinned version, approved plan, membership revision and Vault receipt with the Drive verifier. Identify the exact failed lookup. Determine whether a read is improperly demanding a new processing placement.

**Deliver.** Repair the failing read or placement resolution. Preserve the original citation and surface a specific recovery action if its bytes are genuinely unavailable.

**Expected result.** Open the accepted claim from Workbench after reload. Match the exact words, version and neighboring turns. Send the verified source selector privately to 03 and 04. If the source is inaccessible, report which receipt or version is missing.

**Source entry points**

- `server/api/chat_claim_review.py`
- `server/studio/chat_passage_source.py`
- `server/studio/processing_input.py`
- `server/studio/placement.py`
- `server/api/cell_apply.py`

## 1B · Make Studio intake feed analysis

Related Stele work [TASK-68](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-68). Check current scope and owner.

The December 20 decision is choose file or folder, choose or create Cell, create Package, move and verify, then write .PACK metadata in Studio. Drive folder selection and mounted-path scanning diverged. SMS processing and a completed move have separate receipts.

**Trace first.** Trace one real selected folder through Filestash or Drive, Studio, Vault and Workbench. Find the first missing action. Compare move completion with processing readiness. Check the actual long-running activity and heartbeat history before changing retries.

**Deliver.** Finish the shortest existing import path. Produce a verified original and source version, package metadata, and a usable processing input. For SMS, generate thread metadata once during intake, use the existing DuckDB or streaming path, keep SBV SQLite temporary and defer heavy attachment work. Preserve the clean Drive mirror decision and existing move ledger.

**Expected result.** Reopen the same real package and list its conversations without re-upload or reparsing. Resume an interrupted run without duplicating members. Record which source types actually passed. Use an existing package for reads until a specific move is authorized. Give 02 and 03 its version and coverage.

**Source entry points**

- `server/studio/mount.py`
- `server/studio/processing_input.py`
- `server/studio/sms_vault.py`
- `modules/engine/studioproposal/activities.go`
- `modules/engine/smsraw/flow.go`

## Context and closeout

- **RULINGS** — Matt asked for “Everything a plan before implementation.” Keep the workflow simple. Use existing Temporal for durable steps and human review, LangChainGo for analysis orchestration and RAGFlow for source retrieval. Other tools can fill a demonstrated gap. Use existing configuration and the shared Platform API.
- **DEAD** — No retirement or deletion authorized by this handoff.
- **PIVOTED** — Start with one real selection and expand from working results. A new stack or full-corpus run is unnecessary.
- **UNCOMMITTED** — Planning only. Preserve unrelated checkout edits. No implementation is claimed here.
- **BLOCKED ON OWNER** — None to research and plan. Existing task references do not assign work to another session.

**Targeted Engram references** · read only if needed

- Dec 20 · Simplified Cell/Package move-then-metadata flow · conv_ZTw4pbq7D8eCGxV2pawZB
- Dec 13 · Workbench claim comparison · conv_vCKv5udhzqvSRjV3YcSo1

Finish with a short continuation note. Record the source commit, deployed revision if known, live UI steps and results, remaining gap and next action. Keep private case material outside Git. Use the existing authorized record references to reproduce the result.
