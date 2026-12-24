import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import ts from "typescript";
import * as nativeLocation from "../src/lib/native-chatgpt-location.ts";
import * as intakeLocation from "../src/lib/intake-workspace-href.ts";

const source = readFileSync(new URL("../src/app/unit-workspace/workspace-state.ts", import.meta.url), "utf8");
const module = { exports: {} };
runInNewContext(ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText, {
  module, exports: module.exports, URLSearchParams,
  require: (name) => {
    if (name === "@/lib/native-chatgpt-location") return nativeLocation;
    if (name === "@/lib/intake-workspace-href") return intakeLocation;
    throw new Error(`Unexpected workspace dependency: ${name}`);
  },
});
const { rawMessageSelection, workspaceHref, workspaceLocation, workspaceNativeSelectionHref, workspaceNativeSessionKey, workspaceRecordOrdinal, workspaceSection, workspaceView } = module.exports;
const queryFrom = href => new URL(href, "https://workspace.test").searchParams;
const nativePin = { unitId: "native-unit", memberId: "native-member", generationId: "a".repeat(64), conversationIndex: 0, branchHead: "branch/one", messageNode: "node~one", mode: "side-by-side" };

test("overview wins over retained source-browser and package state", () => {
  const query = new URLSearchParams("view=overview&source_mode=intake&studio_container=c1&package=h1");
  assert.equal(workspaceSection(query), null);
});

test("explicit module navigation survives existing source mode parameters", () => {
  for (const [view, section] of [["metadata", "metadata"], ["context", "context"], ["knowledge", "chunks"], ["process", "workflow"], ["geo", "geo"]]) {
    assert.equal(workspaceSection(new URLSearchParams({ view, source_mode: "catalog" })), section);
  }
});

test("compatibility reader links open the verified source domain", () => {
  const query = new URLSearchParams("view=reader&context_unit=u1&occurrence=o1&version=v1");
  assert.equal(workspaceSection(query, "human_messaging"), "viewer");
  assert.equal(workspaceSection(query, "ai_conversation"), "context");
  assert.equal(workspaceSection(query, "document"), "document");
});

test("card navigation names a view without mutating the selected source", () => {
  assert.equal(workspaceView(null), "overview");
  assert.equal(workspaceView("viewer"), "messages");
  assert.equal(workspaceView("chunks"), "knowledge");
  assert.equal(workspaceView("package"), "units");
});

test("raw preview requires source and provider version pins", () => {
  const query = new URLSearchParams({ raw_message_source: "b2://source", root: "vault", key: "messages.xml", etag: "etag1", source_version: "v1", bytes: "0" });
  assert.equal(rawMessageSelection(query)?.byte_length, 0);
  query.delete("source_version");
  assert.equal(rawMessageSelection(query), null);
  query.set("source_version", "v1");
  query.set("bytes", "-1");
  assert.equal(rawMessageSelection(query), null);
  query.set("bytes", "9007199254740992");
  assert.equal(rawMessageSelection(query), null);
});

test("native record selection preserves zero and rejects malformed or unsafe ordinals", () => {
  assert.equal(workspaceRecordOrdinal(new URLSearchParams("record=0")), 0);
  for (const record of ["", "-1", "1.5", "2e3", "9007199254740992"]) {
    assert.equal(workspaceRecordOrdinal(new URLSearchParams({ record })), undefined);
  }
});

test("native Context takes precedence over every residual legacy identity and reader route", () => {
  const query = queryFrom(nativeLocation.nativeChatGPTHref(nativePin, "/sources?catalog=selected"));
  for (const [key, value] of Object.entries({ context_unit: "old-unit", occurrence: "old-occurrence", version: "old-version", generation: "old-generation", package: "old-handle", raw_message_source: "old-original", source_mode: "catalog" })) query.set(key, value);
  const location = workspaceLocation(query);
  assert.equal(location.native.kind, "selected");
  assert.equal(location.legacyParams.size, 0, "no legacy metadata, original, chunks or processing identity remains readable");
  assert.equal(rawMessageSelection(location.legacyParams), null);
  assert.equal(workspaceSection(query, "human_messaging"), "context");
  query.set("view", "reader");
  assert.equal(workspaceSection(query, "human_messaging"), "context");
  const opened = queryFrom(workspaceHref(query, "context"));
  assert.equal(opened.get("view"), "context");
  for (const legacy of ["context_unit", "occurrence", "version", "generation", "package", "raw_message_source", "source_mode"]) assert.equal(opened.has(legacy), false);
  assert.deepEqual(nativeLocation.parseNativeChatGPTLocation(opened), { kind: "selected", selection: nativePin, returnTo: "/sources?catalog=selected" });
});

