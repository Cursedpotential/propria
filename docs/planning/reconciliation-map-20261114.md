# Full Reconciliation Map: Need → Have → Deliverables

**Date:** 2026-11-14  
**Scope:** Intermediate intelligence extraction layer integration  
**Source:** `docs/planning/intermediate-intelligence-20261113/` (supplied ZIP) vs. existing monorepo

---

## 1. NEED — What the ZIP/Handoff Requires

### 1.1 31 Record Variants (from RECONCILIATION.md)

| Variant | Type | Phase | Reuse/Extend/Adapt/New | Source Location |
|---------|------|-------|------------------------|-----------------|
| `source_account` | Context | Context | Adapt | `server/work_product/atoms.py:35` SourceSpan, MentionAtom |
| `assertion` | Context | Context | Extend | MentionAtom/ctx_statement |
| `recollection` | Context | Context | Extend | Attributed statement |
| `event_candidate` | Context | Context | Adapt | ctx_event_account |
| `issue` | Context | Context | Adapt | Existing issue refs |
| `interest` | Context | Context | New | Source-bound candidate |
| `lead` | Context | Context | Adapt | Open-item/task refs |
| `question` | Context | Context | New | Typed open-item |
| `interpretation` | Context | Context | New | Attributed payload |
| `theory` | Context/Analysis | Context | Extend | Strategy-note semantics |
| `condition` | Context/Analysis | Context | New | Versioned condition |
| `assessment` | Context/Analysis | Context | Extend | Review/strategy-note |
| `strategy` | Context/Analysis | Context | Extend | Strategy-note semantics |
| `decision` | Context/Analysis | Context | Adapt | Actor-bound decision |
| `task` | Context/Analysis | Context | Reference | Task/todo identity |
| `draft_work` | Context | Context | Adapt | Created-work identity |
| `draft_revision` | Context | Context | Extend | ELT work extraction |
| `review` | Context/Analysis | Context | Adapt | Append-only revision-pinned |
| `report` | Context/Analysis | Context | Adapt | Analysis/work artifact |
| `correction` | Any | Context | Adapt | Immutable overlay |
| `behavior_observation` | Context | Context | Extend | Source-grounded observation |
| `behavior_annotation` | Context/Analysis | Context | New | Version-pinned classification |
| `association_candidate` | Analysis | Analysis | New | Typed semantic link |
| `evidence_relation` | Analysis | Analysis | New | Reified relationship |
| `pattern_hypothesis` | Analysis | Analysis | Extend | Hypothesis/strategy |
| `conversation_analysis_packet` | Context | Context | New | Extraction manifest |
| `event_reconciliation` | Analysis | Analysis | New | Proposal/decision linkage |
| `evidence_assessment` | Analysis | Analysis | New | Aggregated relationships |
| `issue_analysis` | Analysis | Analysis | New | Issue/assessment/gap |
| `investigation_gap` | Context/Analysis | Context | Extend | Task/open-item |
| `change_impact` | Context/Analysis | Context | New | Revision dependency traversal |

### 1.2 110 Capabilities (from CAPABILITY-MAP.md) — 8 Living Homes

| Home ID | Home Name | Capabilities | Phase |
|---------|-----------|--------------|-------|
| 01 | Evidence and Assertion Ledger | 001-020, 049 | Context/Analysis |
| 02 | Master Chronology and Event Dossiers | 021-030, 041-042 | Context/Analysis |
| 03 | People Witness and Knowledge Map | 031-039, 038 | Analysis |
| 04 | Parenting Time and Court Order Ledger | 043, 047-059 | Analysis |
| 05 | Issue Allegation and Proof Matrix | 044-046, 050, 061-064, 081-082, 086 | Analysis |
| 06 | Investigation and Discovery Plan | 038, 069-080, 090, 100 | Analysis |
| 07 | Case Strategy and Adversarial Assessment | 060, 065-068, 070, 083-089 | Analysis |
| 08 | Litigation and Hearing Package | 087, 091-099 | Analysis prep → Evidence/Legal |

### 1.3 16+4 Gaps (from GAPS.md)

