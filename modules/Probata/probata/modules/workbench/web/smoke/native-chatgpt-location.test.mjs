import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import test from "node:test";
import ts from "typescript";

const source = readFileSync(new URL("../src/lib/native-chatgpt-location.ts", import.meta.url), "utf8");
const code = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const module = { exports: {} };
runInNewContext(code, { exports: module.exports, URLSearchParams });
const { nativeChatGPTHref, parseNativeChatGPTLocation } = module.exports;
const pin = { unitId: "accepted:package", memberId: "association/one", generationId: "a".repeat(64) };
const parseHref = href => parseNativeChatGPTLocation(new URL(href, "https://workbench.example").searchParams);
const plain = value => JSON.parse(JSON.stringify(value));

test("round trips the exact generation, turn, branch, mode, and return location", () => {
  const selection = { ...pin, conversationIndex: 0, branchHead: "branch/+~", messageNode: "turn:1/2", mode: "side-by-side" };
  const returnTo = "/search?q=same+name&cursor=3#result";
  const href = nativeChatGPTHref(selection, returnTo);
  assert.match(href, /^\/read\?native_unit=/);
  assert.deepEqual(plain(parseHref(href)), { kind: "selected", selection, returnTo });
  assert.deepEqual(plain(parseHref(nativeChatGPTHref({ ...selection, mode: "original" }, returnTo))), {
    kind: "selected", selection: { ...selection, mode: "original" }, returnTo,
  });
});

test("supports an earlier catalog draft and an explicit all-nodes view", () => {
  const draft = { unitId: "native-chatgpt-export-draft", memberId: "legacy-draft-member", generationId: "b".repeat(64) };
  assert.deepEqual(plain(parseHref(nativeChatGPTHref(draft))), { kind: "selected", selection: draft });
  assert.equal(parseHref(nativeChatGPTHref({ ...draft, conversationIndex: 0, branchHead: "" })).selection.branchHead, "");
  assert.equal(parseNativeChatGPTLocation(new URLSearchParams({ context_unit: "human-unit" })).kind, "none");
});

test("rejects partial, invalid and ambiguous native locations", () => {
  const full = nativeChatGPTHref(pin);
  for (const href of [
    "/read?native_member=member&context_unit=human",
    "/read?native_mode=original",
    nativeChatGPTHref({ ...pin, generationId: "xyz" }),
    nativeChatGPTHref({ ...pin, unitId: " " }),
    `${full}&native_unit=another`,
    `${full}&native_unrecognized=anything`,
    `${full}&native_conversation=-1`,
    `${full}&native_conversation=1.5`,
    `${full}&native_conversation=9007199254740992`,
    `${full}&native_mode=unknown`,
    `${full}&native_branch=branch`,
    `${full}&native_node=turn`,
    `${full}&native_conversation=0&native_node=`,
  ]) assert.equal(parseHref(href).kind, "invalid", href);
});

test("allows return to the three internal surfaces and drops unsafe return URLs", () => {
  for (const returnTo of ["/sources?selected=a%2Fb", "/search?q=one", "/m/search?q=one", "/workspace#context"]) {
    assert.equal(parseHref(nativeChatGPTHref(pin, returnTo)).returnTo, returnTo);
  }
  const full = nativeChatGPTHref(pin);
  for (const returnTo of ["//external.example/sources", "https://external.example/", "/read", "/workspace/../sources", "/\\external.example", "/sources\n"]) {
    assert.equal(parseHref(nativeChatGPTHref(pin, returnTo)).returnTo, undefined);
    assert.equal(parseHref(`${full}&return_to=${encodeURIComponent(returnTo)}`).returnTo, undefined);
  }
  assert.equal(parseHref(`${full}&return_to=%2Fsources&return_to=%2Fsearch`).returnTo, undefined);
});
