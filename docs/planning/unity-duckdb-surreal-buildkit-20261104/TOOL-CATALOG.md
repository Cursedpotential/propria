# External tools and runtime dependencies

This is a handoff dependency inventory, not a generated runtime API registry. Actual tool/Activity catalogs continue to be generated from docstrings under repository rules.

| Capability | Existing service or code | Required access / verification | Current kit status |
|---|---|---|---|
| Source listing and byte reads | Existing B2 connector / authorized source adapters | Scoped root, exact version reads, actual endpoint; credentials stay in server configuration | No live source accessed by this kit |
| Catalog metadata | Unity Catalog OSS | Actual deployed base URL, authorization mode, namespace, storage locations | Official docs researched; runtime not probed |
| Inventory queries and transforms | Existing DuckDB server + Unity/Delta extensions | Confirm actual remote execution protocol and compatible versions | No fabricated HTTP API or new DuckDB service |
| Durable tables | Selected managed/external Delta writer | Commit/readback support on real storage, single writer and publication receipts | Proposed, not installed |
| Work scheduling | Existing Go engine / Temporal worker | Current namespace, queue, registered Activities and worker image revision | Placement pattern source-verified |
| Operational receipts | Existing PostgreSQL process journal | Existing restricted service access; no second canonical message store | No schema changes |
| Search and graph | Existing Surreal service/client | Current namespace, SDK and source-read route contract | No new namespace or data writes |
| Owner UI | Existing Workbench/Platform API | Current source tree, same-origin routes, actual source navigation | Existing client/mount source-verified |
| Hosting | Existing Coolify on VPS | App ownership, main revision, resource configuration and rollback receipt | No deploy or service creation |
| Optional analysis | LiteLLM and future selected memory/graph pipeline | Provider/model and extraction version; separate from normalization | Deferred; no model/embedding calls |
| Documentation | Supported Docstore tools | Related-update query before publication; source-plan/apply with exact readback if separately published | Related updates queried; no indexing/publication claimed |
| Prompt refinement | Prompt Perfect requested by owner | Relevant installed tool needed | Not exposed in available tools/plugin search; prompts authored directly |

Do not put secrets in this kit, workflow inputs, fixtures, command history, receipts, or Git. The deployment contract requires VPS/Coolify; the local machine is for development and bounded checks. Respect existing E: cache/temp routing. No new host mounts or lifecycle operations are implied.