| Gap | Description | Closure Required |
|-----|-------------|------------------|
| G01 | Whole-file Studio membership vs conversation-pointer | Add whole-package enumeration |
| G02 | PackageProcessWorkflow → tangible-work routines | Adapt atomic work stage |
| G03 | Intermediate contracts vs foundation envelope | Import/adapt under temporal-binding envelope |
| G04 | LangExtract only entity/event pages | Typed adapter + recipes |
| G05 | Router evaluations separate scripts | Reuse versioned recipes in runtime |
| G06 | Brain pack descriptions → typed persistence | Map vocab to native candidates |
| G07 | Brain grounding not exact-offset | Preserve exact SourceSpan |
| G08 | No universal knowledge snapshot | Captured input-set manifest |
| G09 | No immutable store for variants | Add bounded native records |
| G10 | Packet publication references failed objects | Transaction/recoverable publication |
| G11 | Review vocabularies narrow | Append-only actor-derived review |
| G12 | Evidence links need semantics | Typed reified relations |
| G13 | Strategy notes don't preserve branches | Immutable theory/condition/assessment |
| G14 | Permission labels don't fence reads | Authenticated caller + membership |
| G15 | 8 outputs ≠ 110 reports | Typed bounded living-view projections |
| G16 | Source corrections no dependency traversal | Version-pinned dependency index |
| G17 | Go → LangGraph Activity | Live: 4 plans, 0 model calls |
| G18 | Chonkie chunk/source-coordinate bridge | **OPEN** — neural chunking task-specific |
| G19 | Canonical namespace/credential binding | Live for 225 canonical, 279 typed records |
| G20 | Human messaging formats → SBV fork | Owner carrying full native contracts |

### 1.4 6 Remaining Integrations (from IMPLEMENTATION.md)

1. **Go call site** — complete main rollout, new-run/readback checks
2. **Preprocessing coordinates** — bind Chonkie chunk/source-coordinate maps
3. **Runtime recipes** — bind decision-model/NER/LangExtract to resolved recipes
4. **Canonical publication** — bind `propria.platform` credentials, reopen through API + SurrealFS/Unity
5. **Brain native handoff** — install external pack, bind document/indexer runs, submit candidates
6. **Existing consumers** — connect Workbench cards, chronology, claim/strategy views

### 1.5 Phases (from PHASES.backend.md / PHASES.frontend.md)

| Phase | Backend | Frontend |
|-------|---------|----------|
| B0/F0 | Environment baseline, supplied checks | Read Workbench design, inspect consumers |
| B1 | Shared contracts, generated schema, temporal bindings | — |
| B2 | ELT tangible-work, prepared conversation adapters | — |
| B3 | Task recipes, LangExtract adapter, Brain boundary | Generated typed API consumer |
| B4 | Immutable records, snapshot/publication/retry, review | Context previews + living views |
| B5 | Eight living-view projections | — |
| B6 | Adopted-package integration, live receipt | Live source/view acceptance |
| F1 | — | Generated typed API consumer |
| F2 | — | Context previews + living views |
| F3 | — | Live source/view acceptance |

---

## 2. HAVE — Existing Infrastructure (Verified from Codebase)

### 2.1 Core Platform Services (Running on VPS)

| Service | Location | Status | Notes |
|---------|----------|--------|-------|
| **Platform API** | `modules/Probata/probata/server/` | ✅ Live (Coolify `rz41wqhpjfh1rj796ixvjhfs`) | FastAPI, `/api/intermediate/*` routes registered |
| **Workbench Web** | `modules/Probata/probata/modules/workbench/web/` | ✅ Live | React 19 + Vite + TanStack |
| **Workbench API** | `modules/Probata/probata/modules/workbench/api/` | ✅ Live | FastAPI |
| **Brain API** | `modules/Probata/probata/modules/forks/inite-brain/` | ✅ Live (Coolify `gqvp41flx6eri9ltcvdbu32o`) | NestJS, tenant `context`, NOT deployed by this lane |
| **Container Studio** | `modules/Consignatio/ContainerStudio/` | ✅ Embedded library | Python, Tauri/React UI, detection/manifest only |
| **Intake** | `modules/Consignatio/Intake/` | ✅ Live | CocoIndex + Tauri/React |
| **Legal Desktop** | `modules/Legal-desktop/` | ✅ Live | Next.js 16 |
| **Family Court** | `modules/family-court/workbench/` | ✅ Live | Tauri desktop |

### 2.2 Data Stores

