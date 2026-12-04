// Generates src/lib/generated/platform-api.d.ts from the platform API's OpenAPI document.
// The API origin comes from VITE_API_URL, the same variable the app's clients use as their base.
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const base = process.env.VITE_API_URL;
if (!base) {
  console.error("VITE_API_URL is not set; set it to the platform API origin (the OpenAPI document is read from <origin>/openapi.json).");
  process.exit(1);
}

const out = fileURLToPath(new URL("../src/lib/generated/platform-api.d.ts", import.meta.url));
const bin = fileURLToPath(new URL("../node_modules/openapi-typescript/bin/cli.js", import.meta.url));
const result = spawnSync(process.execPath, [bin, `${base.replace(/\/+$/, "")}/openapi.json`, "-o", out], {
  stdio: "inherit",
});
if (result.status !== 0) process.exit(result.status ?? 1);

// Format with the repo's Prettier config so `npm run format:check` passes on the generated file.
const prettier = fileURLToPath(new URL("../node_modules/prettier/bin/prettier.cjs", import.meta.url));
const config = fileURLToPath(new URL("../../../../../../../config/frontend-lint/.prettierrc", import.meta.url));
const fmt = spawnSync(process.execPath, [prettier, "--config", config, "--write", out], { stdio: "inherit" });
process.exit(fmt.status ?? 1);
