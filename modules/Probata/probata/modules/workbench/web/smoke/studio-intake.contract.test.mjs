// Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
// Contract checks for the Intake mode of the Source Package card (plan D9 to D11, phase C3): the /api/studio client (routes,
// bodies, error detail), live-event invalidation, the adapter (vault tree nodes, member tree, findings, scan summary, triage
// filter, URL views) and the page wiring. No browser, no network, no live services.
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
  runInNewContext(code, { module, exports: module.exports, URLSearchParams, JSON, ...globals, require });
  return module.exports;
}
const plain = (value) => JSON.parse(JSON.stringify(value));
const adapter = load("../src/components/studio/studio-adapter.ts");
const ok = (body) => ({ ok: true, status: 200, text: async () => JSON.stringify(body) });

test("client calls the kit's own routes under /api/studio/api", async () => {
  const seen = [];
  const fetch = async (url, init) => { seen.push({ url, method: init.method, body: init.body ? JSON.parse(init.body) : undefined }); return ok([]); };
  const { studioApi } = load("../src/lib/studio-client.ts", { fetch });
  await studioApi.roots();
  await studioApi.tree("vault", "v1/_Incoming");
  await studioApi.containers();
  await studioApi.containerView("c 1");
  await studioApi.findings();
  assert.deepEqual(seen.map((call) => call.url), [
    "/api/studio/api/scan-roots", "/api/studio/api/tree?root=vault&path=v1%2F_Incoming", "/api/studio/api/containers",
    "/api/studio/api/containers/c%201/view", "/api/studio/api/findings",
  ]);
  assert.ok(seen.every((call) => call.method === "GET"), "reads are GETs");
});

