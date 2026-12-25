import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const source = await readFile(new URL("../src/lib/message-ai-scope.ts", import.meta.url), "utf8");
const { buildMessageAiWindow, messageCitation } = await import(
  "data:text/javascript;base64," +
    Buffer.from(
      ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 } })
        .outputText
    ).toString("base64")
);
const scope = {
  table: "message",
  address: "thread:fixture",
  q: "fixture",
  contact: "Fixture",
  from: "2026-01-01T00:00:00Z",
  mode: "standard",
};
const args = { offset: 0, limit: 8 };

test("AI defaults to existing exact filter/thread scope, not model-selected substitutes", () => {
  const request = buildMessageAiWindow(scope, false, { ...args, contact: "Other", mode: "fuzzy" });
  assert.equal(request.address, scope.address);
  assert.equal(request.contact, scope.contact);
  assert.equal(request.q, scope.q);
  assert.equal(request.from, scope.from);
  assert.equal(request.mode, "standard");
  assert.throws(() => buildMessageAiWindow(scope, false, { ...args, table: "facebook_raw" }), /enable all-messages/);
  assert.throws(() => buildMessageAiWindow(scope, false, { ...args, query: "another" }), /current text filter/);
});
test("owner opt-in permits selected registered scope but requires targeted bounds and limited windows", () => {
  const request = buildMessageAiWindow(scope, true, { ...args, table: "facebook_raw", query: "fixture" });
  assert.equal(request.table, "facebook_raw");
  assert.equal(request.address, undefined);
  assert.equal(request.contact, undefined);
  assert.throws(() => buildMessageAiWindow(scope, true, args), /Enter a search term/);
  assert.throws(() => buildMessageAiWindow(scope, true, { ...args, query: "fixture", limit: 13 }), /limited to 12/);
});
test("exact citation includes version and raw link, never substitutes normalized body for original", () => {
  const result = messageCitation("message", {
    id: "message:⟨fixture⟩",
    body: "x".repeat(1200),
    source: { version: "v1", record: "sms_raw:fixture", raw_href: "/v1/sms/raw-fixture" },
  });
  assert.equal(result.id, "message:⟨fixture⟩");
  assert.equal(Buffer.from(result.exact_record_url.split("/").at(-1), "base64url").toString("utf8"), result.id);
  assert.equal(result.original_source_version, "v1");
  assert.equal(result.original_raw_url, "/v1/sms/raw-fixture");
  assert.equal(result.message_excerpt.length, 1000);
  assert.equal(result.excerpt_truncated, true);
});

test("separate normalized Katrina citation uses its own table and exact raw source", () => {
  const result = messageCitation("katrina_message", {
    id: "katrina_message:fixture",
    source: { version: "v1", record: "katrina_sms_raw:fixture", raw_href: "/v1/sms/raw-fixture" },
  });
  assert.match(result.exact_record_url, /^\/v1\/sms\/tables\/katrina_message\/records\//);
  assert.equal(result.original_source_record, "katrina_sms_raw:fixture");
});
