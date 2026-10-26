import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import test from "node:test";
import { runInNewContext } from "node:vm";
import ts from "typescript";
const require = createRequire(import.meta.url);

/** Load pure source adapters without HTTP or component substitutions.
 * Inputs: repository module and explicit location helper. Output: exports.
 * Effects: source reads and in-memory compilation only; use for provenance contracts.
 */
function load(relative, dependencies = {}) {
  const module = { exports: {} };
  const code = ts.transpileModule(readFileSync(new URL(relative, import.meta.url), "utf8"), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  runInNewContext(code, { module, exports: module.exports, URLSearchParams, require: name => dependencies[name] ?? require(name) });
  return module.exports;
}
const { importedMessageResult } = load("../src/lib/imported-message-results.ts", { "@/components/read/read-location": load("../src/components/read/read-location.ts") });
const page = { source: { id: "actual-source/+", file_name: "human.xml", format: "SMS" }, conversation: "actual conversation" };
const params = new URLSearchParams("source=wrong&thread=wrong&message_view=results&mode=LIVE");
const message = { id: "actual-record", body: "Full source <script>literal</script>", sender: { label: "Actual speaker" }, attribution: { source_version_id: "actual-version", generation_id: "actual-generation", record_ordinal: 0 }, at: null, attachments: 0 };

test("Imported results retain actual source/version/generation/ordinal and complete DTO fields", () => {
  const before = JSON.stringify(message);
  const item = importedMessageResult(message, page, "actual-thread/+", params);
  assert.equal(item.id, message.id);
  assert.equal(item.fields.body, message.body);
  assert.equal(JSON.stringify(item.fields.attribution), JSON.stringify(message.attribution));
  const ref = item.source_refs[0];
  assert.equal(ref.source_version_ref, "actual-version");
  assert.equal(ref.locator.record_id, message.id);
  assert.equal(ref.locator.generation_id, "actual-generation");
  assert.equal(ref.locator.record_ordinal, 0);
  assert.equal(JSON.stringify(message), before);
  assert.equal(item.capabilities.length, 0);
  assert.equal(item.revision, "Not supplied by Imported");
});

test("Original conversation links replace stale source/thread and clear only Results display", () => {
  const item = importedMessageResult(message, page, "actual-thread/+", params);
  const href = new URL(item.source_refs[0].href, "https://fixture.invalid");
  assert.equal(href.searchParams.get("source"), page.source.id);
  assert.equal(href.searchParams.get("thread"), "actual-thread/+");
  assert.equal(href.searchParams.get("around"), message.id);
  assert.equal(href.searchParams.get("message_view"), null);
  assert.equal(href.searchParams.get("mode"), "LIVE");
});

test("Missing attribution pins remain null without native pointers/hash or invented revision", () => {
  const item = importedMessageResult({ ...message, attribution: undefined }, page, "thread", params);
  const ref = item.source_refs[0];
  assert.equal(ref.source_version_ref, null);
  assert.equal(ref.locator.generation_id, null);
  assert.equal(ref.locator.record_ordinal, null);
  assert.equal("native_json_pointer" in ref.locator, false);
  assert.equal("content_sha256" in item, false);
});
