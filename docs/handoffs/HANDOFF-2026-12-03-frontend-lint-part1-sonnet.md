# HANDOFF 2026-12-03: front-end lint and format, part 1 (Sonnet)

> _Byline: Claude Code · Fable 5.2 · 2026-12-03. Owner asked for the split at 20:51 EST._

Session: d48de57f-b4b9-4152-98d4-b5b71453647b
STATUS: PARTIAL (2026-12-03 21:30 EST). Steps 1 and 2 done and re-run by Claude (commits 3dccaa754, 5e5050ae5, 2329a4fb9, e763ddbcc). Step 3, Legal-desktop web, has its config and formatting (08e279483, 87a8059e9, 9db3b6e3e) but `npm run lint` still exits 1 with 23 errors; details in the part 2 handoff.

## Owner's words (verbatim)

- 18:19, pasting the config below: "lets steal this ... I'm sure it needs a tweak, but. It's IBM. I'm sure they know how to do it right"
- 20:48: "I don't think we're using any linters. I don't think we're using. Schemas or Zod or? Fucking anything."
- 20:50: "add it to the front end tyodo.... but ummm the rest of that is much worse than i expected"
- 20:51: "can sonnet handle most of that witha a really giood hand off?" / "split it in 2 one for sonnet one for codex" / "give codex more i hazve more usage there"

## State, read from the repo 2026-12-03

- ESLint config exists in only three of our front ends: `modules/Probata/probata/modules/workbench/web`, `modules/family-court/workbench`, `modules/Probata/probata/modules/custom/llm_probe_ui`. Only the first is run by a workflow (`.github/workflows/probata-workbench.yml`).
- No ESLint in `modules/Consignatio/ContainerStudio/web` (has `typecheck`: `tsc --noEmit -p tsconfig.app.json`) or `modules/Legal-desktop/web`.
- No Prettier config in any of our own front ends. No pre-commit hook.
- Out of scope everywhere: `modules/Probata/probata/modules/forks/**`, anything under `to_be_deleted/`, `vendor/` copies.

## Your job (three steps, in order)

1. **One shared config, one place.** Port the IBM config below into a single shared ESLint flat config plus a single `.prettierrc`, kept in one folder that every front end imports. Before choosing the folder, read how `design-contract/` at the repo root is shared into front ends (`modules/*/vendor/propria-design-contract`); use the same mechanism if it fits, and say what you chose. Keep from the IBM config: the explicit `.prettierrc` load, `react/no-danger`, `no-eval`, `no-implied-eval`, `no-new-func`, the `_`-prefix unused-vars rule, and separate blocks for browser code, end-to-end tests and Node server code. Keep from the current Workbench config (`modules/Probata/probata/modules/workbench/web/eslint.config.mjs`): `no-debugger`, `no-alert`, `prefer-const`, `no-var`, `eqeqeq`, `react-refresh/only-export-components`. File globs and ignores are parameters of the shared config, not copies in each front end.
2. **Container Studio web**: add an `eslint.config` that only imports the shared one, add `lint` and `format` scripts, run them, fix what they report.
3. **Legal-desktop web**: the same.

Commit step 1 first and push it, so part 2 can start.

## Rules

- Commit to `main`, no branches, no worktrees. Always `git commit -m "..." -- <paths>`; other chats keep files staged. Never `git add -A`. Trailer: `Co-Authored-By: <your model> <noreply@anthropic.com>`.
- Do not touch `AGENTS.md`, `CLAUDE.md`, `.handoff/`, `.a2a-bridge/`, `history.txt`, or any backend code.
- One package at a time; no parallel `npm` runs on the workstation.
- Formatting changes go in their own commit per front end, separate from rule fixes.
- A rule that produces many errors is reported, not switched off. Do not add `eslint-disable` lines to make a run pass.
- Done means: `npm run lint` exits 0 and the package's build or typecheck still passes, shown with the command output.

## The IBM config (from ContextForge, pasted by the owner)

```js
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import tseslint from "typescript-eslint";
import reactPlugin from "eslint-plugin-react";
import reactHooks from "eslint-plugin-react-hooks";
import prettierPlugin from "eslint-plugin-prettier";
import prettierConfig from "eslint-config-prettier";
import globals from "globals";

// Load .prettierrc explicitly instead of letting eslint-plugin-prettier
// resolve it via its own cosmiconfig search, so eslint --fix always agrees
// with the prettier CLI.
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const prettierOptions = JSON.parse(fs.readFileSync(path.join(__dirname, ".prettierrc"), "utf8"));

export default tseslint.config(
  {
    ignores: ["src/generated", "dist", "build", "server/dist", "server/public", "playwright-report", "test-results"],
  },
  {
    extends: [...tseslint.configs.recommended],
    files: ["src/**/*.{ts,tsx}"],
    languageOptions: { globals: globals.browser },
    plugins: { react: reactPlugin, "react-hooks": reactHooks, prettier: prettierPlugin },
    rules: {
      ...reactPlugin.configs.recommended.rules,
      ...reactHooks.configs.recommended.rules,
      ...prettierConfig.rules,
      "prettier/prettier": ["error", prettierOptions],
      "react/no-danger": "error",
      "no-eval": "error",
      "no-implied-eval": "error",
      "no-new-func": "error",
      "react/react-in-jsx-scope": "off",
      "react/prop-types": "off",
      "@typescript-eslint/no-unused-vars": [
        "error",
        { argsIgnorePattern: "^_", varsIgnorePattern: "^_", caughtErrorsIgnorePattern: "^_", destructuredArrayIgnorePattern: "^_" },
      ],
    },
    settings: { react: { version: "detect" } },
  },
  {
    extends: [...tseslint.configs.recommended],
    files: ["e2e/**/*.ts", "playwright.config.ts"],
    languageOptions: { globals: { ...globals.node, ...globals.browser } },
    plugins: { prettier: prettierPlugin },
    rules: {
      ...prettierConfig.rules,
      "prettier/prettier": ["error", prettierOptions],
      "no-eval": "error",
      "no-implied-eval": "error",
      "no-new-func": "error",
    },
  },
  {
    extends: [...tseslint.configs.recommended],
    files: ["server/**/*.ts"],
    languageOptions: { globals: globals.node },
    plugins: { prettier: prettierPlugin },
    rules: {
      ...prettierConfig.rules,
      "prettier/prettier": ["error", prettierOptions],
      "no-eval": "error",
      "no-implied-eval": "error",
      "no-new-func": "error",
      "@typescript-eslint/no-unused-vars": [
        "error",
        { argsIgnorePattern: "^_", varsIgnorePattern: "^_", caughtErrorsIgnorePattern: "^_", destructuredArrayIgnorePattern: "^_" },
      ],
    },
  },
);
```

The owner did not paste IBM's `.prettierrc`. Read it from the ContextForge repository (github.com/IBM/mcp-context-forge) before writing ours; if it cannot be found, say so and propose one.

## Not decided by the owner (Claude's split; he can change it)

- Which front ends are in part 1 and which in part 2.
- Keeping the six Workbench rules alongside the IBM ones.
- Formatting in its own commit.
