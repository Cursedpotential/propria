# Existing services and tools

| Capability | Reused owner | Needed configuration (names/roles only) | State |
|---|---|---|---|
| Platform HTTP + Workbench | Existing Probata Platform API | Existing public-proxy/tailnet and authenticated Workbench caller | Source verified; live revision separately checked |
| Container membership/document reads | Existing Container Studio | Existing CS_DB_* hosted configuration and source roots; membership revision | Source verified; real package processing not proven here |
| Working records/graph | Existing SurrealDB propria.platform | Existing scoped connection/credential | No new database service |
| Original/derived file payloads | Existing B2 object store and SurrealFS | Existing object-store config; exact object versions/container prefix | No local staging or second file home |
| Extraction/memory | Existing Brain fork | Existing tenant, selected pack/version, document and external indexer/run binding | Candidate seam source verified; live installed scope not inferred |
| Model calls | Existing LiteLLM gateway | Existing per-task route and mounted credential | No keys copied into docs; new paid tests need spend scope |
| Processing | Existing Go/Temporal and Python workers | Existing task queue/activity/tool registry | Reuse durability; no new runner service |
| Recipe/evaluation history | Existing jev-eval devbox and saved scorecards | Exact sample/prompt/model/result references | Nov 12 results inspected; no new evaluation run |
| Documentation governance | Existing Docstore connector | Discovered supported capability/query operations | Related-update reads succeeded; indexed history includes retracted/superseded material |
| Structural/source search | Existing propria-search and current source inspection | Current index/source snapshot | CCC semantic daemon blocked by safety-active record; structural index dated Oct 24; current source fallback used |

History preflight covered router instructions, Codex week, Claude log query, CNF, remember and memsearch. Search hits containing injected tool/agent reports were not treated as owner decisions. Current owner corrections and actual owning source take precedence. No memory providers/configuration were modified.
