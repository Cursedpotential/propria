// Contract checks for the intake selection surface: the /api/intake client, the ADR-0101 selection rules, the adapter onto Dremio shapes,
// polling, the no-format-picker rule and the Source Package wiring. No browser, no live services.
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
  await api.listIntakeRoots();
  await api.readIntakeTree({ root: "b2:vault", prefix: "Messenger/inbox/", cursor: "c1" });
  await api.searchIntake({ q: "katrina sms", root: "b2:vault" });
  await api.searchIntake({ q: "katrina sms", cursor: "s2" });
  await api.listIntakeContainers("k2");
  await api.readIntakeContainer("c/1", "m3");
  await api.readContainerWorkflow("c/1", "wf 1");
  await api.readPackageProcess("p/1", "wf 2");
  assert.deepEqual(seen.map((s) => s.url), [
    "/api/intake/roots",
    "/api/intake/tree?root=b2%3Avault&prefix=Messenger%2Finbox%2F&cursor=c1",
    "/api/intake/search?q=katrina+sms&root=b2%3Avault",
    "/api/intake/search?q=katrina+sms&cursor=s2",
    "/api/intake/containers?cursor=k2",
    "/api/intake/containers/c%2F1?members_cursor=m3",
    "/api/intake/containers/c%2F1/workflow/wf%201",
    "/api/intake/packages/p%2F1/process/wf%202",
  ]);
  assert.ok(seen.every((s) => s.init.method === "GET" && s.init.credentials === "same-origin"));
});

test("marking and processing POST the contract bodies with the request key as the Idempotency-Key", async () => {
  const seen = [];
  const api = client(202, { container_id: "c", workflow_id: "w" }, seen);
  await api.markContainer({ root: "b2:vault", path: "Facebook/", label: "FB export", request_key: "rk-1" });
  await api.markPackage("c/1", { name: "Messenger", members: [{ path: "Facebook/message_1.json" }], request_key: "rk-2" });
  await api.startPackageProcess("p/1", "rk-3");
  assert.deepEqual(seen.map((s) => [s.url, s.init.method, s.init.headers["Idempotency-Key"]]), [
    ["/api/intake/containers", "POST", "rk-1"],
    ["/api/intake/containers/c%2F1/packages", "POST", "rk-2"],
    ["/api/intake/packages/p%2F1/process", "POST", "rk-3"],
  ]);
  assert.deepEqual(plain(JSON.parse(seen[0].init.body)), { root: "b2:vault", path: "Facebook/", label: "FB export", request_key: "rk-1" });
  assert.deepEqual(plain(JSON.parse(seen[1].init.body)), { name: "Messenger", members: [{ path: "Facebook/message_1.json" }], request_key: "rk-2" });
  assert.equal(api.newRequestKey(), "uuid-1");
});

