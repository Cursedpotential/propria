### D-08 — Other stores

**Status: RESOLVED**

- PostgreSQL remains an upstream operational, registry, authorization, and formal-workflow source where currently established.
- Weaviate may serve migration/discovery support but must not contribute directly to analytical findings unless the required context has first entered SurrealDB.
- Neo4j may remain an upstream relationship source or parity benchmark but is not the graph queried by the custody-analysis agent.
- DuckDB may perform batch validation and staging but is nonauthoritative.
- CocoIndex may support existing intake indexing only where justified.
- No agent may silently move analysis to another store because a SurrealDB feature is inconvenient.

An older architecture used PostgreSQL as the system of record and Weaviate/Neo4j as rebuildable projections, while SurrealDB was deferred at that point; that history must not be mistaken for the newly approved SurrealDB-first analytical policy, but it remains relevant to migration inspection.[^1]

