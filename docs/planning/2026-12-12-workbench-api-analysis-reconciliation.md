# Workbench UI ↔ Unified Platform API ↔ Typed Analysis Graph Reconciliation (2026-12-12)

**Status:** Owner-approved execution plan · Stele Master Document: `DOC-320` · Stele Tickets: `TASK-309`–`TASK-318` · Engram: `conv_SpQjendwAS9iaBrT7ooCE` · Related: [Dec 11 UI Critique](2026-12-11-unit-workspace-critique-and-remediation-plan.md), [Dec 10 Delivery Plan](2026-12-10-workbench-delivery-plan.md), [Analysis Graph Spec](../../modules/Probata/probata/docs/specifications/analysis-graph.md), [Storage Mapping](../../modules/Probata/probata/docs/contracts/analysis-storage-mapping.md), [Platform API Contract](../../modules/Probata/probata/docs/contracts/platform-api.md).

## Scope & Hard Boundaries

- **In scope:** Reconcile `unit-workspace` UI (Dec 11 critique F1–F7 + approved dark charcoal/blue-slate tokens) with Unified Platform API (`/v1/*`) and SurrealDB `analysis/main` SCHEMAFULL typed Analysis Graph contracts to unblock end-to-end **AI Chats + Human Messaging → extraction → owner P3 review → typed publication → Claims / Timeline / People / Behavior & Post-Separation Abuse Patterns → Six Intermediate Artifacts → Eight Living Work Products (`WP01–WP08`)**.
- **Out of scope:** `modules/Legal-desktop/` (Advocatio — `TASK-38`) and `modules/vestigia-geodata_processor/` (Geo/GPS — `TASK-29`). Formal Evidence promotion remains deferred (`TASK-31`; `evidence_promoted: false`).
- **Dec 11 UI Critique Decisions (Approved):** 1A (same-tab `/sbv/` with `ArrowUpRight` cue, preserve Browser Back, never hijack source-pinned readers); 2A (collapse unwired overview cards into `"Not yet connected (N)"` below active cards); 3A (`min-height: 310px; height: auto` on overview row 1).

## Standing Tooling & Infrastructure Rulings (2026-12-12)

1. **SurrealDB Official Tooling & Type Safety:**
   - **`surrealkit` 1.0 + `surrealkit typegen`:** Single source of truth for `analysis/main` schema (`modules/Probata/probata/sql/surreal/analysis-main/`), controlled rollouts, and generated JSON Schema / TypeScript definitions.
   - **Official Python SDK `surrealdb[pydantic]` (3.0+ stable, upgraded from `3.0.0b10`):** Native `into=Model` Pydantic deserialization, strict `RecordID`/`StringRecordId`, lazy query builders, and `LIVE SELECT` subscriptions inside one unified `analysis/main` DB helper.
   - **Official Go SDK v2 (`surrealdb.go/v2`):** Use `contrib/surrealql` query builders and `contrib/rews` auto-reconnecting WebSockets in Go worker/engine code.
   - **Single `/v1` API boundary:** Keep browser clients strictly behind `/v1` Platform API (`platform-api.d.ts` generated from OpenAPI); bridge SurrealDB `LIVE SELECT` via `/v1` SSE rather than direct browser DB access.
2. **Singular Custom MCP Tools Container (`KNOW-321`):**
   - All custom hosted MCP tools run on **one singular Ubuntu-light dev-surface container** with full runtime capabilities, terminal access, SSH, and `mcp-go` so adding tools never requires rebuilding the container image.
3. **Complete MCP / ContextForge Metadata & Slash Commands:**
   - Every MCP server, ContextForge virtual server, and OpenAPI-generated tool MUST have complete, distinct, non-repetitive descriptions, input/output parameter docs, annotations, and useful slash commands / prompts for buried or unexposed capabilities.

## Verified Gap Summary

