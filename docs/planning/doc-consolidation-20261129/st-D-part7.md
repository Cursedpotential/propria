
### docs/PORTAL-APP-LISTING-AUDIT-2026-09-23.md (2026-09-23)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7 | 2026-09-23 | owner (per doc "The owner requires") | "The owner requires one shared, Authentik-protected multi-app portal off Tailnet; direct Tailnet access has Tailscale as its sole barrier. Each user-facing application surface should have exactly one launcher entry, and launcher links should not lead to an API, storage engine, administration, debug, or service endpoint. Probata and Intake are P0." | portal, launcher | y (Authentik portal) |
| 2 | 9 | 2026-09-23 | agent | Live listing sources: `/data/dashboards/homepage/services.yaml` and `/data/dashboards/homepage-public/services.yaml` on ovh-app; unversioned; "The older local `E:/AI_Workspace/Projects/dashboards` folder is unversioned and is not the deployment source." | portal, source-of-truth | n |
| 3 | 20 | 2026-09-23 | agent | Listing schema is Homepage `services.yaml`: array of groups of cards with optional `href`, `description`, `icon`, `siteMonitor`, widget `url` | portal, contract | n |
| 4 | 35-41 | 2026-09-23 | agent | Exceptions: Advocatio card Tailnet-only hostname on public Homepage (wrong lane); admin/internal cards "conflicts with the owner's user-surface-only rule"; duplicate Postgres/Weaviate cards same `/schemas` target; "Raw API and health endpoints must not become launcher `href` values." | portal, requirement | y (Weaviate card) |
| 5 | 45-48 | 2026-09-23 | agent (proposal) | Reconcile: assign portal Git owner; one manifest row per user-facing surface (product owner, display name, full vs preview, Tailnet route, public route, Authentik policy, verification receipt); generate/validate both Homepage files from manifest; remove/relocate internal/admin cards after product-owner review | portal, proposal | y (Authentik policy) |

### docs/PROGRESS-BOARD-PM-REDESIGN-RECEIPT-2026-09-14.md (2026-09-14)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5-6 | 2026-09-14 08:07 | owner | "more project-management app style, with widgets and tracking boards" | progress-board, ui | n |
| 2 | 6 | 2026-09-14 08:22 | owner | "UIs conform to our design system, not the other way around" | design-system, ui | n |
| 3 | 6-7 | 2026-09-14 | owner (supervisor correction per doc) | "trim disclaimers to one small freshness flag, no banners" ("owner's no-disclaimer-banners rule") | ui, disclaimers | n |
| 4 | 27-31 | 2026-09-14 | agent | `style.css` rebuilt on Propria Probata graphite/indigo token contract; tokens vendored verbatim from `resources/design/tokens.json` sha256 4d1ed7b7..., contract 1.0.0; `server.mjs` serves only four fixed filenames | design-tokens, contract | n |
| 5 | 1 | 2026-09-24 | agent | "palette references now reflect the owner-directed Probata color alignment" | design | n |

