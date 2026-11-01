# U02 H06 exact native PDF font allowance — 2026-10-28

Byline: Codex · GPT-6 · U02, chat `01a17216-be5c-7a62-aacf-f476e0cf3ed3`.

Status: one narrow harness correction committed; fresh parent source review and matching browser attempt pending. Production remains frozen at `dbac7e1a56bde3e0cd533f0e0b704face851efd9`. No Node, tests, browser, build, install, SSH, network or push occurred here.

## Exact source

Parent `01a13a49-2627-7e40-809e-7d71d43177b6` authorized adding only the two exact observed bundled font URLs to `isBrowserInternalResource`, preserving the GET requirement and all other guards/assertions.

Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-unit-workspace-20261028`; branch: `codex/wb-unit-workspace-20261028`.

Source commit: `51b9953d84f643221f345800d62bdc513afde2da`.

Only source path: `modules/Probata/probata/modules/workbench/web/smoke/source-workspace.browser.mjs`.

| Property | Exact value |
| --- | --- |
| Git blob | `c0d143c6d9e9f578b581fb6f9dc996f8100b35f3` |
| Bytes | 56046 |
| SHA-256 | `53b3042974830df44413871a679d504d37a8f0e1b4ea22e3f99fa88a1fbbd9a4` |

Raw-file object matches the committed blob. PowerShell/.NET calculated SHA-256 without executing JavaScript. The source diff is four insertions and two deletions, confined to the helper and its description.

## Receipt confirmation before editing

Inspected `E:/AI_Workspace/Projects/Propria/.local/wb-supervision-20261028/h06-browser-focus-final-r2/proof/result.json`, SHA-256 `2b42aaf63f174762615b66a5284280711936b8860e1c8ef1f6855e17fc138ef1`.

Its input harness SHA-256 matches the previous `518a8f7e` head: `a1b9bcea157d48dfbb19df9c50429827ab0c9d8dd2c66071485d1dd261692289`. It records 47 case entries, including explicit coverage limitations, and reaches the 1440-width source/provider reset before the final zero-blocked assertion fails with exactly three requests:

- `chrome://resources/roboto/roboto-regular.woff2` — twice.
- `chrome://resources/roboto/roboto-medium.woff2` — once.

The receipt reports `cleanup.absenceProven: true`. Parent separately reports preservation of 30 exact proof files and independent absence of all owned identities/group. U02 inspected the local result receipt; it did not repeat the runtime or independent process checks. The failed run and all proofs remain unchanged.

## Correction and unchanged boundaries

The helper now accepts either the existing Chrome-resource CSS/JS pattern or equality with either exact URL above, all under the existing `request.method === 'GET'` condition. This does not allow other fonts, font directories, URL query variants, external HTTP or write methods.

The existing bounded browser-internal request evidence, HTTP/write/external guards, final zero-blocked assertion, focus/reset assertions and bounded cleanup are unchanged. No production/dependency or other source file was edited.

Completed here: receipt/source confirmation, full narrow diff review, working/staged whitespace checks, explicit-path source commit and raw/blob/hash readback. This exact font revision remains unexecuted. Parent will review/push and assign one matching browser attempt without repeating unchanged broad source suites. Freeze after this handoff; no further work is authorized in this allocation. External publication/indexing remains with the parent.
