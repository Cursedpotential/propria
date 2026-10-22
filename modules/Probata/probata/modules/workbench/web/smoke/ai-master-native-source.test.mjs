// Byline: Codex · GPT-6 · 2026-10-21.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";
const source = await readFile(new URL("../src/lib/ai-master-native-source.ts", import.meta.url), "utf8");
const js = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 } }).outputText;
const { resolveNativeContribution } = await import("data:text/javascript;base64," + Buffer.from(js).toString("base64"));
const fixture = JSON.parse(await readFile(new URL("../src/lib/fixtures/u04-crossformat-master.json", import.meta.url), "utf8"));
const mappings = fixture.loaded.manifest.extensions["propria.locators"];
const v2 = mappings.find(row => row.contract === "ai-master-locator/v2" && row.source_version_id === "source:html");
const ref = { source_id: v2.source_version_id, locator: v2.native_locator };

test("every retained JSON/HTML/Markdown/print contribution matches actual U03 Python source_value", () => {
  const before = JSON.stringify(fixture.loaded);
  assert.equal(fixture.loaded.units.length, 15);
  assert.ok(mappings.some(row => row.contract === "ai-master-locator/v1"));
  assert.ok(mappings.some(row => row.contract === "ai-master-locator/v2"));
  for (const expected of fixture.expected) {
    const actual = resolveNativeContribution(fixture.loaded, expected.ref);
    assert.deepEqual(actual.value, expected.value);
    assert.equal(actual.mapping.unit_id, expected.unit_id);
    assert.equal(actual.mapping.conversation_id, mappings.find(row => row.unit_id === expected.unit_id && row.source_version_id === expected.ref.source_id && row.native_locator === expected.ref.locator).conversation_id);
  }
  assert.equal(JSON.stringify(fixture.loaded), before);
});

test("v2 missing or ambiguous contribution never falls back to an available primary native value", () => {
  for (const mode of ["missing", "foreign", "duplicate"]) {
    const loaded = structuredClone(fixture.loaded);
    const unit = loaded.units.find(row => row.id === v2.unit_id);
    unit.extensions["propria.native"] = "WRONG PRIMARY VALUE";
    const contributions = unit.extensions["propria.contributions"];
    const selected = contributions.find(row => row.source_ref.source_id === ref.source_id && row.source_ref.locator === ref.locator);
    if (mode === "missing") unit.extensions["propria.contributions"] = [];
    if (mode === "foreign") selected.source_ref = { ...ref, source_id: "foreign" };
    if (mode === "duplicate") contributions.push(structuredClone(selected));
    assert.throws(() => resolveNativeContribution(loaded, ref), /missing or ambiguous/);
    assert.equal(loaded.units.length, fixture.loaded.units.length);
  }
  assert.throws(() => resolveNativeContribution(fixture.loaded, { ...ref, source_id: "foreign" }), /mapping is missing/);
});

test("malformed shared slots fail explicitly while unrelated raw units remain intact", () => {
  const mutations = [
    c => { c.text_slots = null; },
    c => { c.text_slots = [{ path: [], parts: [{ unit_id: "missing", content_index: 0, start: 0, end: 1 }] }]; },
    c => { c.text_slots = [{ path: [], parts: [{ unit_id: v2.unit_id, content_index: -1, start: 0, end: 1 }] }]; },
    c => { c.text_slots = [{ path: [], parts: [{ unit_id: v2.unit_id, content_index: 0, start: -1, end: 1 }] }]; },
    c => { c.text_slots = [{ path: [], parts: [{ unit_id: v2.unit_id, content_index: 0, start: 0, end: 999999 }] }]; },
    c => { c.text_slots = [{ path: [], parts: [{ literal: 42 }] }]; },
    c => { c.template = {}; c.text_slots = [{ path: ["__proto__", "polluted"], parts: [{ literal: "bad" }] }]; },
    c => { c.text_slots = [{ path: [], parts: [] }, { path: [], parts: [] }]; },
    c => { c.template = { text: "not a placeholder" }; c.text_slots = [{ path: ["text"], parts: [] }]; },
  ];
  for (const mutate of mutations) {
    const loaded = structuredClone(fixture.loaded);
    const unit = loaded.units.find(row => row.id === v2.unit_id);
    mutate(unit.extensions["propria.contributions"].find(row => row.source_ref.source_id === ref.source_id && row.source_ref.locator === ref.locator));
    const before = JSON.stringify(loaded);
    assert.throws(() => resolveNativeContribution(loaded, ref), /contribution unavailable/);
    assert.equal(JSON.stringify(loaded), before);
    assert.equal({}.polluted, undefined);
  }
});

test("shared ranges use Unicode codepoints and preserve source representation and absent native IDs", () => {
  const loaded = structuredClone(fixture.loaded);
  const unit = loaded.units.find(row => row.id === v2.unit_id);
  unit.content = [{ type: "text", text: "😀café" }];
  const contribution = unit.extensions["propria.contributions"].find(row => row.source_ref.source_id === ref.source_id && row.source_ref.locator === ref.locator);
  contribution.template = { wrapper: [null], metadata: false };
  contribution.representation = "rendered_text";
  contribution.text_slots = [{ path: ["wrapper", 0], parts: [{ literal: "<p>" }, { unit_id: unit.id, content_index: 0, start: 1, end: 5 }, { literal: "</p>" }] }];
  const mapping = loaded.manifest.extensions["propria.locators"].find(row => row.source_version_id === ref.source_id && row.native_locator === ref.locator);
  mapping.conversation_id = null;
  mapping.native_node_id = null;
  const resolved = resolveNativeContribution(loaded, ref);
  assert.deepEqual(resolved.value, { wrapper: ["<p>café</p>"], metadata: false });
  assert.equal(resolved.representation, "rendered_text");
  assert.equal(resolved.mapping.conversation_id, null);
  assert.equal(resolved.mapping.native_node_id, null);
  mapping.generation++;
  assert.throws(() => resolveNativeContribution(loaded, ref), /generation does not match/);
});