| Store | Purpose | Status |
|-------|---------|--------|
| **SurrealDB 4.0.1** | Namespaces: `intake`, `analysis`, `brain`, `propria_platform` | ✅ Live on ovh-files |
| **PostgreSQL 18** | Process journaling only | ✅ Live |
| **DuckDB 2.0** | ELT / B2 connector / text extraction | ✅ Live |
| **B2 / salem-data** | Object storage (vault, archive, system) | ✅ Live |
| **Unity Catalog** | Delta Lake catalog/index layer | ✅ Live (external) |
| **Temporal** | Durable orchestration | ✅ Live |

### 2.3 Go Engine (modules/Probata/probata/modules/engine/)

| Component | Purpose | Key Files |
|-----------|---------|-----------|
| **PackageProcessWorkflow** | Member Extract → SBV → DuckDB | `proffer/workflow.go` |
| **EntityExtractionActivities** | Rules → Model → Reconcile → Commit | `activities/entity_extraction.go` |
| **ConversationActivities** | Resolve → External → Surreal Send | `activities/conversation_extraction.go` |
| **AI Context Activities** | Decode → Tangible Works → Chunk → Embed | `proffer/context_atomic_ai.go` |
| **SBV Parser** | SMS backup streaming + H1/H2/H3 hashing | `modules/forks/sbv/` |
| **Chonkie Chunker** | Neural chunking with source coordinates | `chunk/` |

### 2.4 Python Server (modules/Probata/probata/server/)

| Component | Purpose | Key Files |
|-----------|---------|-----------|
| **Intermediate Contracts** | 31 variants, temporal-binding envelope | `contracts/intermediate*.py` |
| **Extraction Layer** | Source accounts, draft works, source spans | `analysis/intermediate/extraction.py` |
| **Loaded Context** | Reads verified retained generations | `analysis/intermediate/loaded.py` |
| **Brain Adapter** | External candidate DTOs, pack manifest | `analysis/intermediate/brain_adapter.py` |
| **LangGraph Planner** | `plan_context()` — bounded selection | `analysis/intermediate/agent.py` |
| **Store** | Immutable revisions, publications, reviews | `analysis/intermediate/store.py` |
| **Views** | 8 bounded living views | `analysis/intermediate/views.py` |
| **Validation** | Bundle validation, schema | `analysis/intermediate/validation.py` |
| **Temporal Activities** | `plan_intermediate_context_activity` | `temporal/intermediate_activities.py` |
| **API Routes** | `/api/intermediate/containers/{id}/publications/{id}/views` | `api/intermediate_routes.py` |

### 2.5 Brain Fork (modules/Probata/probata/modules/forks/inite-brain/)

| Component | Purpose | Key Files |
|-----------|---------|-----------|
| **ExtractorService** | LLM + Local NER + Harvest | `src/ai/extractor-service.ts` |
| **CandidateMerge** | Alias DSU + Supersedes + MAX Conf | `src/documents/candidate-merge.ts` |
| **FactResolver** | COMPETING / supersede / retract | `src/ingest/fact-resolver.service.ts` |
| **ConflictResolver** | Bitemporal resolution | `src/ingest/conflict-resolver.ts` |
| **External Candidates** | POST `/v1/documents/:id/candidates` | `src/documents/external-candidates.controller.ts` |
| **AI-Chat Pack** | v0.2.0 installed (37 predicates) | `packs/ai-chat.pack.json` |
| **Custom Pack Location** | `modules/Probata/probata/modules/forks/inite-brain/propria/` | |

### 2.6 Container Studio (modules/Consignatio/ContainerStudio/)

| Component | Purpose | Key Files |
|-----------|---------|-----------|
| **MembershipStore** | Only writer of container/package tables | `src/propria_containerkit/membership.py` |
| **Home Writer** | `.propria/` under `vault/propria-containers/<ctr_id>/` | `src/propria_containerkit/home.py` |
| **Placement** | B2 manifest, Unity registration | `src/propria_containerkit/placement.py` |
| **Detectors** | Suggest candidates, Matt selects | `src/propria_containerkit/detectors/` |
| **Vault Copy** | `promote-local` — explicit byte-verified COPY | `src/propria_containerkit/vault.py` |

---

## 3. DELIVERABLES — Expected Outputs

