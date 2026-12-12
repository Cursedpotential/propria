// Source-backed media/file UI checks. Synthetic SSR; no browser or private corpus.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { runInNewContext } from "node:vm";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";
const require = createRequire(import.meta.url);

/** Render exact production components with only transport/UI boundaries substituted.
 * Inputs: source and explicit overrides. Output: exports. No browser/network writes.
 */
function load(relative, overrides = {}, globals = {}) {
  let input = readFileSync(new URL(relative, import.meta.url), "utf8");
  input = input.replace('import.meta.env.VITE_API_URL || ""', '""');
  const code = ts.transpileModule(input, { compilerOptions: {
    target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX,
  } }).outputText;
  const module = { exports: {} };
  runInNewContext(code, { module, exports: module.exports, URLSearchParams, queueMicrotask, ...globals,
    require: (id) => overrides[id] ?? require(id) });
  return module.exports;
}
const html = (component, props) => renderToStaticMarkup(React.createElement(component, props));
const button = { Button: ({ variant, size, children, ...props }) => React.createElement("button", props, children) };
const ui = {
  "@/components/ui/button": button,
  "@/components/mobile/mobile-ui": {
    Loading: () => React.createElement("p", null, "Loading"),
    ErrorBox: ({ error }) => React.createElement("p", { role: "alert" }, error.message),
  },
};
const preview = load("../src/components/read/unit-asset-preview.tsx", {
  ...ui,
  "@/components/ui/dialog": { Dialog: () => null },
  "@/components/sbv/attachment-preview": { attachmentKind: (type) => type.split("/")[0] },
  "@/lib/unit-assets-client": { unitAssetsApi: {}, originalMediaUrl: (url) => url },
  "@tanstack/react-query": { useQuery: () => ({ isPending: true }) },
});

test("original image, audio and video are real media elements with usable controls", () => {
  const url = "/api/proffer/source-content?root_id=fixture&key=media&etag=pin";
  const image = html(preview.OriginalAssetMedia, { url, name: "a.jpg", type: "image/jpeg" });
  const audio = html(preview.OriginalAssetMedia, { url, name: "a.mp3", type: "audio/mpeg" });
  const video = html(preview.OriginalAssetMedia, { url, name: "a.mp4", type: "video/mp4" });
  assert.match(image, /<img/); assert.match(image, /source-content/);
  assert.match(audio, /<audio[^>]*controls/); assert.match(audio, /preload="none"/);
  assert.match(video, /<video[^>]*controls/);
  assert.doesNotMatch(audio + video, /<button/);
  assert.doesNotMatch(image + audio + video, /\/media\?id=|data:|base64/);
});

test("documents use the existing pinned original link instead of fabricated previews", () => {
  const result = html(preview.OriginalAssetMedia, { url: "/api/proffer/source-content?etag=pin", name: "note.pdf", type: "application/pdf" });
  assert.match(result, /Open note.pdf/);
  assert.match(result, /target="_blank"/);
  assert.match(result, /noopener noreferrer/);
});

test("unresolved attachment counts stay visible without discarding the message", () => {
  const result = html(preview.UnitMessageAssets, { count: 2, items: [], status: "unavailable" });
  assert.match(result, /2 additional attachment reference/);
  assert.match(result, /message remains available/);
});

test("unit transport preserves exact scope and accepts only the original reader route", async () => {
  const calls = [];
  const { unitAssetsApi, originalMediaUrl } = load("../src/lib/unit-assets-client.ts", {}, {
    fetch: async (...args) => { calls.push(args); return { ok: true, json: async () => ({ items: [] }) }; },
  });
  const signal = new AbortController().signal;
  await unitAssetsApi.files("source_7", "photos and files/", "cursor+", signal);
  await unitAssetsApi.gallery("source_7", "thread_1", "part_7", "after", signal);
  const files = new URL(calls[0][0], "https://fixture.invalid");
  assert.equal(files.searchParams.get("folder"), "photos and files/");
  assert.equal(files.searchParams.get("cursor"), "cursor+");
  assert.equal(calls[0][1].signal, signal);
  const gallery = new URL(calls[1][0], "https://fixture.invalid");
  assert.equal(gallery.searchParams.get("member_id"), "part_7");
  assert.equal(gallery.searchParams.get("thread_id"), "thread_1");
  assert.equal(originalMediaUrl("https://external.invalid/x"), null);
  assert.equal(originalMediaUrl("//external.invalid/x"), null);
  assert.equal(originalMediaUrl("/api/proffer/source-content?etag=pin"), "/api/proffer/source-content?etag=pin");
  await assert.rejects(unitAssetsApi.preview("https://external.invalid/x"), /Unexpected unit-reader path/);
});

