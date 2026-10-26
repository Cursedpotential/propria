// U09 mapping/callback proof using U03's actual portable fixture and U04's actual pin model.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { runInNewContext } from "node:vm";
import test from "node:test";
import ts from "typescript";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

const require = createRequire(import.meta.url);
const cache = new Map();
function load(name) {
  if (cache.has(name)) return cache.get(name);
  const path = new URL(`../src/lib/${name}.ts`, import.meta.url);
  const source = readFileSync(path, "utf8");
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  const module = { exports: {} };
  runInNewContext(code, { module, exports: module.exports, structuredClone, require: (id) => id === "@/lib/ai-master-reader-model" ? load("ai-master-reader-model")
    : id === "@/lib/ai-master-native-source" ? load("ai-master-native-source") : require(id) });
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

test("v2 search opening reuses U04 source resolver with no primary-value substitution", async () => {
  const fixture = JSON.parse(readFileSync(new URL("../src/lib/fixtures/u04-crossformat-master.json", import.meta.url), "utf8"));
  const loaded = fixture.loaded;
  const mapping = loaded.manifest.extensions["propria.locators"].find(row => row.contract === "ai-master-locator/v2"
    && row.source_version_id === "source:html" && loaded.units.find(unit => unit.id === row.unit_id)?.content[0]?.text);
  const unit = loaded.units.find(unit => unit.id === mapping.unit_id);
  const ref = { source_id: mapping.source_version_id, locator: mapping.native_locator };
  const native = loaded.manifest.extensions["propria.locators"].filter(row => row.unit_id === unit.id);
  const text = Array.from(unit.content[0].text).slice(0, 20).join("");
  const source = { ...locator, master_id: loaded.manifest.master_id, generation: loaded.manifest.generation,
    unit_id: unit.id, branch_id: unit.branch_id ?? null, quote: text, char_end: Array.from(text).length,
    source_refs: unit.source_refs, native_components: native };
  const result = resolveMasterSource(loaded, source);
  assert.deepEqual(JSON.parse(JSON.stringify(result.resolved_native_sources.find(value => value.source_ref.source_id === ref.source_id
    && value.source_ref.locator === ref.locator).value)), fixture.expected.find(row => row.ref.source_id === ref.source_id && row.ref.locator === ref.locator).value);
  for (const mode of ["missing", "ambiguous", "negative"]) {
    const changed = structuredClone(loaded);
    const target = changed.units.find(value => value.id === unit.id);
    target.extensions["propria.native"] = "WRONG PRIMARY VALUE";
    const contributions = target.extensions["propria.contributions"];
    const selected = contributions.find(value => value.source_ref.source_id === ref.source_id && value.source_ref.locator === ref.locator);
    if (mode === "missing") target.extensions["propria.contributions"] = [];
    if (mode === "ambiguous") contributions.push(structuredClone(selected));
    if (mode === "negative") selected.text_slots = [{ path: [], parts: [{ unit_id: unit.id, content_index: -1, start: 0, end: 1 }] }];
    let calls = 0;
    const open = createMasterSourceOpener(() => changed, async () => { calls++; });
    await assert.rejects(open(source));
    assert.equal(calls, 0);
  }
});

test("current U03 native component rows remain separate from exact retained phrase coordinates", () => {
  const current = JSON.parse(readFileSync(new URL("../src/lib/fixtures/u09-native-master.json", import.meta.url), "utf8"));
  const unit = current.units.find(unit => unit.content[0]?.text === "Repeated" && unit.source_refs.length === 2);
  const native = current.manifest.extensions["propria.locators"].filter(row => row.unit_id === unit.id);
  const source = { ...locator, master_id: current.manifest.master_id, generation: current.manifest.generation,
    unit_id: unit.id, branch_id: unit.branch_id, char_end: 8, quote: "Repeated", source_refs: unit.source_refs, native_components: native };
  const opened = resolveMasterSource(current, source);
  assert.equal(opened.native_components.length, 2);
  assert.ok(opened.native_components.every(row => row.precision === "native_component"));
  assert.equal(opened.quote, "Repeated");
  assert.deepEqual(JSON.parse(JSON.stringify(opened.unit.extensions["propria.native"])), unit.extensions["propria.native"]);
  assert.throws(() => resolveMasterSource(current, { ...source, native_components: [] }), /native component/);
  const forged = structuredClone(native);
  forged[0].source_version_id = "source:invented";
  assert.throws(() => resolveMasterSource(current, { ...source, native_components: forged }), /native component/);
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

test("topic result exposes repeated matches without publishing each turn as a separate hit", () => {
  const source = readFileSync(new URL("../src/components/mobile/ai-topic-search.tsx", import.meta.url), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText;
  const module = { exports: {} };
  runInNewContext(code, { module, exports: module.exports, require: (id) => {
    if (id === "@/components/ui/button") return { Button: ({ variant, ...props }) => React.createElement("button", props) };
    if (id === "@/components/mobile/mobile-ui") return {};
    if (id === "@/components/mobile/ai-topic-inspector") return { AiTopicInspector: () => null };
    if (id === "@/lib/ai-topic-search-client") return { searchAiTopics: () => { throw new Error("No query on render"); } };
    return require(id);
  } });
  let opens = 0;
  const repeated = fixture.units.slice(0, 2).map(unit => ({ ...locator, unit_id: unit.id, branch_id: null, quote: "Again", char_end: 5, source_refs: unit.source_refs }));
  const html = renderToStaticMarkup(React.createElement(module.exports.AiTopicResult, {
    hit: { object_id: "topic-a", title: "Repeated retained turns", body: "Again\nAgain", service: null, topics: [], locator: null, master_matches: repeated },
    onOpenSource: async () => { opens++; }, onFindMessages() {},
  }));
  assert.match(html, /2 exact occurrences in this topic/);
  assert.match(html, /Open exact retained turn/);
  assert.match(html, /Open match 2/);
  assert.equal((html.match(/<article/g) || []).length, 1);
  assert.equal(opens, 0);
});
