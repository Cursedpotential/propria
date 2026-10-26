// Byline: Codex · GPT-6 · 2026-10-24. Actual components; VPS browser only.
import assert from "node:assert/strict";
import test from "node:test";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
test("actual document route preserves full prose, Unicode passages, retry and partial status", {
  skip: process.env.DOCUMENT_READER_BROWSER ? false : "Requires authorized VPS DOCUMENT_READER_BROWSER",
}, async () => {
  assert.notEqual(process.platform, "win32");
  const result = await promisify(execFile)(process.execPath, ["smoke/document-reader.browser.mjs"], { env: { ...process.env, SMOKE_BROWSER: process.env.DOCUMENT_READER_BROWSER }, maxBuffer: 2000000 });
  assert.match(result.stdout, /"passed":true/);
});
