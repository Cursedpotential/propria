// U09 mapping/callback proof using U03's actual portable fixture and U04's actual pin model.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { runInNewContext } from "node:vm";
import test from "node:test";
import ts from "typescript";

const require = createRequire(import.meta.url);
const cache = new Map();
function load(name) {
  if (cache.has(name)) return cache.get(name);
  const path = new URL(`../src/lib/${name}.ts`, import.meta.url);
  const source = readFileSync(path, "utf8");
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  const module = { exports: {} };
  runInNewContext(code, { module, exports: module.exports, require: (id) => id === "@/lib/ai-master-reader-model" ? load("ai-master-reader-model") : require(id) });
  cache.set(name, module.exports);
  return module.exports;
}
const { resolveMasterSource, createMasterSourceOpener } = load("ai-master-search");
const fixture = JSON.parse(readFileSync(new URL("../src/lib/fixtures/u09-portable-master.json", import.meta.url), "utf8"));
const locator = { contract: "portable-ai-source/v1", master_id: fixture.manifest.master_id, generation: 1,
  unit_id: "unit:2", branch_id: "branch:alternative", block_index: 0, coordinate_system: "unicode_codepoints",
  char_start: 0, char_end: 11, quote: "Tool result", source_refs: fixture.units[2].source_refs, origin: "ai", promotion_policy: "forbidden" };

test("exact opening returns U04 pin plus complete U03 unit and native tool fields", async () => {
  let received;
  const open = createMasterSourceOpener(() => fixture, async (result) => { received = result; });
  const returned = await open(locator);
  assert.equal(received, returned);
  assert.deepEqual(JSON.parse(JSON.stringify(returned.pin)), { master_id: "master:synthetic", generation: 1, unit_id: "unit:2", branch_id: "branch:alternative" });
  assert.equal(returned.content_block.text, "Tool result");
  assert.equal(returned.unit.extensions["synthetic.native"].tool_result.code, 0);
});

test("changed generation, branch, quote, block and native source mapping never open guessed content", async () => {
  for (const change of [{ generation: 2 }, { branch_id: null }, { quote: "Invented" }, { block_index: 9 }, { source_refs: [] }, { char_start: true }]) {
    let calls = 0;
    const open = createMasterSourceOpener(() => fixture, async () => { calls++; });
    await assert.rejects(open({ ...locator, ...change }));
    assert.equal(calls, 0);
  }
});

test("codepoint mapping survives emoji before an exact phrase and returns the whole created work", () => {
  const changed = structuredClone(fixture);
  const text = "😀 before café after\n" + "complete work\n".repeat(1500) + "FULL END";
  changed.units[2].content[0].text = text;
  const result = resolveMasterSource(changed, { ...locator, char_start: 9, char_end: 13, quote: "café" });
  assert.equal(result.quote, "café");
  assert.equal(result.content_block.text, text);
  assert.ok(result.content_block.text.endsWith("FULL END"));
});

test("reader rejection propagates and a current package change after search is checked on open", async () => {
  const fail = createMasterSourceOpener(() => fixture, async () => { throw new Error("Reader unavailable"); });
  await assert.rejects(fail(locator), /Reader unavailable/);
  const changed = structuredClone(fixture);
  const open = createMasterSourceOpener(() => changed, async () => {});
  changed.manifest.generation = 2;
  await assert.rejects(open(locator), /generation/);
});

test("actual Python Weaviate mapping fixture resolves byte-for-byte equivalent source data", { skip: !process.env.U09_SOURCE_OPEN_FIXTURE }, async () => {
  const exchange = JSON.parse(readFileSync(process.env.U09_SOURCE_OPEN_FIXTURE, "utf8"));
  const open = createMasterSourceOpener(() => exchange.loaded, async () => {});
  const actual = await open(exchange.locator);
  assert.deepEqual(JSON.parse(JSON.stringify(actual)), exchange.expected);
});
