import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import ts from "typescript";

const source = readFileSync(new URL("../src/lib/upload-inspection.ts", import.meta.url), "utf8");
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { uploadLocatorFromSearch, withUploadLocator, uploadInspectionPath, validateUploadInspection, readUploadText } = await import(`data:text/javascript;base64,${Buffer.from(compiled).toString("base64")}`);
const locator = { sha256: "a".repeat(64), byte_length: 5, name: "messages.xml" };
const descriptor = { ...locator, etag: '"' + locator.sha256 + '"', content_type: "text/plain", preview_kind: "text", preview_url: "/api/proffer/upload-content?" + new URLSearchParams({ sha256: locator.sha256, expected_byte_length: "5", name: locator.name }) };

test("reload locator preserves selection and excludes acquisition authority", () => {
  const original = new URLSearchParams({ root: "vault", prefix: "sms/", file: "record.xml", unit: "u1", operation: "o1", member: "m1" });
  const saved = withUploadLocator(original, locator);
  assert.deepEqual(uploadLocatorFromSearch(saved), locator);
  for (const key of original.keys()) assert.equal(saved.get(key), original.get(key));
  assert.equal(saved.has("validation_ref"), false);
  assert.equal(saved.has("acquisition_id"), false);
  assert.deepEqual(withUploadLocator(saved, null), original);
  assert.match(uploadInspectionPath(locator, "DEV"), /^\/api\/proffer\/upload-inspection\?/);
});

test("malformed or unsafe reload locators fail closed", () => {
  for (const changes of [{ upload_sha256: "../escape" }, { upload_bytes: "-1" }, { upload_bytes: "1e3" }, { upload_bytes: "9007199254740992" }, { upload_name: "" }]) {
    const query = withUploadLocator(new URLSearchParams(), locator);
    for (const [key, value] of Object.entries(changes)) query.set(key, value);
    assert.equal(uploadLocatorFromSearch(query), null);
  }
});

test("reader descriptor must match exact object and fixed BFF route", () => {
  assert.equal(validateUploadInspection(descriptor, locator), descriptor);
  for (const changes of [{ byte_length: 6 }, { sha256: "b".repeat(64) }, { etag: "other" }, { preview_url: "https://foreign.invalid/file" }, { preview_url: descriptor.preview_url + "&token=secret" }, { preview_url: descriptor.preview_url + "&sha256=" + "b".repeat(64) }, { preview_url: descriptor.preview_url.replace("expected_byte_length=5", "expected_byte_length=6") }]) {
    assert.throws(() => validateUploadInspection({ ...descriptor, ...changes }, locator));
  }
});

function response(body, changes = {}) {
  return new Response(body, { status: 206, headers: { ETag: descriptor.etag, "Content-Range": "bytes 0-4/5", "Content-Length": "5", ...changes } });
}

test("text reads original bytes only after exact range confirmation", async () => {
  let called = 0;
  const result = await readUploadText(descriptor, undefined, async (url, init) => {
    called++; assert.equal(url, descriptor.preview_url); assert.equal(init.headers.Range, "bytes=0-4");
    return response("hello");
  });
  assert.deepEqual(result, { text: "hello", truncated: false }); assert.equal(called, 1);
});

test("wrong range metadata cancels without consuming original bytes", async () => {
  let cancelled = false;
  const body = new ReadableStream({ cancel() { cancelled = true; } });
  await assert.rejects(readUploadText(descriptor, undefined, async () => response(body, { "Content-Range": "bytes 0-4/6" })), /confirm/);
  assert.equal(cancelled, true);
});

test("truncated and overlong streams cannot produce a successful preview", async () => {
  await assert.rejects(readUploadText(descriptor, undefined, async () => response("hell")), /ended before/);
  await assert.rejects(readUploadText(descriptor, undefined, async () => response("hello!")), /exceeded/);
});

test("large text requests only the bounded first range", async () => {
  const big = { ...descriptor, byte_length: 300_000 };
  const result = await readUploadText(big, undefined, async (_url, init) => {
    assert.equal(init.headers.Range, "bytes=0-249999");
    return response("x".repeat(250_000), { "Content-Range": "bytes 0-249999/300000", "Content-Length": "250000" });
  });
  assert.equal(result.text.length, 250_000); assert.equal(result.truncated, true);
});

test("empty files need no body request", async () => {
  assert.deepEqual(await readUploadText({ ...descriptor, byte_length: 0 }, undefined, async () => { throw Error("unexpected body read"); }), { text: "", truncated: false });
});
