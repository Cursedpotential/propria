# Retained stack and research

Application: existing desktop-oriented web/platform application with a persistent API and workers. No new infrastructure or desktop execution.

| Layer | Retained choice | Evidence in this run |
|---|---|---|
| Discovery catalog | Unity Catalog, external Delta `casevault.index.files` | Live HTTP 200; exact table ID/schema/location in `live-contracts.json`. No row-completeness claim. |
| Native/normalized/graph data | Existing SurrealDB stores and SurrealFS | Live SurrealDB 4.0.1 schema inspection and Studio document GETs. Embedded component tests use the repository's pinned 3.0.0b10 SDK/embedded package, not production 4.0.1. |
| Source and derived file payloads | Existing B2 placement | Current owner rules; retain original/current location and versions. Do not stage bytes on server disk. |
| Connector and retained SQL | Dedicated DuckDB ELT | Live `/health`: DuckDB 2.0.0; Messenger JSON/HTML, iMessage text and other retained templates present. Health is not execution proof. |
| Durable workflow | Existing Go/Temporal engine | Source `go.mod`: Go 1.26.6, Temporal Go SDK 1.48.0. Existing package/member workflows retained; versions are source pins, not a new upgrade recommendation. |
| Messaging parsers | Existing SBV/native and DuckDB templates | Route-table/source audit; SMS XML already routed, remaining formats explicitly mapped in README. |
| Extraction | Existing LangExtract and typed intermediate adapters; NER candidates where evaluated | Keep existing recipe/model evaluations. No chosen model winner, model installation or paid evaluation in this task. |
| Model gateway | Existing LiteLLM service | Owner rule and extractor configuration use server proxy/default route. |
| Journal | Existing PostgreSQL | Run/status/receipt journaling only. The old entity reader is a gap, not authorization for normalized data to stay in PG. |
| UI | Existing Workbench and embedded Studio | Use current document/candidate APIs and SSE; no new app or separate donor deployment. |

SurrealDB supports direct record links for ownership and graph relations when the relationship itself needs fields. Use links within the owning database and provenance-bearing assertion/annotation records for disputable relationships; cross-database references need application identities, not impossible native graph edges. [Official modeling guidance](https://surrealdb.com/docs/learn/data-models/graph/record-links-vs-graph-relations).

Temporal Activities can execute again after failure; publication needs stable idempotency keys and receiver-side duplicate checks. This supports the existing generation/receipt model, rather than promising exactly-once model calls. [Temporal retry guidance](https://docs.temporal.io/encyclopedia/retry-policies).

GoEmotions supplies a useful expressed-emotion taxonomy, including joy, rather than validating private mood or honesty detection on this corpus. Domain validation remains necessary. [Google research](https://research.google/blog/goemotions-a-dataset-for-fine-grained-emotion-classification/), [dataset documentation](https://github.com/google-research/google-research/tree/master/goemotions).

No current-library upgrade, licensing review or competing stack selection is needed for this bounded repair. Retain the owner's choices. SDK prerelease/native-engine differences and the SurrealDB 4 index syntax are concrete integration risks. [SurrealDB index documentation](https://surrealdb.com/docs/reference/query-language/statements/define/indexes).
