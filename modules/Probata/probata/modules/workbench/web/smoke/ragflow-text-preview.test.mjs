// Byline: Codex · GPT-6 · 2026-10-21.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";
const source = await readFile(new URL("../src/platform-ui/donors/ragflow/decode-blob-text.ts", import.meta.url), "utf8");
const js = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 } }).outputText;
const { decodeBlobText } = await import("data:text/javascript;base64," + Buffer.from(js).toString("base64"));

test("complete UTF-8 works preserve emoji, line endings and legitimate JSON error-shaped content", async () => {
  const text = '{"code":102,"message":"retained tool result"}\r\n😀\n' + "Full retained paragraph\n".repeat(1000) + "END";
  assert.equal(await decodeBlobText(new Blob([text])), text);
  assert.equal(await decodeBlobText(new Blob([])), "");
});
test("RAGFlow BOM handling retains UTF-16 little and big endian text", async () => {
  assert.equal(await decodeBlobText(new Uint8Array([0xff, 0xfe, 0x41, 0, 0xa9, 3])), "AΩ");
  assert.equal(await decodeBlobText(new Uint8Array([0xfe, 0xff, 0, 0x41, 3, 0xa9])), "AΩ");
  assert.equal(await decodeBlobText(new Uint8Array([0xef, 0xbb, 0xbf, 0x41])), "A");
});
test("unknown bytes fail honestly; a caller-supplied legacy encoding is explicit", async () => {
  const gbk = new Uint8Array([0xd6, 0xd0, 0xce, 0xc4]);
  await assert.rejects(decodeBlobText(gbk), /known text encoding/);
  assert.equal(await decodeBlobText(gbk, "gbk"), "中文");
  await assert.rejects(decodeBlobText(new Uint8Array([0xff, 0xfe, 0x41])));
});
