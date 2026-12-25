import assert from "node:assert/strict";
import test from "node:test";
import {
  humanPreviewScope,
  humanPreviewStageBody,
  humanPreviewStartBody,
} from "../src/lib/human-message-preview-model.ts";

test("only exact bounded normalized selection is accepted, never silently dropping raw selections", () => {
  const ids = ["message:a", "message:b"];
  const groups = [{ table: "message", ids }];
  const frozen = humanPreviewScope(groups);
  assert.equal(frozen.reason, null);
  ids.push("message:c");
  assert.deepEqual(frozen.ids, ["message:a", "message:b"]);
  assert.match(humanPreviewScope([...groups, { table: "sms_raw", ids: ["sms_raw:x"] }]).reason, /raw-table/);
  assert.match(humanPreviewScope([{ table: "katrina_message", ids: ["katrina_message:a", "katrina_message:b"] }]).reason, /not enabled for Katrina Device/);
  assert.match(
    humanPreviewScope([{ table: "message", ids: Array.from({ length: 33 }, (_, i) => `message:${i}`) }]).reason,
    /2–32/
  );
  assert.match(humanPreviewScope([{ table: "message", ids: ["message:a", "message:a"] }]).reason, /duplicate/);
});

test("preview request needs explicit source and matter approval", () => {
  const ids = ["message:a", "message:b"];
  assert.throws(() => humanPreviewStartBody(ids, "", true), /matter/);
  assert.throws(() => humanPreviewStartBody(ids, "matter-fixture", false), /approve/);
  assert.deepEqual(humanPreviewStartBody(ids, "matter-fixture", true), {
    message_ids: ids,
    matter_id: "matter-fixture",
    approve_source_scope: true,
  });
});

test("only individually selected preview IDs and separate approval can enter pending P3", () => {
  const available = ["reading-a", "reading-b"];
  assert.throws(() => humanPreviewStageBody(["reading-a"], available, false), /approve/);
  assert.throws(() => humanPreviewStageBody(["other-preview"], available, true), /exact preview/);
  assert.deepEqual(humanPreviewStageBody(["reading-b"], available, true), {
    preview_ids: ["reading-b"],
    approve_source_scope: true,
  });
});
