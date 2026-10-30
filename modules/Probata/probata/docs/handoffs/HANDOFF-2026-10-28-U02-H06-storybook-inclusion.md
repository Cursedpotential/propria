# U02 / H06 exact Storybook inclusion follow-up

Byline: Codex · GPT-6 · 2026-10-28. Existing U02 chat `01a17216-be5c-7a62-aacf-f476e0cf3ed3`; parent integration/release chat `01a13a49-2627-7e40-809e-7d71d43177b6`.

## Source-only result

Confirmed the parent's finding against the actual clean branch at `d1332b5e5862aa6fd240993133f5a4c5feb3264f`: `.storybook/main.ts` listed only `src/platform-ui` and `src/surfaces` story globs. The delivered `src/components/sources/source-workspace.stories.tsx` was outside both.

Commit `232b4007f1691972bb4c6fa288ff2a909ca591b9` adds exactly one literal stories-array entry:

```text
../src/components/sources/source-workspace.stories.tsx
```

Both existing globs and every addon, alias, framework and option remain byte-equivalent after removing this one added line. No broad glob or dependency change was made. All six previously delivered application/story/test source files remain unchanged. This receipt supplements, rather than edits, `HANDOFF-2026-10-28-U02-H06-source-workspace.md` and its original six-file manifest.

## Incremental source manifest

Hash and length describe Git blob bytes at `232b4007f1691972bb4c6fa288ff2a909ca591b9`, not Windows checkout newline encoding.

| Repository-relative path | Bytes | Git blob | SHA-256 |
|---|---:|---|---|
| `modules/Probata/probata/modules/workbench/web/.storybook/main.ts` | 761 | `46a07a315f3335857fc4e501860c7bc03cabc0b6` | `48a55f9db40744afa6ff9593e36912eab199e132a75ce54682473957cc4d94a2` |

Worktree remains `E:/AI_Workspace/Projects/Propria/_worktrees/wb-unit-workspace-20261028`, branch `codex/wb-unit-workspace-20261028`. No history was rewritten. Prior source head `e556d8549e34fd91dbfb09981248b5619e39144d`, delivered docs head `d1332b5e5862aa6fd240993133f5a4c5feb3264f` and prior proofs are preserved.

## Inspection and remaining gates

- Read the actual Storybook config and parent's local `h06-ui-source-review/REVIEW.md`. Parent reported SOURCE PASS for the original bounded composition and reported pushing its exact delivered branch; neither statement proves runtime acceptance of this correction.
- Confirmed the exact relative story path resolves to the delivered file on disk.
- Inspected the one-line config diff and explicit staged-file list. `git diff --check` and staged whitespace check returned exit 0.
- Read back committed config bytes and calculated the manifest above. No application imports, test execution, build or browser was used for this inspection.
- A new source-string assertion duplicating the literal config entry was not added. The decisive remaining inclusion check is the actual configured Storybook build/index: verify `Sources/Unit Workspace` and its RetainedSource, Loading, Empty and IndependentFailures exports are present, then execute the prepared story interactions on the parent's authorized VPS runner.

No push, network, SSH, tests, builds, browser, database, lifecycle, cleanup or external publication was performed for this follow-up. Parent owns independent review, push and matching VPS checks. The path-only decoded-manifest limitation, native trusted keyboard/focus/modal/scroll/phone checks, actual original transport and all other runtime/integration/deployment/owner-acceptance gates in the original handoff remain open. This config correction does not establish a successful Storybook build or test run.