test("explicit invalid native pins fail closed through overview and module navigation", () => {
  const malformed = ["native_unit=u", "native_unit=u&native_member=m&native_generation=wrong", `native_unit=u&native_member=m&native_generation=${"a".repeat(64)}&native_unknown=x`, `native_unit=u&native_unit=other&native_member=m&native_generation=${"a".repeat(64)}`];
  for (const invalid of malformed) {
    const query = new URLSearchParams(invalid + "&context_unit=old&occurrence=o&version=v&package=old&view=process");
    const location = workspaceLocation(query);
    assert.equal(location.native.kind, "invalid");
    assert.equal(location.legacyParams.size, 0);
    assert.equal(workspaceSection(query), "context", "a processing URL cannot open a legacy run");
    const overview = queryFrom(workspaceHref(query, null));
    assert.equal(workspaceSection(overview), null);
    assert.equal(workspaceLocation(overview).native.kind, "invalid", "returning to cards cannot erase the invalid native intent");
    assert.equal(workspaceLocation(queryFrom(workspaceHref(overview, "viewer"))).native.kind, "invalid");
    assert.equal(overview.has("context_unit"), false);
  }
});

test("return to cards and reopen Context preserves exact native position, mode and safe return", () => {
  const returnTo = "/workspace?view=units&studio_container=c1";
  const initial = queryFrom(nativeLocation.nativeChatGPTHref(nativePin, returnTo));
  const overview = queryFrom(workspaceHref(initial, null));
  assert.equal(overview.get("view"), "overview");
  const reopened = queryFrom(workspaceHref(overview, "context"));
  assert.equal(reopened.get("view"), "context");
  assert.deepEqual(nativeLocation.parseNativeChatGPTLocation(reopened), { kind: "selected", selection: nativePin, returnTo });
  const changed = { ...nativePin, conversationIndex: 4, branchHead: "branch/two", messageNode: "node/two", mode: "original" };
  const updated = queryFrom(workspaceNativeSelectionHref(reopened, changed));
  assert.equal(updated.get("view"), "context", "the native serializer's /read destination cannot drop the workspace view");
  assert.deepEqual(nativeLocation.parseNativeChatGPTLocation(updated), { kind: "selected", selection: changed, returnTo });
  const cards = queryFrom(workspaceHref(updated, null));
  assert.equal(queryFrom(workspaceNativeSelectionHref(cards, changed)).get("view"), "overview");
});

test("native session identity survives position changes but resets for unit, member or generation changes", () => {
  const key = pin => workspaceNativeSessionKey(nativeLocation.parseNativeChatGPTLocation(queryFrom(nativeLocation.nativeChatGPTHref(pin))));
  const identity = key(nativePin);
  assert.equal(key({ ...nativePin, conversationIndex: 7, branchHead: "other", messageNode: "another", mode: "original" }), identity);
  for (const change of [{ unitId: "another-unit" }, { memberId: "another-member" }, { generationId: "b".repeat(64) }]) assert.notEqual(key({ ...nativePin, ...change }), identity);
  assert.equal(workspaceNativeSessionKey({ kind: "none" }), null);
});

test("native selection updates do not retain unsafe or ambiguous return destinations", () => {
  for (const returns of [["https://outside.test"], ["//outside.test"], ["/workspace", "/sources"]]) {
    const query = queryFrom(nativeLocation.nativeChatGPTHref(nativePin));
    query.set("view", "context");
    for (const destination of returns) query.append("return_to", destination);
    assert.equal(queryFrom(workspaceNativeSelectionHref(query, { ...nativePin, mode: "ingested" })).has("return_to"), false);
    assert.equal(queryFrom(workspaceHref(query, null)).has("return_to"), false);
  }
});

test("legacy navigation retains its source and workflow state when native parameters are absent", () => {
  const query = new URLSearchParams("context_unit=old&occurrence=o&version=v&wf_old=run&source_mode=catalog");
  assert.equal(workspaceLocation(query).native.kind, "none");
  assert.equal(workspaceLocation(query).legacyParams, query);
  const opened = queryFrom(workspaceHref(query, "metadata"));
  assert.equal(opened.get("view"), "metadata");
  for (const [key, value] of query) assert.equal(opened.get(key), value);
});


test("Messages open and return retain exact catalog and raw provider coordinates", () => {
  const catalog = new URLSearchParams({
    view: "reader", context_unit: "u1", occurrence: "o1", version: "v1", generation: "g1", record: "0",
  });
  const raw = new URLSearchParams({
    raw_message_source: "fixture://source", root: "vault", key: "messages.xml", etag: "etag1",
    source_version: "v1", bytes: "42",
  });
  for (const original of [catalog, raw]) {
    const opened = queryFrom(workspaceHref(original, "viewer"));
    const overview = queryFrom(workspaceHref(opened, null));
    const reopened = queryFrom(workspaceHref(overview, "viewer"));
    assert.equal(reopened.get("view"), "messages");
    for (const [key, value] of original) {
      if (key !== "view") assert.equal(reopened.get(key), value, key);
    }
  }
  assert.equal(rawMessageSelection(queryFrom(workspaceHref(raw, "viewer")))?.provider_version_id, "v1");
});
