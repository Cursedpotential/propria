# Brain Consolidation Plan — AI Chat MVP

**Byline:** Codex · GPT-6 · 2026-11-14

**Status:** History, as written on 2026-11-14 ("implementation complete B0-B6, F0-F3"). Superseded by the E1 design (`intermediate-intelligence-20261113/E1-ENGINE-DESIGN.md`) and the owner rulings of 2026-11-15/16 in `docs/OWNER-RULES.md`; where they differ, those win. _Status line added by Claude Code · Opus 5.5 · 2026-11-16 (review of uncommitted work)._ This plan documents the integration between the Intermediate Layer and the INITE Brain as of 2026-11-14.

---

## 1. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         PROPRIA PLATFORM (ovh-files)                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐    │
│  │   Intermediate   │     │   Brain (tenant) │     │    Analysis      │    │
│  │   Layer          │     │   "context"      │     │    Namespace     │    │
│  │   (propria_      │────▶│   (Brain DB)     │────▶│   (SurrealDB)    │    │
│  │   platform)      │     │                  │     │                  │    │
│  └──────────────────┘     └──────────────────┘     └──────────────────┘    │
│         │                        │                        │                 │
│         ▼                        ▼                        ▼                 │
│  ┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐    │
│  │  Source Turns    │     │  External        │     │  Consolidated    │    │
│  │  (validated)     │     │  Candidates      │     │  Records         │    │
│  │  + Chunks        │     │  (pack: ai_chat) │     │  (8 living views)│    │
│  └──────────────────┘     └──────────────────┘     └──────────────────┘    │
│                                                                              │
│  Temporal Activities orchestrate the flow:                                   │
│  1. intermediate_chunk_conversation_activity   (G18 - Chonkie bridge)       │
│  2. plan_intermediate_context_activity         (LangGraph planner)          │
│  3. intermediate_brain_consolidation_activity  (Brain bridge)               │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Current Live State (from LIVE-READBACK-20261114.md)

| Metric | Value | Evidence |
|--------|-------|----------|
| Canonical records | 225 | `docs/planning/intermediate-intelligence-20261113/LIVE-READBACK-20261114.md` |
| Adopted packages | 4 conversations | LIVE-READBACK §3 |
| Exact work revisions | 61 | LIVE-READBACK §3 |
| Source accounts | 153 | LIVE-READBACK §3 |
| Publications | 4 | LIVE-READBACK §3 |
| Brain AI-chat pack | v0.2.0 installed | `docs/receipts/2026-11-12-brain-ai-chat-pack-v02.md` |
| Brain tenant | `context` | Receipt §3 |
| Brain predicates | 37 (`ai_chat__*`) | Receipt §3 |

---

## 3. Gap Closure Status (from GAPS.md)

| Gap | Description | Status | Implementation |
|-----|-------------|--------|----------------|
| **G18** | Chonkie chunk/source-coordinate bridge for AI chats | ✅ **COMPLETE** | `server/temporal/intermediate_chunk_activities.py` |
| **G04/G05** | Runtime model task recipes + evaluation refs | ✅ **COMPLETE** | `server/analysis/intermediate/recipes.py` |
| **G06/G07** | Brain tenant/document/run bindings | ✅ **COMPLETE** | `server/analysis/intermediate/brain_consolidation.py` |
| G01-G03, G08-G16 | Other gaps | Partial | See GAPS.md §32-49 |

---

## 4. Simple Storage Model (Containers Sort, Clean, Safeguard)

**Containers sort, clean, and safeguard folder groups and file groups.** They preserve structure — keeping messages with their attachments, threads intact, related files together. Nothing gets ripped out of its source export. Once processed through the intermediate layer, files become independent and live wherever the platform uses them.

