# TASK-310 strict SurrealKit type generation

December 12, 2026. [TASK-310](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-310) verified the scoped Analysis rollout, seed readback, and deployed SDK separately. The strict generated contract remains blocked by SurrealKit’s handling of SurrealDB 4 named types.

## Reproduced failure

On the existing Linode devbox, the project used SurrealKit `1.0.0-rc.3` against `analysis/main`. `typegen --out … --typescript … --no-generated-at --strict` exited 1 with 862 `kind-unrecognized` errors. The private run log is `/data/probata/recovery/task309-chatgpt-20261212/task310-kit-typegen---out.log`.

| Engine named type | Errors |
| --- | ---: |
| `coverage_receipt` | 3 |
| `item_provenance` | 27 |
| `place_ref` | 1 |
| `postal_address` | 1 |
| `processing_identity` | 2 |
| `scoped_revision_ref` | 612 |
| `source_chunk_provenance` | 112 |
| `time_bound` | 104 |

The separate run with global `--json` exited 0 and returned a v1 schema document on stdout rather than writing the requested strict TypeScript file. It described 127 tables, carried no named-type dictionary, and represented `analysis_candidate.provenance` as `{ "kind": "unknown", "source": "item_provenance" }`. The array element for `analysis_candidate.source_chunk_refs` likewise became `unknown`. The private stdout log is `/data/probata/recovery/task309-chatgpt-20261212/task310-kit-typegen-stdout-json.log`.

## Upstream cause and release status

- `v1.0.0-rc.3` was the latest published SurrealKit release when checked. Upstream `main` matched the release exactly at `12a8ee816981a11a89979859435e0ddb91ecef24`. [GitHub release](https://github.com/surrealdb/surrealkit/releases/tag/v1.0.0-rc.3) · [Release-to-main comparison](https://github.com/surrealdb/surrealkit/compare/v1.0.0-rc.3...main)
- SurrealDB 4 lists valid `DEFINE TYPE` definitions under `INFO FOR DB` → `types`. The tagged SurrealKit v2 reader recognizes that category only to emit a `definition-unsupported` warning. Its schema contract explicitly omits the definitions, so the kind parser cannot resolve references to these names. [SurrealDB named type statement](https://surrealdb.com/docs/reference/query-language/statements/define/type) · [Tagged v2 schema contract](https://github.com/surrealdb/surrealkit/blob/v1.0.0-rc.3/docs/typegen/schema-document-v2.md#L596) · [Tagged schema reader](https://github.com/surrealdb/surrealkit/blob/v1.0.0-rc.3/crates/surrealkit/src/typegen/structure.rs#L460)
- `compile` applies the schema to an embedded engine and feeds its snapshot into the same v2 assembly. `typegen --from` emits from that document. Neither path resolves named types dropped during assembly. The current upstream release and open changes provide no supported strict TypeScript workaround. [Tagged compile implementation](https://github.com/surrealdb/surrealkit/blob/v1.0.0-rc.3/crates/surrealkit/src/compile.rs#L368) · [Official TypeGen documentation](https://surrealdb.com/docs/operate/schema-migration/typegen)

The strict output remains pending a native generator that retains and resolves SurrealDB 4 named types. The existing rollout pin and deployed schema remain the basis for verification. No generated contract, waiver, replacement tool, or database change was introduced by this investigation.
