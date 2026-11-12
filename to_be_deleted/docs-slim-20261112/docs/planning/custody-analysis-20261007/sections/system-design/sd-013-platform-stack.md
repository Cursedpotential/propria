## Platform stack

| Component | Selected role | Required development | Explicit non-role |
|---|---|---|---|
| SurrealDB | Unified authoritative analytical store | Schema-full graph families, temporal history, snapshots, vector/text/geo verification, restricted writes | Original-file or formal evidence authority |
| PostgreSQL | Existing operational records, registries, outbox, authorization, formal receipts | Reliable event publication, source-version contracts, formal-workflow predicates | Competing analytical store |
| Temporal | Durable imports, retries, checkpoints, human waits, reprocessing, formal sequencing | Worker/poller verification, idempotent activities, reference-only histories | Analytical reasoning engine |
| LangGraph | Bounded analytical investigation state machine | Typed state, stopping rules, validation, contrary-context branches | General workflow durability or unbounded autonomy |
| LlamaIndex | Retrieval adapters, source navigation, optional independent extraction lane | Keep behind restricted Surreal retrieval tools | Canonical storage or unvalidated writer |
| n8n | Review inboxes, operator actions, notifications, approval presentation | Strong identity, authorization, and receipt handling | Evidence authority merely because a workflow node completed |
| Weaviate | Upstream discovery/vector source during migration | Corrections/deletes or controlled migration into SurrealDB | Agent-side fallback analytical store |
| Neo4j | Upstream relationship source or parity benchmark | Import and reconciliation adapter | Competing live context graph |
| DuckDB | Batch reconciliation, Parquet validation, staging | Nonpersistent validation jobs | Authoritative analysis database |
| CocoIndex | Existing indexing or narrowly justified incremental imports | Define exact scope and ownership | Mandatory runtime component |
| Object storage | Original-source retention | Stable locators, access policy, source-version resolution | Analytical graph |
| Family Court Toolkit | Domain vocabulary, drafting aids, legal research leads | Legal remediation, source currency, missing modules, neutral operational definitions | Unreviewed legal authority or diagnostic engine |

