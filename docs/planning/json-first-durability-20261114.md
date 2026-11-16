# JSON-First Durability Architecture

**Date:** 2026-11-14  
**Byline:** Codex · GPT-6 · 2026-11-14  
**Status:** Proposal by an agent, not an owner decision, and not implemented. It conflicts with the current store roles (`docs/OWNER-RULES.md`: actual and normalized data and vectors live in SurrealDB, originals in B2). Matt has not ruled on it. _Status corrected by Claude Code · Opus 5.5 · 2026-11-16 (review of uncommitted work)._

---

## Core Principle

**Every record gets a JSON document copy before/alongside database storage.** The JSON in B2 Case Vault is the canonical durable copy. SurrealDB is the query/index layer. SurrealFS is the file-access layer. Unity Catalog is the sync verification layer.

---

## Storage Flow

```
Extraction / Analysis Output
         │
         ▼
┌─────────────────────────────────────────────────────────────────┐
│ JSON Document (full payload + source spans + temporal refs +    │
│ provenance + captured input manifest)                           │
└──────────────────────────┬──────────────────────────────────────┘
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
    ┌─────────────────────┐    ┌─────────────────────┐
    │ B2 CASE VAULT       │    │ SURREALDB           │
    │ vault/propria-      │    │ propria_platform    │
    │ containers/<ctr_id>/│    │ (20 Context tables) │
    │   context-records/  │    │ analysis            │
    │   analysis-records/ │    │ (10 Analysis tables)│
    │   brain-documents/  │    │ HNSW vectors        │
    │   legal-records/    │    │ Temporal bindings   │
    └─────────────────────┘    └─────────────────────┘
              │                         │
              └────────────┬────────────┘
                           ▼
              ┌─────────────────────────┐
              │ UNITY CATALOG           │
              │ (casevault.index.files) │
              │ Delta Lake on B2        │
              │                         │
              │ Tracks:                 │
              │ - B2 object (SHA-256,   │
              │   size, version, path)  │
              │ - SurrealDB record ID   │
              │ - Content hash match    │
              │ - Last sync timestamp   │
              │ - Drift detection       │
              └─────────────────────────┘
                           │
                           ▼
              ┌─────────────────────────┐
              │ SURREALFS               │
              │ /surrealfs/propria_     │
              │   platform/context/     │
              │   platform/analysis/    │
              │   brain/<ctr_id>/       │
              └─────────────────────────┘
```

---

## JSON Document Schema (Per Record)

```json
{
  "record": {
    "type": "behavior_annotation",
    "item_id": "rec_abc123",
    "revision_id": "rev_001",
    "payload": { ... },
    "source_refs": [
      { "source": "turn_xyz", "locator": {"kind": "unicode_codepoint_range", "start": 100, "end": 250}, "exact_text": "..." }
    ],
    "temporal_bindings": {
      "statement_time": { "start": "...", "end": "...", "precision": "exact", "basis": "..." },
      "occurrence_time": { ... }
    },
    "provenance": {
      "extraction_recipe": "behavior_annotation_v1",
      "model": "nvidia/nemotron-3.5-vl",
      "prompt_ref": "prompt_behavior_annotation_v3",
      "example_refs": ["ex_001", "ex_002"],
      "eval_ref": "eval_behavior_annotation_20261114",
      "heldout_ref": "heldout_behavior_annotation_20261114",
      "extracted_at": "2026-11-14T...",
      "extracted_by": "analysis-tier3"
    },
    "captured_input": {
      "snapshot_ref": "snap_...",
      "generation_ref": "gen_...",
      "package_ref": "pkg_...",
      "container_ref": "ctr_..."
    }
  }
}
```

---

## B2 Vault Layout

