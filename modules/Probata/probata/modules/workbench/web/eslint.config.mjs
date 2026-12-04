import { createFrontendConfig } from "../../../../../../config/frontend-lint/eslint.shared.mjs";

export default createFrontendConfig({
  // Local agent memory is generated workspace metadata, not application source.
  ignores: ["dist", "build", "storybook-static", "src/components/ui", "src/lib/generated", "**/.remember"],
  browser: ["src/**/*.{ts,tsx}", ".storybook/**/*.{ts,tsx}"],
  node: ["vite.config.ts"],
  reactRefresh: true,
});
