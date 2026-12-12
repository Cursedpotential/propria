// Contract checks for package processing: the /api/intake process client, the adapter onto Dremio shapes,
// polling, the no-format-picker rule and the Sources wiring. No browser, no live services.
// The marking/browse surface that read the dead Superindex was removed 2026-11-25, with its tests.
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
  runInNewContext(code, { module, exports: module.exports, URLSearchParams, DOMException, ...globals, require: (id) => overrides[id] ?? require(id) });
  return module.exports;
}
const plain = (value) => JSON.parse(JSON.stringify(value));
/** Fake fetch that records the request and answers with a fixed status/body. */
function fakeFetch(status, body, seen) {
  return async (url, init) => { seen.push({ url, init }); return { ok: status < 400, status, text: async () => JSON.stringify(body) }; };
}
const client = (status = 200, body = {}, seen = []) => load("../src/lib/intake-client.ts", { globals: { fetch: fakeFetch(status, body, seen), crypto: { randomUUID: () => "uuid-1" } } });

test("every call uses the contract path, method and query", async () => {
  const seen = [];
  const api = client(200, {}, seen);
  await api.readLatestPackageRun("p/1");
  await api.readPackageProcess("p/1", "wf 2");
  assert.deepEqual(seen.map((s) => s.url), [
    "/api/intake/packages/p%2F1/process",
    "/api/intake/packages/p%2F1/process/wf%202",
  ]);
  assert.ok(seen.every((s) => s.init.method === "GET" && s.init.credentials === "same-origin"));
});

test("processing POSTs with the request key as the Idempotency-Key", async () => {
  const seen = [];
  const api = client(202, { workflow_id: "w" }, seen);
  await api.startPackageProcess("p/1", "rk-3");
  assert.deepEqual(seen.map((s) => [s.url, s.init.method, s.init.headers["Idempotency-Key"]]), [
    ["/api/intake/packages/p%2F1/process", "POST", "rk-3"],
  ]);
  assert.equal(api.newRequestKey(), "uuid-1");
});

test("no intake call carries a mode, and a server refusal keeps its real text", async () => {
  const seen = [];
  const api = client(409, { detail: "Package p/1 is already processing" }, seen);
  await assert.rejects(api.startPackageProcess("p/1", "rk-1"), (e) => e.name === "IntakeError" && e.status === 409 && /already processing \(409\)/.test(e.message));
  assert.ok(seen.every((s) => !s.url.includes("mode=")));
  for (const file of ["package-process-panel.tsx"]) {
    const source = text(`../src/components/intake/${file}`);
    assert.doesNotMatch(source, /useOperatingMode|"LIVE"|"DEV"/, file);
  }
});

test("the process request carries only request_key: there is no format or parser choice", async () => {
  const seen = [];
  await client(202, { workflow_id: "w" }, seen).startPackageProcess("p", "rk");
  assert.deepEqual(plain(JSON.parse(seen[0].init.body)), { request_key: "rk" }, "LIVE");
  const api = client();
  for (const removed of ["PROCESS_FORMATS", "UnresolvedFormatError", "processFormat"]) assert.equal(removed in api, false, removed);
});

test("errors carry status and the upstream detail verbatim", async () => {
  const api = client(409, { detail: "name already used in this container" });
  await assert.rejects(api.startPackageProcess("c", "k"), (error) => error.name === "IntakeError" && error.status === 409 && /name already used in this container \(409\)/.test(error.message));
  const object = client(422, { detail: { message: "path outside root" } });
  await assert.rejects(object.startPackageProcess("p", "k"), /path outside root \(422\)/);
});

test("runIsOpen keeps polling for unknown states and stops on closed ones", () => {
  const api = client();
  for (const state of ["running", "RUNNING", "pending", "started"]) assert.equal(api.runIsOpen(state), true, state);
  for (const state of ["completed", "completed_with_issues", "completed_with_warnings", "failed", "canceled", "terminated"]) assert.equal(api.runIsOpen(state), false, state);
  assert.equal(api.runIsOpen(undefined), false);
  assert.equal(api.packageProcessParam("p-1"), "wf_p-1");
});

