// Generates src/lib/generated/platform-api.d.ts from the platform API's OpenAPI document.
// Read a captured document from PLATFORM_OPENAPI_FILE or fetch it from VITE_API_URL.
import { spawnSync } from "node:child_process";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const openapiFile = process.env.PLATFORM_OPENAPI_FILE;
const base = process.env.VITE_API_URL;
if (!openapiFile && !base) {
  console.error("Set PLATFORM_OPENAPI_FILE to a captured OpenAPI JSON file or VITE_API_URL to the platform API origin.");
  process.exit(1);
}

const input = openapiFile ? resolve(openapiFile) : `${base.replace(/\/+$/, "")}/openapi.json`;
const out = fileURLToPath(new URL("../src/lib/generated/platform-api.d.ts", import.meta.url));
const bin = fileURLToPath(new URL("../node_modules/openapi-typescript/bin/cli.js", import.meta.url));
const result = spawnSync(process.execPath, [bin, input, "-o", out], {
  stdio: "inherit",
});
if (result.status !== 0) process.exit(result.status ?? 1);

// Format with the repo's Prettier config so `npm run format:check` passes on the generated file.
const prettier = fileURLToPath(new URL("../node_modules/prettier/bin/prettier.cjs", import.meta.url));
const config = fileURLToPath(new URL("../../../../../../../config/frontend-lint/.prettierrc", import.meta.url));
const fmt = spawnSync(process.execPath, [prettier, "--config", config, "--write", out], { stdio: "inherit" });
process.exit(fmt.status ?? 1);
