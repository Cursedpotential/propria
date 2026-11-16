# Workspace code and donor review — task list

Date: 2026-11-16. Responsible: Codex `/root`, chat `01a1e504-2443-74e2-bf4c-3c57a81257b0`.
Scope: completed research increment, followed by owner-authorized frontend wiring. Claude owns backend gaps and every deployment. Dawarich is deferred for later discussion.

Owner request: analyze entry points, chosen donors, cards and backend outputs; fit cards to code and the existing design system. Owner clarification at 11:34 EST: some donors may provide inspiration or direction; avoid as much hand-rolled code as possible. This clarification governs the recommendations; transplantation is not required for every donor.

| Task | Status | Evidence / completion condition |
|---|---|---|
| Read current owner decisions and design authority | Complete for bounded source review | Engram donor conversation read in full; approved workspace-system, latest local rules and active `--pw-*` source checked; full historical transcript audit not claimed |
| Pull Unity platform function index before code review | Complete, live readback | ovh-files helper reported Propria c88add8a8, 86,666 entries and 442,973 lexical/Temporal-name call edges, indexed 2026-11-16T16:13:38Z |
| Review chosen donors and reuse cost | Complete, source checked | Research donor audit supplied pins, runtime/Storybook consumers and missing capability boundaries; no new product runtime acceptance |
| Trace backend entry points and generated data | Complete, source checked | Research backend audit traced current app mounts, canonical selection, overview, P1/P2/P3 contracts and candidate integration defects |
| Trace frontend routes, cards, state and design tokens | Complete, source checked | Current page/state/summary/reader/retained-context inspected. Image tools did not finish opening reference PNG; no fresh pixel comparison |
| Inspect sibling historical resources for inspiration | Complete, bounded private scan | Research historical audit inspected safe source/schema/design references; no original contents copied into this report, Git or Engram |
| Recommend card changes and linked expanded views | Complete as a proposal | REVIEW.md maps each domain's real data to established display patterns, existing selection/navigation and minimal custom code |
| Prepare reviewable visual and source-linked handoff | Research written and source read back | REVIEW.md includes navigation/source-flow Mermaid; HANDOFF.md routes the active frontend/backend split |
| Record owner clarification and findings in Engram, read back | Research commit and ownership publication saved/read back through19;13:25 clarification saved | conv_ijQJ3txhfp5dMcu3t5Sov;14 frontend/backend assignment,17 pushed research,18–19 package-owned drafts,20 case data allowed in chat |
| Review primary documentation for all registered donors and later additions | Research delivered with explicit depth/identity limits | DONORS-001-025.md,026-085.md,086-127.md cover127rows; REGISTER-152-SUPPLEMENT.md maps25later rows; DONOR-BOUNDARIES.md adds later UI kits/plugins. Partial/inaccessible documentation is explicit, not claimed fully read |
| Compare Dawarich with Propria in both integration directions | Research delivered; integration deferred by owner12:47EST | Actual clone atf6b79c9b826f1d1e1ff7e0e3d7d1b252084dddfe; DAWARICH-COMPATIBILITY.md. No install/start/import/deploy |
| Preserve all Research source reports and analysis | Initial reports committed50614744d; frontend follow-up reports written for next commit | RESEARCH-F0-OWNERSHIP.md, RESEARCH-F1-UI-MAP.md, RESEARCH-F1-BACKEND-CONTRACTS.md preserve follow-up source analysis and discrepancies |
| Commit reports and send Claude A2A handoff | Research committed/pushed; bridge task WORKING, no peer acknowledgment yet | Report50614744d, merged/pushed534855f85. Peer1992/task01a1e586-ac19-7c55-a8f5-45d2bcd50c5c verified WORKING |
| F0 baseline, ownership and live read-only screen/API check | Recorded; existing failures and limited browser readiness explicit | docs/receipts/2026-11-16-codex-frontend-F0.md. Devbox build/Storybook pass; lint2existing errors; complete-input smoke295pass1token mismatch8skip.12expanded captures retained; pending200 empty |
| Package-owned drafts, owner13:18 correction | Required, implementation pending live check | Package anchors drafts and source/file/revision; workflow is delivery context. Preserve work-product attribution as well as form drafts |
| F1 Metadata/P1 frontend | Starting source implementation after recorded F0; populated live check blocked | Actual new readback route source known; deployed schema snapshot lacks it; no active E1 P1 run found. No backend edits/deploys by Codex |
| F2 Context and Chunks/P2 frontend | Stage-state eligible; plan reader exists in source, deployment/live plan pending | codex-frontend/F2-context-chunks.md; no invented route, P2 creation/release only by owner |
| F3 Claims/P3 frontend | Prerequisite check pending; do not fabricate absent Brain reads | codex-frontend/F3-claims-knowledge.md |
| F4 work-product frontend views | Prerequisite check pending; actual Brain view contracts required | codex-frontend/F4-work-product-views.md |
| Deployments and final owner acceptance | Claude owns deployments; acceptance pending real flows | Codex reports ready-to-deploy per card with devbox proof; no deployment by this lane |

Preflight limitations: CCC semantic search returned its protected-run guard error; the guard was left intact. Memsearch connector returned an internal error. Docstore related-update query returned partial literal-match coverage. These failures are research coverage limits, not permission to change the services. The shared checkout has concurrent donor/reader/backend changes and is being inspected without taking them over.