test("members link to the reader as soon as the ids exist, with exact package, member, version and generation pins", () => {
  const api = client();
  const member = { path: "Facebook/message_1.json", b2_version: "v1", occurrence_id: "occ-1", version_id: "ver-1", detected_format: "facebook_messenger_json", route: "duckdb", step: "verified", record_count: 12, generation_id: "g1" };
  assert.deepEqual(plain(api.memberReaderParams("p", member)), { view: "reader", context_unit: "p", occurrence: "occ-1", version: "ver-1", generation: "g1" });
  assert.equal(api.memberReaderParams("p", { ...member, occurrence_id: undefined }), null, "no catalog pins, no link");
  assert.deepEqual(plain(api.memberReaderParams("p", { ...member, step: "extracting" })), plain(api.memberReaderParams("p", member)), "the link does not wait for verified");
  assert.equal(api.memberReaderParams("p", { ...member, generation_id: undefined }), null);
  // A partial SBV decode is verified with a note in `error`; it stays readable.
  assert.deepEqual(plain(api.memberReaderParams("p", { ...member, error: "partial decode: 3 rows skipped" })), plain(api.memberReaderParams("p", member)));
});

const selection = load("../src/lib/intake-selection.ts");
const entry = (path, kind = "file", marks = []) => ({ name: path.split("/").filter(Boolean).pop(), path, kind, marks });
const container = (id, path, label = id, root = "b2:vault") => ({ container_id: id, label, root, path, member_count: 3, package_count: 0, manifest_status: "written" });

test("text helpers follow the content constraints", () => {
  assert.equal(selection.middleTruncate("b2:vault", "a/b/c"), "b2:vault/a/b/c");
  assert.equal(selection.middleTruncate("b2:vault", "a/b/c/d/e"), "b2:vault/a/…/d/e");
  assert.equal(selection.shortId("0123456789abcdef"), "01234567");
  assert.equal(selection.pollIntervalMs(0), 1000);
  assert.equal(selection.pollIntervalMs(9999), 1000);
  assert.equal(selection.pollIntervalMs(10000), 3000);
});

const adapter = load("../src/donors/dremio/adapter.ts");
const bucket = { id: "b2:vault", label: "Vault", kind: "b2" };

test("the adapter maps marks and kinds onto Dremio entity types", () => {
  const root = adapter.rootToNode(bucket);
  assert.deepEqual(plain([root.type, root.fullPath, root.meta.kind]), ["SOURCE", ["Vault"], "root"]);
  const folder = adapter.entryToNode({ ...entry("Facebook/", "folder", [{ kind: "container", id: "c1", name: "Facebook" }]), name: "Facebook" }, bucket, root);
  assert.equal(folder.type, "SPACE");
  assert.deepEqual(plain(folder.tags), ["Container: Facebook"]);
  assert.deepEqual(plain(folder.meta.ancestors), [root.id]);
  assert.equal(adapter.entryToNode(entry("a/x.json"), bucket, folder).type, "FILE");
  assert.equal(adapter.entryToNode(entry("a/x.zip", "archive"), bucket, folder).type, "ARCHIVE");
  assert.equal(adapter.entryToNode(entry("a/sub/", "folder"), bucket, folder).type, "FOLDER");
  assert.equal(adapter.treeNodeExpandable(adapter.entryToNode(entry("a/x.zip", "archive"), bucket, folder)), false);
  assert.equal(adapter.treeNodeExpandable(adapter.entryToNode(entry("a/sub/", "folder"), bucket, folder)), true);
  const dataset = adapter.packageToNode({ package_id: "p1", name: "Messenger", member_count: 7 }, container("c1", "Facebook/", "Facebook"));
  assert.deepEqual(plain([dataset.type, dataset.meta.packageId]), ["VIRTUAL_DATASET", "p1"]);
});

