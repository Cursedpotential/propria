// Browser-free contract assertions for TASK-309 (T1: unit-workspace F1-F7 remediation & AgentChat package pinning).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const read = (rel) => readFileSync(new URL(rel, import.meta.url), "utf8");
const pageTsx = read("../src/app/unit-workspace/page.tsx");
const chromeTsx = read("../src/app/unit-workspace/workspace-chrome.tsx");
const summaryTsx = read("../src/app/unit-workspace/workspace-summary.tsx");
const timelineTsx = read("../src/app/unit-workspace/analysis-timeline.tsx");
const graphTsx = read("../src/app/unit-workspace/analysis-graph.tsx");
const containerTsx = read("../src/app/unit-workspace/container-summary.tsx");
const css = read("../src/app/unit-workspace/workspace.css");

test("F1/F2: expanded Timeline/Claims rows use .pw-record-card (no nested .pw-card) and row 1 can grow", () => {
  assert.doesNotMatch(timelineTsx, /<li className="pw-card/);
  assert.match(timelineTsx, /<li className="pw-record-card">/);
  assert.match(css, /\.pw-record-card\s*\{[\s\S]*height:\s*auto;[\s\S]*overflow:\s*visible;/);
  assert.match(
    css,
    /\.pw-grid:not\(\.pw-expanded\)\s+\.pw-grid-row:first-child\s*>\s*\.pw-card\s*\{[\s\S]*min-height:\s*var\(--pw-layout-overview-row-source-min\);[\s\S]*height:\s*auto;/
  );
});

test("F3: open('viewer') and WorkspaceRail preserve source-pinned readers and never call location.replace", () => {
  assert.match(
    pageTsx,
    /const messageSourceLinked = Boolean\(\s*native\.kind !== "none" \|\|\s*selection \|\|\s*raw \|\|\s*handle \|\|\s*packageId \|\|\s*legacyParams\.has\("raw_message_source"\) \|\|\s*legacyParams\.has\("occurrence"\) \|\|\s*legacyParams\.has\("version"\) \|\|\s*legacyParams\.has\("generation"\) \|\|\s*legacyParams\.get\("view"\) === "reader"\s*\);/
  );
  // Global message tables now open in-place, not via an external launcher.
  // An explicit source pin must still use the exact source-specific reader.
  assert.match(
    pageTsx,
    /section\.id === "viewer" && !messageSourceLinked \? \(\s*params\.get\("mw_legacy"\) === "1" \? \(\s*<TanStackMessageViewer selection=\{null\} \/>\s*\) : \(\s*<MessageWorkspace aiHostRef=\{setMessageAiHost\} onAiScopeChange=\{setMessageAiScope\} \/>\s*\)\s*\) : section\.id === "package"[\s\S]*?<ExpandedModule\s+\{\.\.\.summaryProps\}\s+section=\{section\.id\}/
  );
  // Source-linked viewer routes fall through to the native/context/raw readers,
  // and incomplete source evidence locators remain a visible failure.
  assert.match(pageTsx, /<NativeChatGPTViewer selection=\{native\.selection\} onSelectionChange=\{onNativeSelectionChange\}/);
  assert.match(pageTsx, /section === "viewer"\) \{\s*if \(\["raw_message_source", "occurrence", "version", "generation"\]\.some\(\(key\) => props\.params\.has\(key\)\)\) \{\s*return \(\s*<SummaryState title="Source selection unavailable" error>/);
  assert.match(pageTsx, /if \(selection\) \{[\s\S]*?<ContextMessageReader\s+selection=\{selection\}/);
  assert.match(pageTsx, /section === "viewer" && raw\)[\s\S]*?<SourceMessagePreview selection=\{raw\}/);
  assert.match(pageTsx, /void navigate\.push\(workspaceHref\(params, section\)\)/);
  assert.doesNotMatch(pageTsx, /window\.location\.replace\(/);
  assert.match(pageTsx, /onSelect=\{\(place\) => \(place === "overview" \? backToCards\(\) : open\(place\)\)\}/);
  assert.match(chromeTsx, /onClick=\{\(\) => onSelect\(place\)\}/);
  assert.doesNotMatch(chromeTsx, /window\.location\.replace\(/);
});

test("F4/F6: Provenance/Native summaries have real Copy buttons, valid <dl> around lineage, and no inert glyphs or MediaSummary", () => {
  assert.doesNotMatch(summaryTsx, /pw-field-glyph/);
  assert.doesNotMatch(summaryTsx, /\bMediaSummary\b/);
  assert.match(summaryTsx, /function CopyValueButton\(/);
  assert.match(summaryTsx, /const \{ copied, error, copy \} = useCopy\(\);/);
  assert.match(summaryTsx, /<dl className="pw-field-list">\s*<div className="pw-field-row pw-field-row--lineage">/);
  assert.doesNotMatch(timelineTsx, /pw-select/);
  assert.doesNotMatch(timelineTsx, /MoreHorizontal/);
  assert.doesNotMatch(css, /scrollbar-width:\s*none;/);
  assert.match(css, /container:\s*workspace-main\s*\/\s*inline-size;/);
  assert.match(css, /\.pw-breadcrumb\s*>\s*span:has\(\+\s*\[aria-current\]\)/);
});

test("F7: AnalysisGraph uses workspace alert styles + Retry + 'Events by date', ContainerSummary uses 'cells', and WorkspaceFrame pins package_id", () => {
  assert.doesNotMatch(graphTsx, /pk-bad/);
  assert.match(graphTsx, /pw-waiting-note/);
  assert.match(graphTsx, /Retry/);
  assert.doesNotMatch(graphTsx, /Events in order/);
  assert.match(graphTsx, /Events by date/);
  assert.doesNotMatch(containerTsx, /Your containers|No containers created yet/);
  assert.match(containerTsx, /Your cells/);
  assert.doesNotMatch(timelineTsx, /placeholder="katrina_kinzel"/);
  assert.match(chromeTsx, /package_id:\s*framePackageId \|\| undefined/);
});
