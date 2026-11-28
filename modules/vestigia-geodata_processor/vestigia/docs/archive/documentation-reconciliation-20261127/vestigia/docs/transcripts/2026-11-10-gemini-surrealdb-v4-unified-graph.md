---
title: "Gemini: SurrealDB v4 Operational Guide: Unified Vector & Relational Graph Architecture"
source_service: Gemini (Google)
shared_by: owner (Matt Salem), pasted into Claude Code 2026-11-10 18:36 EST
owner_note: "from gemnini --- grain of salt, verify before using"
status: unverified external model output; reference only, not a decision
tags: [vestigia, geo, surrealdb, graph, vectors, transcript, gemini]
saved_by: Claude Code · Fable 5.2 · 2026-11-10
verbatim: true (the paste ends mid-diagram; nothing was added or removed below the line)
---

> _Byline: Claude Code · Fable 5.2 · 2026-11-10. Saved verbatim under the owner's save-external-transcripts rule.
> What was checked against SurrealDB 4.0.1 is recorded in the session reply of the same date, not here._

---

SurrealDB v4 Operational Guide: Unified Vector & Relational Graph Architecture
To ensure your spatiotemporal multi-agent pipeline is entirely consolidated within SurrealDB v4, all relational travel edges, high-dimensional vector embeddings, and geospatial node metadata are managed natively within SurrealDB without external polyglot storage dependencies.
1. Consolidated SurrealDB v4 Schema Definition
This single schema declaration establishes your identity tables, spatiotemporal activity nodes, directed edge relations (`traveled_to`), high-dimensional vector fields for neighborhood embeddings, and MTREE geospatial indexing.
Code snippet

```
-- Define base individual table
DEFINE TABLE individual SCHEMAFULL
    PERMISSIONS FOR select, update WHERE id = $auth.id OR $auth.role = 'admin';

DEFINE FIELD name ON TABLE individual TYPE string;
DEFINE FIELD created_at ON TABLE individual TYPE datetime DEFAULT time::now();

-- Define activity zones (Nodes representing clustered stay points)
DEFINE TABLE activity_zone SCHEMAFULL;
DEFINE FIELD individual ON TABLE activity_zone TYPE record<individual>;
DEFINE FIELD zone_centroid ON TABLE activity_zone TYPE geometry<point>;
DEFINE FIELD convex_hull ON TABLE activity_zone TYPE geometry<polygon>;
DEFINE FIELD visit_count ON TABLE activity_zone TYPE int DEFAULT 0;
DEFINE FIELD duration_profile ON TABLE activity_zone TYPE array<float>;
DEFINE FIELD poi_histogram ON TABLE activity_zone TYPE object;
DEFINE FIELD inferred_activity ON TABLE activity_zone TYPE string;
DEFINE FIELD audit_vector ON TABLE activity_zone TYPE array<float>;
DEFINE FIELD multihop_fused_embedding ON TABLE activity_zone TYPE array<float>;

-- Define native directed relation table (Edges representing trips between zones)
DEFINE TABLE traveled_to SCHEMAFULL TYPE RELATION FROM activity_zone TO activity_zone;
DEFINE FIELD trip_frequency ON TABLE traveled_to TYPE int DEFAULT 1;
DEFINE FIELD avg_duration_sec ON TABLE traveled_to TYPE float;
DEFINE FIELD avg_distance_meters ON TABLE traveled_to TYPE float;
DEFINE FIELD updated_at ON TABLE traveled_to TYPE datetime DEFAULT time::now();

-- Geospatial & Vector Indexing for SurrealDB v4
DEFINE INDEX idx_zone_centroid ON TABLE activity_zone FIELDS zone_centroid MTREE;
DEFINE INDEX idx_audit_vector ON TABLE activity_zone FIELDS audit_vector 
    HNSW DIMENSION 256 DIST COSINE TYPE F32;
DEFINE INDEX idx_multihop_embedding ON TABLE activity_zone FIELDS multihop_fused_embedding 
    HNSW DIMENSION 256 DIST COSINE TYPE F32;

```

2. Unified Upsert & Graph Traversal Workflows
A. Atomic Node and Directed Edge Upsert
This transaction creates or updates activity zones and links them via native directed relation edges with trip metadata.
Code snippet