```
vault/propria-containers/<ctr_id>/
├── .propria/
│   ├── container.yaml
│   ├── manifest.json
│   ├── inventory.parquet
│   └── verification.json
├── context-records/
│   ├── source_account/
│   │   └── <uuid>.json
│   ├── assertion/
│   │   └── <uuid>.json
│   ├── recollection/
│   │   └── <uuid>.json
│   ├── event_candidate/
│   │   └── <uuid>.json
│   ├── issue/
│   │   └── <uuid>.json
│   ├── interest/
│   │   └── <uuid>.json
│   ├── lead/
│   │   └── <uuid>.json
│   ├── question/
│   │   └── <uuid>.json
│   ├── interpretation/
│   │   └── <uuid>.json
│   ├── theory/
│   │   └── <uuid>.json
│   ├── condition/
│   │   └── <uuid>.json
│   ├── assessment/
│   │   └── <uuid>.json
│   ├── strategy/
│   │   └── <uuid>.json
│   ├── decision/
│   │   └── <uuid>.json
│   ├── task/
│   │   └── <uuid>.json
│   ├── draft_work/
│   │   └── <uuid>.json
│   ├── draft_revision/
│   │   └── <uuid>.json
│   ├── review/
│   │   └── <uuid>.json
│   ├── report/
│   │   └── <uuid>.json
│   └── correction/
│       └── <uuid>.json
├── analysis-records/
│   ├── behavior_annotation/
│   │   └── <uuid>.json
│   ├── association_candidate/
│   │   └── <uuid>.json
│   ├── evidence_relation/
│   │   └── <uuid>.json
│   ├── pattern_hypothesis/
│   │   └── <uuid>.json
│   ├── event_reconciliation/
│   │   └── <uuid>.json
│   ├── evidence_assessment/
│   │   └── <uuid>.json
│   ├── issue_analysis/
│   │   └── <uuid>.json
│   ├── investigation_gap/
│   │   └── <uuid>.json
│   └── change_impact/
│       └── <uuid>.json
├── brain-documents/
│   └── <doc_id>.json
├── brain-facts/
│   └── <uuid>.json
└── legal-records/
    └── <variant>/
        └── <uuid>.json
```

---

## Unity Catalog Sync Responsibilities

| Check | How |
|-------|-----|
| **B2 JSON exists** | Unity catalogs `vault/propria-containers/<ctr_id>/**/*.json` as Delta table |
| **SurrealDB record exists** | Catalog indexes SurrealDB record IDs + content hashes |
| **Content matches** | Compare B2 file SHA-256 ↔ SurrealDB record content hash |
| **No orphan records** | Every SurrealDB record has B2 JSON; every B2 JSON has SurrealDB record |
| **Version alignment** | B2 version ID ↔ SurrealDB revision_id |
| **Drift detection** | Scheduled catalog scan flags mismatches (missing, hash diff, version skew) |

---

## Implementation Points

1. **Every record write** → writes JSON to B2 first, then ingests to SurrealDB, then catalog registers both
2. **Catalog entry** = single row linking `b2_path`, `b2_sha256`, `surreal_record_id`, `surreal_content_hash`, `sync_status`, `last_verified`
3. **SurrealFS mount** exposes both namespaces as file trees for portable access
4. **Drift detection job** runs periodically, reports to owner, auto-repairs where possible (re-ingest from B2 JSON)

---

## Benefits

| Concern | Solution |
|---------|----------|
| DB blows up | JSON copies in B2 are source of truth |
| Portability | Copy B2 prefix → full case reconstruction |
| SurrealFS | File-like access for tools that can't speak SurrealQL |
| Audit | Exact JSON that produced each record |
| Replay | Re-ingest from JSON without re-running models |
| Sync verification | Unity Catalog ensures B2 ↔ SurrealDB consistency |

---

## Integration with Existing Pipeline

| Stage | Current | With JSON-First |
|-------|---------|-----------------|
| **Extraction** | `extraction.py` creates records → `store.py` publishes to SurrealDB | `extraction.py` creates records → write JSON to B2 → `store.py` publishes to SurrealDB → catalog registers both |
| **Brain** | `brain_adapter.py` → external candidates → Brain API | Same, but Brain also writes JSON to `brain-documents/` and `brain-facts/` |
| **Analysis** | Not built | Analysis recipes write JSON to `analysis-records/` → SurrealDB `analysis` namespace → catalog |
| **Legal** | Legal-desktop writes to its own DB | Legal-desktop writes JSON to `legal-records/` → SurrealDB → catalog |

---

## Open Decisions

1. **JSON format**: JSON Lines (one record per line) vs single JSON object per file — single object per file for readability
2. **Compression**: zstd for B2 storage? (Unity Catalog handles compressed Delta)
3. **Catalog sync frequency**: Real-time (on every write) vs scheduled (hourly) — real-time for critical records, scheduled for bulk
4. **Conflict resolution**: B2 JSON wins (source of truth) → re-ingest to SurrealDB
5. **SurrealFS mount path**: `/surrealfs/propria_platform/context/` vs `/surrealfs/propria_platform/analysis/` — separate mounts per namespace

---

## Next Steps

1. Add JSON write to `store.py` publication path
2. Add catalog registration to publication path
3. Implement drift detection job
4. Verify SurrealFS mount serves both namespaces
5. Test disaster recovery: delete SurrealDB → re-ingest from B2 JSON