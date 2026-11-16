# F1 Metadata/P1 frontend receipt

Codex · GPT-6.1 Sol · 2026-11-16. Frontend source increment, not deployed or owner-accepted. Backend gaps/deployments remain coordinator-owned (Micah taking over Claude's role during rate limit; donor Engram20). Dawarich parked.

## Result

Metadata now reads actual pending reviews through the unified API, filtered by selected-container package membership. Compact view is read-only. Expanded view stages per-file field approval/correction/relevance and explicitly sends one P1 decision. Existing shared controls/pw tokens are used; retained Metadata fields remain underneath an independent review mount.

Drafts belong to a package. Per-file source/proposal/revision/workflow are nested within that package's tab-storage record. Original JSON values, identifier targets, full names and source basis remain intact. Polling does not reset drafts. Frozen request body/key is saved before POST; save failure prevents sending. Stored-send failure retries its ID without a replacement body. Ambiguous attempts retain the same key after reload; prior files' references remain independently recoverable. This is browser-tab recovery, not a new server store or cross-device draft claim.

Refetch before initial Send checks actual package membership and exact file/P1 revision. Rejections and known first-attempt pre-storage refusals have explicit correction paths; later authorization refusals cannot erase an ambiguous/stored attempt. Applied500 remains applied. Readback displays actual accepted field names/corrections/relevance/actor/time, never calls a local draft a merged server metadata snapshot. Current new revision cannot inherit an old workflow's receipt.

Source-derived types are centralized and cited in review-client.ts; G3 annotation and URGENT-TODO row concern missing OpenAPI requestBody schemas, not placeholder HTTP functionality.

## Verification

Hostovh-files,existingdevbox6a54ca90b877(`devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913`),kasm-user,Node22.23.5/npm10.9.9. Base534855f85; exact uncommitted F1 files transferred separately. F0 source/dependency installation reused only inside the VPS; no workstation execution/new containers/services.

Initial check lane `/home/kasm-user/work/codex-f1-20261116-01a1e504`; recovery check lane `codex-f1-final-20261116-01a1e504`; final identity-guard check lane `codex-f1-release-20261116-01a1e504`. Each retains SOURCE_REV,source hashes,results.csv,logs. Final source hash/readback and release-check outcome are appended before landing.

|Check / exit|State|Evidence / limitation|
|---|---|---|
|Focused lint|checked in existing VPS devbox,exit0|Initial and recovery snapshots; release check also0|
|TypeScript/Vite build|checked in existing VPS devbox,exit0|Final release snapshot checked after all reported identity/retry corrections|
|Full lint|failed,baseline unchanged|2existing consolidation errors,47warnings; F0 has same failures|
|Existing smoke|failed,baseline unchanged|295pass1fail8skip/304; same approved-token projection mismatch as F0|
|Storybook|checked in existing VPS devbox,exit0|Initial and recovery snapshot|
|Compact/expanded mounting with real API|checked in VPS Chrome on built initial artifact|Actual pending GET200empty; membershipGET200; bothreviewinstances mount; no runtime errors or overflow1920/1920|
|Independent retained-output availability|checked in preview|Expanded review resolves while retained-context reader still Loading|
|Populated P1 proposal/field parity|blocked: actual E1 P1 run|Live pending returnedruns:[]; no synthetic proposal fabricated|
|Ticks/corrections/body captured through live UI|built,not checked|No populated file available; no ordinary decision sent|
|Agent403 ordinary Send|blocked: G4configuration confirmation and real run|Agent never pressed Send as Matt|
|Success/reload/applied values|built,not checked|Needs actual owner decision,backend read routes deployment and real file|
|Two-tab stale/retry/reload recovery|source reviewed,built;not checked live|No real run advanced; all independent review findings retained and addressed in source|
|Matt's own acceptance|waiting on Matt after coordinator deploy/run|Not claimed by source/build/API checks|
|Purge/test IDs|not applicable|No test workflows,case rows,decisions or promotions created|

Preview evidence `/home/kasm-user/work/codex-f1-browser-20261116-01a1e504/f1-browser.json`,f1-overview.png,f1-metadata.png. Real live API bytes were proxied without substitutes; all application writes blocked. Initial browser snapshot predates final recovery guard changes; final preview is recorded separately after final build.

Final release preview19:12:58Z–19:13:01Z: `/home/kasm-user/work/codex-f1-browser-release-20261116-01a1e504/f1-browser.json`. Both compact/expanded read actual pending200empty; membership200; zero runtime errors/blocked mutations; width/scroll1920/1920. Retained reader was still loading at capture. This proves review availability independent of that read, not completed retained-reader latency or populated review behavior.

All six local source hashes matched the independently read VPS tested-files.sha256 before landing:

|Source suffix|SHA256|
|---|---|
|lib/review-client.ts|fb6020d1b11cafb746deaddf227491ecf09c503cf7a1b7f27bed50202aa44458|
|lib/intake-client.ts|477d6f386b6f945e9447073edbbb3ab14950b71be34693067134806bfe92893e|
|components/review/use-package-reviews.ts|5778a5f304010f200c6d4bf70f6405f563e25b417264002df624450c09051034|
|components/review/review-relevance.tsx|c88acf9f0553d6c1fba9e7728370ed9d686999d920a68345e3c928d32dee6334|
|components/review/metadata-decision.tsx|63fc1814bd4135ffd270fddb82f20bddeb7c708e0f23fcfb24ece30eb87d9580|
|app/unit-workspace/retained-context.tsx|63c153975e31222137dbd606d7534a3db86a911c70d8ff75f5a4947aab5d2473|

Independent source reports: [F1 backend contracts](../planning/workspace-code-donor-review-20261116/RESEARCH-F1-BACKEND-CONTRACTS.md),[UI map](../planning/workspace-code-donor-review-20261116/RESEARCH-F1-UI-MAP.md),[both code/recovery reviews and root disposition](../planning/workspace-code-donor-review-20261116/RESEARCH-F1-CODE-REVIEW.md). Source review is not proof of browser recovery or owner acceptance.

## Coordinator prerequisites

Confirm actual chatgpt E1 workflow ID; none assumed. Deploy current API/worker source and confirm Matt's owner subjects before ordinary delivery tests. Signed-in read success alone does not establish owner capability. Server still lacks package-run history and unapplied-decision listing; known URL/package-tab references supply bounded recovery only. Accepted-as-proposed original values are not duplicated in decision payload once proposal disappears. Relevance wire currently stores a flag; no unsupported claim of completed analysis promotion/reversible hiding.

Agent-added choices: native sessionStorage supplies tab recovery per package/file; URL retains shareable last-selected run/file/receipt, while independent file drafts remain in their package record. Prior draft snapshots are retained on explicit reconciliation. No additional service, styling system or backend route introduced. Source review found essential custom decision coordination; layout/controls/query/router behavior reuse existing code.
