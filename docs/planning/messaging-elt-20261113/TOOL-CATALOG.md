# Existing services and tools

| Service/tool | Purpose and access | Verified scope |
|---|---|---|
| Engram selected plugin | Recall and shared development handoff; Propria title/tags and actual chat identifier | Relevant conversations read in full; this topic `conv_GRzCzTMBMHEj0ReRLRUF4`. Exact hashes remain in files because Engram automatically redacts long hex strings. |
| Native Docstore connector | Related decisions, governed document/history reads/writes | Native operations work; initial app wrapper failed. Reconciliation history adapter unavailable. No raw DB bypass. |
| Semantic/structural source tools | Current code discovery | Semantic search missing embedding credentials; structural index stale; direct source reads used afterward. |
| Existing VPS devbox | Isolated source/test execution only | `ovh-files`, container `6a54ca90b877`, user `kasm-user`; task path in VERIFICATION. |
| Platform API | Studio candidate/document/OpenAPI reads | Tailnet `http://100.72.169.40:8000`; GETs verified. Browser sign-in and mutations unchanged. |
| Unity | Existing external file catalog | Tailnet `:8078/api/2.1/unity-catalog`; registered table schema verified. No Delta write/refresh. |
| DuckDB ELT | Retained extraction/lexical/participant operations | Tailnet `:9495/health`: 2.0.0/templates/operations verified; no extraction executed. |
| SurrealDB | Schema/count inspection and current native/normalized data | Existing `surreal-analysis` 4.0.1; Studio, intake and platform remain separate owning databases. |
| LiteLLM | Existing server model gateway | Retained by rule/config; no new model call or installation. |
| Prompt Perfect | Selected by owner | No tool or installed skill available; explicit corrected brief provided in README. |

Reuse existing secret bindings when implementation needs them. This package contains no credential values and requests no new accounts. All runtime checks stay inside the existing devbox; Coolify production releases use existing applications and main.
