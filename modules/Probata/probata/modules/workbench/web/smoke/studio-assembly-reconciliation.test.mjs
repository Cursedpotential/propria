// Pure receipt reconciliation checks; no simulated service or browser acceptance claims.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { runInNewContext } from "node:vm";
import test from "node:test";
import ts from "typescript";

const nativeRequire = createRequire(import.meta.url);
function load(relative) {
  const source = readFileSync(new URL(relative, import.meta.url), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  const module = { exports: {} };
  const require = id => {
    if (id === "react") return nativeRequire(id);
    if (id === "@/lib/studio-membership-client") return load("../src/lib/studio-membership-client.ts");
    if (id === "./studio-client") return load("../src/lib/studio-client.ts");
    throw new Error(`Unexpected runtime dependency: ${id}`);
  };
  runInNewContext(code, { module, exports: module.exports, require, URLSearchParams, JSON });
  return module.exports;
}
const { reconcileAcceptedDraft, removeFolderSelection, toggleRetainedSelection } = load("../src/components/studio/use-studio-assembly.ts");
const plain = value => JSON.parse(JSON.stringify(value));
const draft = () => ({ target: "c1", sources: [{ entryId: "direct", key: "vault/a" }, { entryId: "grouped", key: "vault/b" }, { entryId: "later", key: "vault/c" }],
  proposals: [{ proposal_id: "p1", proposal_revision: "v1" }, { proposal_id: "p2", proposal_revision: "v2" }],
  folders: [{ key: "vault", members: ["vault/a", "vault/b", "vault/c"] }],
  changes: { c1: { decisions: { a1: "exclude", a2: "include" }, paths: { a1: "new/path", a2: "later/path" }, removed: ["old", "later"] }, c2: { decisions: { b1: "exclude" }, paths: {}, removed: [] } },
});
const command = { request_key: "same-request", expected_membership_revision: 1, packages: [{ proposal_id: "p1", proposal_revision: "v1" }],
  member_decisions: [{ entry_id: "direct", decision: "include" }, { association_id: "a1", decision: "exclude" }],
  edits: [{ operation: "create_package", label: "group", member_entry_ids: ["grouped"] }, { operation: "set_relative_path", association_id: "a1", path: "new/path" }, { operation: "remove_package", package_id: "old" }],
};

test("unchecking a folder preserves independent choices, exclusions and overlapping scopes", () => {
  const original = { ...draft(), sources: [
    { key: "vault/a", decision: "include", selectedIndividually: true },
    { key: "vault/b", decision: "include", selectedIndividually: false },
    { key: "vault/c", decision: "include", selectedIndividually: false },
    { key: "vault/d", decision: "exclude", selectedIndividually: true },
  ], folders: [{ key: "vault", members: ["vault/a", "vault/b", "vault/c", "vault/d"] }, { key: "other", members: ["vault/c"] }] };
  const result = removeFolderSelection(original, "vault");
  assert.deepEqual(plain(result.sources.map(source => source.key)), ["vault/a", "vault/c", "vault/d"]);
  assert.equal(result.sources[2].decision, "exclude");
  assert.equal(original.sources.length, 4);
  assert.deepEqual(plain(removeFolderSelection(result, "other").sources.map(source => source.key)), ["vault/a", "vault/d"]);
});

test("unchecking a restored legacy folder never guesses away independently selected files", () => {
  const result = removeFolderSelection(draft(), "vault");
  assert.equal(result.sources.length, 3);
  assert.equal(result.folders.length, 0);
});

test("folder then child exclusion then uncheck removes the mixed scope without another enumeration", () => {
  const selected = { ...draft(), sources: [
    { key: "vault/a", decision: "include", selectedIndividually: false },
    { key: "vault/b", decision: "include", selectedIndividually: false },
    { key: "vault/c", decision: "include", selectedIndividually: true },
  ] };
  const mixed = toggleRetainedSelection(selected, "vault/a", true);
  assert.equal(mixed.sources[0].decision, "exclude");
  const unchecked = toggleRetainedSelection(mixed, "vault", false);
  assert.notEqual(unchecked, null, "an existing mixed folder scope must take the retained path");
  assert.equal(unchecked.folders.length, 0);
  assert.deepEqual(plain(unchecked.sources.map(source => [source.key, source.decision])), [["vault/a", "exclude"], ["vault/c", "include"]]);
  assert.equal(toggleRetainedSelection(unchecked, "vault", false), null, "a new folder selection requires a new observation");
  assert.equal(toggleRetainedSelection(unchecked, "vault/a", true).sources[0].decision, "include");
});

test("acknowledgement removes direct and grouped accepted references while retaining unrelated work", () => {
  const original = draft();
  const result = reconcileAcceptedDraft(original, "c1", command);
  assert.deepEqual(plain(result.sources), [{ entryId: "later", key: "vault/c" }]);
  assert.deepEqual(plain(result.proposals), [{ proposal_id: "p2", proposal_revision: "v2" }]);
  assert.deepEqual(plain(result.folders), [{ key: "vault", members: ["vault/c"] }]);
  assert.deepEqual(plain(result.changes.c1), { decisions: { a2: "include" }, paths: { a2: "later/path" }, removed: ["later"] });
  assert.deepEqual(plain(result.changes.c2), original.changes.c2);
  assert.equal(original.sources.length, 3);
  assert.equal(original.changes.c1.decisions.a1, "exclude");
});

test("receipt replay is idempotent and preserves newer proposal revisions and edited decisions", () => {
  const newer = draft();
  newer.proposals[0].proposal_revision = "v3";
  newer.changes.c1.decisions.a1 = "include";
  newer.changes.c1.paths.a1 = "changed/after-accept";
  const once = reconcileAcceptedDraft(newer, "c1", command);
  const twice = reconcileAcceptedDraft(once, "c1", command);
  assert.deepEqual(plain(twice), plain(once));
  assert.equal(twice.proposals[0].proposal_revision, "v3");
  assert.equal(twice.changes.c1.decisions.a1, "include");
  assert.equal(twice.changes.c1.paths.a1, "changed/after-accept");
});

test("clearing a planned path reconciles its whitespace-normalized null command", () => {
  const original = draft();
  original.changes.c1.paths.a1 = "   ";
  const result = reconcileAcceptedDraft(original, "c1", { ...command, edits: [{ operation: "set_relative_path", association_id: "a1", path: null }] });
  assert.equal(Object.hasOwn(result.changes.c1.paths, "a1"), false);
  assert.equal(result.changes.c1.paths.a2, "later/path");
});