```
-- 1. Upsert Origin and Destination Activity Zones
LET $zoneA = (UPSERT activity_zone:zone_48509 SET 
    individual = individual:matthew_salem,
    zone_centroid = (-83.6874, 43.0125),
    visit_count += 1,
    inferred_activity = 'Dwelling',
    multihop_fused_embedding = [0.12, 0.45, -0.22, 0.88], -- 256-dim vector snippet
    updated_at = time::now()
);

LET $zoneB = (UPSERT activity_zone:zone_48502 SET 
    individual = individual:matthew_salem,
    zone_centroid = (-83.6890, 43.0180),
    visit_count += 1,
    inferred_activity = 'Work',
    multihop_fused_embedding = [0.15, 0.41, -0.19, 0.82],
    updated_at = time::now()
);

-- 2. Relate Zones with Directed Traversal Edge
RELATE $zoneA->traveled_to->$zoneB CONTENT {
    trip_frequency: 5,
    avg_duration_sec: 720.0,
    avg_distance_meters: 1540.2,
    updated_at: time::now()
};

```

B. Multihop Neighborhood Traversal Query ($K=2$ Neighborhoods)
Retrieves ego node characteristics alongside 1-hop and 2-hop connected graph neighbors in a single query execution.
Code snippet

```
SELECT 
    id AS root_zone,
    inferred_activity,
    multihop_fused_embedding,
    ->traveled_to->activity_zone.id AS hop1_neighbors,
    ->traveled_to->activity_zone.inferred_activity AS hop1_labels,
    ->traveled_to->activity_zone->traveled_to->activity_zone.id AS hop2_neighbors
FROM activity_zone:zone_48509;

```

C. Hybrid Vector Similarity & Spatial Filtering Query
Combines HNSW vector search across multihop embeddings with MTREE geospatial boundary filters.
Code snippet

```
SELECT 
    id, 
    inferred_activity, 
    vector::similarity::cosine(multihop_fused_embedding, [0.12, 0.45, -0.22, 0.88]) AS similarity_score
FROM activity_zone
WHERE geo::distance(zone_centroid, (-83.687, 43.012)) < 5000
ORDER BY similarity_score DESC
LIMIT 5;

```

3. Updated Mermaid.js Infrastructure Architecture Map (SurrealDB Unified Core)
Code snippet

```
graph TB
    subgraph NODE_1["Compute Node 1: Ingestion & Spatial Preprocessing"]
        A1[GPS Trajectories / Mobile Stream] --> A2[PostgreSQL / PostGIS / TimescaleDB]
        A2 -->|Logical WAL Log| A3[Debezium CDC Service]
        A3 -->|Publish Events| A4[Apache Kafka Bus]
        A4 -->|Spatial Points Stream| A5[DBSCAN Clustering Engine]
        A5 -->|Convex Hull Extraction| A6[Stay-Point / Activity Zone Builder]
    end

    subgraph ORCHESTRATION["Orchestration Layer: n8n Workflow Bus"]
        B1[n8n Master Controller]
        B2[Ingest Pipeline Workflow]
        B3[Embeddings Dispatcher]
        B4[Dead-Letter Queue Worker]
        B1 --> B2
        B1 --> B3
        B1 --> B4
    end

    subgraph MCP_GATEWAY["MCP Context & Tool Gateway"]
        M1[Model Context Protocol Runtime]
        M2[Spatial Query Tool Endpoint]
        M3[Audit Log & Graph State Interceptor]
        M1 --- M2
        M1 --- M3
    end

    subgraph NODE_2["Compute Node 2: Consolidated Unified Engine & Agent Core"]
        direction TB
        subgraph SURREAL_STORAGE["SurrealDB v4 Unified Engine"]
            S1[(Schema-Enforced Document Tables)]
            S2[(Native Directed Graph Edges: ->traveled_to->)]
            S3[(MTREE Geospatial Indexing)]
            S4[(HNSW Vector Similarity Index: F32 Cosine)]
        end
        subgraph AGENT_TIER["Agno / Semantica Framework"]
            C1[Feature Aggregator Agent]
            C2[Neighborhood Pooling Agent]
            C3[Auditable Decision Classifier]
        end
        C1 --> S4
        C2 --> S2
        C3 --> S1
        C3 --> S3
    end

    %% Inter-Cluster Network Connections
    A4 -.->|Event Subscription| B1
    A6 ==>|Sync Staged Nodes| B2
    B3 ==>|Invoke Over Spec| M1
    M1 ==>|Execute Contextual Task| AGENT_TIER
    AGENT_TIER ==>|Atomic Mutate State, Vectors & Edges| SURREAL_STORAGE
    B4 -.->|Recovery Fallback|
```