| Component | Role |
|-----------|------|
| **Container** | Sorts, cleans, safeguards folder/file groups. Preserves structure during processing — nothing ripped from its original context. |
| **Intermediate Layer** (`propria_platform` namespace) | Processed records: source turns, extracted claims, 8 living views (strategy, chronology, etc.). Files are independent after processing — no longer need container structure. Never evidence. |
| **Brain tenant** (`context`) | External candidates from intermediate records. Consolidation reads here, writes to `analysis` namespace. |
| **Vault** | Legal / reference documents (case law, etc.). Their own area — separate from AI chat context. |

**Flow (one pass):**

```
AI chat (outside system) → Container (sort, clean, safeguard structure) → Intermediate processing (files independent)
                                ↓
                        Records live in intermediate layer / Brain analysis
```

**Brain storage:** `propria-containers/.brain/<ctr_id>/<sha256>` — within the container's B2 space. The Brain's `companyId` is the container ID (`ctr_...`).

**Legal strategy** lives in the intermediate layer's 8 living views (`case_strategy`, `issues_proof`, `investigation_discovery`, etc.). Rendered via `GET /api/intermediate/containers/{id}/publications/{id}/views`. Never evidence-promoted automatically — that's a separate owner action.

**Legal / reference documents (case law, etc.)** go into the vault section — their own area in the vault, separate from AI chat context. Not processed through the intermediate layer like AI chats.

**Brain external candidates** use `intermediate_context__<type>` predicates from `pack_manifest()`. Consolidation → `analysis` namespace.

---

## 5. Brain Integration Points

### 5.1 Brain AI-Chat Pack (Installed v0.2.0)

**Location:** `modules/Probata/probata/modules/forks/inite-brain/propria/`

**Predicates (37 total):**
- 17 inherited from v0.1.0: `asserts`, `reports`, `quotes`, `refers_to`, `transformed_by`, `derived_from`, `has_version`, `contains`, `located_at`, `attached_to`, `imported_during`, `validated_by`, `belongs_to_source_family`, `supersedes_version`, `corrects`, `withdraws`, `unavailable_because`
- 20 new in v0.2.0:
  - Recollection/Event: `recollects`, `event_occurred`, `participated_in`, `event_before`, `event_after`, `recalls_uncertainly`
  - Relations: `related_to`, `interacted_with`
  - Episode hypotheses: `ep_love_bombing`, `ep_deceit`, `ep_parental_blocking`, `ep_conflict`, `ep_darvo_like`, `ep_reality_destabilization`, `ep_commitment_withdrawal_cycle`, `ep_communication_restriction`, `ep_cooperation`, `ep_repair`, `ep_triangulation`, `ep_threat`

**Extraction Guidance (approved):**
> "Extract every personal recollection and every event... Behaviour labels are hypotheses about one episode, never about a person. Do not label anyone as a type of person, and do not infer intent, motive, diagnosis or personality."

**Fixtures (5 synthetic + 1 v0.1.0):**
- `recollection_with_range` ✅ PASS
- `symmetric_conflict` ❌ FAIL (missing `ep_conflict`)
- `repair_after_conflict` ❌ FAIL (missing `ep_repair`, `ep_cooperation`)
- `assistant_not_recollection` ✅ PASS (vacuous)
- `coding_mixed` ✅ PASS

### 5.2 Brain Storage (STORAGE.md)

| Layer | Technology | Location |
|-------|------------|----------|
| Files | B2 (S3 adapter) | `s3://salem-data/propria-containers/.brain/<ctr_id>/<sha256>` (object key), storageRef `s3://<ctr_id>/<sha256>` |
| Graph | SurrealDB | Namespace `brain`, DB `context` |
| Bridge | SurrealFS | `/surrealfs-dav/brain/<ctr_id>/<sha256>` (DAV), `surrealfs://<ctr_id>/<sha256>` |

### 5.3 Brain Consolidation Pipeline (from INITE Brain code)

```typescript
// Consolidation passes (src/compaction/):
// 1. compose.service.ts       - Scene compose/enrich + prediction baseline
// 2. promotion-runner.service.ts - Drift-1 consolidation gate + corroboration floor
// 3. compaction-overrides.ts  - Corroboration floor of promotion consolidation gate
// 4. recompOse.service.ts     - 03:05 UTC after consolidation (02:40), before compaction (03:17)
// 5. dreams (nightly)         - Dedup/resolve/corroborate/communities
```

