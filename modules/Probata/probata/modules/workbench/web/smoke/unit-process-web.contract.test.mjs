// Contract checks for the retained unit declaration and unit-catalog reads. The vault picker, the format prompt and the unit process routes were
// replaced by the intake selection surface (see intake-selection.contract.test.mjs). No browser, no live services.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { runInNewContext } from "node:vm";
import test from "node:test";
import ts from "typescript";
const require = createRequire(import.meta.url);

const text = (relative) => readFileSync(new URL(relative, import.meta.url), "utf8");
/** Transpile one production TypeScript module and run it with injected globals and module overrides. */
function load(relative, { overrides = {}, globals = {} } = {}) {
  const code = ts.transpileModule(text(relative), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  const module = { exports: {} };
  runInNewContext(code, { module, exports: module.exports, URLSearchParams, ...globals, require: (id) => overrides[id] ?? require(id) });
  return module.exports;
}

const object = (key, extra = {}) => ({ kind: "object", key, name: key.split("/").pop(), byte_length: 10, etag: `etag-${key}`, last_modified: null,
  source_ref: `b2://bucket/${key}`, source_location: "b2", bucket: "bucket", relative_parent: "", extension: "json", file_kind: "json", ...extra });
const pin = (o, v = `ver-${o.key}`) => ({ object: o, provider_version_id: v, byte_length: o.byte_length, etag: o.etag });

const declaration = load("../src/lib/unit-declaration.ts");

test("one selected file becomes an independent unit rooted at that file", () => {
  const file = object("chats/2026/export.json");
  const command = declaration.buildRegisterCommand({ requestKey: "req-1", name: " My chat ", notes: "", rootId: "root-a", prefix: "chats/2026/", files: [pin(file)], wholeFolder: false });
  assert.deepEqual([command.request_key, command.expected_revision, command.mode], ["req-1", 0, "LIVE"]);
  const d = command.declaration;
  assert.deepEqual([d.unit_slug, d.boundary, d.category, d.source_root, d.member_revision, d.revision, d.content_version],
    ["My chat", "independent", "ai_conversation", "b2://bucket/chats/2026/export.json", 1, 1, "original-v1"]);
  assert.equal("unit_id" in d, false, "Go assigns the canonical unit identity");
  const [member] = d.members;
  assert.deepEqual([member.member_id, member.native_path, member.required], ["export.json", "export.json", true]);
  assert.equal(member.source.provider_version_id, "ver-chats/2026/export.json");
  assert.equal(member.source.version_id, member.source.provider_version_id);
  assert.equal(member.source.occurrence_id, "req-1-m0");
  assert.deepEqual([member.source.source_kind, member.source.attribution, member.source.source_ref], ["ai_conversation", "owner_ai", file.source_ref]);
  assert.equal("matter_id" in member.source || "unit_id" in member.source, false);
  assert.equal(member.source.metadata.etag, file.etag);
});

test("a folder selection is an atomic package with a folder root and relative member paths", () => {
  const files = [object("chats/a/one.json"), object("chats/a/sub/two.json")];
  const command = declaration.buildRegisterCommand({ requestKey: "req-2", name: "a", notes: "note", rootId: "root-a", prefix: "chats/a/", files: files.map((f) => pin(f)), wholeFolder: true });
  const d = command.declaration;
  assert.deepEqual([d.boundary, d.source_root], ["atomic-package", "b2://bucket/chats/a"]);
  assert.deepEqual([...d.members.map((m) => m.native_path)], ["one.json", "sub/two.json"]);
  assert.deepEqual([...d.members.map((m) => m.source.occurrence_id)], ["req-2-m0", "req-2-m1"]);
  assert.equal(d.metadata.notes, "note");
  assert.equal(d.metadata.whole_folder, true);
  // Intake's rooted-path rule: every member source lies under source_root + "/".
  for (const m of d.members) assert.ok(m.source.source_ref.startsWith(`${d.source_root}/`));
});

test("the builder refuses what Intake would reject", () => {
  const base = { requestKey: "k", name: "n", notes: "", rootId: "r", prefix: "p/", wholeFolder: false };
  assert.throws(() => declaration.buildRegisterCommand({ ...base, name: "  ", files: [pin(object("p/a.json"))] }), /Name the unit/);
  assert.throws(() => declaration.buildRegisterCommand({ ...base, files: [] }), /at least one file/);
  assert.throws(() => declaration.buildRegisterCommand({ ...base, files: [pin(object("p/a.json"), " ")] }), /no pinned provider version/);
  assert.throws(() => declaration.buildRegisterCommand({ ...base, files: [pin(object("p/a:b.json"))] }), /cannot register this path/);
  assert.throws(() => declaration.buildRegisterCommand({ ...base, files: [pin(object("other/a.json"))] }), /outside the selected folder/);
});

test("whole-folder listing recurses, follows continuation tokens and refuses to truncate silently", async () => {
  const pages = {
    "p/": [{ objects: [object("p/a.json")], prefixes: [{ kind: "prefix", prefix: "p/sub/", name: "sub" }], is_truncated: true, continuation_token: "t1" },
      { objects: [object("p/b.json")], prefixes: [], is_truncated: false }],
    "p/sub/": [{ objects: [object("p/sub/c.json")], prefixes: [], is_truncated: false }],
  };
  const calls = [];
  const list = async (prefix, token) => { calls.push([prefix, token ?? null]); return pages[prefix][token ? 1 : 0]; };
  const found = await declaration.collectFolderObjects(list, "p/");
  assert.deepEqual([...found.map((o) => o.key)].sort(), ["p/a.json", "p/b.json", "p/sub/c.json"]);
  assert.deepEqual(calls, [["p/", null], ["p/", "t1"], ["p/sub/", null]]);
  await assert.rejects(declaration.collectFolderObjects(list, "p/", 2), /more than 2 files/);
});

test("a retry of an unchanged selection reuses its request key; an edit gets a new one", () => {
  let n = 0; const fresh = () => `key-${++n}`;
  const first = declaration.nextRequestKey(null, "a", fresh);
  assert.equal(declaration.nextRequestKey(first, "a", fresh).key, first.key);
  assert.notEqual(declaration.nextRequestKey(first, "b", fresh).key, first.key);
});

/** Build a fake fetch that records the request and answers with a fixed status/body. */
function fakeFetch(status, body, seen) {
  return async (url, init) => { seen.push({ url, init }); return { ok: status < 400, status, text: async () => JSON.stringify(body) }; };
}

test("registerUnit posts the command with Idempotency-Key = request_key", async () => {
  const seen = []; const receipt = { status: "started_or_existing", workflow_id: "wf" };
  const client = load("../src/lib/unit-catalog-client.ts", { globals: { fetch: fakeFetch(202, receipt, seen) } });
  const command = { request_key: "rk-9", expected_revision: 0, mode: "LIVE", declaration: {} };
  assert.deepEqual(JSON.parse(JSON.stringify(await client.registerUnit(command))), receipt);
  assert.equal(seen[0].url, "/api/unit-catalog/commands/register");
  assert.equal(seen[0].init.method, "POST");
  assert.equal(seen[0].init.headers["Idempotency-Key"], "rk-9");
  assert.equal(JSON.parse(seen[0].init.body).request_key, "rk-9");
});

test("readUnit keeps the unit-catalog path and surfaces upstream errors with status", async () => {
  const seen = [];
  let client = load("../src/lib/unit-catalog-client.ts", { globals: { fetch: fakeFetch(200, { unit_id: "u/1" }, seen) } });
  await client.readUnit("u/1");
  assert.deepEqual(seen.map((s) => s.url), ["/api/unit-catalog/u%2F1"]);
  client = load("../src/lib/unit-catalog-client.ts", { globals: { fetch: fakeFetch(503, { detail: "Temporal down" }, []) } });
  await assert.rejects(client.readUnit("u"), (e) => e.status === 503 && /Temporal down \(503\)/.test(e.message));
});

test("the format prompt is gone from the unit-catalog client", () => {
  const client = load("../src/lib/unit-catalog-client.ts");
  for (const removed of ["PROCESS_FORMATS", "UnresolvedFormatError", "startUnitProcess", "readUnitProcess"]) assert.equal(removed in client, false, removed);
});