test("Sources reads candidates a page at a time and never the whole candidate table (plan step 1)", async () => {
  const seen = [];
  const fetch = async (url) => { seen.push(url); return ok({ candidate_packages: [], next_cursor: null }); };
  const { studioApi } = load("../src/lib/studio-client.ts", { fetch });
  await studioApi.candidatePackages({ after: "pkg_1", limit: 50 });
  await studioApi.candidatePackages({ candidateContainerId: "cc1" });
  assert.deepEqual(seen, ["/api/studio/api/candidates/candidate_packages?limit=50&after=pkg_1", "/api/studio/api/candidates/candidate_packages?limit=50&candidate_container_id=cc1"]);
  assert.equal(studioApi.packages, undefined, "the whole-table candidate read is gone from the client");
  for (const file of ["studio/candidate-list.tsx", "sources/sources-regions.tsx", "sources/create-blocks.tsx", "sources/container-detail.tsx"]) {
    assert.doesNotMatch(text(`../src/components/${file}`), /studioApi\.packages\(/, `${file} does not read every candidate at once`);
  }
  assert.equal(adapter.listedContainerRow({ container_id: "ctr_1", label: "chatgpt", created_at: "2026-11-13", membership_revision: 5, counts: { packages: 1, files: 1, bytes: 9, loose_files: 0 } }).tags.join(" · "), "1 package · 1 file");
});

test("Detect on the mount goes to /scans with the kit's field names; the Superindex listing and triage are gone", async () => {
  const seen = [];
  const fetch = async (url, init) => { seen.push({ url, method: init.method, body: JSON.parse(init.body) }); return ok({ containers: 0 }); };
  const { studioApi } = load("../src/lib/studio-client.ts", { fetch });
  await studioApi.scan({ rootId: "vault", subpath: "", provider: "phone", recursive: false, inspectZip: true });
  assert.equal(studioApi.superindex, undefined);
  assert.equal(studioApi.triage, undefined);
  assert.deepEqual(plain(seen), [
    { url: "/api/studio/api/scans", method: "POST", body: { root_id: "vault", subpath: "", provider: "phone", inspect_zip: true, recursive: false } },
  ]);
});

test("package tree, preview, raw and roster call the kit's own routes; the retired Accept tray is gone", async () => {
  const seen = [];
  const fetch = async (url, init) => { seen.push({ url, method: init.method ?? "GET" }); return { ...ok([]), blob: async () => "bytes" }; };
  const { studioApi, studioPackageRawUrl } = load("../src/lib/studio-client.ts", { fetch });
  await studioApi.roster();
  await studioApi.package("p 1");
  await studioApi.packageTree("p1");
  await studioApi.packagePreview("p1", "a b/x.zip/c.txt", "c.txt", 2);
  await studioApi.packageRaw("p1", "img.jpg");
  assert.equal(studioApi.outbox, undefined);
  assert.equal(studioApi.stage, undefined);
  assert.equal(studioApi.accept, undefined);
  assert.deepEqual(plain(seen), [
    { url: "/api/studio/api/roster", method: "GET" },
    { url: "/api/studio/api/packages/p%201", method: "GET" },
    { url: "/api/studio/api/packages/p1/tree", method: "GET" },
    { url: "/api/studio/api/packages/p1/preview?path=a+b%2Fx.zip%2Fc.txt&entry=c.txt&page=2", method: "GET" },
    { url: "/api/studio/api/packages/p1/raw?path=img.jpg&entry=", method: "GET" },
  ]);
  assert.equal(studioPackageRawUrl("p1", "v.mp4"), "/api/studio/api/packages/p1/raw?path=v.mp4&entry=");
});

test("client reports the kit's own error detail and status", async () => {
  const fetch = async () => ({ ok: false, status: 503, text: async () => JSON.stringify({ detail: "Set TEMPORAL_ADDRESS on the Platform API" }) });
  const { studioApi } = load("../src/lib/studio-client.ts", { fetch });
  await assert.rejects(studioApi.smsPropose("v", ""), (error) => error.status === 503 && /TEMPORAL_ADDRESS/.test(error.message));
});

test("a pushed working-table change invalidates the Intake reads; occurrences and other tables are ignored", () => {
  const client = load("../src/lib/studio-client.ts", { fetch: async () => { throw new Error("no fetch"); } });
  const calls = [];
  const queryClient = { invalidateQueries: async (filter) => { calls.push(plain(filter.queryKey)); } };
  assert.equal(client.applyStudioLiveEvent(queryClient, { table: "cs_occurrence" }), false);
  assert.equal(client.applyStudioLiveEvent(queryClient, { table: "context_unit_catalog" }), false);
  assert.equal(calls.length, 0);
  assert.equal(client.applyStudioLiveEvent(queryClient, { table: "cs_package", record: { container_id: "c1" } }), true);
  assert.deepEqual(calls, [["studio", "containers"], ["studio", "container-listing"], ["studio", "packages"], ["studio", "candidates"], ["studio", "findings"], ["studio", "roster"], ["studio", "package"], ["studio", "container-view", "c1"]]);
  calls.length = 0;
  assert.equal(client.applyStudioLiveEvent(queryClient, { table: "cs_outbox", record: { container_id: "c1" } }), false);
  const live = text("../src/components/studio/use-sources-live.ts");
  assert.match(live, /applyCatalogLiveEvent/, "one stream serves the Catalog mode too");
});

test("vault tree: roots are SOURCEs, folders FOLDERs, archives ARCHIVEs, files FILEs", () => {
  const root = adapter.rootNode({ id: "vault", name: "vault", exists: true });
  assert.equal(root.type, "SOURCE");
  assert.equal(adapter.rootNode({ id: "x", name: "x", exists: false }).state.status, "bad");
  const kinds = [{ name: "v1", path: "v1", kind: "dir", size: null }, { name: "+1906.zip", path: "+1906.zip", kind: "file", size: 9 }, { name: "a.txt", path: "a.txt", kind: "file", size: 1 }]
    .map((entry) => adapter.entryNode(entry, "vault", root));
  assert.deepEqual(plain(kinds.map((node) => [node.type, node.fullPath.join("/"), node.meta.path])), [["FOLDER", "vault/v1", "v1"], ["ARCHIVE", "vault/+1906.zip", "+1906.zip"], ["FILE", "vault/a.txt", "a.txt"]]);
  assert.equal(adapter.studioNodeId("vault", "v1"), kinds[0].id);
  for (const name of ["a.tar.bz2", "a.tbz2", "a.txz", "a.json.gz", "a.xz", "a.7z"]) assert.equal(adapter.isArchiveName(name), true);
  assert.equal(adapter.isArchiveName("a.json"), false);
});

test("member tree groups paths into folders with file counts, folders first", () => {
  const tree = adapter.memberTree(["b/x.json", "b/c/y.jpg", "a.zip", "b/x.json"], "t");
  assert.deepEqual(plain(tree.map((node) => [node.type, node.name, node.meta.files ?? null])), [["FOLDER", "b", 2], ["ARCHIVE", "a.zip", null]]);
  assert.deepEqual(plain(tree[0].resources.map((node) => node.name)), ["c", "x.json"]);
});

test("findings and scan summaries keep the kit's wording; missing parts list candidates", () => {
  assert.equal(adapter.findingTitle("expected_not_found"), "expected not found");
  assert.equal(adapter.findingText({ detail: "gap", unresolved_count: 2, expected_count: 5, expected_by: "index.txt" }), "gap · 2 missing of 5 · expected by index.txt");
  assert.deepEqual(plain(adapter.missingParts({ candidates: [{ key: "v1/a.jpg", size: 3, sha1: "ab" }] })), ["v1/a.jpg  (3 bytes, sha1 ab)"]);
  assert.deepEqual(plain(adapter.missingParts({ references: ["r1"] })), ["r1"]);
  assert.equal(adapter.scanSummary({ candidate_containers: 1, candidate_packages: 2, unresolved: 3, stats: { rows: 10, objects_read: 1, expected_found_elsewhere: 0, expected_not_found: 4 } }),
    "1 candidate containers · 2 candidate packages · 3 unresolved findings · 10 catalog rows · 1 files read · 0 found elsewhere · 4 not found");
  assert.equal(adapter.evidenceText({ payload: { identity_basis: "matching_phone_stem", evidence: [{ rule: "stem", strength: 0.9 }] } }), "Files share one +number stem · stem · strength 0.9");
});

test("the card's Intake mode is Workbench components, not an iframe or a second app", () => {
  const page = text("../src/app/unit-workspace/page.tsx");
  assert.match(page, /<SourcesScreen active=\{active\} \/>/, "the expanded card is the one Sources screen (plan regions A to E)");
  assert.doesNotMatch(page, /<iframe/);
  assert.match(page, /useSourcesLive\(active\)/, "the retained Sources module streams only while active");
  assert.match(page, /<SourcesView active=\{expanded === "package"\}/, "only the visible Sources panel enables its live stream");
  assert.match(page, /<WorkspaceSummary /, "collapsed cards use read-only source-aware summaries");
  const summary = text("../src/app/unit-workspace/workspace-summary.tsx");
  assert.match(summary, /useSourcesCounts\(\)/, "the Sources summary uses the existing catalog counts");
  assert.match(summary, /value: count\(counts\.containers\),\s*label: "Cells"/);
  assert.doesNotMatch(summary, /Cataloged units|Working containers/, "the retired intake unit catalog is not read for counts (owner, 2026-11-09)");
  assert.match(summary, /<ContainerSummary /, "the Sources card lists the live Container Studio containers");
  const card = text("../src/app/unit-workspace/container-summary.tsx");
  assert.match(
    card,
    /<B2Search\s*\/>\s*<CreatedContainers\s+listing=\{listing\}\s+params=\{params\}\s*\/>\s*<CreateContainer\s*\/>/,
    "the Sources card shows B2 search, the created cells, and the create form in that order",
  );
  assert.match(card, /rows\.length\s*\?\s*"Your cells"\s*:\s*"No cells created yet"/);
  assert.match(card, /A cell exists only when you create one/);
  assert.match(text("../src/app/unit-workspace/create-container.tsx"), /membershipApi\.create\(/, "creating a container goes through the one membership client");
  for (const file of ["container-summary.tsx", "create-container.tsx", "b2-search.tsx"]) {
    assert.doesNotMatch(text(`../src/app/unit-workspace/${file}`).replace(/\/\*[\s\S]*?\*\//g, ""), /\b(unit|accept(ed)?|seal(ed)?|kit|mark(ed)?|approved)\b/i, `${file} uses none of the retired words`);
  }
  const screen = text("../src/components/sources/sources-regions.tsx");
  assert.match(screen, /@\/donors\/dremio\/resource-tree/, "the folder tree is the ported Dremio tree");
  assert.match(text("../src/components/sources/containers-listing.tsx"), /@\/donors\/dremio\/catalog-listing/, "the container list is the ported Dremio listing");
  assert.doesNotMatch(screen, /@\/components\/intake\//, "nothing calls the retiring marks screens");
  for (const gone of ["studio/intake-mode.tsx", "studio/package-triage.tsx", "studio/container-panel.tsx", "catalog/catalog-mode.tsx", "sources/sources-shell.tsx",
    "studio/assembly-pane.tsx", "studio/use-studio-assembly.ts"]) {
    assert.throws(() => text(`../src/components/${gone}`), /ENOENT/, `${gone} was removed (Sources plan step 8)`);
  }
  for (const file of ["sources/sources-regions.tsx", "sources/create-blocks.tsx", "sources/container-detail.tsx", "sources/detect.tsx", "studio/use-studio-tree.ts"]) {
    assert.doesNotMatch(text(`../src/components/${file}`), /(?<![.\w])fetch\(/, `${file} reads only through the clients`);
  }
});

// Task searchpkg (Matt 2026-11-21 01:23-01:26): any search hit or browsed file or folder becomes a package block with a
// package type; the loose-file accept chain is gone. Byline: Claude Code · Opus 5.5 · 2026-11-21.
test("a package from any selected file or folder: locate, expand, package types; no accept-packages call from the web", async () => {
  const seen = [];
  const fetch = async (url, init) => { seen.push({ url, method: init.method, body: init.body ? JSON.parse(init.body) : undefined }); return ok({}); };
  const client = load("../src/lib/studio-client.ts", { fetch });
  const code = ts.transpileModule(text("../src/lib/studio-membership-client.ts"), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  const module = { exports: {} };
  runInNewContext(code, { module, exports: module.exports, URLSearchParams, JSON, fetch, require: (id) => { if (id === "./studio-client") return client; throw new Error(id); } });
  const { proposalApi, membershipApi } = module.exports;
  await proposalApi.packageTypes();
  await proposalApi.locate("b2:salem-data/a b/c.xml");
  await proposalApi.expandSelection([{ root_id: "salem-data", path: "a/b.xml" }]);
  assert.deepEqual(plain(seen), [
    { url: "/api/studio/api/package-types", method: "GET" },
    { url: "/api/studio/api/vault/locate?key=b2%3Asalem-data%2Fa+b%2Fc.xml", method: "GET" },
    { url: "/api/studio/api/selections/expand", method: "POST", body: { items: [{ root_id: "salem-data", path: "a/b.xml" }] } },
  ]);
  assert.equal(membershipApi.accept, undefined, "the web no longer adopts loose files outside the block approval");
  const screen = text("../src/components/sources/sources-regions.tsx");
  assert.match(screen, /onToggleExpanded=\{toggle\}/, "the folder tree expands independently of preview");
  assert.match(screen, /<PackageMembership\b/, "selected items appear in the package membership panel");
  assert.doesNotMatch(screen, /AssemblyPane|AssemblyBrowser|useStudioAssembly/, "the source tree is the single Browse picker");
  assert.match(screen, /<ResourceTree\b[\s\S]*?onToggleExpanded=\{toggle\}/, "folder tree retains independent navigation");
  assert.match(screen, /<FolderFiles\b[\s\S]*?actions=\{actions\}/, "folder listing receives shared package selection actions");
  assert.match(screen, /type="checkbox"[\s\S]*?checked=\{!!parent \|\| actions\.direct\(item\)\}[\s\S]*?onChange=\{\(event\) => actions\.pick\(item, event\.target\.checked\)\}/, "file and folder rows reflect and update package membership");
  const placement = text("../src/components/sources/create-blocks.tsx");
  assert.match(placement, /proposalApi.prepareApply\(/, "Review freezes the complete selected membership");
  assert.match(text("../src/components/sources/apply-placement.ts"), /cellOperations.apply\(/, "Apply places those reviewed pins");
});