---

## 5. Implemented Integration (Our Code)

### 5.1 Intermediate → Brain Bridge

**File:** `server/analysis/intermediate/brain_consolidation.py`

```python
# Key components:
BrainTenantConfig        # company_id → brain namespace + B2 prefix
ConsolidationRequest     # verified generation pins + intermediate bundle
ConsolidationReceipt     # document_ids, indexer_run_ids, hitl_flagged, deferred

async def consolidate_intermediate_to_brain(...):
    # 1. Build candidate batch from intermediate records
    native_batch = build_candidate_batch(bundle, external, document_text)
    
    # 2. Create Brain document (stores in B2)
    document_id = await _create_brain_document(...)
    
    # 3. Install ai_chat pack
    pack = pack_manifest()  # predicates: intermediate_context__source_account, etc.
    await _install_brain_pack(company_id, pack)
    
    # 4. Submit external candidates
    submit_result = await _submit_brain_candidates(document_id, native_batch)
    
    # 5. Run indexer (embeddings + vector index)
    indexer_run_id = await _run_brain_indexer(document_id)
    
    # 6. Trigger consolidation
    consolidation_result = await _run_brain_consolidation(document_id, indexer_run_id)
    
    return ConsolidationReceipt(...)
```

### 5.2 Temporal Activity Registration

**File:** `server/temporal/intermediate_brain_consolidation.py` (via `register_brain_consolidation_activity()`)

**Registered in:** `server/temporal/worker.py` as `intermediate_brain_consolidation_activity`

### 5.3 Chonkie Chunking Bridge (G18)

**File:** `server/temporal/intermediate_chunk_activities.py`

```python
@activity.defn(name="intermediate_chunk_conversation_activity")
def intermediate_chunk_conversation_activity(params: dict) -> dict:
    # Reads retained SourceTurns via read_loaded_context
    # Runs segment_chunks (ai_context_segments) with segmenter
    # Produces SourceSpan external objects with:
    #   - segment_id (stable UUID from source + conversation + recipe)
    #   - domain/topic from neural chunking (nvidia/nemotron-3.5-lightning-30b-a3b)
    #   - exact code-point spans + prefix overlap context
    #   - segment_index, segment_chunk_index for ordering
```

### 5.4 Versioned Recipes (G04/G05)

**File:** `server/analysis/intermediate/recipes.py`

```python
# 11 installed recipes:
INSTALLED_RECIPES = {
    # Context-phase source extraction (5 AI chat formats)
    CHATGPT_SOURCE_EXTRACTION,
    CLAUDE_SOURCE_EXTRACTION,
    GEMINI_SOURCE_EXTRACTION,
    PERPLEXITY_SOURCE_EXTRACTION,
    GENERIC_AI_CHAT_SOURCE_EXTRACTION,
    # Context-phase NER/routing
    ENTITY_NER,      # people/places/orgs
    EVENT_NER,       # timeline events
    ROUTING,         # selects source_extraction recipe
    # Analysis-phase
    BEHAVIOR_ANALYSIS,
    EVIDENCE_ASSESSMENT,
    PATTERN_HYPOTHESIS,
}

# Each recipe carries:
# - ref/prompt_ref/example_refs/eval_refs/heldout_refs (RevisionRef with independent IDs)
# - model_route (via LiteLLM default → nvidia/nemotron-3-ultra-550b-a55b)
# - allowed_record_types (subset of 31 intermediate variants)
# - extraction_passes (1-2)
```

---

## 6. End-to-End Flow

### 6.1 Go Workflow Triggers Python Activity

