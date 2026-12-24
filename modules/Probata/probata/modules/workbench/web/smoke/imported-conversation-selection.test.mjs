import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const source = await readFile(new URL("../src/lib/message-collection.ts", import.meta.url), "utf8");
const compiled = ts.transpileModule(source, {
  compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 },
}).outputText;
const { mergeMessagePages, groupExportIds } = await import(
  "data:text/javascript;base64," + Buffer.from(compiled).toString("base64")
);

test("deduplicates only fetched thread pages without reconstructing attribution", () => {
  const old = { id: "a", attribution: { direction: "unknown", source_version_id: "v1" } };
  const newCopy = { ...old, attribution: { direction: "received", source_version_id: "v2" } };
  const other = { id: "b", sender: { id: null } };
  assert.deepEqual(mergeMessagePages([{ items: [newCopy] }, { items: [old, other] }]), [newCopy, other]);
  assert.deepEqual(mergeMessagePages([]), []);
});

test("groups only actual complete IDs and never guesses the raw table from UUIDs", () => {
  assert.deepEqual(groupExportIds(["sms_raw:a", "facebook_raw:b", "sms_raw:c", "sms_raw:a"]), [
    { table: "sms_raw", ids: ["sms_raw:a", "sms_raw:c"] },
    { table: "facebook_raw", ids: ["facebook_raw:b"] },
  ]);
  assert.throws(() => groupExportIds(["33e9aa98-1111-2222-3333-445566778899"]), /does not expose/);
  assert.throws(() => groupExportIds(["sms_raw:"]), /does not expose/);
});
