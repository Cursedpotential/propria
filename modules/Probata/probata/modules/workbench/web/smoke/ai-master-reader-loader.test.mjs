// Byline: Codex · GPT-6 · 2026-10-21.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";
const source = await readFile(new URL("../src/lib/ai-master-reader-loader.ts", import.meta.url), "utf8");
const js = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 } }).outputText;
const { loadedMaster, masterLocation } = await import("data:text/javascript;base64," + Buffer.from(js).toString("base64"));
const fixture = JSON.parse(await readFile(new URL("../src/lib/fixtures/u04-reopened-master.json", import.meta.url), "utf8"));
const pin = { master_id: "master:synthetic", generation: 1 };

test("actual U03 archive projection retains opaque package members without fabricating chat turns", async () => {
  const archive = JSON.parse(await readFile(new URL("../src/lib/fixtures/u04-archive-master.json", import.meta.url), "utf8"));
  const loaded = loadedMaster(archive.manifest, archive);
  assert.equal(loaded.units.filter(unit => unit.kind === "archive.member").length, 5);
  assert.equal(loaded.units.filter(unit => unit.kind === "archive.metadata").length, 1);
  assert.equal(loaded.units.some(unit => unit.kind.startsWith("chat.")), false);
  assert.deepEqual(loaded.manifest.assets, archive.manifest.assets);
  assert.deepEqual(loaded.inventory, archive.inventory);
  assert.deepEqual(loaded.coverage, archive.coverage);
});

test("U03 projection preserves every record and native field without an original hash gate", () => {
  const snapshot = JSON.stringify(fixture);
  const result = loadedMaster(pin, fixture);
  assert.deepEqual(result.units, fixture.records.units);
  assert.deepEqual(result.inventory, fixture.records.inventory);
  assert.deepEqual(result.coverage, fixture.records.coverage);
  assert.deepEqual(result.relations, fixture.records.relations);
  assert.deepEqual(result.annotations, fixture.records.annotations);
  assert.equal(result.units[0].content[0].text, result.units[1].content[0].text);
  assert.notEqual(result.units[0].id, result.units[1].id);
  assert.equal(JSON.stringify(fixture), snapshot);
});
test("wrong generations, unsupported schemas and evidence classification cannot render", () => {
  for (const change of [{ generation: 2 }, { master_id: "other" }, { schema_version: "2.0" }, { classification: "evidence" }, { formal_evidence: "admitted" }]) {
    assert.throws(() => loadedMaster(pin, { ...fixture, manifest: { ...fixture.manifest, ...change } }));
  }
  assert.throws(() => loadedMaster(pin, undefined));
  assert.throws(() => loadedMaster({ ...pin, generation: 0 }, fixture));
});
test("missing records and duplicate native identities fail visibly rather than appear complete", () => {
  assert.throws(() => loadedMaster(pin, { ...fixture, records: { ...fixture.records, inventory: undefined } }));
  assert.throws(() => loadedMaster(pin, { ...fixture, records: { ...fixture.records, units: [...fixture.records.units, fixture.records.units[0]] } }));
  assert.throws(() => loadedMaster(pin, { ...fixture, records: { ...fixture.records, coverage: [null] } }));
});
test("mapped location verifies branch and generation without interpreting source ranges", () => {
  const data = loadedMaster(pin, fixture);
  const target = { ...pin, unit_id: "unit:2", branch_id: "branch:alternative" };
  assert.equal(masterLocation(data, target), data.units[2]);
  for (const change of [{ generation: 2 }, { unit_id: "2" }, { branch_id: "main" }, { branch_id: undefined }]) {
    assert.throws(() => masterLocation(data, { ...target, ...change }));
  }
});

test("U03 load_context remains readable with missing assets and shards and preserves exact issues", () => {
  const context = { manifest: fixture.manifest, ...fixture.records, units: fixture.records.units.slice(0, 2),
    readIssues: ["Attachment read issue: asset:shared: missing bytes", "records/partial.jsonl: unavailable"] };
  const data = loadedMaster(pin, context);
  assert.deepEqual(data.readIssues, context.readIssues);
  assert.equal(data.units.length, 2);
  assert.equal(data.units[0].content[0].text, "Again");
  assert.throws(() => masterLocation(data, { ...pin, unit_id: "unit:2", branch_id: "branch:alternative" }));
});
