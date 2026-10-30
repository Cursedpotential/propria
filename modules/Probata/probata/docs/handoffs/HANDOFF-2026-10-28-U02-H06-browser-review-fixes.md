# U02 H06 browser preparation: source-review corrections — 2026-10-28

Byline: Codex · GPT-6 · U02, chat `01a17216-be5c-7a62-aacf-f476e0cf3ed3`.

Status: the three parent source-review findings have source corrections in a separate commit. Parent re-review is pending. No runtime, syntax-parser, test, build, browser, SSH, network, push, deployment or live acceptance was performed by this allocation.

## Authority and preserved history

Parent: `01a13a49-2627-7e40-809e-7d71d43177b6`.

Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-unit-workspace-20261028`.

Branch: `codex/wb-unit-workspace-20261028`.

The parent authorized only a source correction to the existing fixture for F1–F3. The complete parent review was read from `E:/AI_Workspace/Projects/Propria/.local/wb-supervision-20261028/h06-browser-source-review/REVIEW.md`. Its verdict on initial fixture commit `ec1b82ebd0352e7a4ba61239d2e00aa250d5a578` was SOURCE HOLD; this follow-up does not replace that historical verdict or grant runner authority.

Initial fixture and immutable preparation handoff remain preserved in commits `ec1b82ebd0352e7a4ba61239d2e00aa250d5a578` and `0e8b48020ef8fe2307e40c24da4ec90247a47fb3`. See `HANDOFF-2026-10-28-U02-H06-browser-preparation.md` in this directory for the earlier fixture and donor pins.

## Exact follow-up source manifest

Source commit: `fc1d57fc1d0c2b9b2f129082a531cd849ddcc7a5`.

Only changed source path:

`modules/Probata/probata/modules/workbench/web/smoke/source-workspace.browser.mjs`

| Property | Exact value |
| --- | --- |
| Git blob | `319d22db00029f6fdaa3ade563119b4781b58eda` |
| Bytes | `48287` |
| SHA-256 | `6388af4abedbaab42a5052eca18d0f765e62c499e41cd6866db79dcb6a13186b` |

The raw working-file `git hash-object --no-filters` matches the committed Git blob. SHA-256 was calculated over those exact raw bytes using PowerShell/.NET, without loading or executing JavaScript. The source diff is 86 insertions and 5 deletions relative to the prior handoff HEAD.

## Corrections mapped to the parent findings

- **F1 — cancellation:** SIGTERM and SIGINT share an idempotent stop latch with the internal deadline. The latch rejects the awaited cancellation promise and pending CDP operations, reaching the existing top-level finally. Cancellation during bounded setup is handled before browser spawn or by the subsequent race. Cleanup precedes receipt persistence; cancellation is recorded in the result. No generic supervisor or additional PID authority was added.
- **F2 — failed process observation:** a bounded identity-read error is recorded and does not suppress best-effort closure through the verified returned ChildProcess. Exact spawnfile, complete argv and newly created profile binding remain required. An actually observed start-identity mismatch still throws before signalling. Observation failures prevent a successful absence verdict. Only owned pipe/child event-loop handles are released after the closure attempt, preventing those handles from retaining Node indefinitely. No enumerated process is signalled.
- **F3 — original-reader failures:** per-format synthetic HTTP 503 failures now cover text, image, audio and supported video. The journey waits for the actual reader alert and activates its actual `Retry text preview` or `Retry media` control with trusted Enter input. It asserts successful original requests, unchanged key/version/ETag/length and workspace pin, while metadata and workflow cards remain healthy. Media retry must advance the existing `_preview_retry` parameter without changing source identity. Both viewport widths run these cases.

The source control labels and retry parameter were checked against the existing production `source-metadata-panel.tsx` and `source-media-preview.tsx`. Those production files were not modified.

## Explicit remaining coverage and validation

PDF has no application retry control in the current iframe branch. Its retry case reports `NOT_COVERED`, with native/plugin recovery requiring separate observation; it is not counted as a successful media retry. Existing successful PDF byte transport assertions do not establish plugin rendering, native scroll or failure recovery.

Unsupported browser video encoding remains an explicit capability gap. The earlier limitations for human-message/decoded readers, route departure/Back/reload and OS/new-tab download behavior remain recorded in the fixture and earlier handoff.

Completed here: bounded source inspection of the parent review and entire changed diff, comparison of actual retry controls, `git diff --check`, staged diff whitespace check, explicit one-file commit, exact-byte hash/blob readback and clean source-commit working-tree readback. These are source checks only.

Not run here: Node syntax check/import, lint, tests, build, Storybook, browser journeys or lifecycle cancellation/observation-failure exercises. Earlier VPS validation in the preparation handoff remains parent-reported and is not a rerun of this source. The separately approved decoded-reader correction remains commit `7b385c875915ec315b9d182360561ef28d3a855d`, blob `2939ff785f0b049bbb9d1c33092c8e385ec37a5b`, SHA-256 `242d11a4c3f1bb69f87f707e73d4b2d41ce97cda049b273c852452aca24bd311`.

Parent next gate: re-review this pinned lifecycle and original-response diff, then separately authorize any runner operation against matching production assets. Ordinary completion, deadline, external TERM/INT and observation-error cleanup all need actual owned-child/profile validation. Source preparation does not establish runtime acceptance.

During preparation of this follow-up, the parent reported exit 0 for the focused decoded-reader command and full smoke command at exact pushed loader commit `7b385c875915ec315b9d182360561ef28d3a855d`, with all 350 source and 30,869 dependency files unchanged and both owned process groups absent. Exact counts/raw proof were still being collected. This is parent-reported, not independently inspected here; it does not validate the new browser fixture. The prior failed smoke log remains preserved, and the parent explicitly stated that no browser ran.

No push or external handoff publication occurred. Docstore/MEMSearch/Engram publication and indexing remain with the parent under the current network/publication hold.
