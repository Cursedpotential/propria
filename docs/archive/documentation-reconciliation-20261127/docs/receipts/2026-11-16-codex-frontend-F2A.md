# F2A per-file Activity frontend receipt

Codex · GPT-6.1 Sol · 2026-11-16. Basec295d041b plus exact F2A edits. Source ready for coordinator deployment; actual E1 states not live accepted. Claude/Micah retain backend/deployment ownership.

Container-bound Activity now reads actual package process runs independently from the retained-context overview. It lists all reported members, including legacy rows without E1 file_key. New stage takes precedence over legacy parse step; actual pause/revision/wait/decision IDs and errors remain visible. Verified parsing does not finish E1; Brain-off and review pauses are held/waiting, not active work. Closed mixed held/error runs retain the held count. Missing run discovery says No identified process run instead of inferring completed work.

The existing PackageProcessMembers table is reused in Activity and the existing process panel; source links, format, route, counts and B2 version remain. A shared pure wait formatter also serves Metadata. No start/decision/adoption or other mutation is introduced on Activity.

## Existing VPS verification

Hostovh-files;devbox6a54ca90b877(`devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913`);userkasm-user;Node22.23.5/npm10.9.9. Check lanes `/home/kasm-user/work/codex-f2a-20261116-01a1e504` and final `codex-f2a-release-20261116-01a1e504`. Exact archive+uncommitted edits transferred; F0 installed dependencies reused only in the devbox. Each lane retains source/hash/check logs.

|Check/exit|Observed state|Proof/limit|
|---|---|---|
|Focused lint|checked,exit0|Final five-file release check|
|TypeScript/Vite|checked,exit0|Final five-file release check|
|Existing full smoke|baseline failure unchanged|295pass1token projection mismatch8skip/304 in preceding full F2A check|
|Storybook|checked,exit0|Preceding full F2A check|
|No identified run|checked with real API|Built artifact,pending200empty,no URL run: explicit No identified process run|
|Legacy file/stage preservation|checked with real API|Known products workflow200,one real member,verified fallback,225records,4contextwindows,61workrevisions|
|Source identity/navigation|checked with real API|Link pins match actual package,occurrence,version,generation; navigation opens Context Reader; sourceGET200 and generationGET200|
|Independent Activity availability|checked in browser|Activity uses progress independently from retained overview|
|Runtime/layout|checked in browser|Zero runtime errors;1920/1920width/scroll;all appwritesblocked|
|E1 awaiting_metadata/awaiting_chunks/held|built,not checked live|No actual E1 run identified; no synthetic progress supplied|
|Owner acceptance/deployment|pending coordinator/Matt|No deployment or ordinary case decision by this lane|

Actual Chrome evidence19:31:09Z–19:31:16Z: `/home/kasm-user/work/codex-f2a-browser-release-20261116-01a1e504/f2a-browser.json`,f2a-overview.png,f2a-activity.png,f2a-source.png. A built snapshot proxied real authenticated API status/body with no substitutes. Source navigation establishes the correct reader/identity, not complete message-list or whole-original-byte acceptance.

All five local source hashes matched independently read devbox tested-files.sha256:

|Source suffix|SHA256|
|---|---|
|components/review/package-activity.tsx|fee58647ad03edffcee74558941a3938df630a0213ec07dd4d1cb73e59233e8f|
|components/review/review-time.ts|3cff6c292c608da0ad644c231873f2c0499b8645e69a0d0854bdd3a9bdba7c0f|
|components/review/metadata-decision.tsx|39cd2dad4c4afcbcba9ccc0ff6e1b954bb0d37e52911e65d90a8c46557531451|
|components/intake/package-process-panel.tsx|af1c57b9e3f7192dcd59d24a62810f3fbad19d75bb0215904c72643cdd3c02cb|
|app/unit-workspace/retained-context.tsx|afe087fa1758b1e172d41758961165ba87d0e2c1c9cf6431f5c678286d84373a|

Independent review and all findings/dispositions: [F2A source review](../planning/workspace-code-donor-review-20261116/RESEARCH-F2A-CODE-REVIEW.md). Known backend limit remains absence of a durable package-run list; existing workflow URL pins and actual pending runs identify reads. No route invented.
