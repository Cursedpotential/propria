// Shared ESLint flat config for Propria front ends.
// Based on IBM ContextForge's React UI config (explicit .prettierrc load, react/no-danger,
// no-eval family, "_"-prefix unused vars, separate browser / e2e / node blocks), plus the
// Workbench rules (no-debugger, no-alert, prefer-const, no-var, eqeqeq, react-refresh).
// File globs and ignores are parameters; a front end's eslint.config.mjs only calls
// createFrontendConfig with its own paths.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import tseslint from "typescript-eslint";
import reactPlugin from "eslint-plugin-react";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import prettierPlugin from "eslint-plugin-prettier";
import prettierConfig from "eslint-config-prettier";
import globals from "globals";

// Load .prettierrc explicitly instead of letting eslint-plugin-prettier resolve it via its own
// cosmiconfig search, so eslint --fix always agrees with the prettier CLI.
const here = path.dirname(fileURLToPath(import.meta.url));
export const prettierrcPath = path.join(here, ".prettierrc");
const prettierOptions = JSON.parse(fs.readFileSync(prettierrcPath, "utf8"));

const unusedVars = [
  "error",
  { argsIgnorePattern: "^_", varsIgnorePattern: "^_", caughtErrorsIgnorePattern: "^_", destructuredArrayIgnorePattern: "^_" },
];

const baseRules = {
  ...prettierConfig.rules,
  "prettier/prettier": ["error", prettierOptions],
  "no-eval": "error",
  "no-implied-eval": "error",
  "no-new-func": "error",
  "no-debugger": "error",
  "no-alert": "error",
  "prefer-const": "error",
  "no-var": "error",
  eqeqeq: ["error", "always"],
  "@typescript-eslint/no-unused-vars": unusedVars,
};

/**
 * @param {object} opts
 * @param {string[]} opts.ignores   glob ignores for this front end
 * @param {string[]} opts.browser   globs of browser (React) code
 * @param {string[]} [opts.e2e]     globs of end-to-end test code (node + browser globals)
 * @param {string[]} [opts.node]    globs of Node server / script code
 * @param {boolean} [opts.reactRefresh] enable react-refresh/only-export-components on browser code
 */
export function createFrontendConfig({ ignores, browser, e2e = [], node = [], reactRefresh: refresh = false }) {
  const blocks = [
    { ignores },
    {
      extends: [...tseslint.configs.recommended],
      files: browser,
      languageOptions: { globals: globals.browser },
      plugins: {
        react: reactPlugin,
        "react-hooks": reactHooks,
        prettier: prettierPlugin,
        ...(refresh ? { "react-refresh": reactRefresh } : {}),
      },
      rules: {
        ...reactPlugin.configs.recommended.rules,
        ...reactHooks.configs.flat.recommended.rules,
        ...baseRules,
        "react/no-danger": "error",
        "react/react-in-jsx-scope": "off",
        "react/prop-types": "off",
        ...(refresh ? { "react-refresh/only-export-components": ["warn", { allowConstantExport: true }] } : {}),
      },
      settings: { react: { version: "detect" } },
    },
  ];
  if (e2e.length) {
    blocks.push({
      extends: [...tseslint.configs.recommended],
      files: e2e,
      languageOptions: { globals: { ...globals.node, ...globals.browser } },
      plugins: { prettier: prettierPlugin },
      rules: baseRules,
    });
  }
  if (node.length) {
    blocks.push({
      extends: [...tseslint.configs.recommended],
      files: node,
      languageOptions: { globals: globals.node },
      plugins: { prettier: prettierPlugin },
      rules: baseRules,
    });
  }
  return tseslint.config(...blocks);
}
