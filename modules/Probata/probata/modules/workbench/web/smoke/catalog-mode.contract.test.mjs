// Legacy pinned catalog client/adapter compatibility checks (plan D8, D11, phase CC): the /api/unit-catalog client,
// live-event invalidation, the D8 mapping (type folder → container → package), the Type column, lineage and the page wiring.
// No browser, no network, no live services.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { runInNewContext } from "node:vm";
import test from "node:test";
import ts from "typescript";
const require = createRequire(import.meta.url);

const text = (relative) => readFileSync(new URL(relative, import.meta.url), "utf8");
function load(relative, globals = {}) {
  const code = ts.transpileModule(text(relative), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  const module = { exports: {} };
  runInNewContext(code, { module, exports: module.exports, URLSearchParams, ...globals, require });
  return module.exports;
}
const plain = (value) => JSON.parse(JSON.stringify(value));
const adapter = load("../src/components/catalog/catalog-adapter.ts");

const HOME = "casevault/containers/messaging/phone-transcripts/+19062044529__c7f3a1/";
const unit = (id, extra = {}) => ({
  unit_id: id, revision: 1,
  declaration: { unit_slug: `pkg-${id}`, container_id: "c7f3a1", home: { provider: "b2", bucket: "salem-data", key: `consignatio/${HOME}compressed/`, version_id: "" }, category: "messaging", revision: 2, source_root: "b2://salem-data/consignatio/",
    members: [{ member_id: "m1", native_path: "compressed/+19062044529.zip", source: { source_ref: `b2://salem-data/consignatio/${HOME}compressed/+19062044529.zip`, provider_version_id: "4_z_v1" }, metadata: { original_v1_path: "vault/v1/_Incoming/+19062044529.zip", original_version_id: "4_z_old" } }] },
  versions: { k: { selection: { unit_id: id, occurrence_id: "occ", version_id: "ver", generation_id: "gen" }, generation: { generation_id: "gen", parser_id: "sbv", parser_version: "1.2" }, metadata_state: "enriched_from_retained_generation" } },
  ...extra,
});

test("client reads every page of /api/unit-catalog and stops on the last cursor", async () => {
  const seen = [];
  const pages = [{ total: 3, items: [{ unit_id: "a" }, { unit_id: "b" }], next_after: "b" }, { total: 3, items: [{ unit_id: "c" }], next_after: null }];
  const fetch = async (url, init) => { seen.push({ url, init }); return { ok: true, status: 200, text: async () => JSON.stringify(pages.shift()) }; };
  const client = load("../src/lib/platform-catalog-client.ts", { fetch });
  const all = await client.listAllCatalogUnits();
  assert.deepEqual(plain(all.items.map((item) => item.unit_id)), ["a", "b", "c"]);
  assert.equal(all.total, 3);
  assert.equal(seen[0].url, "/api/unit-catalog?limit=100");
  assert.equal(seen[1].url, "/api/unit-catalog?limit=100&after=b");
  assert.ok(seen.every((call) => call.init.method === "GET"), "catalog mode never writes");
});

test("client reports the server's own error detail and status", async () => {
  const fetch = async () => ({ ok: false, status: 404, text: async () => JSON.stringify({ detail: "Logical unit is unavailable in the selected scope" }) });
  const client = load("../src/lib/platform-catalog-client.ts", { fetch });
  await assert.rejects(client.readCatalogUnit("x/y"), (error) => error.status === 404 && /unavailable in the selected scope/.test(error.message));
});

test("a pushed catalog change invalidates the cached catalog; other tables are ignored", () => {
  const client = load("../src/lib/platform-catalog-client.ts", { fetch: async () => { throw new Error("no fetch"); } });
  const calls = [];
  const queryClient = { invalidateQueries: async (filter) => { calls.push(plain(filter.queryKey)); } };
  assert.equal(client.applyCatalogLiveEvent(queryClient, { table: "cs_container", action: "UPDATE" }), false);
  assert.equal(calls.length, 0);
  assert.equal(client.applyCatalogLiveEvent(queryClient, { table: "context_unit_catalog", action: "CREATE", unit_id: "u1" }), true);
  assert.deepEqual(calls, [["platform-catalog", "units"], ["platform-catalog", "unit", "u1"]]);
});

test("D8: type folder is a SPACE, container a FOLDER, package a VIRTUAL_DATASET, in one tree", () => {
  const tree = adapter.buildCatalogTree([unit("u1"), unit("u2"), { unit_id: "loose", revision: 1, declaration: { unit_slug: "loose", members: [] } }]);
  assert.deepEqual(plain(tree.map((node) => [node.type, node.name])), [["SPACE", "messaging/phone-transcripts"], ["SPACE", adapter.UNPLACED_SPACE]]);
  const [container] = tree[0].resources;
  assert.equal(container.type, "FOLDER");
  assert.equal(container.name, "+19062044529__c7f3a1");
  assert.equal(container.meta.prefix, `consignatio/${HOME}`);
  assert.deepEqual(plain(container.resources.map((node) => [node.type, node.name])), [["VIRTUAL_DATASET", "pkg-u1"], ["VIRTUAL_DATASET", "pkg-u2"]]);
  assert.equal(tree[1].resources[0].name, adapter.NO_CONTAINER);
});

test("vault places: two-level type folders keep their subtype, one-level ones don't", () => {
  assert.deepEqual(plain(adapter.vaultPlace("b2://salem-data/consignatio/casevault/containers/ai-chats/chatgpt/export-2026__ab12/x.json")).space, "ai-chats/chatgpt");
  assert.deepEqual(plain(adapter.vaultPlace("casevault/containers/email/inbox__ff00/a.eml")), { space: "email", container: "inbox__ff00", prefix: "casevault/containers/email/inbox__ff00/" });
  assert.equal(adapter.vaultPlace("vault/v1/_Incoming/a.zip"), null);
});

test("Type column names folders, archives and file kinds", () => {
  const cases = { "a/": "Folder", "x.zip": "Archive (zip)", "x.7z": "Archive (7z)", "x.tar.gz": "Archive (tar.gz)", "x.tar": "Archive (tar)", "x.pdf": "PDF", "x.JPG": "Image", "x.mp4": "Video", "x.m4a": "Audio",
    "x.txt": "Text", "x.sqlite": "Database", "x.json": "Data", "x.html": "Web page", "x.eml": "Email", "x.docx": "Document", "x.xyz": "File (.xyz)", "README": "File" };
  for (const [path, label] of Object.entries(cases)) assert.equal(adapter.fileType(path), label, path);
  const tree = adapter.buildCatalogTree([unit("u1")]);
  assert.equal(tree[0].meta.typeLabel, "Type folder");
  assert.equal(tree[0].resources[0].meta.typeLabel, "Folder");
  assert.equal(tree[0].resources[0].resources[0].meta.typeLabel, "Archive (zip)");
});

test("package lineage shows original v1 path and version, Case Vault ref, B2 version and processing", () => {
  const entity = adapter.packageEntity(unit("u1"));
  assert.match(entity.wiki, /vault\/v1\/_Incoming\/\+19062044529\.zip/);
  assert.match(entity.wiki, /4_z_old/);
  assert.match(entity.wiki, /4_z_v1/);
  assert.match(entity.wiki, /sbv 1\.2, generation `gen`/);
  assert.equal(entity.columns[0].type, "Archive (zip)");
  const bare = adapter.memberLineage({ member_id: "m", native_path: "a.pdf" });
  assert.equal(bare.originalPath, adapter.NOT_RECORDED, "a missing field is shown as not recorded, never guessed");
});

test("opening a package selects it in the unit workspace URL with its exact coordinates", () => {
  assert.deepEqual(plain(adapter.packageWorkspaceParams(unit("u1"))), { context_unit: "u1", occurrence: "occ", version: "ver", generation: "gen" });
  assert.deepEqual(plain(adapter.packageWorkspaceParams({ unit_id: "bare", revision: 1 })), { context_unit: "bare", occurrence: null, version: null, generation: null });
});

test("Source Package card has Intake and Catalog modes, one tree, honest empty state, Type column", () => {
  const page = text("../src/app/unit-workspace/page.tsx");
  assert.match(page, /source_mode/);
  assert.match(page, /<CatalogMode \/>/);
  assert.match(page, /<IntakeMode showToolbar=\{false\} \/>/, "Intake mode is Container Studio's screens (phase C3), its tabs in the Sources header");
  const mode = text("../src/components/catalog/catalog-mode.tsx");
  assert.equal((mode.match(/<ResourceTree\b/g) ?? []).length, 1, "exactly one tree");
  assert.doesNotMatch(mode, /FinderNav/, "no separate Roots/Containers navigation beside the tree");
  assert.match(mode, /No containers yet/);
  assert.doesNotMatch(mode, /No accepted containers yet|listAllCatalogUnits|accepted in Intake and moved/);
  assert.match(mode, /typeOf=/);
  assert.doesNotMatch(mode, /method: "(POST|PUT|PATCH|DELETE)"/);
  assert.doesNotMatch(mode, /@\/components\/intake\//, "patterns are copied from the retiring marks screens, not imported");
  const listing = text("../src/donors/dremio/catalog-listing.tsx");
  assert.match(listing, /label: "Type"/);
});
