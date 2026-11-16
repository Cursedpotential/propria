# F0 frontend baseline and deployed workspace audit

Codex · GPT-6.1 Sol · 2026-11-16. Chat01a1e504-2443-74e2-bf4c-3c57a81257b0. Source534855f852068b2f69e3024d6475975669621d4e; no product source changes in F0. Claude owns backend/deployment. Dawarich is parked.

Host ovh-files(100.91.190.107), existing devbox `devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913`, container6a54ca90b877, imageprobata-devbox:latest; execution userkasm-user,Node22.23.5/npm10.9.9. Local isolated source is `_worktrees/codex-frontend-20261116`. Git archive transferred source only; no secrets/corpus/node_modules. Existing services only.

Baseline lane: `/home/kasm-user/work/codex-f0-20261116-01a1e504-534855f85-cache2`. Logs retained under logs/; SOURCE_REV and baseline.csv record revision and exit codes. Initial lane without cache2 failed npm ci due shared root-owned npm cache. The retry used task-local npm_config_cache and did not chown shared state.

| Check | Observed result | First failure / evidence |
|---|---|---|
|npm ci|checked live,exit0 with isolated cache|Initial attempt EACCES recorded separately|
|npm run lint|failed,exit1|49 problems:2errors47warnings. Existing consolidation.tsx48 set-state-in-effect,88 eqeqeq|
|npm run build|checked live,exit0|Existing chunk-size warning; logs/build.log|
|npm run smoke|failed,exit1|Initial transfer omitted design tokens.css. Same-revision token file supplied; full command rerun still295pass1fail8skip/304: app token projection differs from approved tokens, navigation32px vs47px,sidebar164px vs182px. logs/smoke-complete-input.log|
|npm run build-storybook|checked live,exit0|logs/build-storybook.log|
|Legacy opt-in matter-flow browser harness|blocked as live acceptance|It uses synthetic backend fixtures. Later real-data assignment governs; not executed as acceptance|
|Real deployed overview and12 expanded destinations|checked live for navigation/capture, limited readiness|Two audit selector mistakes(messages/gps vs actualviewer/geo) corrected in supplemental run. No product fix|
|Pixel-level comparison with approved PNG|built,captures retained;not checked|No claim that screenshot capture establishes visual parity|

Index pull on ovh-files: review --limit20,indexc88add8a8,plugins368560f18,indexed16:13:38Z,86,666entries442,973edges. Older than source; direct source inspection used. Full card/history/concurrency analysis is in [Research ownership](../planning/workspace-code-donor-review-20261116/RESEARCH-F0-OWNERSHIP.md). Backend and UI child reports are preserved beside it.

## Read-only deployed observations

URL `https://workbench.tilapia-skilift.ts.net/workspace?container=ctr_b13dad3e16caf1f2af7e7d6d6632b8f1`; existing devbox Keycloak client-credentials identity, token scoped to same origin. No decision, chat message, processing start, adoption or promotion was sent. Browser interception blocked every application non-GET/HEAD/OPTIONS request.

Screenshots/JSON remain on VPS under `/home/kasm-user/work/codex-f0-browser-20261116-01a1e504/` and supplemental `codex-f0-browser-extra-20261116-01a1e504/`. Overview shell+3second settling capture4.689s(first),4.420s(second). Card navigation+fixed1.8second settling captures1.921–2.068s; these are capture timings, not complete network-ready latency measurements. Sources still showed Loading and Graph still showed engine loading at capture; no claim those views finished.

| Surface | Screenshot | Observed state / UI breach |
|---|---|---|
|Overview|overview.png|12cards; retained Metadata217messages/4AI conversations while Messages says not parsed. Disabled topbar Search/Review/Export and sidebar Help remain source-defined|
|Sources|package.png|Real organization/membership controls; loading at fixed capture. Explanatory paragraphs remain outside F1 scope|
|Metadata|metadata.png|Retained counts only, no P1. Add review independently above counts|
|Provenance|provenance.png|Exact retained-generation/source/created-work links; no P1 receipt yet|
|Messages|supplement/viewer.png|Requires exact source version; container selection alone not enough|
|Agent Chat|chat.png|Actual composer/model surface; existing compact exception preserved; no message sent|
|Knowledge|chunks.png|Tabs exist; Completed not-connected message and Proposed unbound. Source page307–311|
|Timeline|timeline.png|Retained event-candidate count and explanatory text; source retained-context53–57|
|GPS|supplement/geo.png|Katrina Kinzel export appears while chatgpt selected: scope binding to reconcile in Geo lane. Audit blocked read-style Geo POST query and Chrome WebGL failed, so map/data-query usability not established|
|Graph|graph.png|Engine loading / select-source state; compact not-wired messaging stale relative to retained context|
|Claims|claims.png|Retained source-account/assertion counts, not P3 review; explanatory paragraph remains|
|Activity|workflow.png|Static adopted/parsed/works/chunking/analysis stages; No chunking receipt remains; F2A should use actual E1 per-file state|
|Audio/Video|media.png|Not-wired/explanatory fallback, no result inferred|

Code UI breaches: `page.tsx:190–208` disabled global controls; heading/detail prose; `workspace-summary.tsx:416–417` not-wired prose; `retained-context.tsx:45–57` static stages and explanatory text. Fix only the assigned card's behavior in its increment; preserve source/type identity and other ownership.

## API and schema reads

|Read|Status / actual result|
|---|---|
|GET /api/review/pending|200,runs:[],truncated:false. First6.622s,second67ms; no running E1 review found|
|Legacy transport workflow a3f6fb14…|200,completed,one member,legacy fields,no E1 stage/pause|
|Legacy products workflow6150a1df…|200,completed,one member,context_products present,no E1 stage/pause|
|GET /openapi.json|200,OpenAPI3.1.0. Three review decision POSTs have no requestBody. No type generator in package.json. New chunk-plan/decision GETs are in inspected source but absent from this deployed schema snapshot|

Legacy exact workflow IDs are in [live readback](../planning/intermediate-intelligence-20261113/LIVE-READBACK-20261114.md). Full API responses remain in private VPS receipt; this document records behavior and field identity.

## Ready-to-build boundary

F1 can be source-built against actual contracts; populated live acceptance is blocked by a running E1 P1 file, current worker/API deployment and owner-subject configuration confirmation. Never press ordinary Send as Matt from the agent browser. There is no browser can_decide projection or durable package run list; preserve known package workflow URL pins and report those limits. Source-built G1/G2 do not establish deployment.

Matt13:18: drafts are tied to a package. Package anchors draft identity and source/revision; workflow is delivery context. Matt13:25 explicitly permits case data in chat/transcript; inspection is allowed with full names. This does not authorize private originals in Git. A diagnostic output was initially rejected by automatic review, then a bounded screen-text read succeeded after that explicit clarification. No file was deleted and no app mutation/test data was created.
