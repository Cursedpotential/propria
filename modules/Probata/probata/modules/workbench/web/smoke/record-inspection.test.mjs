// Synthetic source-comparison and anchored-reader checks. No browser or live case data.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { runInNewContext } from "node:vm";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";
const require = createRequire(import.meta.url);

function load(path, overrides = {}) {
  const text = readFileSync(new URL(path, import.meta.url), "utf8");
  const js = ts.transpileModule(text, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText;
  const module = { exports: {} };
  runInNewContext(js, { module, exports: module.exports, URLSearchParams, require: (key) => overrides[key] ?? require(key) });
  return module.exports;
}
const fields = load("../src/lib/record-field-comparison.ts");
const locations = load("../src/components/read/read-location.ts");
const record = { id: "record-one", generation_id: "generation-one", normalized_payload: { content: { body: "Original text" } } };

function render(result, context = false) {
  const calls = [], queries = [];
  const overrides = {
    react: { ...React, useState: (initial) => React.useState(initial === "comparison" && context ? "context" : initial) },
    "@tanstack/react-query": {
      useInfiniteQuery: (options) => { queries.push(options); return context ? { isPending: true } : result; },
      useQuery: (options) => { queries.push(options); return result; },
    },
    "@/components/ui/button": { Button: ({ children, variant, size, ...props }) => React.createElement("button", props, children) },
    "@/components/mobile/mobile-ui": { Loading: () => React.createElement("p", null, "Loading"), ErrorBox: ({ error }) => React.createElement("p", { role: "alert" }, error.message) },
    "@/components/sbv/message-bubble": { MessageBubble: ({ row, highlighted, attachmentsContent }) => React.createElement("div", { "data-highlighted": highlighted }, row.message.body, attachmentsContent) },
    "@/components/imported/record-rows": { toMessageRow: (message) => ({ message }) },
    "@/components/read/unit-asset-preview": { UnitMessageAssets: () => React.createElement("span", null, "Existing source-linked attachments") },
    "@/components/read/read-location": locations,
    "@/lib/record-inspection-client": { recordInspectionApi: {
      lineage: (...args) => { calls.push(args); return Promise.resolve({ record }); },
      context: (...args) => { calls.push(args); return Promise.resolve(result.data); },
    } },
    "@/lib/record-field-comparison": fields,
    "@/lib/fixed-case-context": { useOperatingMode: () => "LIVE" },
    "@/lib/router-compat": {
      AppLink: ({ href, children }) => React.createElement("a", { href }, children),
      useBrowserSearchParams: () => new URLSearchParams("unit_q=target&unit_member=member-two&unit_view=media"),
    },
  };
  const { RecordInspection } = load("../src/components/read/record-inspection.tsx", overrides);
  return { html: renderToStaticMarkup(React.createElement(RecordInspection, { sourceId: "unit-one", record })), queries, calls };
}

test("comparison distinguishes missing, null, types and unchanged source strings", () => {
  assert.equal(fields.compareFields({ value: null }, "/value", {}, "/value").status, "missing");
  assert.equal(fields.compareFields({ value: null }, "/value", { value: null }, "/value").status, "equal");
  assert.equal(fields.compareFields({ n: 1 }, "/n", { n: "1" }, "/n").status, "different");
  assert.equal(fields.compareFields({ text: "same " }, "/text", { text: "same" }, "/text").status, "different");
  assert.equal(fields.compareFields({ time: "2020-01-01T00:00:00Z" }, "/time", { time: "2020-01-01T00:00:00+00:00" }, "/time").status, "different");
});

test("field paths support escaped keys and arrays without inherited lookups", () => {
  const value = { "a/b": { "~name": [false, null] } };
  assert.equal(fields.pointerValue(value, "/a~1b/~0name/0").value, false);
  assert.equal(fields.pointerValue(value, "/a~1b/~0name/1").exists, true);
  assert.equal(fields.pointerValue({}, "/constructor").exists, false);
  assert.equal(fields.pointerValue(value, "/bad~9").exists, false);
  assert.ok(fields.pointerOptions(value).includes("/a~1b/~0name/1"));
});

test("object key order does not change equality; array order still matters", () => {
  assert.equal(fields.sameJson({ a: 1, b: 2 }, { b: 2, a: 1 }), true);
  assert.equal(fields.sameJson([1, 2], [2, 1]), false);
  assert.equal(fields.sameJson([1], { 0: 1 }), false);
  assert.equal(fields.sameJson(false, 0), false);
});

test("raw parents are source-linked and paged rather than merged into one fake original", async () => {
  const links = [1, 2].map((n) => ({ lineage_id: `lineage-${n}`, raw_record_id: `raw-${n}`,
    raw_source_key: `source-${n}.json`, raw_record: { native_fields: { body: "Original text", nullable: null } }, lineage: { origin: n } }));
  const { html, queries, calls } = render({ data: { pages: [{ items: links, total_links: 3, next_cursor: "lineage-2" }] }, hasNextPage: true });
  assert.match(html, /source-1.json/);
  assert.match(html, /source-2.json/);
  assert.match(html, /2 loaded of 3/);
  assert.match(html, /Load more contributing sources/);
  assert.match(html, /Original file bytes have not been reread/);
  assert.match(html, /Read surrounding messages/);
  const signal = new AbortController().signal;
  await queries[0].queryFn({ pageParam: "lineage-2", signal });
  assert.equal(calls[0][0], "unit-one");
  assert.equal(calls[0][1], record.id);
  assert.equal(calls[0][2], record.generation_id);
  assert.equal(calls[0][3], "lineage-2");
  assert.equal(calls[0][4], signal);
});

test("missing lineage and failed reads are distinct from successful verification", () => {
  const missing = render({ data: { pages: [{ items: [], total_links: 0 }] } }).html;
  assert.match(missing, /No retained raw-to-normalized lineage/);
  const failed = render({ isError: true, error: new Error("PG unavailable") }).html;
  assert.match(failed, /PG unavailable/);
  assert.doesNotMatch(failed, /No retained raw-to-normalized lineage/);
});

test("surrounding message view reuses SBV, keeps historical scope and preserves main filters", async () => {
  const result = { data: { record_id: record.id, pivot_id: record.id, revision: "revision",
    scope: "historical_generation", generation_ids: [record.generation_id], first_position: 4,
    last_position: 5, total_records: 20, previous_pivot: "before", next_pivot: "after", items: [
      { id: record.id, body: "Context <script> is inert", sender: { label: "Fixture A" },
        source: { file_name: "message_1.json" }, at: null },
      { id: "record-two", body: "Following message", sender: { label: "Fixture B" },
        source: { file_name: "message_2.json" }, at: "2020-01-01T00:00:00Z" },
    ] } };
  const { html, queries, calls } = render(result, true);
  assert.match(html, /Historical source generation only/);
  assert.match(html, /Context &lt;script&gt; is inert/);
  assert.match(html, /Following message/);
  assert.match(html, /Existing source-linked attachments/);
  assert.match(html, /unit_q=target/);
  assert.match(html, /unit_member=member-two/);
  assert.match(html, /around=record-two/);
  const signal = new AbortController().signal;
  await queries[1].queryFn({ signal });
  assert.equal(calls[0][0], "unit-one");
  assert.equal(calls[0][1], record.id);
  assert.equal(calls[0][4], signal);
});

test("the expanded inspector integrates comparison without adding mutations", () => {
  const inspector = readFileSync(new URL("../src/components/read/unit-inspector.tsx", import.meta.url), "utf8");
  const component = readFileSync(new URL("../src/components/read/record-inspection.tsx", import.meta.url), "utf8");
  assert.match(
    inspector,
    /<RecordInspection\s+key=\{\x60\$\{record\.data\.id\}:\$\{record\.data\.generation_id\}\x60\}\s+sourceId=\{unit\.source_id\}\s+record=\{record\.data\}\s*\/>/,
  );
  assert.doesNotMatch(component, /useMutation|method:\s*["']POST/);
  assert.match(component, /generation_id/);
});