| ID | Seam | Critical Mismatch | Target Ticket |
|---|---|---|---|
| **G1** | P3 Held Queue | Active `CandidateDecision` hits `/v1/review/runs/{wf}/held-batch` → deleted `BrainClient` (**503**); `P3ReviewWorkspace` is Storybook-only targeting unbuilt `/v1/review/candidates*`; no held-candidate table in `analysis/main`. | `TASK-310`, `TASK-311`, `TASK-313` |
| **G2** | S5 Typed Writer | `package_analysis_projection.py` only writes `claim` & `event` behind Brain commit; `IntermediateStore` rejects `phase != "context"` and writes SCHEMALESS blobs instead of the 93 SCHEMAFULL tables already in `analysis/main`. | `TASK-314`, `TASK-315`, `TASK-318` |
| **G3** | Pydantic ↔ SurrealQL Drift | `behavior_observation.knowledge_basis` (5 vs 4 values), `time_bound.precision` (`season`/`relative`), `draft_revision_immutable` (conflicts with Nov 29 correctability ruling), `review_decision.decided_by = 'matt'` (conflicts with `server/decider.py`). | `TASK-310` |
| **G4** | Timeline & Claims UI | Nested `.pw-card` clips rows to `206px` (F1); fake `Events ▾` / `...` (F4); unstyled inputs & hardcoded `katrina_kinzel` (F7); `/api/timeline` not under `/v1`. | `TASK-309`, `TASK-316` |
| **G5** | Messages & SMS | Committed `881cd93f7` `open("viewer")` hijacks pinned readers + `location.replace()` breaks Back (F3); `/sms` has `message_index` vs `message` hash, `cursor=0` vs hex `""`, and ms/s date bugs; `fn::normalize_run` hardcodes `FROM sms_raw`; missing holder PUT & normalize route. | `TASK-309`, `TASK-312` |
| **G6** | AI Chats in `/workspace` | `/v1/ai-chats/*` (`ChatPackageReader`) only mounted at `/read?chat_package=`; `/passages/relations` only queries `corrects`; no `GET /v1/ai-chats/{pkg}/created-works`. | `TASK-314`, `TASK-316` |
| **G7** | Graph, People & Behavior | Compact `Graph` says `NOT_WIRED` while expanded `Graph` loops 100 pages of `/api/timeline`; `.pk-bad` undefined; `/v1/entities` reads PG instead of Surreal `person`; zero API/UI for Behavior & Patterns; `ana_approved_projection` non-existent. | `TASK-309`, `TASK-316`, `TASK-317` |
| **G8** | Six Artifacts → `WP01–WP08` | Zero UI and zero SCHEMAFULL writers/readers for `conversation_analysis_packet`, `event_reconciliation`, `evidence_assessment`, `issue_analysis`, `investigation_gap`, `change_impact`. | `TASK-318` |
| **G9** | Shell & Starter Hygiene | `SourcesHome` `310px` clipping (F2), inert Copy/Info/tabs (F4), `380px` dock crushes 3-col grid at `1440px` (F5), orphan `<dt>/<dd>` & hidden scrollbars (F6), `WorkspaceFrame` `AgentChat` drops `package_id`, ~40 legacy `/api/*` routes hit dead starter (`503`). | `TASK-309`, `TASK-316` |

## Ordered Vertical-Slice Ticket Sequence (Tracked in Stele `DOC-320`)

| Slice | Stele ID | Parent(s) | Blocked By | Scope |
|---|---|---|---|---|
| **T1** | `TASK-309` | `TASK-72` | None | Remediate `unit-workspace` F1–F7 + `AgentChat` `package_id` pinning + contract tests |
| **T2** | `TASK-310` | `TASK-16`, `TASK-23`, `TASK-299` | None | SurrealKit forward rollout (`analysis_candidate`, enum/event parity, 18 `behavior_definition` seeds), `surrealkit typegen`, unified `analysis/main` DB helper (`surrealdb[pydantic]`) |
| **T3** | `TASK-311` | `TASK-22`, `TASK-299` | `TASK-310` | `/v1/extraction/runs*` + `/v1/review/queue` + `/v1/review/candidates*` + regenerated `platform-api.d.ts` |
| **T4** | `TASK-312` | `TASK-21`, `TASK-72` | `TASK-310` | Fix `/sms` cursor/hash/timestamp bugs, `PUT /v1/sms/runs/{id}/holder`, `POST /v1/sms/runs/{id}/normalize`, per-holder `fn::normalize_run` |
| **T5** | `TASK-313` | `TASK-22`, `TASK-72` | `TASK-309`, `TASK-311` | Wire live `P3ReviewWorkspace` + `WaitingOnYou`; retire dead Brain `held-batch` 503 |
| **T6** | `TASK-314` | `TASK-22`, `TASK-23` | `TASK-311`, `TASK-313` | AI Chats tracer bullet → `analysis_candidate` → P3 review → unified SCHEMAFULL typed publisher + `/workspace` `ChatPackageReader` + `/created-works` |
| **T7** | `TASK-315` | `TASK-21`, `TASK-23` | `TASK-312`, `TASK-314` | Human Messaging stretch extraction → `evidence_relation` / `contradicts_candidate` corroborating/date-pinning AI-chat claims |
| **T8** | `TASK-316` | `TASK-23`, `TASK-72`, `TASK-299` | `TASK-309`, `TASK-314`, `TASK-315` | `/v1/analysis/{timeline,people,graph}`, expand `/passages/relations`, wire compact `Graph`, replace 100-page client loop & starter 503 links |
| **T9** | `TASK-317` | `TASK-23`, `TASK-72` | `TASK-315`, `TASK-316` | Forensic Behavior & post-separation abuse pipeline (`behavior_observation` → `behavior_annotation` → `association_candidate` → `pattern_hypothesis`, zero person-diagnosis edges) + UI |
| **T10** | `TASK-318` | `TASK-23`, `TASK-72` | `TASK-316`, `TASK-317` | Six Intermediate Artifacts on SCHEMAFULL `analysis/main` → `WP01–WP08` living views + `evidence_promoted: false` boundary check |
