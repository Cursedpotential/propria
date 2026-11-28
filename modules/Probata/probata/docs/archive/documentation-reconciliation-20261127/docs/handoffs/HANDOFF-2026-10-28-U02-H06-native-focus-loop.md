# U02 H06 native dialog focus-loop correction — 2026-10-28

Byline: Codex · GPT-6 · U02, chat `01a17216-be5c-7a62-aacf-f476e0cf3ed3`.

Status: narrow production correction and strengthened existing browser assertions committed. Parent review and matching-source validation are pending. No Node, parser, tests, compiler, build, browser, SSH, network, push or deployment ran in this allocation. No competing compiler job was started.

## Authorization and exact source

Parent `01a13a49-2627-7e40-809e-7d71d43177b6` extended ownership to `source-workspace-session.tsx` and necessary own story/harness changes after the second real browser attempt reproduced the first phone Tab-cycle failure. The assignment requires preserving native mounted dialogs/readers, Escape/return, focus/scroll and source pins; no framework/dependency change or whole-component rewrite.

Worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-unit-workspace-20261028`.

Branch: `codex/wb-unit-workspace-20261028`.

Source commit: `0c2ba5743cb7eb5611ffc8d01a67bb47a0dc6f04` (two explicit paths, 44 added lines).

Paths below are relative to `modules/Probata/probata/modules/workbench/web/`:

| Path | Bytes | Git blob | SHA-256 |
| --- | ---: | --- | --- |
| `src/components/sources/source-workspace-session.tsx` | 9373 | `5a8d3103d383330eb67f5fa192be924a09cc44cf` | `146087ee0fba2792427cf99670e456d10995eee9feda36630ab97d69667a8d3a` |
| `smoke/source-workspace.browser.mjs` | 53591 | `a784f4487d505c7321997b4548faa9c43853c2e1` | `5a2463348f01f5cf1727a64872c5853a33daa7cd55cffdb17753e8c32de18b9a` |

Raw working-byte objects match both committed blobs. SHA-256 was computed with PowerShell/.NET without loading or executing JS/TS.

## Confirmed failure and implementation preflight

Locally inspected parent receipt: `E:/AI_Workspace/Projects/Propria/.local/wb-supervision-20261028/h06-browser-run2/RESULT.json`, SHA-256 `f7fe59b6fdb1343ee1c0c127bea2c8d7bb76ac2e587afc7e8cfc5741c25c7ed7`.

The diagnostic fixture was `c497e2913a663ec925c322d9354df98220798640`, SHA-256 `c86cd9eb7592e9bf34dd10469296b8a198b281c55e5049409aa7c1902a760357`. At `Tab containment original/390/0/3`, trusted keydown targets the overflowing PRE with `tabIndex: -1`; focusout reaches BODY. Window blur briefly records document focus false, then window focus and trusted keyup record BODY with document focus true. The original dialog remains open and matches `:modal` throughout. This reproduces failure of the required in-dialog cycle. It does not prove focus landed on a background control or exclude a transient browser-chrome transition.

The actual component calls `showModal()` and explicitly focuses the return button; it had no custom Tab loop. The observed PRE has no explicit tabindex attribute and uses overflow-auto. The assignment is consistent with the code; no contradictory architecture was found.

Read the existing `src/components/ui/dialog.tsx` sibling, which uses installed `radix-ui` Dialog. Read the installed implementations from the primary checkout's `web/node_modules/@radix-ui/`, without importing them:

| Implementation | Lock version | SHA-256 of inspected `dist/index.js` |
| --- | --- | --- |
| `react-dialog` | 1.1.23 | `9b9f07b64d45ec22bbc9ea031a258789f0fbe339ef8e1933f6ee1955bf4c9064` |
| `react-focus-scope` | 1.1.16 | `e05be05877377c63757d36db272686f6b6f5bc742b07005ba60fa9529e24678e` |
| `react-focus-guards` | 1.1.6 | `e2fd6c905824fc324c6e8165efc35ce4ed2375f1b2e3ead009f6387354823845` |

Radix Dialog combines loop/trap scope behavior with focus guards. Its scope's candidate test uses `tabIndex >= 0`, which alone misses this observed PRE. Replacing the native retained dialog would also alter lifecycle ownership. This patch applies internal boundary guards to the existing native dialog instead; it adds no dependency or imported vendor implementation.

## Narrow correction

Two invisible internal focus guards bracket the retained dialog content. Native Tab traversal remains responsible for ordinary controls, implicitly focusable scrolling readers, media shadow controls and iframe contents. Reaching a boundary redirects to the opposite eligible edge with `preventScroll: true`.

The edge lookup excludes guards, hidden/inert ancestors, disabled controls (including native disabled-fieldset behavior), hidden inputs and invisible elements. It honors explicit negative tabindex. It includes ordinary tab stops, controlled audio/video and overflowing auto/scroll regions without explicit tabindex; scroll ancestors with eligible descendants do not replace their reader/control descendants. If a candidate refuses focus, it tries the next candidate. No keyboard event is intercepted, so no Ctrl/Alt/Meta shortcut is consumed by the new code.

The native dialog/reader subtree is retained. Existing showModal/close, Escape/cancel, compact return, focus/scroll restoration and source-version behavior are unchanged. There are no global focus listeners, new stores, routes, credentials or canonical mutations.

The harness's existing containment assertion remains byte-for-byte unchanged. Six additional lines require that focus never remains stranded on a guard and that both forward and reverse native traversal actually reach the scrollable text PRE. The earlier focus diagnostics, bounded pre-close failure capture, cleanup ordering and failed proofs are preserved.

## Validation boundary and next parent gate

Completed: local trace readback, implementation/sibling/vendor inspection, full changed source diff review, working/staged whitespace checks, explicit-path source commit and raw/blob hash equality. The source-commit worktree readback was clean. These checks do not establish compiler or browser success.

Parent next gate: review both exact changed files, run matching final-source checks and the actual synthetic HTTP browser fixture under a fresh bounded allocation. Verify the initial phone cycle now reaches/wraps the PRE in both directions, all remaining media/iframe cycles, Escape/return and retained reader/scroll/source pins. No media/iframe-internal success is claimed before that run. Existing PDF native retry/renderer and unsupported-video limitations remain explicit.

All earlier failed source/proofs and handoffs remain preserved. External handoff publication/indexing remains with the parent under the current hold. H04's separately owned compiler allocation is unaffected.
