# Chunk / vector viewing donors: pins and feature inventory

_Claude Code · Opus 5.5 · 2026-11-23. Task 7 of the final UI work order (Matt's go, 17:45 EST): "pin the repos and write the feature inventory before any vector view is built". Donor row: `docs/DONORS.md`, "Chunk / vector viewing" (owner 2026-10-30). Nothing is built from these yet._

## Pins

| Donor | Repo | Commit (default branch `main`) | License | Last push |
|---|---|---|---|---|
| turbopuffer-gui (D008) | https://github.com/MrPeker/turbopuffer-gui | `af05c738f01982e86a43cb34027f54982eff3394` | MIT | 2026-10-30 |
| Weavit UI (D007) | https://github.com/xenoraai/weavit-ui | `98eb44474fda494c9fb1ac595bc4113e74bfce39` | Apache-2.0 | 2026-08-11 |

Both are Electron desktop apps written in React and TypeScript. Their UI lives in `src/renderer`. Their data layers talk to Turbopuffer and Weaviate directly. For Propria (vectors in SurrealDB), only the renderer components are PART candidates, behind an adapter that serves each donor's own data shapes. Weaviate itself is retired for the platform (`docs/DEAD-PIVOTED.md`); Weavit is a UI donor only.

The paths below are from each repo's tree at the pinned commit.

## turbopuffer-gui (`src/renderer/components/...`)

| Feature | Source | Propria use |
|---|---|---|
| Document table with paging and column picking | `documents/DocumentsPage.tsx`, `DocumentsTable.tsx` | Chunk and record list per package or container |
| Filter bar: chips, builder, multi-select, group by | `documents/FilterBar/FilterBar.tsx`, `FilterBuilder.tsx`, `FilterChip.tsx`, `MultiSelectInput.tsx`, `GroupBySelector.tsx` | Filter by domain (Personal history, Legal, Development), speaker, conversation, date |
| Vector search box | `documents/VectorSearchInput.tsx` | Nearest chunks to a text |
| Full-text (BM25) settings | `documents/BM25ConfigPanel.tsx` | Hybrid search tuning view (read-only first) |
| Ranking expression builder | `documents/RankingExpressionBuilder.tsx` | Hybrid ranking inspection |
| Aggregations and grouped counts | `documents/AggregationsPanel.tsx`, `AggregationResults.tsx`, `AggregationGroupsTable.tsx` | Counts per domain, conversation, speaker |
| Document details and viewer | `documents/DocumentDetailsPanel.tsx`, `DocumentViewer.tsx` | One chunk with its source words and vector facts |
| Query timing | `documents/QueryPerformanceMetrics.tsx` | Search latency readout |
| Raw query bar | `documents/RawQueryBar.tsx` | Advanced use only; hidden by default |
| Namespace tree, recent, query history | `namespaces/NamespaceTreeView.tsx`, `RecentNamespaces.tsx`, `NamespaceQueryHistory.tsx` | Container → package tree; recent searches |
| Inspector side panel | `layout/InspectorPanel.tsx` | Details beside the list |
| Schema view | `schema/SchemaPage.tsx`, `shared/SchemaAttributeCard.tsx` | Read-only field list of the vector table |
| Not used | connections, settings, document import, update banner, logo | Desktop-client plumbing |

## Weavit UI (`src/renderer/src/...`)

| Feature | Source | Propria use |
|---|---|---|
| Object browser and drawer | `features/data/DataBrowser.tsx`, `ObjectDrawer.tsx` | Browse chunks and records; open one in a drawer |
| Vector view | `components/VectorView.tsx` | Show a chunk's vector (dimensions, values, model) |
| Inspect panel and JSON view | `components/InspectPanel.tsx`, `JsonView.tsx` | Raw record view under "More" |
| Query panel, filter builder, options, history | `features/query/QueryPanel.tsx`, `FilterBuilder.tsx`, `AdvancedOptions.tsx`, `HistoryDrawer.tsx` | Search with filters; query history |
| Tokenizer preview | `features/admin/TokenizerPreview.tsx` | How a chunk tokenizes for full-text search |
| Collection detail and schema | `features/schema/CollectionDetail.tsx`, `CollectionView.tsx`, `PropertyFields.tsx` | Read-only table and field view |
| Stats | `features/stats/StatsPanel.tsx` | Counts and index sizes |
| Command palette | `features/palette/CommandPalette.tsx` | Keyboard jump between views |
| Not used | connections, cluster, RBAC, backup, aliases, tenants, generate, create/edit/delete collection, insert/import, raw console | Database administration, or writes the viewer must not do |

## Matt's picks (2026-11-23 18:10 EST)

- **Browse:** Weavit object browser with side drawer; turbopuffer-gui container → package tree. Also the turbopuffer-gui chunk table with filters (Matt 18:16: "soory cnahge that to now", replacing his 18:15 "Later"). Counts by group: later.
- **Search:** search by meaning (turbopuffer-gui vector search); ranking view (BM25 and ranking builder); search history.
- **One chunk:** details with source words; raw record (Weavit JSON, under More); tokenizer preview.
- **Extras:** command palette; field list; raw query bar (hidden by default).

## Before anything is built

1. Matt picks which features above the chunk/vector view gets (`DONORS.md`: "Features from both").
2. The view copies the chosen renderer components with an `UPSTREAM.json` per donor, pinned to the commits above (anti-knockoff rule 1).
3. An adapter serves each component's own data shape from SurrealDB (vectors, chunk text, domain, source pins). The components are not rewritten against new shapes.
4. A side-by-side check against the running donor apps comes before acceptance (anti-knockoff rule 2).
