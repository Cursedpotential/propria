// Pure native Studio document projection checks. Synthetic documents, real adapters; no network or service doubles.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { runInNewContext } from "node:vm";
import test from "node:test";
import ts from "typescript";
const require = createRequire(import.meta.url);
const modules = new Map();
function load(relative) {
  const url = new URL(relative, import.meta.url);
  if (modules.has(url.href)) return modules.get(url.href);
  const module = { exports: {} };
  const code = ts.transpileModule(readFileSync(url, "utf8"), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  const resolve = (name) => name === "@/lib/studio-client" ? load("../src/lib/studio-client.ts") : name === "./catalog-adapter" ? load("../src/components/catalog/catalog-adapter.ts") : require(name);
  runInNewContext(code, { module, exports: module.exports, URLSearchParams, require: resolve });
  modules.set(url.href, module.exports);
  return module.exports;
}
const adapter = load("../src/components/catalog/studio-catalog-adapter.ts");
const plain = (value) => JSON.parse(JSON.stringify(value));
const container = { container_id: "ctr_catalog_fixture", record_kind: "working", label: "ChatGPT original exports", membership_revision: 5, tags: ["context"], where_it_is: { bucket: "salem-data", prefix: "vault/propria-containers/ctr_catalog_fixture/", volume: "casevault.placement.vault" } };
const pkg = { package_id: "pkg_catalog_fixture", container_id: container.container_id, owner_container_id: container.container_id, title: "export_2025-12-20_hash.zip", platform: "chatgpt", format: "zip", source_uri: "file:///mnt/b2-vault-v1/chats/chatgpt/_TO_SORT/export_2025-12-20_hash.zip", record_pointer: null, members_total: 1, adopted: true, processable: true, tags: ["ai-chat", "context"], processing: { extract_scope: null, brain_processed_at: null, brain_document_ids: [] } };
const document = { container: { ...container, package_count: 1 }, packages: [pkg], packages_truncated: false };

test("created containers are visible before package reads, processing and consolidation", () => {
  const tree = adapter.buildStudioCatalogTree([container]);
  assert.equal(tree.length, 1);
  assert.equal(tree[0].name, container.label);
  assert.equal(tree[0].id, `container::${container.container_id}`);
  assert.equal(tree[0].resources, undefined, "summary projection does not load every package");
  assert.equal(adapter.studioContainerId(tree[0].id), container.container_id);
  assert.equal(adapter.studioContainerHome(container), `b2://salem-data/${container.where_it_is.prefix}`);
});

test("adopted unprocessed packages keep exact names and IDs under the actual container", () => {
  const [node] = adapter.buildStudioCatalogTree([container], document);
  assert.equal(node.resources.length, 1);
  assert.equal(node.resources[0].name, pkg.title);
  assert.equal(node.resources[0].meta.packageId, pkg.package_id);
  assert.equal(node.resources[0].meta.containerId, container.container_id);
  assert.equal(node.resources[0].meta.status, "adopted");
  assert.equal(adapter.studioPackageProcessing(pkg), "No Brain processing recorded");
  const entity = adapter.studioCatalogEntity(node.resources[0], [container], document);
  const fields = Object.fromEntries(entity.overview.map((field) => [field.label, field.value]));
  assert.equal(fields["Source locator"], pkg.source_uri, "old source location is retained independently of container home");
  assert.equal(fields["Container home"], `b2://salem-data/${container.where_it_is.prefix}`);
  assert.equal(fields.Membership, "Adopted");
});

test("missing location is unknown while created membership stays visible", () => {
  const unknown = { ...container, where_it_is: null };
  const [node] = adapter.buildStudioCatalogTree([unknown]);
  assert.equal(node.name, container.label);
  const fields = Object.fromEntries(adapter.studioCatalogEntity(node, [unknown]).overview.map((field) => [field.label, field.value]));
  assert.equal(fields.Membership, "Created");
  assert.equal(fields["Container home"], "Not recorded");
  assert.doesNotMatch(JSON.stringify(fields), /Not in the Case Vault yet|No container recorded/);
});

test("selected document cannot populate a different container's package children", () => {
  const other = { ...container, container_id: "ctr_other_fixture", label: "Other" };
  const tree = adapter.buildStudioCatalogTree([container, other], document);
  assert.equal(tree.find((node) => node.meta.containerId === other.container_id).resources, undefined);
  const [node] = adapter.buildStudioCatalogTree([container], { ...document, packages_truncated: true, container: { ...document.container, package_count: 7000 } });
  assert.equal(node.meta.packageCount, 7000, "total is not replaced by the bounded loaded length");
  assert.equal(node.resources.length, 1);
});

test("native Catalog cache keys inherit existing Studio live invalidation prefixes", () => {
  assert.deepEqual(plain(adapter.studioCatalogKeys.containers()), ["studio", "containers", "documents"]);
  assert.deepEqual(plain(adapter.studioCatalogKeys.container(container.container_id)), ["studio", "container-view", container.container_id, "documents"]);
});
