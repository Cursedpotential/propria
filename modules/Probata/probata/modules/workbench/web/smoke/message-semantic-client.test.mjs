import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const source = await readFile(new URL("../src/lib/message-semantic-client.ts", import.meta.url), "utf8");
const { buildSemanticMessageRequest, assertSemanticConversation, searchSemanticMessages, semanticCitation } =
  await import(
    "data:text/javascript;base64," +
      Buffer.from(
        ts.transpileModule(source, {
          compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 },
        }).outputText
      ).toString("base64")
  );

const scope = { table: "sms_raw", address: "+18105550101", mode: "standard" };
const query = "When did we discuss the fictional meeting?";
const rawPiece = {
  raw: "sms_raw:fixture",
  pin: "revision",
  source_version: "v1",
  start: 1,
  end: 8,
  excerpt: "meeting",
};

test("semantic scope preserves exact source and conversation, refuses silent scope widening", () => {
  assert.deepEqual(buildSemanticMessageRequest(scope, false, query), {
    query,
    source_table: "sms_raw",
    thread: scope.address,
  });
  assert.throws(() => buildSemanticMessageRequest(scope, false, query, "facebook_raw"), /enable All messages/);
  assert.throws(() => buildSemanticMessageRequest(scope, false, query, undefined, "other"), /different conversation/);
  for (const key of ["q", "from", "to", "contact", "platform", "device", "direction"]) {
    assert.throws(() => buildSemanticMessageRequest({ ...scope, [key]: "fixture" }, false, query), /active text, date/);
  }
  assert.throws(() => buildSemanticMessageRequest(scope, false, "   "), /natural-language query/);
});

test("explicit all scope broadens only to the requested corpus, not every store", () => {
  assert.deepEqual(buildSemanticMessageRequest({ ...scope, from: "2026-01-01" }, true, query), {
    query,
    source_table: "sms_raw",
  });
  assert.deepEqual(buildSemanticMessageRequest(scope, true, query, "message", "thread:fixture"), {
    query,
    thread: "thread:fixture",
  });
  assert.throws(() => buildSemanticMessageRequest(scope, true, query, "unregistered"), /registered/);
  assert.throws(() => buildSemanticMessageRequest({ table: "katrina_message" }, false, query), /not enabled for Katrina Device/);
  assert.throws(() => buildSemanticMessageRequest(scope, true, query, "katrina_message"), /not enabled for Katrina Device/);
  assert.throws(() => buildSemanticMessageRequest(scope, true, query, "message", "+18105550101"), /exact conversation/);
});

test("raw aliases are never silently omitted from nearest ranking", () => {
  const request = buildSemanticMessageRequest(scope, false, query);
  assert.doesNotThrow(() => assertSemanticConversation(request, [{ address: scope.address }]));
  assert.throws(
    () => assertSemanticConversation(request, [{ address: scope.address, aliases: ["legacy"] }]),
    /multiple original aliases/
  );
  assert.throws(() => assertSemanticConversation(request, []), /unavailable/);
});

test("citations retain exact original source version; anchor-only result does not fabricate text", () => {
  const hit = { source_table: "sms_raw", thread: scope.address, distance: 0.2, pieces: [rawPiece] };
  const anchor = semanticCitation(hit, rawPiece);
  assert.equal(anchor.excerpt, "meeting");
  assert.equal(anchor.original_source_version, "v1");
  assert.equal(Buffer.from(anchor.exact_record_url.split("/").at(-1), "base64url").toString("utf8"), rawPiece.raw);
  const normalized = semanticCitation(
    { ...hit, source_table: undefined },
    { ...rawPiece, excerpt: null, message: "message:fixture" }
  );
  assert.equal(normalized.excerpt, null);
  assert.equal(
    Buffer.from(normalized.exact_record_url.split("/").at(-1), "base64url").toString("utf8"),
    "message:fixture"
  );
  assert.equal(normalized.original_raw_url, anchor.original_raw_url);
});

test("semantic client posts only explicit scoped query and rejects wrong-source or unpinned hits", async () => {
  const originalFetch = globalThis.fetch;
  const request = buildSemanticMessageRequest(scope, false, query);
  const hit = { source_table: "sms_raw", thread: scope.address, distance: 0.2, pieces: [rawPiece] };
  try {
    let body;
    globalThis.fetch = async (path, init) => {
      assert.equal(path, "/v1/sms/semantic-search");
      assert.equal(init.method, "POST");
      body = JSON.parse(init.body);
      return new Response(JSON.stringify({ hits: [hit], coverage: { status: "partial" } }));
    };
    assert.equal((await searchSemanticMessages(request)).coverage.status, "partial");
    assert.deepEqual(body, request);
    globalThis.fetch = async () => new Response(JSON.stringify({ hits: [{ ...hit, source_table: "facebook_raw" }] }));
    await assert.rejects(searchSemanticMessages(request), /requested corpus/);
    globalThis.fetch = async () =>
      new Response(JSON.stringify({ hits: [{ ...hit, pieces: [{ ...rawPiece, source_version: "" }] }] }));
    await assert.rejects(searchSemanticMessages(request), /verified source anchor/);
    globalThis.fetch = async () => new Response(JSON.stringify({ hits: [], coverage: { status: "empty" } }));
    assert.deepEqual(await searchSemanticMessages(request), { hits: [], coverage: { status: "empty" } });
  } finally {
    globalThis.fetch = originalFetch;
  }
});
