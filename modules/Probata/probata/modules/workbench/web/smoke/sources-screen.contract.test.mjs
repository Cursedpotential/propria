// Byline: Claude Code · Opus 5 · 2026-09-22
// Contract for Sources — the screen that replaces the Intake page's front door
// (ratified 2026-09-22 09:09, option A).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

function source(path) {
  return readFileSync(new URL(path, import.meta.url), "utf8");
}

const screen = source("../src/components/sources/sources-screen.tsx");
const tree = source("../src/components/sources/source-tree.tsx");
const grid = source("../src/components/sources/source-rows-grid.tsx");
const panel = source("../src/components/sources/source-metadata-panel.tsx");
const search = source("../src/components/sources/source-search.tsx");
const state = source("../src/components/sources/source-state.ts");
const page = source("../src/app/sources/page.tsx");
const router = source("../src/router.tsx");
const navigation = source("../src/surfaces/primary/navigation.ts");
const selector = source("../src/components/intake/matter-mode-selector.tsx");
const intake = source("../src/components/intake/unified-intake.tsx");
const client = source("../src/lib/api-client.ts");
const packageManifest = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8"));

test("Sources is a route and the navigation entry; Intake bookmarks redirect", () => {
  assert.match(router, /applicationRoute\("sources"/);
  assert.match(router, /legacyRoute\("intake"/);
  assert.match(navigation, /title: "Sources"/);
  assert.match(navigation, /href: "\/sources"/);
  assert.doesNotMatch(navigation, /href: "\/intake"/);
});

test("the landing view is one viewport with three resizable regions", () => {
  assert.match(page, /overflow-hidden/);
  assert.doesNotMatch(page, /overflow-auto/);
  assert.equal(packageManifest.dependencies["react-resizable-panels"], "^3.0.6");
  assert.match(screen, /PanelGroup[\s\S]{0,200}direction="horizontal"/);
  assert.equal((screen.match(/<Panel /g) ?? []).length, 3);
  assert.match(screen, /<SourceTree/);
  assert.match(screen, /<SourceRowsGrid/);
  assert.match(screen, /<SourceMetadataPanel/);
});

test("Glide stays confined to the one row adapter and keeps its pinned version", () => {
  assert.equal(packageManifest.dependencies["@glideapps/glide-data-grid"], "6.0.4-alpha24");
  assert.match(grid, /@glideapps\/glide-data-grid/);
  for (const [name, text] of Object.entries({ screen, tree, panel, search, state })) {
    assert.doesNotMatch(text, /@glideapps\/glide-data-grid/, `${name} must not import Glide directly`);
  }
});

test("state marks come from server facts, never from a file name", () => {
  assert.match(state, /"not_processed" \| "decoded" \| "in_context" \| "failed"/);
  assert.match(client, /\/api\/proffer\/decoded\/exists/);
  assert.match(screen, /getDecodedExists/);
  assert.match(screen, /listProfferProposalResources/);
  // sourceState reads run records and the decode-manifest set only.
  const body = state.slice(state.indexOf("export function sourceState"), state.indexOf("export interface HandlerChoice"));
  assert.doesNotMatch(body, /\.name|extension|endsWith/);
});

test("legacy catalog hints remain readable and new declarations use shared placement", () => {
  assert.match(client, /\/api\/intake\/discovery\/unit-lookup/);
  assert.match(tree, /unitRoots\.get/);
  assert.match(grid, /unitMark/);
  assert.match(panel, /catalog unit/);
  assert.match(panel, /recorded member of/);
  assert.match(panel, /Legacy folder marks are read-only hints/);
  assert.match(panel, /shared catalog editor/);
  assert.match(screen, /SourcePlacementPanel/);
  assert.match(client, /\/api\/sources\/unit-marks/);
});

test("Sources uses the shared content retrieval component beside its location filter", () => {
  assert.match(screen, /<ContextSearch/);
  assert.match(screen, /Search content and relationships/);
  assert.match(search, /File names and paths/);
  assert.doesNotMatch(screen, /searchDiscovery|modeAvailable/);
});

test("explicit Process follows verified placement and never auto-starts on upload", () => {
  assert.match(screen, /Process\s*<\/Button>/);
  assert.match(screen, /processSelection\(entries, startProffer/);
  assert.doesNotMatch(screen, /startProfferBatch\(/);
  assert.match(screen, /placement_proof: proof/);
  const upload = screen.slice(screen.indexOf("async function upload()"), screen.indexOf("async function markUnit"));
  assert.match(upload, /uploadProfferSource/);
  assert.doesNotMatch(upload, /startProffer|processSelection/);
  assert.match(client, /\/api\/proffer\/start-batch/);
  assert.match(client, /\/api\/proffer\/batches\//);
  // Only backend-admitted exact placement selection can enable explicit processing.
  assert.match(screen, /disabled=\{processing \|\| !placementSelection \|\| !matter \|\| !primaryCourtCase\}/);
  assert.doesNotMatch(screen, /useEffect\([^)]*\)\s*=>\s*\{\s*void process\(\)/);
});

test("the Test / Live switch is shown once, in the top bar", () => {
  assert.match(selector, /DEV: "Dev", LIVE: "Live"/);
  assert.doesNotMatch(screen, /MatterModeSelector/);
  assert.doesNotMatch(intake, /MatterModeSelector/);
});
