
### docs/ROOT-SOURCE-RECONCILIATION-2026-09-20.md (2026-09-20)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3-4 | 2026-09-20 | owner (per doc "the owner's partial structure move and instruction to merge, push, and leave the repositories clean") | source preservation and Git routing receipt | git-boundary | n |
| 2 | 8-13 | 2026-09-20 | agent | Propria tracks shared governance, `modules/FL-MCP/`, moved `scripts/` and `plugins/`; "The Docstore registry keeps its existing `docs/` junction roots and stable canonical prefixes. Registry path configuration is not ingestion or deployment proof." | ownership, docstore | n |
| 3 | 32-38 | 2026-09-20 | agent | "This root snapshot preserves the moved edits; it is not an assertion that all root copies supersede the integrated Probata implementations." Reconcile 41 differing paths, classify 9 root-only; "Do not copy either tree wholesale onto the other." (212 equal / 41 differ / 9 root-only of 262) | reconciliation | n |
| 4 | 45-56 | 2026-09-20 | agent | All 106 `FL-MCP/` to `modules/FL-MCP/` renames identical blob IDs; `docs/.docstore/` credential backups excluded as entire runtime directory; scratch helpers moved to `to_be_deleted/root-clean-20260920/scripts/`; "No file was permanently deleted." | preservation | n |
| 5 | 63-73 | 2026-09-20 | agent | Root Docstore control snapshot: 284 passed, 1 skipped, 8 failed (service-port registry and worker Dockerfile retained in Probata; project-registry/handoff fixture mismatches) "recorded, not hidden"; no deployment | test-status | n |

### docs/STORAGE-RECLAIM-AUDIT-2026-09-13.md (2026-09-13)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3-4 | 2026-09-13 | agent | "No file was permanently deleted." rebuildable caches (.venv, node_modules, .mypy_cache, dist, __pycache__) moved to `to_be_deleted/storage-reclaim-20260913` (1,018,480,118 bytes) | disk, quarantine | n |
| 2 | 32-34 | 2026-09-13 | agent | `node_modules` under `unified-operator-surface` retained because "Git proved that their native binaries are tracked" | disk | n |
| 3 | 77-83 | 2026-09-13 | agent | "Moving caches into quarantine does not itself free disk space. ... Deleting that folder permanently is an owner action." Do not sum parent and nested quarantine byte counts | disk, deletion-rule | n |
| 4 | 42-51 | 2026-09-13 | agent | Existing owner-deletable quarantine roots (typi 3.6 GB, Propria/to_be_deleted 1.28 GB etc.) retained without content inspection | disk | n |

