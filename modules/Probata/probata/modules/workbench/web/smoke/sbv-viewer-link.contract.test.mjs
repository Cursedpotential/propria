// Byline: Claude Code · Opus 5.5 · 2026-11-22 (task sbvreader).
// Workbench opens stored human messages in the real SBV viewer with the exact Intake pins.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const helperSource = await readFile(new URL("../src/lib/sbv-viewer-link.ts", import.meta.url), "utf8");
const readerSource = await readFile(new URL("../src/components/context/context-message-reader.tsx", import.meta.url), "utf8");
const { outputText } = ts.transpileModule(helperSource, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
});
const { buildSbvViewerUrl } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`);

const selection = { unit_id: "package-a", occurrence_id: "occurrence-b", version_id: "version-c", generation_id: "generation-d" };

test("carries all four pins and the record into the viewer URL", () => {
  const url = new URL(buildSbvViewerUrl(selection, 42), "https://workbench.example.invalid");
  assert.equal(url.origin, "https://workbench.example.invalid");
  assert.equal(url.pathname, "/sbv/");
  for (const [key, value] of Object.entries(selection)) assert.equal(url.searchParams.get(key), value);
  assert.equal(url.searchParams.get("record"), "42");
  assert.equal(new URL(buildSbvViewerUrl(selection), "https://workbench.example.invalid").searchParams.has("record"), false);
});

test("needs an exact generation and a plain origin", () => {
  assert.equal(buildSbvViewerUrl({ ...selection, generation_id: undefined }), null);
  assert.equal(buildSbvViewerUrl(selection, 1, "javascript:alert(1)"), null);
  assert.equal(buildSbvViewerUrl(selection, 1, "https://sbv.example.invalid/path"), null);
  assert.equal(buildSbvViewerUrl(selection, 1, "https://user:pw@sbv.example.invalid"), null);
  assert.equal(new URL(buildSbvViewerUrl(selection, 1, "https://sbv.example.invalid")).origin, "https://sbv.example.invalid");
});

test("the stored-messages reader opens the pinned SBV viewer", () => {
  assert.match(
    readerSource,
    /const sbvViewerUrl\s*=\s*humanMessages\s*\?\s*buildSbvViewerUrl\(selection, ordinal, import\.meta\.env\.VITE_SBV_WEB_ORIGIN\)\s*:\s*null/,
  );
  assert.match(
    readerSource,
    /\{sbvViewerUrl\s*&&\s*\(\s*<Button\b[^>]*>\s*<a\s+href=\{sbvViewerUrl\}\s+target="_blank"\s+rel="noopener noreferrer"/,
  );
  assert.match(readerSource, /data-testid="open-in-sbv-viewer"\s+aria-label="Read file in SBV"\s*>\s*Read file\s*<\/a>/);
});
