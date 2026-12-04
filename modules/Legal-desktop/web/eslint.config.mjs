import { createFrontendConfig } from "../../../config/frontend-lint/eslint.shared.mjs";

export default createFrontendConfig({
  ignores: [".next", "node_modules", "vendor", "next-env.d.ts"],
  browser: ["src/**/*.{ts,tsx}"],
  node: ["smoke/**/*.{mjs,cjs}", "next.config.ts"],
});
