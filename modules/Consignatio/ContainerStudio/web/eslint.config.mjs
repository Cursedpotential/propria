import { createFrontendConfig } from "../../../../config/frontend-lint/eslint.shared.mjs";

export default createFrontendConfig({
  ignores: ["dist", "src-tauri", "node_modules"],
  browser: ["src/**/*.{ts,tsx}"],
  node: ["vite.config.ts"],
});
