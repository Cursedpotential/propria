import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const source = await readFile(new URL("../src/lib/catalog-unit-navigation.ts", import.meta.url), "utf8");
const javascript = ts.transpile(source, { module: ts.ModuleKind.ES2022, target: ts.ScriptTarget.ES2022 });
const helpers = await import("data:text/javascript;base64," + Buffer.from(javascript).toString("base64"));

test("catalog selection accepts only nonnegative numeric legacy IDs and does not alias placement unit", () => {
  assert.equal(helpers.catalogUnitIdFromSearch("?catalog_unit=42&unit=placement-u"), 42);
  assert.equal(helpers.catalogUnitIdFromSearch("?catalog_unit=0"), 0);
  for (const value of ["", "-1", "1.2", "1e2", "unsafe", "9007199254740992"]) {
    assert.equal(helpers.catalogUnitIdFromSearch(`?catalog_unit=${encodeURIComponent(value)}`), null);
  }
  assert.equal(helpers.catalogUnitIdFromSearch("?unit=42"), null);
});

test("parent and member navigation preserves all unrelated Sources and placement context", () => {
  const initial = "?root=case-files&prefix=messages&file=before.xml&catalog_unit=7&unit=place-u&operation=op-2&upload_sha256=abc&upload_bytes=8&upload_name=chat.zip";
  const parent = new URLSearchParams(helpers.withCatalogUnit(initial, 3));
  assert.equal(parent.get("catalog_unit"), "3");
  for (const [key, value] of new URLSearchParams(initial)) {
    if (key !== "catalog_unit") assert.equal(parent.get(key), value, `${key} must survive parent navigation`);
  }
  const closed = new URLSearchParams(helpers.withCatalogUnit(parent, null));
  assert.equal(closed.has("catalog_unit"), false);
  assert.equal(closed.get("file"), "before.xml");
});

test("current occurrence opens only its exact returned vault key and clears catalog selection", () => {
  const initial = new URLSearchParams("root=case-files&prefix=messages&catalog_unit=7&unit=place-u&operation=op-2&upload_sha256=abc&upload_bytes=8&upload_name=chat.zip");
  const saved = initial.toString();
  const opened = new URLSearchParams(helpers.withCatalogOccurrence(initial, "sms/Exact key.xml"));
  assert.equal(opened.get("file"), "sms/Exact key.xml");
  assert.equal(opened.has("catalog_unit"), false);
  for (const key of ["root", "prefix", "unit", "operation", "upload_sha256", "upload_bytes", "upload_name"]) {
    assert.equal(opened.get(key), initial.get(key), `${key} must survive file navigation`);
  }
  assert.equal(initial.toString(), saved, "navigation must not mutate caller query state");
});