### 3.1 From PHASES.backend.md (B0-B6)

| Phase | Hard Exit Criterion | Deliverable |
|-------|---------------------|-------------|
| B0 | Supplied 19 checks pass; owners/paths/dependencies verified | Verified baseline |
| B1 | All 31 variants validate; legacy envelope not second authority | Generated JSON Schema, contracts deployed |
| B2 | Decoder/work extractor produces exact work revisions + source anchors | Two alternatives + uncertain times survive |
| B3 | Same validated record shape from ELT/LangExtract/Brain; misses recorded | Runtime recipes installed, no duplicate extraction |
| B4 | Transaction/readback proves idempotency/conflict/no dangling | Immutable records, captured inputs, review history |
| B5 | Scoped views return appropriate stored material, exact refs | 8 bounded living views via API |
| B6 | Actual adopted package reaches source/work/chunk/record readbacks | End-to-end live receipt |

### 3.2 From PHASES.frontend.md (F0-F3)

| Phase | Hard Exit Criterion | Deliverable |
|-------|---------------------|-------------|
| F0 | Actual Context/Knowledge/document/timeline ownership recorded | Baseline build recorded |
| F1 | Typecheck/build pass against generated contract | Typed API consumer |
| F2 | Recovered docs, chronology, claims, strategy open with exact refs | Context previews + living views |
| F3 | Existing app reads real authorized package, opens exact originals | Live source/view acceptance |

### 3.3 From GAPS.md — Gap Closure Acceptance Tests

| Gap | Acceptance Test |
|-----|-----------------|
| G01 | One adopted ZIP = one package; all conversations retain native pointers |
| G02 | Two full draft alternatives reopen byte-identically with exact spans |
| G03 | All 31 variants validate; legacy envelope not installed |
| G04 | Claims, uncertainty, recollections preserve attribution; alignment errors recorded |
| G05 | Runtime extraction names exact recipe/model/prompt/example refs |
| G06 | Compatible batch reaches candidate boundary without extraction call |
| G07 | Repeated text/emojis never bind to wrong occurrence |
| G08 | Earlier snapshot excludes later inputs; no latest-content fallback |
| G09 | Same revision/different content conflicts; exact retry yields same objects |
| G10 | Forced missing dependency prevents publication; retry resolves |
| G11 | Re-extraction preserves human review and rejected candidates |
| G12 | Statement-made support ≠ event proof; overlap ≠ motive |
| G13 | Dormant/conditional/deferred/unauthorized coexist; both branches reopen |
| G14 | Cross-container/restricted dependencies fail consistently |
| G15 | All 8 homes appear; source records reused; coverage explicit |
| G16 | Correction identifies dependent assessment without rewriting issued reports |
| G18 | **Chunk receipt with exact source coordinates** (NEURAL CHUNKING TASK-SPECIFIC) |

### 3.4 From SPLIT-EXTRACTION-DESIGN.md (Owner's Split System)

| Tier | Deliverable |
|------|-------------|
| Tier 0 | Parse/normalize/dedupe with existing decoders; dates, phones, emails, URLs, code detection, message metrics |
| Tier 1 | Topic router (personal/legal/events/technical); people/places/orgs/dates; created-work detector; sentiment |
| Tier 2 | Source-grounded extraction (events, claims, recollections, relationships); created-work details; legal-strategy tagging |
| Tier 3 | Behaviour-label hypotheses; recollections checked against messages; episode summaries |
| Views | Timelines, graphs, sentiment — SurrealDB queries only |
| Brain | Pre-structured input + our extractions as candidates + our vocabulary as packs |

---

## 4. HOW THEY CONNECT — Need → Have → Deliverable Mapping

### 4.1 Variant → Existing Code → Phase Deliverable

| Variant | Existing Code Owner | Phase | Deliverable |
|---------|---------------------|-------|-------------|
| `source_account` | `server/work_product/atoms.py:35` SourceSpan | B2 | Exact work revisions + source anchors |
| `assertion` | MentionAtom/ctx_statement | B2/B3 | Typed extraction with attribution |
| `recollection` | Attributed statement | B3 | Preserve hedge, knowledge basis, statement time |
| `event_candidate` | ctx_event_account | B2/B3 | Stated event account + temporal refs |
| `draft_work` | `server/analysis/ai_content.py:1058` full_work_product_spans | B2 | Two alternatives byte-identical with exact spans |
| `draft_revision` | ELT work extraction | B2/B4 | Immutable exact text, source spans, parents/branch |
| `conversation_analysis_packet` | NEW | B1/B4 | Bounded source scope, output refs, errors, coverage |
| `behavior_observation` | Source-grounded observation | B3 | Descriptive conduct, attributed |
| `behavior_annotation` | NEW | B3 | Version-pinned classification |
| `pattern_hypothesis` | Strategy semantics | B5/B6 | Episode set, comparison, falsification |