test("no intake call carries a mode, and a server refusal keeps its real text", async () => {
  const seen = [];
  const api = client(409, { detail: "Package p/1 is already processing" }, seen);
  await assert.rejects(api.markContainer({ root: "b2:vault", path: "Facebook/", request_key: "rk-1" }), (e) => e.name === "IntakeError" && e.status === 409 && /already processing \(409\)/.test(e.message));
  assert.ok(seen.every((s) => !s.url.includes("mode=")));
  for (const file of ["mark-dialogs.tsx", "container-page.tsx", "package-process-panel.tsx"]) {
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
  await assert.rejects(api.markPackage("c", { name: "x", members: [], request_key: "k" }, "LIVE"), (error) => error.name === "IntakeError" && error.status === 409 && /name already used in this container \(409\)/.test(error.message));
  const object = client(422, { detail: { message: "path outside root" } });
  await assert.rejects(object.markContainer({ root: "r", path: "p", request_key: "k" }, "LIVE"), /path outside root \(422\)/);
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
const item = (path, kind, marks, root = "b2:vault") => ({ root, entry: entry(path, kind, marks) });
const container = (id, path, label = id, root = "b2:vault") => ({ container_id: id, label, root, path, member_count: 3, package_count: 0, manifest_status: "written" });

test("Mark container needs exactly one folder or archive, not already marked, not inside a container", () => {
  const known = [container("c1", "Facebook/", "Facebook")];
  assert.deepEqual(plain(selection.validateMarkContainer([], known)), { ok: false, reason: "Select one folder or archive" });
  assert.equal(selection.validateMarkContainer([item("a/x.json", "file")], known).reason, "Select one folder or archive");
  assert.equal(selection.validateMarkContainer([item("a/", "folder"), item("b/", "folder")], known).reason, "Select one folder or archive");
  assert.equal(selection.validateMarkContainer([item("SMS/", "folder")], known).ok, true);
  assert.equal(selection.validateMarkContainer([item("SMS/backup.zip", "archive")], known).ok, true);
  assert.equal(selection.validateMarkContainer([item("Facebook/", "folder", [{ kind: "container", id: "c1", name: "Facebook" }])], known).reason, "Already marked as container Facebook");
  assert.equal(selection.validateMarkContainer([item("Facebook/inbox/", "folder")], known).reason, "Inside container Facebook");
});

test("an archive and its extracted sibling are one container selection", () => {
  const known = [];
  const pair = [item("SMS/backup.zip", "archive"), item("SMS/backup/", "folder")];
  assert.equal(selection.validateMarkContainer(pair, known).ok, true);
  assert.equal(selection.archivePair(pair).folder.entry.path, "SMS/backup/");
  assert.equal(selection.validateMarkContainer([item("SMS/backup.zip", "archive"), item("SMS/other/", "folder")], known).ok, false);
});

test("Mark package needs everything inside one marked container and allows overlap", () => {
  const known = [container("c1", "Facebook/", "Facebook"), container("c2", "SMS/", "SMS")];
  assert.equal(selection.validateMarkPackage([], known).ok, false);
  assert.equal(selection.validateMarkPackage([item("Elsewhere/a.json", "file")], known).reason, "Selection is outside any container: mark the container first");
  const spans = selection.validateMarkPackage([item("Facebook/a.json", "file"), item("SMS/b.xml", "file")], known);
  assert.equal(spans.ok, false);
  assert.equal(spans.reason, "Selection spans 2 containers: a package never spans containers");
  const overlap = selection.validateMarkPackage([item("Facebook/a.json", "file", [{ kind: "package", id: "p9", name: "Other" }]), item("Facebook/images/", "folder")], known);
  assert.equal(overlap.ok, true);
  assert.equal(overlap.container.container_id, "c1");
});

test("check state is mixed when only descendants are checked", () => {
  const map = new Map([["b2:vault::Facebook/inbox/a.json", item("Facebook/inbox/a.json", "file")]]);
  assert.equal(selection.checkStateFor("b2:vault", "Facebook/inbox/a.json", map), "true");
  assert.equal(selection.checkStateFor("b2:vault", "Facebook/", map), "mixed");
  assert.equal(selection.checkStateFor("b2:vault", "SMS/", map), "false");
  assert.equal(selection.checkStateFor("other", "Facebook/", map), "false");
});

test("text helpers follow the content constraints", () => {
  assert.equal(selection.countsText([item("a", "file"), item("b", "file"), item("c", "file"), item("d/", "folder")]), "3 files, 1 folder");
  assert.equal(selection.middleTruncate("b2:vault", "a/b/c"), "b2:vault/a/b/c");
  assert.equal(selection.middleTruncate("b2:vault", "a/b/c/d/e"), "b2:vault/a/…/d/e");
  assert.equal(selection.shortId("0123456789abcdef"), "01234567");
  assert.equal(selection.pollIntervalMs(0), 1000);
  assert.equal(selection.pollIntervalMs(9999), 1000);
  assert.equal(selection.pollIntervalMs(10000), 3000);
});

test("folder members are expanded to files by following every cursor, without a cap", async () => {
  const pages = {
    "Facebook/": [{ entries: [entry("Facebook/a.json"), entry("Facebook/images/", "folder")], next_cursor: "n1" }, { entries: [entry("Facebook/b.json")], next_cursor: null }],
    "Facebook/images/": [{ entries: Array.from({ length: 2500 }, (_, i) => entry(`Facebook/images/${i}.jpg`)), next_cursor: null }],
  };
  const calls = [];
  const read = async ({ prefix, cursor }) => { calls.push([prefix, cursor ?? null]); return { root: "r", prefix, ...pages[prefix][cursor ? 1 : 0] }; };
  const paths = await selection.collectMemberPaths([item("Facebook/", "folder"), item("Facebook/a.json", "file")], read);
  assert.equal(paths.length, 2 + 2500);
  assert.deepEqual(calls, [["Facebook/", null], ["Facebook/images/", null], ["Facebook/", "n1"]]);
  assert.equal(new Set(paths).size, paths.length, "duplicates are removed");
});

test("package selectors keep folders as trailing-slash prefixes and checked files as their own paths", () => {
  // The tree API lists folders without a trailing slash; the backend resolves a selector ending in "/" against the container's members, page by page.
  const picked = [item("Exports/FB", "folder"), item("Exports/FB/", "folder"), item("Exports/FB/message_1.json", "file"), item("Exports/Other/readme.txt", "file"), item("Exports/Other/bundle.zip", "archive"), item("Exports/Other/readme.txt", "file")];
  assert.deepEqual(plain(selection.packageSelectors(picked)), [{ path: "Exports/FB/" }, { path: "Exports/Other/readme.txt" }, { path: "Exports/Other/bundle.zip" }]);
  assert.deepEqual(plain(selection.packageSelectors([item("a", "folder"), item("ab/x.json", "file")])), [{ path: "a/" }, { path: "ab/x.json" }], "a folder does not swallow a sibling that merely shares its prefix");
  assert.deepEqual(plain(selection.packageSelectors([])), []);
});

test("a huge folder is submitted as one selector: the request body stays far below Intake's 1.5 MiB bound", async () => {
  // 100,000 files under one folder would be about 6 MB as expanded paths; as a selector it is a few dozen bytes.
  const selectors = selection.packageSelectors([item("Messenger/inbox/huge", "folder")]);
  assert.deepEqual(plain(selectors), [{ path: "Messenger/inbox/huge/" }]);
  const seen = [];
  await client(202, { package_id: "p", workflow_id: "w" }, seen).markPackage("c1", { name: "Huge", members: selectors, request_key: "rk" }, "LIVE");
  assert.ok(seen[0].init.body.length < 200, seen[0].init.body);
  assert.deepEqual(plain(JSON.parse(seen[0].init.body).members), [{ path: "Messenger/inbox/huge/" }]);
  // The dialog submits selectors; folder expansion is only used to show a count and never feeds the request.
  const dialogs = text("../src/components/intake/mark-dialogs.tsx");
  assert.match(dialogs, /members: selectors/);
  assert.doesNotMatch(dialogs, /members: files\.paths|paths\.map\(\(path\) => \(\{ path \}\)\)/);
  assert.match(dialogs, /disabled=\{invalid \|\| selectors\.length === 0 \|\| mutation\.isPending\}/, "Mark does not wait for the count walk");
});

test("search hits are mapped back to their configured B2 root and the root prefix is removed", () => {
  const roots = [{ id: "b2-vault", label: "Vault", kind: "b2" }, { id: "b2-other", label: "Other", kind: "b2" }, { id: "catalog", label: "Superindex catalog", kind: "catalog" }];
  const hit = (path, extra = {}) => ({ ...entry(path), ...extra });
  // Unscoped: the server sent the full key as `path` and the root-relative path as `root_path`.
  const placed = selection.placeSearchHit(hit("consignatio/casevault/Exports/FB/message_1.json", { root: "b2-vault", root_path: "Exports/FB/message_1.json" }), "catalog", roots);
  assert.equal(placed.root.id, "b2-vault");
  assert.equal(placed.entry.path, "Exports/FB/message_1.json");
  assert.equal("root_path" in placed.entry || "root" in placed.entry, false, "server-only fields are not kept on the entry");
  // A second root is chosen by the hit, not by position.
  assert.equal(selection.placeSearchHit(hit("x/y.json", { root: "b2-other", root_path: "y.json" }), "catalog", roots).root.id, "b2-other");
  // No configured root covers the key: shown, not markable.
  for (const unplaced of [hit("elsewhere/a.json", { root: null, root_path: null }), hit("elsewhere/a.json"), hit("p/a.json", { root: "catalog", root_path: "a.json" }), hit("p/a.json", { root: "gone", root_path: "a.json" })]) {
    const result = selection.placeSearchHit(unplaced, "catalog", roots);
    assert.equal(result.root, null, JSON.stringify(unplaced));
    assert.equal(result.entry.path, unplaced.path, "an unplaced hit keeps the path the server sent");
  }
  // A search scoped to a B2 root already returns root-relative paths.
  const scoped = selection.placeSearchHit(hit("Exports/FB/message_1.json"), "b2-vault", roots);
  assert.deepEqual(plain([scoped.root.id, scoped.entry.path]), ["b2-vault", "Exports/FB/message_1.json"]);
});

test("a placed hit is checkable under its B2 root and an unplaced hit or catalog entry is shown but not checkable, with the reason as text", () => {
  const strings = load("../src/components/intake/intake-strings.ts");
  const b2 = { id: "b2-vault", label: "Vault", kind: "b2" };
  const parent = { id: "b2-vault::", fullPath: ["Vault"], meta: { ancestors: [] } };
  const good = adapter.entryToNode(entry("Exports/FB/message_1.json"), b2, parent, {});
  assert.equal(good.meta.root, "b2-vault");
  assert.equal(good.meta.unselectableReason, undefined);
  const stray = adapter.entryToNode(entry("elsewhere/a.json"), { id: "catalog", label: "Superindex catalog", kind: "catalog" }, parent, { unselectableReason: strings.S.hitOutsideRoots });
  assert.match(stray.meta.unselectableReason, /not under any configured B2 root/);
  // The surface prints the reason and never offers the checkbox for it.
  const source = text("../src/components/intake/intake-source-package.tsx");
  assert.match(source, /function isCheckableNode\(node: DremioNode\): boolean \{[^}]*!node\.meta\?\.unselectableReason/);
  assert.match(source, /role="note"[^>]*>\{reason\}/);
  assert.match(source, /placeSearchHit\(hit, page\.root, known\)/);
  assert.doesNotMatch(source, /rootById\.get\(page\.root/, "the whole page is no longer pinned to one fallback root");
  const treeSource = text("../src/components/intake/use-intake-tree.ts");
  assert.match(treeSource, /root\.kind === "catalog" \? \{ unselectableReason: S\.catalogEntry \}/, "catalog tree rows cannot be marked either");
});

test("marking refreshes when its workflow closes, for container and package marks alike", () => {
  const api = client();
  // Settled means closed, or that the read failed; an unread or open run keeps the watcher alive.
  assert.equal(api.markingSettled(undefined, false), false);
  assert.equal(api.markingSettled({ state: "running" }, false), false);
  assert.equal(api.markingSettled({ state: "completed" }, false), true);
  assert.equal(api.markingSettled({ state: "completed_with_warnings" }, false), true);
  assert.equal(api.markingSettled({ state: "failed" }, false), true);
  assert.equal(api.markingSettled(undefined, true), true, "a failed read still refreshes once");
  // What is invalidated: the container list and the container the mark changed.
  assert.deepEqual(plain(api.markingRefreshKeys({ kind: "container", id: "c1" })), [["intake-containers"], ["intake-container", "c1"]]);
  assert.deepEqual(plain(api.markingRefreshKeys({ kind: "package", id: "p1", containerId: "c9" })), [["intake-containers"], ["intake-container", "c9"]]);
  const source = text("../src/components/intake/intake-source-package.tsx");
  // The receipt's workflow id is kept for both kinds and polled with the shared helper; the refresh runs on close, not on the POST.
  assert.match(source, /usePolledRun\(\{ queryKey: \["intake-container-workflow", containerId, result\.workflowId\]/);
  assert.match(source, /readContainerWorkflow\(containerId, result\.workflowId, signal\)/);
  assert.match(source, /isOpen: \(data\) => !data \|\| runIsOpen\(data\.state\)/);
  assert.match(source, /markingSettled\(run\.data, !!run\.error\)/);
  assert.match(source, /<MarkingWatcher key=\{result\.workflowId\}/);
  const onMarked = /const onMarked = useCallback\(\(result: MarkedResult\) => \{([\s\S]*?)\}, \[go\]\);/.exec(source)?.[1] ?? "";
  assert.match(onMarked, /setMarking/);
  assert.doesNotMatch(onMarked, /invalidateQueries|tree\.refresh|refreshTree/, "no refresh at POST time: nothing is persisted yet");
  const onSettled = /const onMarkSettled = useCallback\(\(result: MarkedResult\) => \{([\s\S]*?)\}, \[refreshTree, queryClient\]\);/.exec(source)?.[1] ?? "";
  assert.match(onSettled, /refreshTree\(\)/);
  assert.match(onSettled, /markingRefreshKeys\(result\)/);
  // The shared helper keeps the 1 s then 3 s schedule.
  const polled = text("../src/components/intake/use-polled-run.ts");
  assert.match(polled, /pollIntervalMs/);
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
  const files = ["intake-source-package", "selection-tray", "mark-dialogs", "package-process-panel", "package-page", "container-page", "intake-status", "intake-compact-card"].map((name) => [name, text(`../src/components/intake/${name}.tsx`)]);
  for (const [name, source] of files) {
    assert.doesNotMatch(source, /<select\b|<option\b/, `${name} has no select`);
    assert.doesNotMatch(source, /Choose format|chatgpt_json_array|claude_ai_export_json|PROCESS_FORMATS|UnresolvedFormatError/, `${name} has no format prompt`);
    assert.doesNotMatch(source, />\s*(Move|Rename|Delete|Split)\b/, `${name} has no destructive control`);
    assert.doesNotMatch(source, /localStorage|sessionStorage/, `${name} keeps no browser storage`);
  }
});

test("the Sources card mounts the native Sources module and the old picker and unit browser are gone", () => {
  const workspace = text("../src/components/units/unit-intake-workspace.tsx");
  assert.ok(workspace.includes("IntakeSourcePackage"));
  assert.doesNotMatch(workspace, /VaultUnitPicker|LogicalUnitBrowser/);
  for (const gone of ["../src/components/units/vault-unit-picker.tsx", "../src/components/units/logical-unit-browser.tsx"]) assert.throws(() => text(gone), /ENOENT/);
  const page = text("../src/app/unit-workspace/page.tsx");
  // The approved workspace shell retains the operational panels in expansion and uses read-only overview summaries.
  assert.ok(page.includes("<UnitProcessProgress />") && page.includes("<SourcesModule ") && page.includes("<IntakeMode showToolbar={false} />") && !page.includes("IntakeCompactCard"));
  const progress = text("../src/components/units/unit-process-progress.tsx");
  assert.ok(progress.includes("PackageProcessPanel") && progress.includes("readOnly"));
});

test("workspace controls use the approved semantic tokens with accessible contrast", () => {
  const css = text("../src/app/unit-workspace/workspace.css");
  const tokenValues = (source) => Object.fromEntries([...source.matchAll(/(--pw-[\w-]+)\s*:\s*([^;]+);/g)].map(([, name, value]) => [name, value.trim()]));
  const approved = tokenValues(text("../../../../../../../docs/design/workspace-system/tokens.css"));
  const current = tokenValues(text("../src/app/unit-workspace/workspace-tokens.css"));
  assert.ok(Object.keys(approved).length > 0, "the governed token source was loaded");
  assert.deepEqual(current, approved, "the app token projection matches the approved design package");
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
  const dialogs = text("../src/components/intake/mark-dialogs.tsx");
  assert.match(dialogs, /useState\(\(\) => newRequestKey\(\)\)/, "minted when the dialog opens");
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

test("search follows next_cursor: the box offers more matches instead of presenting page one as complete", () => {
  const page = text("../src/components/intake/intake-source-package.tsx");
  assert.match(page, /searchIntake\(\{ q, cursor \}/);
  assert.match(page, /page\.next_cursor/);
  assert.match(page, /next: next \? \(nextSignal\) => read\(next, nextSignal\) : undefined/);
  const box = text("../src/donors/dremio/resource-tree.tsx");
  assert.match(box, /export interface SearchResultsPage \{ results: DremioNode\[\]; next\?:/);
  assert.match(box, /More matches/);
  assert.match(box, /\[\.\.\.previous\.results, \.\.\.page\.results\]/, "the next page is appended, never replacing what was shown");
});