test("the container wiki is generated from the manifest and invents nothing", () => {
  const detail = { container: container("c1", "Facebook/", "Facebook"), packages: [{ package_id: "p1", name: "Messenger", member_count: 2 }],
    manifest: { status: "written", path: "Facebook.propria.json", revision: 3, mismatches: ["entry a.json: crc differs"] },
    members: [{ path: "Facebook/a.json", size: 10, b2_version: "v1", status: "changed" }, { path: "Facebook/b.json", size: 5, b2_version: "v2", status: "ok" }], members_next_cursor: null };
  const wiki = adapter.containerWiki(detail, container("c1", "Facebook/", "Facebook"));
  assert.match(wiki, /Manifest written\*\*, revision `3`/);
  assert.match(wiki, /Facebook\.propria\.json/);
  assert.match(wiki, /Mismatches \(1\)/);
  assert.match(wiki, /`Facebook\/a\.json`: changed/);
  assert.doesNotMatch(wiki, /Facebook\/b\.json/, "ok members are not flagged");
  const entity = adapter.containerEntity(detail, container("c1", "Facebook/", "Facebook"));
  assert.equal(entity.columns.length, 2);
  assert.equal(entity.overview.find((field) => field.label === "Flagged members").tone, "warn");
});

test("the manifest and member status text follow the spec", () => {
  const strings = load("../src/components/intake/intake-strings.ts");
  assert.equal(strings.manifestText("credential_missing"), "Mark saved in catalog. Manifest not written: B2 write credential missing.");
  assert.equal(strings.manifestText("pending"), "Writing manifest…");
  assert.equal(strings.manifestText("written", 4), "Manifest rev 4");
  assert.equal(strings.manifestText("failed", undefined, "quota"), "Manifest write failed: quota");
  assert.equal(strings.noRouteText("kakao_html"), "No route for kakao_html");
  assert.equal(strings.S.memberChanged, "changed since mark");
  assert.equal(strings.S.memberMissing, "missing from B2");
});

test("no component on this surface offers a format picker or a move, rename, delete or split control", () => {
  const files = ["package-process-panel", "intake-status"].map((name) => [name, text(`../src/components/intake/${name}.tsx`)]);
  for (const [name, source] of files) {
    assert.doesNotMatch(source, /<select\b|<option\b/, `${name} has no select`);
    assert.doesNotMatch(source, /Choose format|chatgpt_json_array|claude_ai_export_json|PROCESS_FORMATS|UnresolvedFormatError/, `${name} has no format prompt`);
    assert.doesNotMatch(source, />\s*(Move|Rename|Delete|Split)\b/, `${name} has no destructive control`);
    assert.doesNotMatch(source, /localStorage|sessionStorage/, `${name} keeps no browser storage`);
  }
});

test("the Sources card mounts the native Sources module and the old picker, unit browser and Superindex browser are gone", () => {
  const workspace = text("../src/components/units/unit-intake-workspace.tsx");
  assert.doesNotMatch(workspace, /IntakeSourcePackage|DatasetPanels|VaultUnitPicker|LogicalUnitBrowser/);
  for (const gone of ["../src/components/units/vault-unit-picker.tsx", "../src/components/units/logical-unit-browser.tsx", "../src/components/intake/intake-source-package.tsx", "../src/app/datasets/page.tsx"]) assert.throws(() => text(gone), /ENOENT/);
  const page = text("../src/app/unit-workspace/page.tsx");
  // The approved workspace shell retains the operational panels in expansion and uses read-only overview summaries.
  assert.ok(page.includes("<UnitProcessProgress />") && page.includes("<SourcesScreen />") && !page.includes("IntakeCompactCard"));
  const progress = text("../src/components/units/unit-process-progress.tsx");
  assert.ok(progress.includes("PackageProcessPanel") && progress.includes("readOnly"));
});

