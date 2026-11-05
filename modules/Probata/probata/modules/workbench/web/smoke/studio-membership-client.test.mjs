// Pure saved-page assembly checks. These exercise metadata consistency, not a mocked backend or live acceptance.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import test from "node:test";
import ts from "typescript";

function load(relative) {
  const source = readFileSync(new URL(relative, import.meta.url), "utf8");
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  const module = { exports: {} };
  const require = (id) => {
    if (id === "./studio-client") return load("../src/lib/studio-client.ts");
    throw new Error(`Unexpected runtime dependency: ${id}`);
  };
  runInNewContext(code, { module, exports: module.exports, require, URLSearchParams, JSON });
  return module.exports;
}
const { mergeEnumerationPages, mergeMembershipPages, MembershipApiError } = load("../src/lib/studio-membership-client.ts");
const scope = { request_key: "request-1", root_id: "vault-v1", subpath: "two/directories", scope: "recursive", include_hidden: false };
const enumeration = (entries, next_cursor, overrides = {}) => ({
  enumeration_id: "enumeration-1", scope, state: "partial", coverage: "partial", count: 2,
  observation_basis: "live_directory_listing_not_atomic_snapshot", findings: [{ code: "listing_failed", path: "unreadable" }],
  entries: entries.map((unit_id) => ({ unit_id, enumeration_id: "enumeration-1", path: `${unit_id}/same-name.xml`, selectable: true })),
  source_files_modified: false, next_cursor, ...overrides,
});
const membership = (ids, next_cursor, overrides = {}) => ({
  container_id: "container-1", membership_revision: 3, membership_revision_id: "revision-3",
  packages: [{ package_id: "package-1", package_revision: 2, label: "Messages" }],
  counts: { packages: 1, included_associations: 1, included_objects: 1, excluded: 1 }, findings: [],
  entries: ids.map((association_id) => ({ association_id, decision: association_id === "a" ? "include" : "exclude" })),
  next_cursor, ...overrides,
});
const badResponse = (error) => error instanceof MembershipApiError && error.code === "invalid_membership_response";

test("complete page traversal preserves partial enumeration coverage and both same-name occurrences", () => {
  const result = mergeEnumerationPages([enumeration(["one"], "enumeration-1:one"), enumeration(["two"], null)]);
  assert.equal(result.coverage, "partial");
  assert.equal(result.count, 2);
  assert.equal(result.entries.length, 2);
  assert.equal(result.findings[0].code, "listing_failed");
  assert.equal(result.next_cursor, null);
  assert.equal(result.scope, scope);
});

test("enumeration assembly rejects a changed root, depth, request identity or count", () => {
  const first = enumeration(["one"], "enumeration-1:one");
  for (const changed of [{ root_id: "other" }, { scope: "direct" }, { request_key: "request-2" }]) {
    assert.throws(() => mergeEnumerationPages([first, enumeration(["two"], null, { scope: { ...scope, ...changed } })]), badResponse);
  }
  assert.throws(() => mergeEnumerationPages([first, enumeration(["two"], null, { count: 3 })]), badResponse);
});

test("terminal count and duplicate observation validation prevent silently accepting loaded subsets", () => {
  assert.throws(() => mergeEnumerationPages([enumeration(["one"], null)]), badResponse);
  assert.throws(() => mergeEnumerationPages([enumeration(["one"], "enumeration-1:one"), enumeration(["one"], null)]), badResponse);
  assert.throws(() => mergeEnumerationPages([enumeration(["one"], "enumeration-1:one")]), badResponse);
});

test("membership assembly preserves exclusion decisions from the frozen revision", () => {
  const result = mergeMembershipPages([membership(["a"], "revision-3:a"), membership(["b"], null)]);
  assert.equal(result.membership_revision, 3);
  assert.equal(result.entries[1].decision, "exclude");
  assert.equal(result.packages[0].package_revision, 2);
  assert.equal(result.next_cursor, null);
});

test("membership assembly rejects a newer head, another container and duplicate associations", () => {
  const first = membership(["a"], "revision-3:a");
  for (const changed of [{ membership_revision: 4 }, { membership_revision_id: "revision-4" }, { container_id: "container-2" }]) {
    assert.throws(() => mergeMembershipPages([first, membership(["b"], null, changed)]), badResponse);
  }
  assert.throws(() => mergeMembershipPages([first, membership(["a"], null)]), badResponse);
  assert.throws(() => mergeMembershipPages([membership(["a"], null)]), badResponse);
});

test("repeated cursors and pages after the terminal page are rejected", () => {
  assert.throws(() => mergeEnumerationPages([
    enumeration([], "enumeration-1:one"), enumeration(["one"], "enumeration-1:one"), enumeration(["two"], null),
  ]), badResponse);
  assert.throws(() => mergeMembershipPages([membership(["a"], null), membership(["b"], null)]), badResponse);
});

test("structured conflict retains current revision without hiding the HTTP status", () => {
  const error = new MembershipApiError(409, { code: "stale_membership_revision", message: "Review changed membership", current_revision: 4 });
  assert.equal(error.status, 409);
  assert.equal(error.code, "stale_membership_revision");
  assert.equal(error.details.current_revision, 4);
});
