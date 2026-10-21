// Byline: Codex · GPT-6 · 2026-10-21. Browser-free projection tests.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const source = await readFile(new URL("../src/lib/ai-master-reader-model.ts", import.meta.url), "utf8");
const compiled = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 } }).outputText;
const { masterBranch, masterBranches, masterUnitPin } = await import("data:text/javascript;base64," + Buffer.from(compiled).toString("base64"));
const fixtureSource = await readFile(new URL("../src/components/packages/ai-master-reader.fixture.ts", import.meta.url), "utf8");
const fixtureJs = ts.transpileModule(fixtureSource, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 } }).outputText;
const { aiMasterFixture, completeDocument } = await import("data:text/javascript;base64," + Buffer.from(fixtureJs).toString("base64"));

test("alternative includes explicit ancestors, repeated text, and no sibling continuation", () => {
  const { units } = aiMasterFixture();
  const snapshot = JSON.stringify(units);
  const view = masterBranch(units, "branch:alternative");
  assert.deepEqual(view.units.map(unit => unit.id), ["turn:request", "turn:alternate", "turn:repeat", "turn:opaque"]);
  assert.equal(view.units.filter(unit => unit.content[0].text === "Please write the complete document.").length, 2);
  assert.deepEqual(view.issues, []);
  assert.equal(JSON.stringify(units), snapshot);
  assert.deepEqual(masterBranches(units), ["branch:main", "branch:alternative"]);
});
test("all branches retain tool arguments, unknown native payloads and unit order", () => {
  const { units } = aiMasterFixture();
  assert.deepEqual(masterBranch([...units].reverse(), "").units, units);
  assert.equal(masterBranch(units, "").units[1].content[0].value.tool, "write_document");
  assert.equal(masterBranch(units, "").units[6].content[0].payload.native_type, "future-audio-format");
});
test("missing ancestors, cycles, duplicates and missing order are reported without crashing", () => {
  const a = aiMasterFixture().units[0];
  assert.match(masterBranch([{ ...a, parent_id: "missing" }], "").issues.join(), /Parent not loaded/);
  assert.match(masterBranch([{ ...a, parent_id: a.id }], "").issues.join(), /Parent cycle/);
  assert.equal(masterBranch([a, a], "").units.length, 2);
  assert.match(masterBranch([a, a], "").issues.join(), /Duplicate unit/);
  const unknown = { ...a, id: "unknown", order: undefined };
  assert.deepEqual(masterBranch([unknown, a], "").units, [unknown, a]);
  assert.match(masterBranch([unknown, a], "").issues.join(), /ordering is unknown/);
});
test("adapter pins use exact master generation and native unit/branch identity", () => {
  const fixture = aiMasterFixture();
  assert.deepEqual(masterUnitPin(fixture.manifest, fixture.units[4]), {
    master_id: "master:reader-fixture", generation: 3, unit_id: "turn:alternate", branch_id: "branch:alternative",
  });
});
test("fixture supplies a full document beyond common preview truncation and explicit coverage gaps", () => {
  assert.ok(completeDocument.length > 15000);
  assert.ok(completeDocument.endsWith("END OF COMPLETE WORK"));
  assert.equal(aiMasterFixture().coverage.filter(item => item.disposition === "unresolved").length, 1);
});
