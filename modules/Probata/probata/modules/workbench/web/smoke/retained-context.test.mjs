import assert from "node:assert/strict";
import test from "node:test";
import { retainedReaderHref } from "../src/lib/intermediate-client.ts";
import { matchesContextConversation, orderedContextConversation } from "../src/lib/context-conversation.ts";

test("retained conversation links preserve exact source/version/message and current container", () => {
  const previous = new URLSearchParams({ view: "units", container: "created-container", unit: "legacy-unit", preview_handle: "legacy-preview", native_unit: "other-source", source_mode: "catalog" });
  const selection = { unit_id: "adopted-package", occurrence_id: "occurrence", version_id: "version/with?reserved&characters", generation_id: "generation" };
  const href = retainedReaderHref(previous, selection, 0, "native-conversation", 9);
  const params = new URL(href, "https://workbench.test").searchParams;
  assert.equal(params.get("view"), "context");
  assert.equal(params.get("container"), "created-container");
  assert.equal(params.get("context_unit"), selection.unit_id);
  assert.equal(params.get("version"), selection.version_id);
  assert.equal(params.get("generation"), selection.generation_id);
  assert.equal(params.get("record"), "0");
  assert.equal(params.get("conversation"), "native-conversation");
  assert.equal(params.get("context_start"), "9");
  for (const key of ["unit", "preview_handle", "native_unit", "source_mode"]) assert.equal(params.has(key), false);
  assert.equal(previous.get("native_unit"), "other-source");
});

test("the native conversation selector keeps all roles and unknown structural rows without mixing chats", () => {
  const rows = ["user", "assistant", "system", "tool", null].map((role, ordinal) => ({ ordinal, role, native: { fields: { conversation_id: "chat-a" } }, locator: {} }));
  rows.push({ ordinal: 5, role: "user", native: { fields: { conversation_id: "chat-b" } }, locator: {} });
  rows.push({ ordinal: 6, role: null, native: {}, locator: { native_metadata: { conversation_id: "chat-a" } } });
  const original = JSON.stringify(rows);
  const selected = rows.filter(row => matchesContextConversation(row, "chat-a"));
  assert.deepEqual(selected.map(row => row.role), ["user", "assistant", "system", "tool", null, null]);
  assert.equal(matchesContextConversation(rows[0], "missing-chat"), false);
  assert.equal(rows.filter(row => matchesContextConversation(row)).length, rows.length);
  assert.equal(JSON.stringify(rows), original);
});

test("native tree order retains null slots, orphan/cyclic nodes and duplicate observations", () => {
  const row = (ordinal, key, parent, children, role = "user") => ({ ordinal, role, native: { fields: role ? { conversation_id: "chat-a" } : {} }, locator: { native_metadata: { conversation_index: 2, mapping_key: key, source_row: { parent, children } } } });
  const envelope = { ordinal: 0, native: { fields: {} }, locator: { native_metadata: { conversation_index: 2, source_row: { id: "chat-a", title: "Title" } } } };
  const rows = [envelope, row(1, "a-child", "z-root", []), row(2, "z-root", null, ["a-child"], null), row(3, "cycle-one", "cycle-two", ["cycle-two"]), row(4, "cycle-two", "cycle-one", ["cycle-one"]), row(5, "a-child", "z-root", []), row(6, "orphan", "absent", [])];
  const before = JSON.stringify(rows);
  const ordered = orderedContextConversation(rows, "chat-a");
  assert.equal(ordered.length, rows.length);
  assert.equal(new Set(ordered).size, rows.length);
  assert.equal(ordered[0], envelope);
  assert.ok(ordered.indexOf(rows[2]) < ordered.indexOf(rows[1]));
  assert.equal(JSON.stringify(rows), before);
});
