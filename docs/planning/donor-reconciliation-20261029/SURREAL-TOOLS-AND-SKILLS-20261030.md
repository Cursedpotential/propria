# Surreal tools and installed skills: reconciliation supplement

By Codex, 2026-10-30. Source review and candidate routing only; no migration or generator has been installed by this review. This supplements `RECONCILED-DONOR-ROUTES-20261030.md` and the dated 152-entry inventory snapshot.

## Owner direction and present runtime

Use the existing hosted SurrealDB servers. Original packages belong in the canonical B2 Case Vault; derived works belong directly in SurrealDB and are exposed through SurrealFS. The original-file catalog remains active for discovery. One cohesive application, existing containers, preserved originals and unfinished work. Do not start the deferred agent-memory implementation while selecting database tools.

On 2026-10-30, Coolify still pins Workbench to `6818b9dc3a626cdc4af57bd1ee6b984d7373c36f` and Superindex to `76ae74eaa09c1785ad0f472ef6c23c01d58c3f3c`. The public tailnet workspace returns HTTP 200; its `/api/proffer/workspace/units` returns `{"detail":"Not Found"}`. Source completion is not deployment completion.

The existing admin service `jxh28zhi8i1o94wcznpvhjbn` uses `surrealdb/surrealist:latest` at port 8095. Its actual HTML title is **Surrealist**. That is not a verified Studio installation. The [official historical repository](https://github.com/surrealdb/surrealist) identifies Studio as its successor. [Official Studio documentation](https://surrealdb.com/docs/explore/studio) describes connections to SurrealDB instances; [the product page](https://surrealdb.com/studio) provides web and desktop access. No supported self-hosted Studio container image has been established in this review. Do not relabel the old image or assume updating its `latest` tag installs Studio.

## New candidates supplied by the owner

| Candidate | Verified source behavior | Intended integration route | Still required |
| --- | --- | --- | --- |
| [siteforge-io/surreal-codegen](https://github.com/siteforge-io/surreal-codegen) | README labels it WIP, built with Cargo; generates TypeScript query/result types from schema and query files; currently documents SCHEMAFULL tables only. | Development-time generation against Propria's actual schema and selected queries. Keep generated types beside the existing API/UI contract. No extra runtime service. | Inspect parser/version compatibility and supported queries against our Surreal 3.x schema; compare coverage with SurrealKit before choosing one generator. README inspection is not a successful local run. |
| [sebastianwessel/surrealdb-client-generator](https://github.com/sebastianwessel/surrealdb-client-generator) | Generates Zod schemas and optional TS client from DEFINE metadata. README documents external server mode; schema-file mode starts a temporary Docker database. | Consider read-only introspection of the existing hosted schema, producing validation/types for the existing client. Use external-server mode; do not introduce the temporary Docker path. | Check exact permissions, SDK and Zod compatibility, generated record/option/graph types, and whether its client duplicates existing code. No generator was executed. |
| [Owner-supplied LangChain SurrealDB loader URL](https://python.langchain.com/docs/integrations/document_loaders/surrealdb) | That exact URL returned HTTP 404 on 2026-10-30. The reviewed current LangChain loader index did not establish this specific implementation. | Candidate for reading existing Surreal records into a supported document interface only if the actual maintained implementation is located and useful. It is not a B2 package mover, unit boundary authority, or derived-work writer. | Resolve current package/source identity and inspect metadata preservation, paging and version pins. Do not replace the native context reader based on a dead documentation link. |

README source identities retrieved: Siteforge README blob `4d5506b4beb8cdb398463d55645179787edc7d6e`; client-generator README blob `bcac7f9eafaf3d6c00fe4b30910a294f51cb7078`. These are document blobs, not donor release pins.

## Installed skill applicability

Fourteen matching skill directories were found under `C:/Users/matts/.agents/skills`. Installing a skill is not installing its application or proving runtime compatibility.

| Installed skill | Use in this rebuild |
| --- | --- |
| surrealdb-docs | Applied for current official Studio, SDK and database documentation. Prefer current primary docs over old quickstarts. |
| surrealkit | Reviewed for schema baselines, controlled rollouts, static SurrealQL checking and types. Candidate tooling, not adopted or run. Compare with both code generators; avoid three competing generation pipelines. |
| surrealdb | Database design/reference guidance; reconcile against hosted deployment and current owner scope. |
| surrealdb-cli | Bounded hosted-server inspection and administration when needed; do not start another server. |
| surrealdb-js | Existing TypeScript client integration and generated contract compatibility. |
| surrealdb-python | Existing Python context and SurrealFS adapters and actual installed SDK compatibility. |
| surrealql | Actual schema, queries, record identities, graph and permission contracts. |
| surrealql-functions | Reuse built-in functions where they replace local duplication. |
| surrealql-performance | Investigate demonstrated query/index bottlenecks after the functional slice works. |
| surrealdb-vector | Hosted retrieval and indexes after source/version/generation contracts are connected. |
| surrealfs | Useful concepts, but the installed skill is an older 2026-02-22 snapshot with Rust/AI/embedded examples; current retained upstream is Python and requires Surreal 3.x. Verify against the pinned source rather than copying the old embedded setup. |
| surreal-sync | Possible explicit migration adapter. Its installed snapshot is old; do not bulk-copy rejected processed data or add another normalization store. |
| surrealism | Optional server extension candidate; no demonstrated need or adoption decision yet. |
| surrealdb-agent-memory-docs | Deferred with the owner-requested agent-memory design. Saving this reconciliation in existing memory systems is distinct from building that new application feature. |

Applied skills in this pass: official documentation lookup and SurrealKit assessment. Other listed skills are identified for their scope, not claimed to have been fully executed or audited. Production compatibility and licensed source provenance still require the donor-specific audit.

## Delivery order

1. Preserve and reconcile existing worktree changes and stronger selected-version readers; use the existing implementation ledger.
2. Complete the package-to-unit placement/list contract in the existing Temporal/Intake services. Prove canonical B2 placement and exact original reopening with a real selected package.
3. Connect the fresh hosted context database and actual derived payloads through SurrealFS. Reuse retained dependency/lock changes before regenerating them.
4. Connect the existing workspace API and selector to the categorized units, metadata, provenance and actual content. Deploy the existing applications explicitly; verify their served revisions and the user journey.
5. Add source-backed Brain/Taro/Synapse/RAGFlow features in bounded increments, keeping their full capability audits visible. Graph semantics use the existing 37-family, 432-predicate vocabulary.

This order records the technical route, not a new approval gate. It does not claim the new unit flow, donor features, Studio, or fresh DB cutover is already live.