test("original file browser shows unimported siblings and retains folder pagination", async () => {
  let query; const calls = [];
  const result = { items: [{ name: "message_8.json", source_ref: "b2://fixture/unit/message_8.json", import_state: "not_registered", byte_length: 123 }],
    folders: [{ name: "photos", folder: "photos/", source_ref: "b2://fixture/unit/photos/" }],
    next_cursor: "next", directory_ref: "b2://fixture/unit", ancestor_units: [], unit_marks_status: "available", read_at: "fixture", coverage: "Original listing" };
  const { UnitOriginalFiles } = load("../src/components/read/unit-assets-panel.tsx", {
    ...ui,
    "@tanstack/react-query": { useInfiniteQuery: (options) => { query = options; return { data: { pages: [result] }, hasNextPage: true }; } },
    "@/components/read/unit-asset-preview": { UnitAssetPreview: () => null },
    "@/lib/unit-assets-client": { unitAssetsApi: { files: (...args) => { calls.push(args); return result; } } },
  });
  const markup = html(UnitOriginalFiles, { sourceId: "source_7", folder: "photos/", onFolder() {} });
  assert.match(markup, /message_8.json/); assert.match(markup, /Not imported/);
  assert.match(markup, /Up one folder/); assert.match(markup, /Load more original files/);
  const signal = new AbortController().signal;
  await query.queryFn({ pageParam: "after", signal });
  assert.equal(calls[0][0], "source_7"); assert.equal(calls[0][1], "photos/");
  assert.equal(calls[0][2], "after"); assert.equal(calls[0][3], signal);
});

test("original listing failure is not presented as an empty folder", () => {
  const { UnitOriginalFiles } = load("../src/components/read/unit-assets-panel.tsx", {
    ...ui,
    "@tanstack/react-query": { useInfiniteQuery: () => ({ isError: true, error: new Error("Provider offline") }) },
    "@/components/read/unit-asset-preview": { UnitAssetPreview: () => null },
    "@/lib/unit-assets-client": { unitAssetsApi: {} },
  });
  const result = html(UnitOriginalFiles, { sourceId: "source_7", onFolder() {} });
  assert.match(result, /Provider offline/);
  assert.doesNotMatch(result, /No objects were returned/);
});

test("gallery independently reads all scoped references and checks the generation", async () => {
  let query; const calls = [];
  const { UnitAttachmentGallery } = load("../src/components/read/unit-assets-panel.tsx", {
    ...ui,
    "@tanstack/react-query": { useInfiniteQuery: (value) => { query = value; return { data: { pages: [{ items: [], coverage: "retained references" }] } }; } },
    "@/components/read/unit-asset-preview": { UnitAssetPreview: () => null },
    "@/lib/unit-assets-client": { unitAssetsApi: { gallery: (...args) => { calls.push(args); return Promise.resolve({ generation_signature: "other" }); } } },
  });
  const markup = html(UnitAttachmentGallery, { sourceId: "source_7", threadId: null, memberId: "source_3", generation: "current", onRecord() {} });
  assert.match(markup, /independently of the message text filter/);
  await assert.rejects(query.queryFn({ pageParam: "after" }), /generations changed/);
  assert.equal(calls[0][2], "source_3");
});

test("SBV bubble retains both its existing derived media and the source-original slot", () => {
  const source = readFileSync(new URL("../src/components/sbv/message-bubble.tsx", import.meta.url), "utf8");
  assert.match(source, /attachmentsContent\?: ReactNode/);
  assert.match(source, /\{attachmentsContent\}/);
  assert.match(source, /message\.attachments\.map/);
  const workspace = readFileSync(new URL("../src/components/read/unit-workspace.tsx", import.meta.url), "utf8");
  assert.match(
    workspace,
    /attachmentsContent=\{\s*<UnitMessageAssets\s+items=\{message\.attachment_items\}\s+count=\{message\.attachments\}\s+status=\{message\.attachment_read_status\}\s*\/>\s*\}/,
  );
  assert.match(workspace, /Media & files/);
  assert.match(workspace, /unit_folder: next \|\| null/);
});