### 4.2 Gap → Existing Code → Phase → Deliverable

| Gap | Existing Code | Phase | Deliverable |
|-----|---------------|-------|-------------|
| G01 | `src/propria_containerkit/membership.py` | B2 | Whole-package enumeration |
| G02 | `server/analysis/ai_content.py`, `ai_context.py` | B2 | Atomic work stage adapted |
| G03 | `contracts/intermediate*.py` | B1 | Temporal-binding envelope |
| G04 | `tools/extractors/entity_events/langextract_extractor.py` | B3 | Typed LangExtract adapter |
| G05 | `docs/receipts/jev-eval/` | B3 | Versioned recipes in runtime |
| G06 | `forks/inite-brain/src/documents/candidate-merge.ts` | B3 | Brain vocab → native candidates |
| G07 | `candidate-grounding.ts` | B3 | Exact SourceSpan preserved |
| G18 | `chunk/` (Chonkie) | **B3** | **Chunk receipt with source coordinates** |
| G19 | `connection.py` PlatformWorkspace | B4 | Canonical namespace binding |
| G20 | `modules/forks/sbv/` | Owner | SBV fork owns messaging |

### 4.3 Integration → Existing Service → Phase → Deliverable

| Integration (IMPLEMENTATION.md) | Existing Service | Phase | Deliverable |
|----------------------------------|------------------|-------|-------------|
| 1. Go call site | `proffer/workflow.go` | B6 | Main rollout + readback |
| 2. Preprocessing coordinates | `chunk/` Chonkie | B3 | **Chunk receipt** |
| 3. Runtime recipes | `jev-eval` devbox | B3 | Resolved recipes |
| 4. Canonical publication | `propria.platform` SurrealDB | B4/B6 | API + SurrealFS/Unity readback |
| 5. Brain native handoff | INITE Brain fork | B3/B6 | Install pack, submit candidates, readback |
| 6. Existing consumers | Workbench cards | F2/F3 | Live source/view acceptance |

### 4.4 Capability → Living Home → Phase → Component

| Capability Range | Living Home | Phase | Component |
|------------------|-------------|-------|-----------|
| 001-020, 049 | 01 Evidence/Assertion Ledger | B2/B5 | Context cards, source accounts, draft revisions |
| 021-030, 041-042 | 02 Master Chronology | B3/B5 | Event candidates, temporal refs, source spans |
| 031-039 | 03 People/Witness Map | B3/B5 | Source accounts, assertions, recollections |
| 043, 047-059 | 04 Parenting/Court Orders | Analysis | Order/source records + analysis |
| 044-046, 050, 061-064, 081-082, 086 | 05 Issue/Proof Matrix | Analysis | Typed assessment records |
| 038, 069-080, 090, 100 | 06 Investigation/Discovery | Analysis | Legal-desktop consumers |
| 060, 065-068, 070, 083-089 | 07 Case Strategy | Analysis | Strategy consumers |
| 087, 091-099 | 08 Litigation/Hearing | Analysis prep | Legal-desktop work products |

---

## 5. CRITICAL PATH — What Must Happen in Order

### 5.1 Dependency Chain (from PHASES.backend.md + IMPLEMENTATION.md)

```
B0 (Baseline) 
    → B1 (Contracts/Schema) 
        → B2 (ELT/Tangible Work + G01/G02/G07) 
            → B3 (Recipes/LangExtract/Brain + G04/G05/G06/G07/G18) 
                → B4 (Immutable Records + G08-G14/G16) 
                    → B5 (8 Living Views + G15) 
                        → B6 (Adopted Package End-to-End)
                            → F1-F3 (Frontend Consumer)
```

### 5.2 Blockers (Current State)