### docs/PROPRIA-PRODUCT-AND-ARCHITECTURE.md (2026-10-11; later annotations)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-10-11 | agent | "Historical product and architecture reference, first recorded October 11, 2026, with later annotations. For current document routing, start with the specification index (blueprint/index.md)." | status | n |
| 2 | 5 | 2026-10-11 | owner (per doc "owner's six steps", PURPOSE.md) | "help the owner find a source, check its relevance and integrity, choose an extractor, review the result, and fill gaps in context. These are the owner's six steps." | purpose | n |
| 3 | 9-18 | 2026-10-11 | agent | Product map: Consignatio/Case Bible (vault and source context); Intake (filesystem exploration, organization, review); Indicia Probata (evidence record: custody, parsing, normalization, provenance, export; Workbench its operator surface); Indagatio Veri (downstream analysis, knowable-then vs known-now); Advocatio (legal research, claims, drafts, owner review); Geo Data (Workbench card; formerly Vestigia/TraceIQ, old app archived 2026-11-12); Family Court Workbench; Docstore | product-map, contract | y (Vestigia standalone) |
| 4 | 20 | 2026-10-11 | agent | "One repository preserves their histories without combining their storage or authority." | boundaries | n |
| 5 | 26 | 2026-10-11 | agent | "Sources retain their identity. Originals, package membership, versions, hashes and source locators remain traceable through derived work. Context and search do not promote material into formal evidence; that remains an explicit owner action." | architecture, evidence-promotion | n |
| 6 | 27 | 2026-10-11 | agent | "PostgreSQL holds canonical evidence/control records. Weaviate serves semantic content search; raw AI chats may enter it directly, and selected derived canonical facts may go to PostgreSQL. SurrealDB is the governed, rebuildable relationship and temporal-analysis surface. Docstore has its own documentation store and tracking state. Case/corpus search excludes Docstore and development material." | storage-roles | y (Weaviate role superseded; marked "historical") |
| 7 | 28 | 2026-10-11 | agent | "Temporal owns durable sequencing and retries; parsing, hashing, normalization and other Activities each do one job." (Activity contract: AGENTS.md atomicity) | engine, atomicity | n |
| 8 | 29 | 2026-10-11 | agent | "The as-lived view uses what was knowable at that point; hindsight uses later knowledge. Source availability and event time remain distinct, and unknown dates remain unknown." | temporal | n |
| 9 | 35-64 | 2026-10-11 | agent | Implemented features listed (Docstore search/recall/notes/flags/hash-checked source updates; Probata parser pinned to exact parser+version, distinct custody hashes/context fingerprints/reproducibility digests, modular normalization with lineage/validation/sealing/publication; Advocatio claims, draft fork when released section changes, owner review/gated release candidates; Intake CSV/JSON import and review search; Family Court Workbench views) | features, contract | y (custody hashes - old evidence pipeline) |

### docs/PROPRIA-ROOT-RECONCILIATION-2026-09-13.md (2026-09-13)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 11-20 | 2026-09-13 | agent | Canonical topology then: root monorepo; `projects/` and `resources/` (superseded by `modules/`); Probata transitional child repo; "New Propria-owned worktrees belong under the ignored `E:/AI_Workspace/Projects/Propria/_worktrees/` directory." | layout | n (worktree convention superseded) |
| 2 | 34-43 | 2026-09-13 | agent | Docstore registry roots (project id / source root / claim): propria `.` pending; probata `Probata/probata/docs` current full source; consignatio `projects/consignatio`; family-court-workbench; advocatio; vestigia - all `pending multi-root CDC` | docstore, registry, contract | y (vestigia) |
| 3 | 45 | 2026-09-13 | agent | "This proves path existence, not deployment, indexing, CDC, or retrieval." | verification | n |
| 4 | 70-82 | 2026-09-13 | agent | Gated Probata import sequence 1-6; "Any retirement moves to `to_be_deleted/`; only the owner deletes it." | migration, deletion-rule | n |
| 5 | 59 | 2026-09-13 | agent | `.cnf/memories/project_memory.json` is machine-local runtime state, explicitly ignored | cnf | n |

### docs/REPOSITORY-BOUNDARY-INVENTORY-2026-09-12.md (2026-09-12)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5-6 | 2026-09-12 | agent | "Recommendations are migration guidance, not owner rulings about product scope." | status | n |
| 2 | 11-15 | 2026-09-12 | agent | Primary roots: Propria `fcf564e` (private `Cursedpotential/propria`); Consignatio `fa4f249`; Probata `99941cc` (1,046 commits) | inventory | n |
| 3 | 19-29 | 2026-09-12 | agent | Nested repo dispositions: Xplorer fork private-remote writable/public remotes fetch-only; repair-tool-kit worktree "never import as a second repository"; SBV gitlink dirty `platform-sync` 6927a23; Timesketch "controlled vendor/dependency pending provenance review"; Vestigia/TraceIQ 2,085 changes | inventory, boundaries | y (Vestigia, Xplorer) |
| 4 | 39-41 | 2026-09-12 | agent | "Root database snapshots, scan databases, patches, worktrees, agent stores, credentials, caches, and generated logs are explicitly ignored. They remain local and are not monorepo source." | git-ignore | n |

