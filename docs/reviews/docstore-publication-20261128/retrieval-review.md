# Docstore current-search correction — review and verification

## Result

The candidate implements `current` as the default retrieval scope. It includes stored statuses `active`, `unverified`, and `proposed`; it excludes `superseded` and `retracted`. It changes no stored approval or lifecycle value. Explicit `active` remains an exact status selection, and explicit `all` remains historical lookup.

The eight changed repository paths, exact SHA-256 and baseline Git blob identities are recorded in `retrieval-manifest.json`. The inspected baseline is `Cursedpotential/propria@40e20801`. Root remains the sole publisher and deployer.

## Actual consuming paths

| Entry point | Previous behavior | Candidate behavior |
|---|---|---|
| `scripts/docstore/recall.py::recall` | Default `all`; status predicate on chunks only | Shared default `current`; bounded lifecycle predicates on raw BM25, contextual BM25 and vector queries; document lifecycle checked again before exposing or reranking snippets |
| `scripts/docstore/api.py::recall` | Default `all`; untyped free-text status | Shared `SearchStatus` type and `current` default; generated OpenAPI enum; invalid scope returns HTTP 422 |
| `plugins/docstore/control/server.py::coco_docstore_search` | Explicitly forwarded `all` when omitted | Explicitly forwards `current`; generated MCP enum includes current, historical and exact status choices |
| `server.py::docstore_search` | Compatibility operation explicitly forwarded `all` | Same current default, including discovery and `docstore_query` dispatch |
| `surface.py::register/read_search` | Categorized search defaulted to `all` | Same current default; explicit exact/historical selections preserved |
| `control/cli.py` search commands | Default `active`, hiding working documents | Default `current`; shared validated choices |
| `recall.py` command line | Default `all` | Default `current`; shared validated choices |

`scripts/docstore/search_status.py` is the single definition of the search type, accepted values, default and three current lifecycle values. Public operation schemas are derived from the registered tool signatures; no duplicate hand-written public schema was added.

The final document-status check protects against a retained chunk whose status temporarily disagrees with its parent document. Historical `all` queries still return retained records. This change does not infer source retirement from note/decision flag status: `docstore_flag` remains a separate annotation/decision layer.

## Both existing deployments consume the correction

The inspected deployment files establish this shared route:

- `deploy/docstore.yaml` uses `deploy/docker/docstore/Dockerfile`.
- `deploy/mcp-runtime.yaml` uses the same Dockerfile with target `mcp-runtime`.
- The `docstore-base` stage copies the entire `scripts/docstore/` and `plugins/docstore/control/` directories. This includes the new shared status module in both images.
- The `mcp-runtime` stage inherits that base. Its `mcp_runtime.py` launches `/app/plugins/docstore/control/hosted.py`.
- `hosted.py` builds the public surface from `server.build_server`. `public_surface.py` takes `coco_docstore_search` directly from that backend and exposes the compatibility operation through its validated dispatcher.
- The document picker omits status when calling `coco_docstore_search`, so it receives the corrected server default.

These are source/build-path observations, not a claim that either live deployment already contains the candidate. A cached client schema with optional `active|all` still permits an omitted status; the corrected server then applies current. Explicit current becomes discoverable from the deployed operation schema.

## Verification

Executed only in the existing VPS devbox, container `6a54ca90b877`, in:

`/home/kasm-user/work/docstore-current-search-20261129/modules/Probata/probata`

No production database, live indexing job, service deployment, credential copy, or source mutation was used by these tests. The test fixture uses synthetic retained rows and intercepted HTTP while exercising the actual recall, FastAPI, FastMCP, public-surface and CLI code.

Exact command:

```sh
uv run --isolated --no-project \
  --with pytest --with pytest-asyncio \
  --with fastmcp==4.1.6 --with fastapi==0.162.0 --with httpx==0.28.1 \
  --with surrealdb==3.0.0b11 --with pyyaml==6.0.3 \
  --with python-dotenv==1.2.4 --with duckdb==2.0.0 \
  python -m pytest -q -o asyncio_mode=auto \
  -o asyncio_default_fixture_loop_scope=function \
  plugins/docstore/control/tests/test_search_status.py \
  plugins/docstore/control/tests/test_server.py -k search
```

**Observed result: 30 passed, 58 deselected in 12.84 seconds; process exit 0.** An earlier isolated dependency bootstrap omitted explicit `httpx` and stopped at collection; the command above supplies the deployed lock version and is the completed verification.

Coverage:

- Default and explicit current preserve active, unverified and proposed; every exact status remains exact; all retains superseded/retracted history.
- Raw/contextual keyword and vector legs carry the same lifecycle filter.
- A stale chunk cannot expose a superseded/retracted parent as current.
- Invalid scopes fail before database access in core recall, at the HTTP boundary, and at the actual MCP dispatcher.
- HTTP OpenAPI and public MCP operation discovery advertise current as the default and the complete enum.
- Direct public `coco_docstore_search` and discovered `docstore_search` both forward omitted/current/active/all correctly.
- Categorized search and terminal commands use current by default.
- The existing search protocol tests still pass after their single expected-default assertion is updated.

After the test run, SHA-256 of all eight files was read inside the devbox and matched the local candidate manifest exactly. `retrieval-test-evidence.json` contains the returned result and hash receipt.

## Release boundary

The test result is sufficient for this bounded retrieval change. Root's release still must place these same bytes in both existing consumers and verify the deployed public operation schema and representative current/historical searches. The independently justified CSV lifecycle corrections and publisher integration are separate candidate work. This report does not claim Docstore is already clean, all historical requirements are superseded, or working specifications have received final owner approval.