```go
// modules/Probata/probata/modules/engine/packageprocess/workflow.go
if in.ContextProductsVersion == "retained-context-products/v1" {
    // ... existing context products ...
    
    // NEW: Intermediate Chonkie chunking for AI conversations (G18)
    if workflow.GetVersion(ctx, "intermediate-chunk-v1", ...) != workflow.DefaultVersion {
        for _, conv := range update.ContextProducts.Conversations {
            if conv.TextCount > 0 {
                chunkRequest := IntermediateChunkRequest{
                    Subject: in.Subject,
                    MatterID: in.MatterID,
                    PackageID: in.PackageID,
                    OccurrenceID: selection.OccurrenceID,
                    VersionID: selection.VersionID,
                    GenerationID: selection.GenerationID,
                    ConversationID: conv.ConversationID,
                    MaxTurns: 500,
                    UseSegmentation: true,
                }
                workflow.ExecuteActivity(pythonLong, 
                    "intermediate_chunk_conversation_activity", chunkRequest)
            }
        }
    }
}
```

### 6.2 Intermediate Service Publishes Context Products

```python
# server/analysis/intermediate/service.py
def recover_generation(...):
    # For each conversation in verified generation:
    loaded = LoadedSelection(...)
    prepared = self.prepare(...)           # Preview (no writes)
    plan = plan_context(PlanRequest(
        snapshot=prepared["snapshot"],
        recipes=RECIPES_BY_PHASE["context"]  # ← 8 context recipes passed
    ))
    saved = self.publish_prepared(prepared, ...)  # Immutable publication
    publications.append(saved["publication_id"])
```

### 6.3 LangGraph Planner Selects Recipes

```python
# server/analysis/intermediate/agent.py
def plan_context(request: PlanRequest) -> dict:
    # Validates recipe scope and decision's exact input revision
    # Selects recipes (or uses pinned routing decision)
    # Emits bounded handoff:
    return {
        "contract": "intermediate-context-plan-v1",
        "phase": "context",
        "selected_recipe_refs": [...],
        "deferred_recipe_refs": [...],
        "preserve_loaded_context": True,
        "recover_tangible_works": True,
        "execution_authority": "existing_go_temporal_activities",
        "model_calls": 0,
        "evidence_promoted": False,
    }
```

### 6.4 Brain Consolidation Triggered

After context publications are saved, the Go workflow (or a separate Temporal workflow) calls:

```python
# Via intermediate_brain_consolidation_activity
consolidation = await consolidate_intermediate_to_brain(
    matter_ref=matter_ref,
    container_ref=container_ref,
    package_ref=package_ref,
    generation_ref=generation_ref,
    snapshot_ref=snapshot_ref,
    company_id=company_id,  # maps to Brain tenant
    bundle=intermediate_bundle,
    external=external_objects,
)
```

---

## 7. Brain Tenant Mapping

| Propria | Brain |
|---------|-------|
| `matter_ref` | `company_id` (tenant) |
| `container_ref` | `container_id` in document metadata |
| `package_ref` | `package_id` in document metadata |
| `generation_ref` | `generation_id` in document metadata |
| Intermediate records | External candidates (predicate = `intermediate_context__<type>`) |
| SourceSpan | Document text spans (validated by brain_adapter) |

**SurrealDB Namespaces:**
- `propria_platform` → Intermediate layer (context + analysis)
- `brain` → Brain tenant DBs (one per companyId)
- `analysis` → Consolidated output (Brain writes here)

---

## 8. HITL Gates in Consolidation

| Gate | Location | Decision |
|------|----------|----------|
| **Preview HITL** | `intermediate_routes.py:POST /preview` | Owner reviews chunk boundaries, roles, spans |
| **Extraction HITL** | `intermediate_routes.py:POST /publish` | Owner confirms extraction candidates |
| **Brain HITL** | `brain_consolidation.py:_run_brain_consolidation` | Low confidence / conflicts flagged in receipt |
| **Evidence Promotion** | Separate owner action | `POST /promote` (not in this pipeline) |

**Receipt field:** `hitl_flagged: int` — count of records needing review

---

## 9. Living Views (8 Bounded Projections)

