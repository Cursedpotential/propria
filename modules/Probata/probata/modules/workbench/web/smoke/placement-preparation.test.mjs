import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const source = await readFile(new URL("../src/lib/placement-preparation.ts", import.meta.url), "utf8");
const javascript = ts.transpile(source, { module: ts.ModuleKind.ES2022, target: ts.ScriptTarget.ES2022 });
const helpers = await import("data:text/javascript;base64," + Buffer.from(javascript).toString("base64"));
const upload = {
  sha256: "new-hash",
  byte_length: 91,
  acquisition_id: "acq-new",
  acquisition_ref: "upload://new-hash",
  validation_ref: "validation-1",
};
const member = {
  member_id: "member-native-1",
  native_path: "Export/messages.json",
  required: true,
  sha256: "a".repeat(64),
  bytes: 40,
  source: { provider: "", bucket: "", key: "", version_id: "" },
  acquisition_provenance: {
    kind: "legacy-occurrence",
    acquisition_id: "acq-old",
    acquisition_ref: "legacy://old",
    validation_ref: "legacy-proof",
  },
};

test("missing-slot association replaces only the exact input pin and preserves native slot identity", () => {
  const untouched = { ...member, member_id: "member-native-2", native_path: "Export/manifest.json" };
  const next = helpers.associateMissingMember([member, untouched], member.member_id, upload);
  assert.equal(next[0].member_id, member.member_id);
  assert.equal(next[0].native_path, member.native_path);
  assert.equal(next[0].required, true);
  assert.deepEqual(next[1], untouched);
  assert.equal(next[0].source.provider, "upload");
  assert.equal(next[0].acquisition_provenance.acquisition_id, "acq-new");
  assert.throws(() => helpers.associateMissingMember([member], "unknown", upload), /existing native member slot/);
  assert.throws(() => helpers.associateMissingMember([member], member.member_id, upload, [member.member_id]), /already has a received placement pin/);
  const received = { ...member, source: { provider: "b2", bucket: "evidence", key: "old/key", version_id: "v-old" } };
  assert.equal(helpers.hasReceivedExactInputPin(received), true);
  assert.throws(() => helpers.associateMissingMember([received], received.member_id, upload), /received exact input pin/);
});

test("extra companion creation is explicit and produces a distinct required member", () => {
  const next = helpers.createExtraCompanion([member], "member-extra", "Export/attachment.bin", upload);
  assert.equal(next.length, 2);
  assert.equal(next[0], member);
  assert.equal(next[1].required, true);
  assert.equal(next[1].native_path, "Export/attachment.bin");
  assert.notEqual(next[1].member_id, member.member_id);
});

test("exact comparison separates content, provider version, and acquisition identity", () => {
  const sameBytesDifferentAcquisition = {
    ...member,
    acquisition_provenance: { ...member.acquisition_provenance, acquisition_id: "acq-other" },
  };
  assert.deepEqual(helpers.compareExactMemberPins(member, sameBytesDifferentAcquisition), ["acquisition_id"]);
  const relocated = { ...member, source: { ...member.source, key: "new/key", version_id: "v-new" } };
  assert.deepEqual(helpers.compareExactMemberPins(member, relocated), ["key", "version_id"]);
});

test("nested BFF blocker parsing returns typed resolution context", () => {
  const blocker = {
    code: "MEMBER_MISSING",
    message: "Required native member is not received",
    action: "Associate the uploaded item with the existing slot",
    unit_id: "unit-1",
    operation_id: "op-1",
    member_id: "member-native-1",
  };
  assert.deepEqual(helpers.parsePlacementBlocker({ detail: { detail: "conflict", blocker } }), blocker);
  assert.equal(helpers.parsePlacementBlocker({ detail: "plain refusal" }), null);
});

test("placement context merge retains Sources filters and upload locator parameters", () => {
  const query = helpers.mergePlacementSearchContext(
    "?root=case-files&prefix=messages&file=abc&upload_sha256=hash&upload_bytes=7&upload_name=chat.zip",
    "unit-2",
    "op-3",
  );
  const params = new URLSearchParams(query);
  assert.equal(params.get("unit"), "unit-2");
  assert.equal(params.get("operation"), "op-3");
  assert.equal(params.get("root"), "case-files");
  assert.equal(params.get("prefix"), "messages");
  assert.equal(params.get("file"), "abc");
  assert.equal(params.get("upload_sha256"), "hash");
  assert.equal(params.get("upload_bytes"), "7");
  assert.equal(params.get("upload_name"), "chat.zip");
});
