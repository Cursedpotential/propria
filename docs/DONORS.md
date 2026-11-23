# Donor decisions: read before any UI, donor or workflow work

The owner's standing decisions on which donor application backs each Workbench surface. They were scattered across Engram, Docstore and dated handoffs and kept being lost between sessions, so they are consolidated here (owner, 2026-10-31). Newest decision wins. Change a row only on a new owner decision, and cite it.

Definitions (container, package, human vs AI conversation layer, first/second/third party, device holder): [ADR-0101](decisions/2026-10-30-adr-0101-containers-packages-conversations.md).

## Anti-knockoff rule (owner, 2026-10-30)

1. Prefer **PART**: transplant the donor's real code with an `UPSTREAM.json` pin (repo, commit). No license checks: this is a personal project (owner, 2026-11-09 14:29).
2. If a UI must be rebuilt, the donor's own source is the spec. Build a capability checklist from that source and review it side by side against the real donor before acceptance.
3. Never ship a reduced imitation under the donor's name. "Every time we've copied likeness or borrowed features it ended up a wish.com version of what I wanted."

Modes: **WHOLE** = run the donor engine behind an adapter. **PART** = copy its modules with an upstream pin. **LIKENESS** = rebuild its behavior from its source as spec. **REFERENCE** = idea only.

## Donor contract

Every donor reads only through Propria APIs and runs only as Go-started Temporal Activities. It stores to SurrealDB in the platform namespace `propria` (layout: `docs/OWNER-RULES.md`, SurrealDB layout; SurrealFS for files) — except the INITE Brain, which runs in a clean namespace of its own, `brain` (owner, 2026-11-11 11:07); originals stay in B2. Every donor shows a compact card plus an expanded module in the twelve-card Workspace shell (approved baseline `docs/design/workspace-system`), using the shared charcoal and blue/slate tokens (no yellow, no light panels). Every item links back to its container, package, member and record. The container is the full dataset (owner, 2026-11-09 15:15, correcting "datasets map onto packages"); the Dremio engine is not run, so only the mapping logic has to be right. How packages, sketches and collections sit inside a container's dataset is not yet stated by the owner.

## Surfaces