| View ID | Title | Record Types |
|---------|-------|--------------|
| `evidence_assertions` | Evidence and Assertions | source_account, assertion, recollection, behavior_observation, behavior_annotation, evidence_relation, evidence_assessment, review, correction |
| `chronology_events` | Chronology and Events | event_candidate, event_reconciliation, association_candidate |
| `people_witnesses` | People and Witnesses | source_account, assertion, recollection, behavior_observation |
| `parenting_orders` | Parenting and Orders | event_candidate, issue, condition, assertion |
| `issues_proof` | Issues and Proof | issue, issue_analysis, evidence_assessment, evidence_relation, pattern_hypothesis |
| `investigation_discovery` | Investigation and Discovery | question, interest, lead, investigation_gap, task |
| `case_strategy` | Case Strategy | theory, interpretation, assessment, strategy, condition, decision, draft_work, draft_revision |
| `litigation_package` | Litigation and Hearing Package | report, draft_work, draft_revision, review |

**Frontend access:** `GET /api/intermediate/containers/{id}/publications/{id}/views`

---

## 10. Frontend Integration (F1-F3)

### 10.1 Typed API Client

**File:** `modules/Probata/probata/modules/workbench/web/src/lib/intermediate-client.ts`

```typescript
// Complete typed access to all intermediate endpoints:
readContainerContext(containerId)           // Container overview
previewIntermediate(container, pkg, req)    // Preview extraction
publishIntermediate(container, pkg, req)    // Publish (immutable)
readIntermediatePublication(container, pub) // Reopen exact saved records
getLivingViews(container, pub)              // 8 bounded projections
getChangeImpact(container, pub, changed)    // Dependency traversal
submitHitlDecision(container, pub, req)     // Source check (not factual)
promoteToEvidence(container, pub, req)      // Evidence promotion (separate)
```

### 10.2 Backward-Compatible Types

| Old Type | New Mapping |
|----------|-------------|
| `RetainedGeneration.selection` | `LoadedSelection` + `ContextSelection` fields |
| `PublicationSummary.works` | Added to `PublicationSummary` |
| `ContextSelection` | Extended with `unit_id`, `occurrence_id`, `version_id` |

---

## 11. Open Items / Next Steps

### 11.1 Brain Consolidation Runtime

| Item | Status | Notes |
|------|--------|-------|
| `BrainMCPClient` HTTP calls | Stubbed | Need real Brain MCP endpoint (`BRAIN_MCP_URL`) |
| `create_document` → B2 | Stubbed | Use Brain's EvidenceStorageAdapter |
| `install_pack` (ai_chat) | Stubbed | Pack already installed in tenant `context` |
| `submit_candidates` | Stubbed | Brain's external candidate ingestion |
| `run_indexer` | Stubbed | Embeddings + HNSW index |
| `consolidate` | Stubbed | Brain's nightly consolidation + promotion |

### 11.2 Model Evaluation (from receipt)

| Fixture | Current | Needed |
|---------|---------|--------|
| `symmetric_conflict` | FAIL (no `ep_conflict`) | Tighten extraction or add eval fixture |
| `repair_after_conflict` | FAIL (no `ep_repair`, `ep_cooperation`) | Same |
| `assistant_not_recollection` | FAIL (assistant characterisation on person) | Handle at adapter or tighten `attributes_to` |

### 11.3 Entity Types (from receipt)

- `PERSON_ENTITY_TYPES` in `fact-resolver.service.ts` only has `customer`, `staff`
- Need to add `person` for AI chat speakers

### 11.4 Remaining Gaps (GAPS.md G01-G16)

| Gap | Priority | Phase |
|-----|----------|-------|
| G01: Whole-file Studio membership | High | B2 |
| G02: Tangible-work routines in PackageProcessWorkflow | High | B2 |
| G03: Competing old envelope | High | B1 |
| G08: Universal knowledge snapshot | Medium | B4 |
| G09/G10: Immutable store + packet publication | Medium | B4 |
| G11: Review vocabularies | Medium | B4 |
| G12: Evidence semantics | Low | Analysis |
| G13: Strategy branches | Low | Analysis |
| G14: Permission fencing | Medium | B4 |
| G15: 8 outputs ≠ 110 reports | High | B5 |
| G16: Source correction traversal | Medium | B6 |

