import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const toModule = source => "data:text/javascript;base64," + Buffer.from(ts.transpileModule(source, {
  compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 }
}).outputText).toString("base64");
const base = new URL("../src/app/unit-workspace/", import.meta.url);
const geo = toModule(await readFile(new URL("geo/geo-scope.ts", base), "utf8"));
const model = await readFile(new URL("message-workspace-model.ts", base), "utf8");
const { rowKey, selectRows, selectedGroups, pageOffset, easternDateBoundary, contactNumbers } =
  await import(toModule(model.replace('"./geo/geo-scope"', JSON.stringify(geo))));

test("source-qualified selections survive pagination, duplicate ids and unrelated deselection", () => {
  const a = selectRows(new Map(), "message", ["message:same", "message:page1"], true);
  const b = selectRows(a, "raw_sms", ["message:same"], true);
  const c = selectRows(b, "message", ["message:page2", "message:page1"], true);
  const d = selectRows(c, "raw_sms", ["message:same"], false);
  assert.equal(b.size, 3);
  assert.equal(c.size, 4);
  assert.notEqual(rowKey("raw_sms", "message:same"), rowKey("message", "message:same"));
  assert.deepEqual(selectedGroups(d), [{table:"message",ids:["message:same","message:page1","message:page2"]}]);
  assert.equal(c.size, 4);
  assert.deepEqual(selectedGroups(b), [{table:"message",ids:["message:same","message:page1"]},{table:"raw_sms",ids:["message:same"]}]);
});
test("bounded pages address 168,001 records without allocating the corpus", () => {
  assert.equal(pageOffset(99999,168001,250),168000);
  assert.equal(pageOffset(888,168001,200),168000);
  assert.equal(pageOffset(-1,168001,200),0);
  assert.equal(pageOffset(1,0,200),0);
});
test("calendar date filters use Eastern start and exclusive next day, preserving DST", () => {
  assert.equal(easternDateBoundary("2026-01-15"), "2026-01-15T05:00:00.000Z");
  assert.equal(easternDateBoundary("2026-07-15",true), "2026-07-16T04:00:00.000Z");
  assert.equal(easternDateBoundary("invalid"),undefined);
});
test("contact display preserves exact stored addresses alongside phone numbers", () => {
  assert.equal(contactNumbers({id:"m:1",sender_number:"+1 555 0100",counterpart:"+1 555 0100",addresses:[{normalized_value:"+1 555 0101"},"legacy"]}),"+1 555 0100, +1 555 0101, legacy");
});
