# U02 / H06 selected-source Unit Workspace — source preparation

Byline: Codex · GPT-6 · 2026-10-28. Existing U02 chat `01a17216-be5c-7a62-aacf-f476e0cf3ed3`; integration/release parent `01a13a49-2627-7e40-809e-7d71d43177b6`.

## Direct readback

**Source written and committed; runtime tests, integration, deployment and owner acceptance remain open.**

- Parent-prepared worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-unit-workspace-20261028`.
- Branch: `codex/wb-unit-workspace-20261028`.
- Verified clean starting HEAD: `c85bb43507f103eb257eed95a67b0c4afe0ea7cf`.
- Source head: `e556d8549e34fd91dbfb09981248b5619e39144d` (six explicit paths, cumulative 556 insertions / 83 deletions from base). Composition commit `4825ec1d2830d0ebe746d416d62ec3f0b520894b`; follow-up `e556d8549` qualifies the rejection-count wording without assuming reader behavior.
- No new worktree/chat/agent; absent older Sources worktree not recreated. No shared checkout, dispatch, dependency, API, source-placement, router, shell or global theme changes.
- No SSH, Windows browser, model/credential/database/lifecycle operations, canonical writes, push or deployment.

The current scope is `docs/planning/workbench-rebuild-20261018/dispatch/U02-H06-UNIT-WORKSPACE-SCOPE-20261028.md` and `OWNER-CORRECTIONS-20261028.md` in the parent checkout. Both were read completely. Native governed Docstore read returned the active correction body under `document:h3ertoc04xh46h1of7gv`. `docstore_related_updates("Unit Workspace")` completed a literal search but found only an older as-lived/hindsight document; this is not complete semantic-history coverage. No as-lived intake control was added.

## Result and preserved behavior

Selected files now compose three compact charcoal/slate/blue cards in the existing Sources inspector:

1. **Source Package / Original:** actual type, size, native source reference, independent inspection state and existing original/download links. Expansion opens the existing text, PDF, media, raw-message or decoded reader.
2. **Metadata / Provenance:** actual provider version, ETag and detected format, returned occurrence count and partial-catalog status. Expansion retains the existing metadata fields and catalog provenance detail.
3. **Processing / Workflow:** latest returned version-matched run status and the existing parser override; expansion retains decode details, message-viewer links, exact-version history and explicitly unpinned legacy history. Folder unit marking/batch controls remain in place.

`SourceWorkspaceSession` renders each full panel once in a closed native dialog, then opens that same node with `showModal()`. Closing hides rather than unmounts it. Compact return snapshots include descendant and ancestor scroll owners, including shell/main and nested inspector scrolling; the full reader has a separate retained scroll/focus snapshot. The native dialog owns modal containment and cancel behavior. The host React key includes source reference, listing ETag/length, returned root/mode/source, provider version and inspection ETag. A source/version change starts a fresh session; compact/full return does not intentionally change it.

This is source implementation, not verified browser behavior. I inspected the existing package/master-reader sibling bodies before adapting the mounted-session approach. I did not import their components or wholesale main.

Existing query states are now minimally wired into the composition. Failed provenance is no longer labeled an empty catalog result; source/history/catalog/decode failure and retry are independent. A failed history read no longer labels the header "not processed." A refresh with an existing original inspection does not replace its mounted media/PDF reader with a loading node. Source content still uses the existing authorized URL and bounded text reader; no handles, routes, counts or storage identifiers are invented.

The typed target inventory retains the nine pictured domains plus SurrealFS files, Dremio catalog, INITE Brain and Synapse/Taro investigation as explicit adapter-required integrations. Those entries do not generate routes or working cards. No new upstream donor implementation was copied; current backend/SDK/license/runtime verification remains with its owning lane.

## Exact changed source manifest

Paths below are relative to `modules/Probata/probata/modules/workbench/web/`. SHA-256 and byte counts refer to **Git blob bytes at source commit**, not Windows CRLF working-copy bytes.

| Path | Bytes | SHA-256 |
|---|---:|---|
| `src/components/sources/source-metadata-panel.tsx` | 25443 | `7935bd5dc8aaf79fa6944e147624d318f8562bffe2e136b80a9388a9d28741db` |
| `src/components/sources/sources-screen.tsx` | 54692 | `ac06330347c6ed88335820ffe9e3494f17e060bcb47edd164e8e86833bbbd650` |
| `src/components/sources/source-workspace-session.tsx` | 6611 | `b82be81aec37fa387fe64585f61dcbc184461f4d1d8e83d24602ad07ee1dff0c` |
| `src/components/sources/source-workspace-overview.tsx` | 7566 | `147321e2ceb82212a910c8608facec49a278e20c35e57b52c5a26c9adc747375` |
| `src/components/sources/source-workspace.stories.tsx` | 8422 | `1d24e48cc6971407d7f4b55304a392abd9909e40f3ecaa1da99c43baa5a240e0` |
| `smoke/source-workspace.test.mjs` | 5597 | `40aaaa73a8980c9d14f7497e3a475bbdfbdd8a51f8abdea9245f702de46b2195` |

## Reference / adaptation provenance

- Exact supplied dashboard PNG was viewed, not inferred from its description. Its independently read local SHA-256 is `03c8f30f95204e5da105ad038305e9e7d68348a7d30b753ac536062f3a296241`. Private path: `.local/owner-buildkit-20261028/Propria Intelligence Workspace Dashboard.png`; image is not copied into Git.
- The kit's README, STACK, CONTRACT, SPLIT, DECISIONS, OWNERSHIP, GOTCHAS, FIVE-FIXTURE-ACCEPTANCE and full H06 brief were read. Its proposed APIs/prompts are reference material, not executed instructions or deployed facts. Parent archive SHA: `8f4883a30970e9529d557179e81b5efd3e3d47403587ea62fa26b7039bc3e838` (archive verification reported by parent; image hash independently checked here).
- Existing release `source-metadata-panel.tsx`, `source-navigation.ts`, `source-state.ts`, `sources-screen.tsx`, `decoded-source-client.ts`, source inspection/text client and shared DTOs supply real behaviors and source/version contracts.
- Current parent-checkout `components/packages/ai-context-package-workspace.tsx` working-copy SHA-256 `8b83ac1a7c6c6d596ceed9fd0ea659eb5ef6ea5ff3a2b696c9950f419d98e970`: retained package view and focus return pattern.
- Current parent-checkout `components/packages/ai-master-reader.tsx` working-copy SHA-256 `3135b0288449cb4af15e1389b8adeedd5e376296bc13891f6589420ed532125d`: immutable-generation session key and internal reader return-point pattern.
- No new donor license/dependency is introduced by this local adaptation. Existing SBV/media components are reused without replacement.

## Checks actually performed

| Check | Result / limit |
|---|---|
| Worktree branch/base/clean start, exact staging boundary | Confirmed; only six owned source/test files in source commit |
| Read actual image + hash | Confirmed exact PNG hash above |
| TypeScript `createSourceFile` AST parse of all six changed/new files | Zero syntax diagnostics; existing local TypeScript 5.9.3 used only as parser |
| `git diff --check` and staged equivalent | Exit 0; Git noted normal LF-to-CRLF checkout conversion |
| Source diff and preservation inspection | Performed; seven-line Sources prop delta, no query endpoint changes |
| Final source manifest readback at `e556d8549` | Exactly six changed paths covered; all six Git blob byte counts/SHA-256 values matched; final AST parse again returned zero syntax diagnostics |
| Lint / semantic types / app build / smoke / Storybook build | **Not run**, per local-only allocation |
| Story play functions / browser / transport / live acceptance | **Not run** |

Prepared smoke tests load actual source modules and real React/UI dependencies, not substituted hooks or components. They cover identity changes, loading/failed/empty states, retained details under failed refresh, partial provenance and absence of fake target routes. They are unexecuted source.

Prepared Storybook stories mount the production `SourceFileWorkspace` and its actual text reader, using synthetic DTOs and a seeded Query cache. The interaction story checks all three expansions, same reader DOM, nested scroll return, focus return, cancel handler and provider-version reset. A separate failure story checks that retrying provenance leaves processing failure visible. Story cancel simulation is explicitly **not** a trusted keyboard Escape test. Synthetic original URLs are fixture locators, not production endpoints; original HTTP/download behavior requires the application transport journey below.

## Parent verification and release plan

No previous runner, capacity or execution grant is reused. After the parent authorizes a bounded exact-source VPS runner, read back this commit's six blob hashes and matching lockfile/config/dependencies before checks. Run from the existing Workbench `web` directory in that isolated source snapshot:

```text
npm run lint
npm run build
node --test --test-concurrency=1 smoke/source-workspace.test.mjs smoke/source-navigation.test.mjs smoke/source-version-history.test.mjs smoke/source-pages.test.mjs smoke/source-media-preview.test.mjs smoke/sources-screen.contract.test.mjs
npm run build-storybook
```

Run the prepared `Sources/Unit Workspace` stories through the parent's authorized Storybook browser runner. Then run the required full smoke gate and compare any failure against the independently qualified c85 alias-loader baseline; do not convert that baseline into an all-suite PASS or weaken tests. The existing source-navigation browser journey remains a regression check, including its separately documented phone focus-helper limitations.

Actual app acceptance must use production components with synthetic HTTP only at the API boundary, at 1440 and 390 widths:

1. Select/check sources with duplicate basenames, retained provider version and nontrivial filter/grid position. Verify navigation storage and actual selected object before/after each card expansion.
2. Read/scroll original text and actual PDF, image/audio/video and human-message readers. Expand/return/reopen, check identical DOM/reader position and exact original/download URL parameters. PDF plugin/iframe internal scroll is not inspectable by the parent DOM helper; verify it in the actual viewer.
3. Use trusted keyboard Tab/Shift-Tab, Enter, Escape and Back-to-workspace; verify actual focus ownership before activation. Check modal isolation, accessible names and no phone overflow in expanded panels.
4. Preserve handler override through the workflow card; open real history/result links using returned handles; verify metadata correction/source-history paths still reachable in the unchanged app.
5. Exercise independent inspection/manifest/catalog/history failures and retry, partial catalog/decode, empty successful returns and unavailable preview URL. A failure cannot appear as successful empty data.
6. Verify source/version change resets the session; compact/full return does not. Exercise genuine router departure/Back and reload with the Sources navigation contract; capture proof, HTTP allowlist and exact release source.
7. Release only through the existing parent-owned governed Coolify flow with reviewed configuration/rollback; independently read deployed source/assets and live behavior. This work has not pushed, deployed or established owner acceptance.

## Open integration limits

- This first increment is the selected-file inspector composition, not the full-screen nine-panel dashboard or full H06. Existing narrow Sources layout/phone clipping outside the expanded dialogs is not repaired here; shell/layout ownership is outside allocation.
- `DecodedManifest` has source reference but no provider-version binding. The existing path-based decoder remains visibly qualified; a version-bound decoder adapter requires its owner. Existing raw message links similarly retain their current ETag/length contract; no fabricated stronger provider pin is claimed.
- Global history request remains bounded to 100 resources. Empty text is scoped to returned history; it is not proof no older matching run exists.
- Brain/Synapse/Taro, SurrealFS placement/BFF, Dremio, full RAGFlow/Timesketch and cross-module source-return adapters are not integrated by this composition. H04's dirty peer work was not copied or edited.
- Source/runtime validation is still required for native modal behavior, hidden-mounted readers, CSS dimensions, screen reader/phone usability and all five fixture families. No visual acceptance screenshot was produced in this allocation.
- No external handoff publication or memory/index write was attempted because this allocation forbids external publication. This local handoff and source commit are ready for parent review/publication; Docstore delivery, MEMSearch/Engram records and semantic indexing of this increment are outstanding, not failed or verified.