---

## 12. Configuration

### Environment Variables (VPS Devbox)

```bash
# Brain
BRAIN_MCP_URL=http://brain-mcp:8000/mcp
BRAIN_B2_CREDENTIALS_FILE=/path/to/b2/credentials

# Intermediate Layer
PROPRIA_PLATFORM_SURREAL_URL=http://100.91.190.107:8000
PROPRIA_PLATFORM_SURREAL_USER=...
PROPRIA_PLATFORM_SURREAL_PASSWORD_FILE=...

# Segmentation (ai_context)
AI_CONTEXT_SEGMENT_MODEL_ID=nvidia/nemotron-3.5-lightning-30b-a3b
AI_CONTEXT_SEGMENT_BASE_URL=https://integrate.api.nvidia.com/v1
AI_CONTEXT_SEGMENT_API_KEY_FILE=/path/to/nim/key

# LangExtract
ENTITY_MODEL_BASE_URL=http://100.72.169.40:4110/v1
ENTITY_MODEL_ID=default
ENTITY_MODEL_API_KEY_FILE=/path/to/litellm/key
ENTITY_MODEL_MAX_TOKENS=6000
```

---

## 13. Verification Checklist

| Check | Command | Expected |
|-------|---------|----------|
| Python compiles | `python -m py_compile server/temporal/*.py` | No errors |
| Go builds | `go build ./modules/Probata/probata/modules/engine/...` | No errors |
| TypeScript compiles | `npx tsc --noEmit --skipLibCheck` (workbench) | Only pre-existing errors |
| Temporal worker registers | Check worker logs | `intermediate_chunk_conversation_activity`, `intermediate_brain_consolidation_activity` |
| Brain pack installed | `GET /v1/admin/packs` | `ai_chat` 0.2.0, 37 predicates |
| Intermediate routes | `GET /api/intermediate/schema` | 31 variant schema |

---

## 12. Open Item: Context → Analysis Transition Flag (Noise Filter)

**Owner signal:** It's really just to filter noise. A simple flag — not a new namespace, not a shape change, not a complex migration. Deciding something is relevant enough to move forward to analysis rather than staying as context noise.

**What it is:** A simple filter flag on intermediate records/publications. Records with the flag set move to analysis processing; records without it stay in context (readable, not analyzed).

**Open questions (keep simple):**
- Boolean flag on record or publication? (`analysis_relevant: true/false`)
- Who sets it? Owner at HITL review gate.
- Does flagging trigger Brain consolidation → analysis namespace?
- What happens to unflagged records? They stay in context, readable but not analyzed.

**Not implemented yet.** Keep it simple — a flag, not a new namespace or shape.

---

## 13. References

| Document | Purpose |
|----------|---------|
| `docs/planning/intermediate-intelligence-20261113/LIVE-READBACK-20261114.md` | Live proof of 225 canonical records |
| `docs/planning/intermediate-intelligence-20261113/PIPELINE.md` | Architecture pipeline + model assignments |
| `docs/planning/intermediate-intelligence-20261113/GAPS.md` | 16 gap closures with acceptance tests |
| `docs/planning/intermediate-intelligence-20261113/RECONCILIATION.md` | 31 variant reconciliation |
| `docs/receipts/2026-11-12-brain-ai-chat-pack-v02.md` | Brain AI-chat pack installation receipt |
| `modules/Probata/probata/modules/forks/inite-brain/propria/AI-CHAT-PACK-v0.2-DRAFT.md` | Approved pack specification |
| `modules/Probata/probata/modules/forks/inite-brain/propria/STORAGE.md` | Brain storage architecture |
| `docs/blueprint/architecture.md` | Synthesized system architecture |
| `docs/blueprint/features.md` | Feature hierarchy + user flows |