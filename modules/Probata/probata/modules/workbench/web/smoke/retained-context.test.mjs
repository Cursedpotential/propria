import assert from "node:assert/strict";
import test from "node:test";
import { retainedReaderHref } from "../src/lib/intermediate-client.ts";
import { matchesContextConversation } from "../src/lib/context-conversation.ts";

test("retained conversation links preserve exact source/version/message and current container", () => {
  const previous = new URLSearchParams({ view: "units", container: "created-container", unit: "legacy-unit", preview_handle: "legacy-preview", native_unit: "other-source", source_mode: "catalog" });
  const selection = { unit_id: "adopted-package", occurrence_id: "occurrence", version_id: "version/with?reserved&characters", generation_id: "generation" };
  const href = retainedReaderHref(previous, selection, 0, "native-conversation");
  const params = new URL(href, "https://workbench.test").searchParams;
  assert.equal(params.get("view"), "context");
  assert.equal(params.get("container"), "created-container");
  assert.equal(params.get("context_unit"), selection.unit_id);
  assert.equal(params.get("version"), selection.version_id);
  assert.equal(params.get("generation"), selection.generation_id);
  assert.equal(params.get("record"), "0");
  assert.equal(params.get("conversation"), "native-conversation");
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
