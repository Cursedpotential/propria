# Verified source map

Inspected against canonical main f21befb99c9eeccd8134066c1c609d6ab7ccb32b and the retained handoff worktree aba47cc8f38e5c3360ab89e7efb9b7f1c12b3321. Recheck paths and drift before implementation. Runtime health was not inferred from these files.

| Existing source | Reuse / required change |
|---|---|
| [Container Studio models](../../../modules/Consignatio/ContainerStudio/src/propria_containerkit/models.py) | InventoryRow, DiscoveryReport, Container, Package, DetectorDraft; retain supporting observations and unresolved status. |
| [Detector registry](../../../modules/Consignatio/ContainerStudio/src/propria_containerkit/detectors/__init__.py) | Reuse registered providers; no invented parallel detector framework. |
| [AI chat detector](../../../modules/Consignatio/ContainerStudio/src/propria_containerkit/detectors/ai_chat.py) | Content signatures, record pointers, context-only flags, bounded reads; extend large-export and attachment behavior. |
| [Grouping](../../../modules/Consignatio/ContainerStudio/src/propria_containerkit/grouping.py) | Source-scoped grouping; audit path-derived IDs before relocation. |
| [Catalog adapters](../../../modules/Consignatio/ContainerStudio/src/propria_containerkit/catalog.py) | Adapt scan/name lookup to Unity/DuckDB; CatalogIndex includes PG-specific code and is not a perfect drop-in seam. |
| [Reassembly](../../../modules/Consignatio/ContainerStudio/src/propria_containerkit/reassembly.py) | CatalogStorage and reassemble use catalog rows plus an opener; name-only matches remain candidates. |
| [Discovery engine](../../../modules/Consignatio/ContainerStudio/src/propria_containerkit/engine.py) | discover and discover_from_catalog; existing mixed-folder behavior. |
| [Kit API](../../../modules/Consignatio/ContainerStudio/src/propria_containerkit/api.py) | /api/reassemble and /api/reassemble/ai-chat directly instantiate si readers; bounded call-site change required. |
| [Platform mount](../../../modules/Probata/probata/server/studio/mount.py) | Imports the kit and mounts its API in the existing Platform API. Avoid a new relay/service. |
| [Workbench client](../../../modules/Probata/probata/modules/workbench/web/src/lib/studio-client.ts) | Current base /api/studio/api; preserve same-origin behavior and existing data shapes. |
| [Intake UI](../../../modules/Probata/probata/modules/workbench/web/src/components/studio/intake-mode.tsx) | Existing source browsing and scan/reassembly surface. |
| [Catalog UI](../../../modules/Probata/probata/modules/workbench/web/src/components/catalog/catalog-mode.tsx) | Existing unit browsing; avoid inventing a parallel Datasets screen. |
| [ChatGPT wrapper](../../../modules/Probata/probata/server/tools/parsers/ai_chat/chatgpt_official.py) | Existing parser registration transcripts.chatgpt-official and adapter. Audit fidelity before extending. |
| [Native parser](../../../modules/Probata/probata/server/vendored/chatminer/parsers/chatgpt_official.py) | Underlying native mapping-tree parsing; branch/content loss must be checked. |
| [Placement workflow](../../../modules/Probata/probata/modules/engine/placement/workflow.go) | Existing OrdinarySourcePlacementWorkflow; resolve/copy/verify/finalize and receipt readback. Adapt authority, retain recovery pattern. |
| [ContainerStudio dependencies](../../../modules/Consignatio/ContainerStudio/pyproject.toml) | duckdb<2 conflict, Python and SDK constraints. |
| [Engine dependencies](../../../modules/Probata/probata/modules/engine/go.mod) | Existing Go/Temporal pins. |
| [Placement amendment](../../../docs/decisions/2026-10-30-adr-0101-containers-packages-conversations.md) | November 4 compressed/uncompressed/.propria layout and whole-container preservation. |

Retained prior experiment: modules/Consignatio/chat-rag-surreal exists in branch chat-rag-surreal-langchain at 074bc03a9 and the isolated merged worktree, not canonical main at the inspected base. It is historical integration material, not a deployment prerequisite or proof of ingest. Do not silently merge that runtime while publishing this kit.
