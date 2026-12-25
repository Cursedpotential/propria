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

test("F3: ordinary module navigation and explicit source readers have different intent", () => {
  assert.match(pageTsx, /const messageSourceLinked = messageReaderLinked\(legacyParams\)/);
  assert.match(pageTsx, /section\.id === "viewer" && !messageSourceLinked \?/);
  assert.match(pageTsx, /<MessageWorkspace aiHostRef=\{setMessageAiHost\} onAiScopeChange=\{setMessageAiScope\} \/>/);
  assert.match(pageTsx, /<NativeChatGPTViewer selection=\{native\.selection\} onSelectionChange=\{onNativeSelectionChange\}/);
  assert.match(pageTsx, /section === "viewer"\) \{\s*if \(\["raw_message_source", "occurrence", "version", "generation"\]\.some/);
  assert.match(pageTsx, /if \(selection\) \{[\s\S]*?<ContextMessageReader\s+selection=\{selection\}/);
  assert.match(pageTsx, /section === "viewer" && raw\)[\s\S]*?<SourceMessagePreview selection=\{raw\}/);
  assert.match(pageTsx, /sourceLocal \? workspaceHref\(params, section\) : workspaceNavigationHref\(params, section\)/);
  assert.doesNotMatch(pageTsx, /window\.location\.replace\(/);
  assert.match(pageTsx, /onSelect=\{\(place\) => \(place === "overview" \? backToCards\(\) : open\(place\)\)\}/);
  assert.match(chromeTsx, /onClick=\{\(\) => onSelect\(place\)\}/);
  assert.doesNotMatch(chromeTsx, /window\.location\.replace\(/);
});

test("system registry and analyses dispatch before reader errors; Open Source is absent from the global shell", () => {
  const expanded = pageTsx.slice(pageTsx.indexOf("function ExpandedModule("));
  const guard = expanded.indexOf('if (native.kind === "invalid")');
  assert.ok(guard > 0);
  for (const module of ["endpoints", "geo", "graph", "timeline", "claims", "media"]) {
    const index = expanded.indexOf('section === "' + module + '"');
    assert.ok(index >= 0 && index < guard, module);
  }
  assert.match(expanded, /section === "endpoints"\) return <EndpointRegistryPanel \/>/);
  assert.match(expanded, /<EndpointRegistryCard \/>/);
  assert.doesNotMatch(pageTsx, /<FolderOpen size=\{16\} \/>\s*Open Source/);
  assert.match(pageTsx, /readerContext &&\s*(?:\(\s*)?<div className="pw-unit">/);
  assert.doesNotMatch(pageTsx, /The selected-source/);
  assert.match(expanded, /<ActivityPage \/>/);
  assert.match(expanded, /<KnowledgeBrowser \/>/);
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
