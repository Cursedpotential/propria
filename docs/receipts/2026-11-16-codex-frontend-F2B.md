# F2B Proposed chunk review frontend receipt

Codex · GPT-6.1 Sol · 2026-11-16. Source base `305347b78` plus exact F2B edits. Source is ready for the coordinator's deployment and populated E1 acceptance. Claude/Micah retain backend and deployment ownership. Codex has not deployed this increment or submitted an ordinary owner decision.

Knowledge → Proposed now reads the actual immutable P2 plan, shows its chunk/segment geometry and recorded labels using the existing RAGFlow result cards, and links each whole source turn through exact package/occurrence/version/generation/conversation/ordinal pins. Plan metadata bypasses RAGFlow's text extractor; no reconstructed chunk text or substring highlighting is claimed. Completed remains the existing retained-output destination.

Each package owns its per-file P2 drafts. Plan revision, frozen request body/key, stored decision and prior revisions stay inside that package/file record. P1 and P2 share storage mechanics with separate unchanged phase contracts. A failed persistence write blocks POST. Retries retain the original delivery identity and remain available when reading an old plan fails. Creating a new decision requires a current matching pending file, membership and plan. Rechunking starts a new unapproved revision without discarding the previous decision.

Boundary choices send `approve:false` and rely on the backend's new-plan applied/refused history. Non-boundary speaker/date/conversation-label/relevance choices require explicit approval and remain attributed stored decisions displayed separately from the immutable plan. No claim is made that the original labels, source bytes or original aggregates changed. Assistant speaker edits, mixed-role identifier renaming and undefined created-work controls are excluded. Relevance readback does not establish analysis promotion or reversible hiding.

## Exact-source VPS checks

Host `ovh-files` (`100.91.190.107`), existing devbox `6a54ca90b877` / `devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913`, user `kasm-user`, Node `22.23.5`, npm `10.9.9`. Final lane: `/home/kasm-user/work/codex-f2b-final-20261116-01a1e504`. The committed base archive and intended uncommitted source were transferred with monorepo paths; existing devbox dependencies were reused. Nothing ran on the owner's workstation except source inspection/editing, Git and transfer/orchestration.

| Check | Observed result | Limit |
|---|---|---|
| Focused lint | Exit 0 | Two existing refresh warnings in workspace-summary |
| Seven pure production-model checks | 7 passed, exit 0 | Ordered boundaries, explicit approval, assistant protection, target validation, date semantics and strict payload/pin checks; no HTTP mocks or case-workflow fixtures |
| TypeScript and Vite | Exit 0 | Exact final source |
| Storybook build | Exit 0 | Exact final source |
| Global lint | Exit 1; same 2 existing errors and 47 warnings | Existing consolidation `set-state-in-effect` and `eqeqeq`; not repaired or suppressed here |
| Full smoke suite | 302 passed, 1 failed, 8 skipped / 311 | Same existing navigation/sidebar token-projection failure; seven added model checks pass |
| Real-API compact and expanded navigation | Passed | Actual empty queue only |
| Metadata after shared storage refactor | Passed in real-API browser | Empty P1 state, not populated recovery |
| Populated P2 edits/Send/reload/rechunk/readback | Blocked by missing actual pending E1 file | No synthetic plan, owner decision or start was supplied |
| Deployment and owner acceptance | Pending coordinator/Matt | A build or source commit does not establish either |

Actual Chrome evidence: `2026-11-16T20:30:41.192Z`–`20:30:43.861Z`, `/home/kasm-user/work/codex-f2b-browser-verified-20261116-01a1e504/f2b-browser.json`, `f2b-overview.png`, `f2b-proposed.png`. The exact built dist was served on devbox loopback and proxied real authenticated APIs, preserving status/body. All application writes were blocked. Membership and pending reads returned 200. Compact chunk review opened Knowledge → Proposed with the actual empty state; Completed was selectable; Metadata opened with its actual empty state after returning to overview. No runtime errors, no blocked application writes attempted, width/scroll both 1920.

The initial browser attempt timed out on Knowledge because the audit expression had an incorrectly escaped selector. Its failure DOM showed the correct Knowledge/Completed screen and no runtime errors. The audit selector was corrected and rerun against the identical build. Both initial receipts remain on the devbox; no application source change was needed for that failure. A separate actual pending read at `20:22:46Z` returned `runs:[]`, `truncated:false`.

The original build caught an undefined `containerId` in the new mount; it was fixed to `props.containerId` before the final checks. Source review also caught off-page selection, incomplete-queue messaging, weak P2 map validation and plan-dependent retry controls. All findings and all three agents' analysis are retained in [the F2B code review](../planning/workspace-code-donor-review-20261116/RESEARCH-F2B-CODE-REVIEW.md).

## Source identity

All ten local source hashes matched the independently read final devbox `tested-files.sha256` before landing. Paths below are relative to `modules/Probata/probata/modules/workbench/web/`.

| Source | SHA256 |
|---|---|
| src/components/review/use-package-review-drafts.ts | 7bfa374a3dba34613d69d7212c715a3d809761a1deb20d9bf06abfb608bf8e6f |
| src/components/review/metadata-decision.tsx | 2c6ac216f2b6c1b1f147b58ae14b286d9bdaae6d6e30c8ccf81df9ad465cd1e3 |
| src/components/review/chunk-review-model.ts | 41cd96bb2790b3634037ef4c5d08ae80c7211b6edacfa3090d4ac79058dd80e5 |
| src/components/review/chunk-decision.tsx | 735b115c6dd5c3049597d8690ca0381b79cbcb149fc935abe053bf3cc9b4b610 |
| src/lib/review-client.ts | 5f4439dcdf0a1aae30a90cba76fecc8265a6ef97f74a8befbd068971a4872c39 |
| src/platform-ui/donors/ragflow/chunk-results.tsx | 71c5589ba9efe461371521dbf5e48642bb41d03ef5647825a092c729e4a04974 |
| src/platform-ui/donors/ragflow/UPSTREAM.json | 11443b9e15383569828ffad15ac83f031833f4c49a8199186e75dbe27293cc58 |
| src/app/unit-workspace/page.tsx | d2a628b4b0bb3657714a77dd99c1d30b3d7b487538d473c5fb203ff116d4fa5d |
| src/app/unit-workspace/workspace-summary.tsx | a3a9f06578ef9f090f3a2a40c9497f7d3198abc12914334de5cc762494ed94f5 |
| smoke/chunk-review.contract.test.mjs | 0a5f17f2015752e1dad35329fe0d51500b1b44aa964965b1f4491b2c732f6ecf |

## Remaining backend and live prerequisites

The existing G3 type-generation gap now covers P1 and P2: routes manually parse requests, so deployed OpenAPI does not supply request-body schemas. The client uses real HTTP and source-cited manual types; the existing urgent TODO records generation as pending backend schemas. No endpoint or backend service was invented for this card.

A real E1 run, configured owner authorization, deployed plan/decision reads and an actual P2 pending file are required to check populated edits, ambiguous retries, reload, stale revisions, refusal history and owner acceptance. Exact chunk-text preview would need a server projection; whole source-turn links implement the current contract. Created-work correction target/value validation and actual Brain S3c/S4/S5 consumers remain backend gaps.

F3 still needs Platform held-candidate/Conflicts reads and exact batch-to-Brain IDs. F4 still needs the B11 work-product row/horizon contracts and committed P3 data. Existing routes and old summaries do not fill those gaps. Their source analysis remains in [F2–F4 readiness](../planning/workspace-code-donor-review-20261116/RESEARCH-F2-READINESS.md).