| Blocker | Location | Required For |
|---------|----------|--------------|
| **G18: Chonkie chunk/source-coordinate bridge OPEN** | `chunk/` | B3, B6, F2 |
| **Runtime recipes unresolved** | `jev-eval` devbox | B3 |
| **Brain native handoff not done** | INITE Brain fork | B3, B6 |
| **Canonical publication credentials not bound** | `propria.platform` SurrealDB | B4, B6 |
| **Go call site incomplete** | `proffer/workflow.go` | B6 |

### 5.3 What's Already Done (LIVE-READBACK-20261114.md)

| Done | Evidence |
|------|----------|
| 225 canonical records in `propria.platform` | 4 conversations, 217 messages, 8 structural |
| 4 publications | 61 exact work revisions, 153 source accounts |
| LangGraph planner registered | `plan_intermediate_context_activity` — 4 plans, 0 model calls |
| Platform API routes live | `/api/intermediate/containers/{id}/publications/{id}/views` |
| Brain compatibility adapter | `brain_adapter.py` → generates `intermediate-context.pack.json` |
| Container `ctr_b13dad...` with 1 adopted package | Revision 5, `brain_processed_at` = null |

---

## 6. RECONCILIATION SUMMARY

### What the ZIP Requires (NEED)
- 31 typed record variants with temporal-binding envelope
- 110 capabilities mapped to 8 living homes across Context → Analysis phases
- 16+4 gaps with concrete acceptance tests
- 6 remaining integrations to close
- Split extraction system: Tier 0-3 + Views + Brain integration

### What Exists (HAVE)
- **Go/Temporal engine** with PackageProcessWorkflow, EntityExtraction, ConversationActivities
- **Python Platform API** with intermediate contracts, extraction layer, brain_adapter, LangGraph planner
- **SurrealDB** `propria.platform` namespace (3 tables: publication, review, revision)
- **Brain fork** with ai-chat pack v0.2.0 installed, candidate merge/fact resolver/conflict resolver
- **Container Studio** embedded library for detection/manifest/membership
- **Workbench** consuming Platform API with Context/Knowledge/Timeline cards
- **B2 storage** with vault/propria-containers/<ctr_id>/ structure

### What Must Be Delivered (DELIVERABLES)
1. **B1:** All 31 variants validate, generated JSON Schema, temporal-binding envelope replaces foundation
2. **B2:** Whole-package enumeration, tangible work extraction with exact source anchors
3. **B3:** **Chunk receipt (G18)**, resolved runtime recipes, LangExtract typed adapter, Brain vocab → native candidates
4. **B4:** Immutable publications with captured inputs, retry, review, dependency traversal
5. **B5:** 8 bounded living views via API (Metadata, Provenance, Claims, Timeline, Activity, Context, etc.)
6. **B6:** One adopted package end-to-end through existing services with readback
7. **F1-F3:** Workbench consumes typed API, shows recovered docs/chronology/claims/strategy with exact source refs

### The Connection Logic

```
ZIP Contracts (31 variants) 
    → Mapped to existing code ownership (RECONCILIATION.md table)
    → Implemented in server/contracts/intermediate*.py + server/analysis/intermediate/
    → Exposed via server/api/intermediate_routes.py
    → Consumed by Workbench (existing cards) via typed API consumer (F1)
    → Brain receives external candidates via brain_adapter.py (G06/G07)
    → Chonkie provides chunk/source-coordinate bridge (G18) before Brain
    → All persists to propria.platform SurrealDB with immutable revisions
    → 8 living views rendered from stored records (no model needed)
    → Workbench shows exact source navigation, honest phase/coverage
```

---

## 7. NEXT ACTION REQUIRED

**Per the handoff:** The reconciliation was supposed to trace every supplied contract/gap/capability to actual code ownership — **not create a new blueprint.**

The blueprints I created (`docs/blueprint/`) are **my synthesis**, not the required reconciliation.

**What needs to happen:**
1. **Verify** the mapping in Section 4 against actual file ownership
2. **Confirm** G18 (Chonkie chunk bridge) is the critical path blocker
3. **Decide** whether to proceed with B3 implementation (chunk coordinates + runtime recipes + Brain handoff)
4. **Coordinate** with Container Studio membership/placement for B2 whole-package enumeration

**No code changes until this mapping is verified and next step agreed.**