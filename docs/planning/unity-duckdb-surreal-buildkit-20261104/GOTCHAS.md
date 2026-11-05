# Concrete integration traps

S = loss/corruption/authority risk. A = blocks or misrepresents the usable flow. B = bounded operational or compatibility issue.

| ID | Severity | Specific trap | Required treatment / verification |
|---|---|---|---|
| S1 | S | Container Studio stable_id inputs include paths/scope | Add persistent aliases and move-independent IDs; open the same normalized record before and after placement. |
| S2 | S | Delta appends and Temporal Activity retries can duplicate writes after lost acknowledgements | Persist deterministic batch keys, writer serialization and commit reconciliation; interrupt after commit and prove no duplicate logical publication. |
| S3 | S | Unity/Delta/Surreal do not share one transaction | Publish a manifest only after every required table completes; use independent Surreal checkpoints. |
| S4 | S | Placement can split marked membership or overwrite collisions | Plan the entire membership revision, pin versions, verify destination independently, preserve old occurrences. No deletion in this scaffold. |
| S5 | S | Native mapping-tree parsers may omit branches, parts or metadata | Measure native-to-normalized loss accounting on the selected format; retain originals and unsupported fields. |
| A1 | A | ContainerStudio pyproject declares duckdb>=1.2,<2, while owner and current Unity examples use 2.0 | P0 reconciles and pins compatible server/client/extensions. Do not leave a dependency conflict for the ingest phase. |
| A2 | A | B2 is S3-compatible but Unity credential vending/data access has not been tested here | Verify from actual worker context; prove append and independent readback. AWS-specific IAM assumptions are not B2 proof. |
| A3 | A | CatalogIndex has PG-specific implementation and api.py constructs SuperindexCatalog directly | Audit callers and add a bounded reader factory/adapter, retaining existing reports. Merely adding a class does not switch execution. |
| A4 | A | AiChatDetector uses bounded reads and needs_streaming findings | Add streaming enumeration with explicit page/coverage state; no arbitrary cap presented as complete. |
| A5 | A | AI attachment-to-message mapping is incomplete | Resolve native references with basis/status; keep missing and orphan entries visible. |
| A6 | A | Mount/catalog success does not prove original byte access | Test exact version and archive-member opening through the deployed API; do not infer a B2 URL is a local mount path. |
| A7 | A | Existing UI has source and platform catalog routes with separate shapes | Keep the current Workbench and same-origin API; test search -> message -> original. No empty replacement panel acceptance. |
| A8 | A | Unity registration is not detailed inventory or automatic move tracking | Maintain occurrence/location tables and rescan coverage; record moves explicitly. |
| A9 | A | Legacy si and Surreal catalog state can be mislabelled as fresh processing | Import as historical observations with legacy IDs; reconcile and select one source authority at cutover. |
| B1 | B | Retained LangChain scaffold uses older Surreal Python SDK constraints than Container Studio | Keep optional integration isolated until compatibility is demonstrated; no embedding dependency in first slice. |
| B2 | B | Giant export payloads or per-file events can grow Temporal histories | Pass references/cursors, page Activities, heartbeat long I/O, use bounded child workflows or continue-as-new. |
| B3 | B | Unity source-volume and table paths may overlap | Separate roots and validate namespace/location relationships before registration. |

Official compatibility details: [Unity/DuckDB](https://docs.unitycatalog.io/how-to/duckdb), [Unity volumes](https://docs.unitycatalog.io/how-to/manage-volumes), [Temporal Activity execution](https://docs.temporal.io/activity-execution). Source-specific findings are linked in SOURCE-MAP.md. These are targeted implementation checks, not additional gates on ordinary context availability.
