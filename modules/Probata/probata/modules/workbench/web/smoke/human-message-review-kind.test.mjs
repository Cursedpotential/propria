import assert from "node:assert/strict";
import test from "node:test";
import { isNativeMessageReview } from "../src/lib/human-message-review-kind.ts";

test("human claims and events reopen native turns, not an AI export citation", () => {
  for (const candidate_type of ["assertion", "event_candidate", "behavior_observation"]) {
    assert.equal(isNativeMessageReview({ candidate_type, source_kind: "human_messaging", turns: [] }), true);
  }
  assert.equal(isNativeMessageReview({ candidate_type: "assertion", citation: { package_id: "fixture" } }), false);
  assert.equal(isNativeMessageReview({ candidate_type: "event_candidate", citation: { package_id: "fixture" } }), false);
});

test("legacy behavior observations still use the native source panel", () => {
  assert.equal(isNativeMessageReview({ candidate_type: "behavior_observation", turns: [] }), true);
});
