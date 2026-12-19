# One Propria search in Workbench, Studio and Seafile

Session: 01a251bb-a525-75a0-9726-89cfafd08f9f
Date: 2026-12-18 ET
Task: [TASK-330](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-330)
Owner wording: “Unifi the index and catlaogs andsearch and make the shit work ” and “Seafile workbench studio e erywhere ”

## DEAD

See [DEAD-PIVOTED](../DEAD-PIVOTED.md) for the existing storage and search retirements.

## PIVOTED

See [PRP-003 §5](../specifications/PRP-003_Data_Knowledge_and_Storage.md#5-catalog-holdings-and-duckdb) for Holdings as a search scope, the existing Propria identity, Elasticsearch lexical search, and Marmot's technical catalog role.

## RULINGS

Verbatim owner messages and receipt are indexed in Engram conversation `conv_ivbdbdGSJjNEUb41C4PQ6`. The [TASK-330 plan](../planning/TASK-330-unified-search-and-marmot-20261216.md) holds the current implementation sequence.

## Verified live

- Platform search and the mounted Workbench and Studio routes use the same authenticated handler. The existing Seafile Elasticsearch library returned actual files. The signed-in Workbench Search returned real Cell matches. A selected file exposed its exact open action. An HTTPS range request followed the signed redirect and returned original bytes at the recorded revision and size.
- Coolify deployment `2kw95uw9nsnajw5nzwulocep` finished on the existing Platform API with source `d5053aec262cd176e97477a68123801b520c0683`. The signed-in Studio Search form returned 31 actual Cell file matches and displayed **Open exact file** with a placement operation. Its **Ingested records** scope returned 100 results at the form's cap and displayed **Open record**. Its **Holdings** scope correctly displayed **Holdings search is unavailable right now**.
- The same API searched normalized SMS in SurrealDB and reopened the identical record with the exact native source reference. This check covers normalized SMS body text.
- The existing DuckLake writer and a separate configured reader verified one current Drive observation and replay without duplication. Filestash reopened the pinned original with HTTP 206. Historical snapshot `310` and its `309` referenced files were preserved. The verified seed receipt is on Linode in `/data/probata/migration/task330-current/exact-salem85-current-seed.json`.
- `e4222b696` compiles and passed the repository anti-hardcoding check in the existing Linode Devbox. The new Elasticsearch projection has yet to serve production queries.

## UNCOMMITTED

All scoped source changes are on `origin/main`. The shared working tree contains unrelated edits. The Platform release uses the reviewed `codex/unified-search-workbench` branch and the existing Coolify application. The Workbench build reused the previous npm installation after verifying identical package and lock files. The release verified 905 compiled inputs. The earlier API deployment failed because its compiler and base tags were pruned. Resuming used the archived exact compiler and the still-running production image as the base.

## BLOCKED ON OWNER

The requested shared search maintenance is awaiting approval. Native Seafile and the Cell files in Workbench and Studio already use the existing private search cluster. Adding Holdings requires authenticated access to that cluster and verification of Seafile during the change. The built-in Seafile navigation entry for shared Propria search also requires a Seahub restart. See the [Seahub configuration documentation](https://manual.seafile.com/13.0/config/seahub_customization/).

## Remaining work

- The external Holdings scope still reports HTTP 503. The 309 historical catalog parts were absent from the checked approved storage. Publish and test the confirmed CURRENT source in Elasticsearch after coordinated access is available. Open the hit through the existing Filestash-backed source path and verify its revision. Grow coverage from individually verified current observations.
- Seafile's native library search works. Its own interface has yet to surface the shared search for Holdings and ingested records. The official custom sidebar entry can point to the existing authenticated Propria search route.
- Extend the ingested lexical projection past normalized SMS and verify semantic coverage independently. Keep Marmot for technical catalog metadata and lineage. Search should return authoritative source links.