| Surface | Donor | Mode | Status | Decision source |
|---|---|---|---|---|
| Selection: catalog → container → package → dataset | **Dremio** (`dremio/dremio-oss`, Apache-2.0, React `dac/ui`) | PART: Spaces/folder tree, virtual-dataset pages, wiki/labels behind an adapter serving Dremio REST shapes from the SurrealDB package catalog. Engine not run. | Pinned `dremio-oss` 26.0.5 (`799ccbda`). Capability checklist and the ported tree, listing, wiki, labels and details panel are in `workbench/web/src/donors/dremio` (`UPSTREAM.json`, `CAPABILITIES.md`), mounted in the Source Package card. Wiki and label writes wait for BFF routes. | Owner 2026-10-27 (Engram `conv_1NThjqJ8u8oYTRn1Dok2F` seq 27–28), 2026-10-30 (`conv_ijQJ3txhfp5dMcu3t5Sov` seq 5) |
| Datasets and chunks management | **RAGFlow** (pin 94369fc, Apache-2.0) | PART of the web UI only: preview, chunk list/edit, retrieval testing, parse config. No RAGFlow server. Dataset = package or collection. | Panels in `workbench/web/src/app/datasets`, not wired to canonical chunks | Owner 2026-10-28, 2026-10-30 |
| Chunk / vector viewing | **turbopuffer-gui** (D008) and **Weavit UI** (D007) | Features from both | Pinned 2026-11-23: `MrPeker/turbopuffer-gui@af05c738` (MIT), `xenoraai/weavit-ui@98eb4447` (Apache-2.0). Feature inventory: `docs/planning/vector-viewer-donors-20261123/INVENTORY.md`. Matt picks features before any view is built | Owner 2026-10-30 |
| Documents: extraction, preview, markup/review | **Retab** and **Extend** | LIKENESS until the exact repos are identified, then PART | Repo identity unresolved | Pivot 2026-10-27 (`docs/planning/propria-unified-pivot-20261027`), WB-13 2026-10-17 |
| Messaging viewer (SMS/MMS, Messenger, AI) | **SBV fork** (`modules/Probata/probata/modules/forks/sbv`, MIT) | PART, already ported (`components/sbv/*`) | Real on PostgreSQL data; needs re-pointing to the SurrealDB normalized records | Standing |
| Messenger archive | **FB-Messages-Archive-Explorer** | PART (messengerExport services, attachmentReferenceIndex) | Not in repo | Donor plan 2026-10-30 |
| Geo Data | **MapLibre GL JS 5** with the owner's plugins: maplibre-gl-temporal-control, map-gl-js-spiderfy, maplibre-gl-export, MapLibre Theme, maplibre-gl-geocoder (route-snapper for hand-drawn routes later); **ApexCharts** for charts; Glide Data Grid for tables; behaviour from `vestigia/ui` MapView/ResultsTable | PART (npm packages, pinned in `package-lock.json`); kepler.gl as a second view is not yet added (its current release is an alpha on React 18) | Built 2026-11-10: `workbench/web/src/app/unit-workspace/geo/`, reads `/api/geo` (Platform API `server/geo`) over SurrealDB analysis/geo; plan `vestigia/docs/plans/2026-11-10-geo-visualization-plan.md` | Owner 2026-11-10 08:41 ("build it"), plugin links 01:59 |
| Timeline | **Timesketch fork** (Apache-2.0) | Option B: React vis-timeline over SurrealDB, with analyzers as Activities via a SurrealDataStore adapter. No OpenSearch. | Not started | Owner 2026-10-30 |
| Knowledge / claims | **INITE Brain** | WHOLE behind the Claims card; also feeds the Context and Knowledge workbenches, the Timeline and the Graph tab (owner 2026-11-11 13:40–13:46); it is the context-stage extraction engine replacing the hand-rolled parsers and knowledge-ingest (13:17) | Being redeployed on ovh-files as its own app (namespace `brain`, LiteLLM route `brain-extract`, files in B2) — `make-it-work/CHAT-INFRA-plan.md` Step 9 | Donor plan 2026-10-30; owner 2026-11-11 |
| Investigation | **Synapse** (PART as Activities), **Taro** (PART as an Investigate action) | — | Synapse projection deployed | Donor plan 2026-10-30 |
| Parsing | SBV Go parsers, DuckDB 2.0 templates, Docling, Unstructured, MarkItDown, html2text, xberg, Chonkie, Semantica, LangExtract, Vestigia | WHOLE | Varies | Donor plan 2026-10-30 |
| Agent Chat | **Ant Design X** (`@ant-design/x` and `@ant-design/x-markdown` 2.10.0), **TanStack AI** | PART via pinned npm components: Conversations, Bubble.List and Sender; TanStack owns chat/tool state | Implementation in `workbench/web/src/components/agent-chat`; actual live checks recorded in `docs/receipts/2026-11-13-agent-chat.md` | Owner 2026-11-13, chat `01a1d764-0e25-7de1-92e6-1b57078cbaf9`: TanStack AI, WebMCP, then “ANT” |
| Chrome | shadcn, ReUI, Origin/COSS (and Glide, TanStack, resizable panels) | PART under one dark token set | — | Donor plan 2026-10-30 |

## Not a donor for these surfaces

- **Xplorer** (`modules/Consignatio/Intake/xplorer-copilot-buildkit`) is a separate AI-assisted file-management and sorting project, not the intake picker or the document viewer (owner, 2026-10-31).

## Search

There is no source-type search barrier (owner, 2026-10-31). Everything is searchable, and type is a filter and a label. See root `AGENTS.md`.

## Full plan of record

Docstore `document:l1mydjz1b6oqysu7pwnp` (Engram `conv_ijQJ3txhfp5dMcu3t5Sov`); `docs/planning/workbench-rebuild-20261018/DONOR-ADOPTION.csv` (127+ rows); `docs/planning/intake-to-view-20261031/PLAN.html`.
