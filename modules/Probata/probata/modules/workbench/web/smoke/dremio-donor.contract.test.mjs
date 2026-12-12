// Contract checks for the transplanted Dremio selection donor: pin, byte-identical upstream copies, license files,
// capability checklist and per-port attribution. No browser, no network, no live services.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import test from "node:test";

const root = new URL("../src/donors/dremio/", import.meta.url);
const read = (relative) => readFileSync(new URL(relative, root));
const sha256 = (bytes) => createHash("sha256").update(bytes).digest("hex");
const upstream = JSON.parse(read("UPSTREAM.json").toString("utf8"));

test("UPSTREAM.json pins repo, exact commit, license and the transplanted paths", () => {
  assert.equal(upstream.repo, "dremio/dremio-oss");
  assert.match(upstream.revision, /^[0-9a-f]{40}$/);
  assert.equal(upstream.license, "Apache-2.0");
  assert.equal(upstream.mode, "PART");
  assert.equal(upstream.engine_run, false);
  assert.ok(upstream.source_url.endsWith(upstream.revision), "source_url is pinned to the commit, not a branch");
  assert.ok(upstream.files.length >= 30, "the checklist ports are backed by many real upstream files, not a handful");
  for (const required of [
    "dac/ui/src/components/Tree/TreeNode.jsx",
    "dac/ui/src/components/Tree/TreeBrowser.jsx",
    "dac/ui/src/components/FinderNav.jsx",
    "dac/ui/src/components/BreadCrumbs.tsx",
    "dac/ui/src/pages/ExplorePage/components/Wiki/Labels/Labels.tsx",
    "dac/ui/src/pages/ExplorePage/components/Wiki/Wiki.jsx",
    "dac/ui/src/pages/HomePage/components/CatalogDetailsPanel/CatalogDetailsPanel.tsx",
    "dac/ui/src/pages/HomePage/components/MainInfo.jsx",
  ]) assert.ok(upstream.files.some((file) => file.path === required), `${required} is listed`);
});

test("LICENSE and NOTICE are the Apache-2.0 text and Dremio notice, matching the pinned hashes", () => {
  const license = read("LICENSE");
  assert.equal(sha256(license), upstream.license_sha256);
  assert.match(license.toString("utf8"), /Apache License\s+Version 2\.0, January 2004/);
  const notice = read("NOTICE");
  assert.equal(sha256(notice), upstream.notice_sha256);
  assert.match(notice.toString("utf8"), /Dremio/);
});

test("every upstream copy is byte-identical to the pinned original and is never compiled", () => {
  for (const file of upstream.files) {
    assert.ok(file.copy.endsWith(".txt"), `${file.path} is stored with a .txt suffix so tsc/eslint/vite ignore it`);
    assert.equal(sha256(read(file.copy)), file.sha256, `${file.copy} differs from upstream ${file.path}`);
    assert.ok(file.runtime && file.adaptation, `${file.path} names the runtime port and what changed`);
  }
  for (const icon of upstream.icons) assert.equal(sha256(read(icon.copy)), icon.sha256, `${icon.copy} differs from upstream ${icon.path}`);
});

test("upstream copies carry the Dremio copyright header (the file the port derives from is the real one)", () => {
  const code = upstream.files.filter((file) => /\.(jsx?|tsx?)$/.test(file.path));
  assert.ok(code.length >= 20);
  for (const file of code) assert.match(read(file.copy).toString("utf8"), /Copyright \(C\) 20\d\d(-20\d\d)? Dremio Corporation/, file.path);
});

test("the capability checklist exists and states a plan for every row", () => {
  const text = read("CAPABILITIES.md").toString("utf8");
  for (const heading of ["## 1. Compatibility", "### A. Spaces", "### B. Folder and dataset contents", "### C. Dataset page", "### D. Wiki", "### E. Labels", "## 3. Dremio concept to ADR-0101 mapping"]) assert.ok(text.includes(heading), heading);
  const rows = text.split("\n").filter((line) => /^\|\s+[A-F]\d+\s+\|/.test(line));
  assert.ok(rows.length >= 30, `${rows.length} checklist rows`);
  for (const row of rows) assert.match(row, /\b(copy|adapt|out|new)\b/i, row);
  assert.ok(text.includes(upstream.revision), "the checklist names the pinned commit");
});

test("every runtime port names its upstream source and carries the Apache attribution header", () => {
  const ports = [...new Set(upstream.files.map((file) => file.runtime))].filter((name) => /\.(tsx?)$/.test(name));
  assert.ok(ports.length >= 8);
  for (const port of ports) {
    assert.ok(existsSync(new URL(port, root)), `${port} exists`);
    const head = read(port).toString("utf8").split("\n").slice(0, 24).join("\n");
    assert.match(head, /Copyright \(C\) 20\d\d(-20\d\d)? Dremio Corporation/, `${port} keeps the upstream copyright`);
    assert.match(head, /Apache License, Version 2\.0/, `${port} keeps the license notice`);
    assert.match(head, /dremio\/dremio-oss/, `${port} names the donor repo`);
    assert.match(head, /Modified/, `${port} states it was modified`);
    assert.match(head, /dac\/ui/, `${port} names the upstream path`);
  }
  assert.ok(readdirSync(new URL("upstream/", root)).length > 0);
});

test("accessibility patches to upstream behavior are recorded with the upstream file, the gap and the port", () => {
  const ids = upstream.patches.map((patch) => patch.id);
  for (const id of ["aria-tree", "tree-load-error", "search-label", "breadcrumb-landmark", "listing-table", "reduced-motion"]) assert.ok(ids.includes(id), id);
  for (const patch of upstream.patches) {
    assert.ok(patch.upstream && patch.gap && patch.patch && patch.files.length > 0, patch.id);
    for (const file of patch.files) assert.ok(existsSync(new URL(file, root)), `${patch.id}: ${file} exists`);
  }
  for (const [name, note] of Object.entries(upstream.support_files)) { assert.ok(existsSync(new URL(name, root)), name); assert.ok(note.length > 10); }
});
