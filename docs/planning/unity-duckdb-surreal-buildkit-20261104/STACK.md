# Stack and integration choices

Application type: an extension to the existing desktop/browser Workbench and persistent server-side intake pipeline. This is an existing-system integration, not a greenfield app.

| Layer | Selected choice | Evidence and implementation consequence |
|---|---|---|
| Source catalog | Unity Catalog OSS | Owner-selected replacement for si source catalog authority; cutover remains future work. |
| Original storage | Existing B2 objects exposed through external volumes | Preserve versions and exact locators; use separate non-overlapping table storage. |
| Query/transform | DuckDB 2.0 candidate, on the existing server path | Root instructions specify 2.0, but ContainerStudio analytics dependencies still specify duckdb>=1.2,<2. Resolve this conflict in Phase 0. |
| Durable normalized data | Versioned Delta tables registered in Unity | Prefer catalog-managed tables after real provider verification; externally registered Delta with a compatible scoped writer is the fallback, not an untested claim. |
| Detection | Existing propria_containerkit | Source version 0.3.2a1; reuse detectors, models, grouping, and reassembly. |
| Parsing | Existing Probata server/tools/parsers/ai_chat | Audit fidelity and streaming; do not replace native parsing with an LLM. |
| API | Existing Probata Platform API | Keep same-origin Workbench calls and current internal trust contract. No new service-to-service token layer. |
| Orchestration | Existing Go engine + Temporal | Checked go.mod declares Go 1.26.6 and Temporal SDK 1.48.0. These are source pins, not verified deployed versions. |
| Search/knowledge | Existing SurrealDB service | Reuse the installed client/namespace contract after Phase 0 confirms it; server version was not probed for this kit. |
| UI | Existing React/TypeScript Workbench | Reuse studio-client.ts, intake-mode.tsx, catalog-mode.tsx, and the nine-card unit workspace. No standalone replacement UI. |
| Deployment | Existing Coolify VPS resources | Deploy from main only when runtime work is authorized. No desktop service installation. |

Current official Unity examples use Unity Catalog 0.7.0 with DuckDB 2.0.0 and the delta/unity_catalog extensions. They document reads, appends, and catalog-managed table creation, but not DuckDB UPDATE/DELETE/DROP or CTAS through that integration. Treat these as a compatibility candidate, not a tested local lock. [Official DuckDB guide](https://docs.unitycatalog.io/how-to/duckdb)

External volumes point to existing directories. Managed volumes allocate their own storage and have different deletion semantics. Registering a volume does not produce our detailed file inventory. [Official volume guide](https://docs.unitycatalog.io/how-to/manage-volumes)

## Specific exclusions and deferred choices

- No new memory framework is required for the first ingest. INITE Brain, Cognee, Semantica, and agent-state memory are later consumers or analyses, not prerequisites.
- Keep the retained chat-rag-surreal scaffold as reference. It declares langchain-surrealdb with surrealdb~=1.0.8, while Container Studio pins the embedded SDK at 3.0.0b10. Do not combine those environments blindly.
- Embedding provider/dimensions remain deferred. Exact message retrieval, source links, and full-text behavior must work without embeddings.
- DuckDB is the query/transform engine. A worker-local .duckdb file is not the durable shared catalog authority.
- No Spark deployment is assumed for the first slice. If the selected writer cannot publish safe durable batches, report the specific capability gap rather than silently adding an infrastructure stack.

## Research boundary

Official docs were checked on 2026-11-04 in this chat. B2 endpoint behavior, credential vending, remote DuckDB RPC protocol, deployed versions, and operational licenses for the eventual image composition require Phase 0 readback. Existing repository version facts are linked in SOURCE-MAP.md. No new dependencies were installed for this handoff.