test("workspace controls use the approved semantic tokens with accessible contrast", () => {
  const css = text("../src/app/unit-workspace/workspace.css");
  const tokenValues = (source) => Object.fromEntries(
    [...source.matchAll(/(--pw-[\w-]+)\s*:\s*([^;]+);/g)].map(([, name, value]) => {
      const token = value.trim();
      return [name, /^#[\da-f]{6}$/i.test(token) ? token.toLowerCase() : token];
    })
  );
  const approved = tokenValues(text("../../../../../../../docs/design/workspace-system/tokens.css"));
  const current = tokenValues(text("../src/app/unit-workspace/workspace-tokens.css"));
  assert.ok(Object.keys(approved).length > 0, "the governed token source was loaded");
  // Owner's 2026-11-12 compact menu ruling, implemented in 890c06954.
  const compactRail = { "--pw-layout-sidebar": "164px", "--pw-layout-navigation-height": "32px" };
  assert.deepEqual(current, { ...approved, ...compactRail }, "the projection matches the approved tokens and compact rail");
  assert.match(css, /@import\s+["']\.\/workspace-tokens\.css["']/);
  assert.match(css, /--ctl:\s*var\(--pw-color-border-control\)/, "legacy control edges map to the approved control token");
  assert.match(css, /\.pw-shell :is\(\.ds-app, \.ds-dialog\) :is\(select, input, textarea\)\s*\{[^}]*border-color:\s*var\(--pw-color-border-control\)/, "embedded reader controls use the approved edge color");
  assert.match(css, /\.pw-shell :focus-visible\s*\{[^}]*outline:\s*var\(--pw-focus-width\) solid var\(--pw-color-accent\)/);
  const luminance = (token) => {
    const hex = current[`--pw-color-${token}`];
    assert.match(hex, /^#[\da-f]{6}$/i, `${token} is an opaque six-digit color`);
    const linear = hex.slice(1).match(/../g).map((channel) => {
      const value = parseInt(channel, 16) / 255;
      return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
    });
    return linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722;
  };
  const contrast = (foreground, background, minimum) => {
    const a = luminance(foreground), b = luminance(background);
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    assert.ok(ratio >= minimum, `${foreground} / ${background}: ${ratio.toFixed(2)}:1 must meet ${minimum}:1`);
  };
  for (const background of ["canvas", "surface", "surface-raised", "surface-hover", "surface-selected"]) {
    for (const foreground of ["text-primary", "text-secondary", "text-muted", "accent", "positive", "attention", "danger"]) contrast(foreground, background, 4.5);
    contrast("border-control", background, 3);
  }
  contrast("on-accent", "accent", 4.5);
  contrast("on-accent", "accent-hover", 4.5);
  for (const file of ["../src/donors/dremio/dremio.css", "../src/components/intake/intake.css"]) {
    const source = text(file).replace(/\/\*[\s\S]*?\*\//g, "");
    assert.doesNotMatch(source, /#(?:ffc|ffd|fe[0-9a-f]|f5a|facc|e6b)|yellow|amber|#(?:2e7d32|3ACBAC|8BD282|22c55e|16a34a)/i, `${file} has no yellow, amber or green`);
    assert.match(text(file), /prefers-reduced-motion/);
  }
});

test("polling, request keys and tree ARIA are wired as the spec says", () => {
  const polled = text("../src/components/intake/use-polled-run.ts");
  assert.match(polled, /pollIntervalMs/);
  assert.match(polled, /state\.error \|\| !isOpen/);
  const panel = text("../src/components/intake/package-process-panel.tsx");
  assert.match(panel, /requestKey\.current \?\?= newRequestKey\(\)/, "one key per intent, reused by retries");
  const node = text("../src/donors/dremio/tree-node.tsx");
  for (const aria of ["aria-level", "aria-setsize", "aria-posinset", "aria-expanded", "aria-checked", "aria-busy", 'role="treeitem"']) assert.ok(node.includes(aria), aria);
  const tree = text("../src/donors/dremio/resource-tree.tsx");
  for (const needle of ['role="tree"', "aria-multiselectable", "Shift", '"Home"', '"End"', "typeahead"]) assert.ok(tree.includes(needle) || tree.includes(needle.replace(/"/g, "")), needle);
});

test("no-worker warning and declared counts follow the backend fields", () => {
  const api = client();
  assert.match(api.noWorkerWarning(true, 0), /no worker is polling/);
  assert.equal(api.noWorkerWarning(true, null), null, "unknown poller count is not reported as zero");
  assert.equal(api.noWorkerWarning(true, 2), null);
  assert.equal(api.noWorkerWarning(false, 0), null);
  assert.deepEqual(plain(api.recordCountText({ record_count: 1200, native_count: 1200 })), { text: "1,200 of 1,200 declared", mismatch: false });
  assert.deepEqual(plain(api.recordCountText({ record_count: 1199, native_count: 1200 })), { text: "1,199 of 1,200 declared", mismatch: true });
  assert.deepEqual(plain(api.recordCountText({ record_count: 5 })), { text: "5", mismatch: false });
  assert.deepEqual(plain(api.recordCountText({})), { text: "—", mismatch: false });
});
