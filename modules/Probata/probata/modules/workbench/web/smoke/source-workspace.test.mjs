// Byline: Codex · GPT-6 · 2026-10-28. Real modules/React rendering; no substituted components or hooks.
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { runInNewContext } from "node:vm";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";

const require = createRequire(import.meta.url);
const root = fileURLToPath(new URL("../src/", import.meta.url));
const modules = new Map();
/** Load actual local TypeScript modules with the app's alias mapping and installed dependencies.
 * Input: source path. Output: module exports. Effects: in-memory transpilation only.
 * This verifies pure identity/markup contracts; modal behavior requires the actual browser stories.
 */
function load(path) {
  const file = [path, `${path}.ts`, `${path}.tsx`].find(candidate => existsSync(candidate));
  if (!file) throw new Error(`Missing source module: ${path}`);
  if (modules.has(file)) return modules.get(file).exports;
  const module = { exports: {} };
  modules.set(file, module);
  const compiled = ts.transpileModule(readFileSync(file, "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true },
  });
  runInNewContext(compiled.outputText, { module, exports: module.exports, console,
    require: name => name.startsWith("@/") ? load(resolve(root, name.slice(2)))
      : name.startsWith(".") ? load(resolve(dirname(file), name)) : require(name) });
  return module.exports;
}
const { SourceWorkspaceOverview, sourceWorkspaceKey, SOURCE_WORKSPACE_TARGETS } = load(resolve(root, "components/sources/source-workspace-overview"));
const object = { source_ref: "b2://synthetic/folder/notes.txt", name: "notes.txt", key: "folder/notes.txt", byte_length: 10, etag: "etag-a", file_kind: "document" };
const inspection = { source_ref: object.source_ref, root_id: "synthetic-root", matter_mode: "LIVE", provider_version_id: "version-a", etag: "etag-a", parser_preflight: { declared_format: "text" } };
const ready = { loading: false, error: null, retry() {} };
const props = { object, inspection, inspectionState: ready, provenance: null,
  reads: { manifest: ready, provenance: ready, runs: ready }, runs: [],
  original: React.createElement("p", null, "Synthetic returned original"), metadata: null, workflow: null, handler: null, originalActions: null, status: null };
const render = changes => renderToStaticMarkup(React.createElement(SourceWorkspaceOverview, { ...props, ...changes }));

test("source sessions distinguish actual provider version, ETag, mode, root and duplicate basenames", () => {
  const key = sourceWorkspaceKey(object, inspection);
  for (const change of [{ provider_version_id: "version-b" }, { etag: "etag-b" }, { root_id: "other-root" }, { matter_mode: "DEV" }]) {
    assert.notEqual(sourceWorkspaceKey(object, { ...inspection, ...change }), key);
  }
  assert.notEqual(sourceWorkspaceKey({ ...object, source_ref: "b2://synthetic/other/notes.txt" }, inspection), key);
  assert.notEqual(sourceWorkspaceKey({ ...object, byte_length: 11 }, inspection), key);
  assert.notEqual(sourceWorkspaceKey(object, null), key);
  assert.equal(sourceWorkspaceKey({ ...object }, { ...inspection }), key);
});

test("failed catalog/history reads cannot become empty success and retain explicit retries", () => {
  const failed = { ...ready, error: "Synthetic 503" };
  const html = render({ reads: { manifest: ready, provenance: failed, runs: failed } });
  assert.match(html, /catalog provenance unavailable: Synthetic 503/);
  assert.match(html, /Retry catalog provenance/);
  assert.match(html, /processing history unavailable: Synthetic 503/);
  assert.doesNotMatch(html, /No matching run in returned history|Catalog provenance has not returned/);
});

test("loading, absent provider identity and empty returned runs remain distinct", () => {
  const loading = render({ reads: { manifest: ready, provenance: ready, runs: { ...ready, loading: true } } });
  assert.match(loading, /Loading processing history/);
  assert.doesNotMatch(loading, /No matching run in returned history/);
  assert.match(render({ inspection: { ...inspection, provider_version_id: null } }), /Provider version unavailable; history cannot be matched/);
  assert.match(render({}), /No matching run in returned history/);
});

test("partial provenance and failed refresh retain returned details without hiding failure", () => {
  const html = render({ provenance: { occurrences: 7, items_truncated: true },
    reads: { manifest: ready, provenance: { ...ready, error: "Refresh failed" }, runs: ready } });
  assert.match(html, /7 catalog occurrence\(s\) · partial listing/);
  assert.match(html, /catalog provenance unavailable: Refresh failed/);
});

test("full panels are rendered once in retained dialogs and wider targets create no fake links", () => {
  const html = render({});
  assert.equal((html.match(/<dialog /g) ?? []).length, 3);
  assert.equal((html.match(/Synthetic returned original/g) ?? []).length, 1);
  assert.equal((html.match(/data-workspace-reader=/g) ?? []).length, 3);
  assert.doesNotMatch(html, /href=.*(?:brain|surrealfs|investigation)/);
  for (const kind of ["brain", "files", "catalog", "investigation"]) {
    assert.equal(SOURCE_WORKSPACE_TARGETS.find(item => item.kind === kind)?.integration, "adapter-required");
  }
});