### docs/SURFACE-DESIGN-ADOPTION-REGISTER-2026-09-12.md (2026-09-12; later annotations)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5 | 2026-09-12 | agent | "Status: OPEN - the shared contract/package is verified and imported; product adoption is not assigned." Canonical package `design-contract/` (was `resources/design/` until 2026-09-18) pinned at source commit `c6da141` | design-contract | n |
| 2 | 11 | 2026-09-12 | agent | "Chat status, an active process, a generated sample, or a local build is not completion." | acceptance, status-vocab | n |
| 3 | 15-20 | 2026-09-12 | agent | Dependency order: keep package durable; one owner per product lane; "Vendor a pinned package copy into each product repository; never add a relative runtime dependency on the Propria router directory."; cross-surface reconciliation; "Do not turn a cross-surface design review into a bundled release." | design-contract | n |
| 4 | 26-33 | 2026-09-12 | agent | Work register SDA-00..SDA-07 with acceptance gates (SDA-00 verified: 15-file package incl. authoritative `tokens.json`, `npm.cmd run verify`; SDA-01 Probata Evidence Operations Desk + Advanced/gated Modular Service Cockpit; SDA-02 Intake; SDA-03 advocatio Legal Workdesk; SDA-04 Family Court Console; SDA-05 cross-surface; SDA-06 authenticated proxy; SDA-07 per-product release) | register, acceptance | n |
| 5 | 27 | 2026-09-12 | agent | SDA-01 gate: "explicit TEST DATA/REAL MATTERS selector and selected matter ... Scope switches must clear or refresh every matter-bound selection, preview, record, chunk, receipt and action"; General/Advanced independent of theme and Advanced gated | probata-ui, matter-selector | n |
| 6 | 28 | 2026-09-12 | agent | SDA-02: Xplorer "sorts, organizes, compares and deduplicates vault material. Its adjacent preview/chat may use only ephemeral, in-app selected file/group metadata. Evidence-candidate review remains a separate stage-two surface." | intake, xplorer | y (Xplorer) |
| 7 | 32 | 2026-09-12 | agent | SDA-06: "Two lanes: enrolled owner systems retain unfettered total access through existing Tailscale routes exactly as-is; outside browsers use Traefik plus Authentik and receive only authorized human UIs. Cloudflare is DNS only: no Tunnel, Access, Worker or application-auth layer. Never publish APIs, workers, databases, tool runtime/gateway, storage bridges, credentials or native/Tauri command surfaces." Per-surface proofs required (DNS/TLS, unauthenticated redirect, approved-user login, page/asset/WebSocket, bypass resistance, logout/expiry, unchanged Tailscale) | access, public-proxy | y (Authentik) |
| 8 | 35-39 | 2026-09-12 | agent | Assignment rule: assignee is "a named task or owner with explicit repository scope. ... Process existence, an idle historical task, or a suggestion that a task 'could' do it is not assignment."; "preserve the prior entry and add the successor; do not silently erase history." | process | n |
| 9 | 43-49 | 2026-09-12 | agent | "`tokens.json` is the only editable token source. Do not hand-edit generated `tokens.css`."; run `npm.cmd run build:tokens` and `npm.cmd run verify`; "Centrally adjustable tokens do not authorize a shared runtime or framework migration."; "Contract/package verification is not adoption. Adoption is not browser parity. Browser parity is not deployment. Deployment is not authenticated live-workflow proof."; "Never permanently delete files. Quarantine removals under the owning repository's `to_be_deleted/`" | design-contract, acceptance | n |
| 10 | 53-55 | 2026-09-12 | agent | "The required Matter Selector is a safety boundary, not a preference. It must explicitly distinguish TEST DATA from REAL MATTERS ... prevent test data from being mistaken for or written into a real matter" | matter-selector, requirement | n |
| 11 | 59-63 | 2026-09-12 | agent | Authority boundaries: "Probata/PostgreSQL remains canonical for evidence, custody, governed review decisions, projection generations and receipts."; advocatio consumes issuer-verified, manifest-hashed, version-pinned `LegalSourcePackage` and cannot write evidence; Family Court Console separate from Legal Workdesk; Intake prepares source material, Xplorer selection state ephemeral; "Browser identifiers are navigation hints, never authorization. Every eventual cross-surface launch requires audience-bound, expiring, single-use exchange and authoritative server-side scope validation." | authority, security | y (Xplorer, old evidence-first custody) |

### docs/WS00-ROOT-REMOTE-RECONCILIATION-2026-09-23.md (2026-09-23)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7-9 | 2026-09-23 | agent | Root `main` 3aa3b198 pushed normally after proving remote tip ancestor; gitleaks 8.30.0 zero findings on outbound history; "No force update, child repository push, second history import, deployment, or source removal occurred." | git, history-scan | n |
| 2 | 11-28 | 2026-09-23 | agent | Boundary inventory table (Propria root, Consignatio, Intake Xplorer fork, build-kit, Legal-desktop, Probata, build crew, custom modules, SBV `platform-sync@4031c339`, Timesketch, Vestigia outer, TraceIQ rebuild) with HEAD, divergence, remote | git-boundary, inventory | y (Xplorer, Vestigia) |
| 3 | 41-45 | 2026-09-23 | agent | "No second source qualifies for import now." TraceIQ rebuild history 6 `generic-api-key` findings (held); Consignatio 6 and Legal-desktop 22 earlier findings held; later import must "re-pin the source, account for overlays, pass a full redacted history scan, use an isolated integration worktree, prove unsquashed ancestry and tree parity, and receive a separately bylined receipt." | import-gates | n |
| 4 | 49 | 2026-09-23 | agent | Acceptance identifiers `WS00-ACCEPT`, `AC-W-W01`, `AC-W-W30` "missing from the supplied acceptance ledger and are not marked passed." | acceptance | n |

### docs/WS00-XPLORER-HISTORY-IMPORT-2026-09-23.md (2026-09-23)

Whole file concerns Xplorer build-kit history import (Xplorer dead per brief): one row.

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | whole | 2026-09-23 | agent | Xplorer build-kit imported unsquashed to `modules/Consignatio/Intake/xplorer-copilot-buildkit/xplorer-copilot-buildkit` (merge 8266c0d8; source d0954e37); original repo moved intact to `modules/Consignatio/to_be_deleted/2026-09-23-ws00-xplorer-buildkit-pre-root-import`; "Only the owner may delete anything from `to_be_deleted`." | xplorer-import | y (Xplorer) |

