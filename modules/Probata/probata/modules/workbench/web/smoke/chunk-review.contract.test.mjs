// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
// Pure production decision-model checks. No mocked HTTP, workflows, services or case-data writes.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import test from "node:test";
import ts from "typescript";
const module = { exports: {} };
const source = readFileSync(new URL("../src/components/review/chunk-review-model.ts", import.meta.url), "utf8");
runInNewContext(ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText, { module, exports: module.exports });
const { boundaryOptions, chunkDecisionBody, emptyChunkDraft, segmentTurns } = module.exports;
const plain = value => JSON.parse(JSON.stringify(value));
const turn = (ordinal, role = "user", raw_speaker = "owner-identifier") => ({ ordinal, role, raw_speaker, conversation_id: "conversation-one", speaker: null, occurred_at: null });
const plan = {
  package_id: "package-contract", file_key: "file-contract", plan_ref: "package_chunk_plan:contract", plan_revision: 1,
  turns: [turn(11), turn(4, "assistant", "assistant-identifier"), turn(25), turn(9)],
  segments: [{ segment_id: "segment-one", conversation_id: "conversation-one", first_ordinal: 11, last_ordinal: 9 }],
  chunks: [
    { chunk_id: "chunk-one", segment_id: "segment-one", conversation_id: "conversation-one", first_ordinal: 11, turn_ordinals: [11, 4] },
    { chunk_id: "chunk-two", segment_id: "segment-one", conversation_id: "conversation-one", first_ordinal: 25, turn_ordinals: [25, 9] },
  ],
};
const file = { packageId: plan.package_id, fileKey: plan.file_key, workflowId: "package-process-contract", path: "contract-source", review: { pause: "P2", revision: 1, plan_ref: plan.plan_ref } };
const draft = () => emptyChunkDraft(file);

test("native parent order preserves non-contiguous and backwards ordinals", () => {
  assert.deepEqual(plain(segmentTurns(plan, "segment-one").map(item => item.ordinal)), [11, 4, 25, 9]);
  assert.deepEqual(plain(boundaryOptions(plan, "chunk_boundary", "chunk:chunk-one").split.map(item => item.ordinal)), [4]);
  assert.equal(boundaryOptions(plan, "chunk_boundary", "chunk:chunk-two").merge, false);
});
test("a boundary correction requests rechunk even when approval was previously ticked", () => {
  const value = { ...draft(), approve: true, boundaries: { one: { kind: "chunk_boundary", target: "chunk:chunk-one", action: "split_before", turn: "turn:4" } } };
  const body = chunkDecisionBody(value, plan, "stable-request");
  assert.equal(body.approve, false);
  assert.deepEqual(plain(body.corrections), [{ kind: "chunk_boundary", target: "chunk:chunk-one", scope: "item", value: { split_before: "turn:4" } }]);
});
test("nonexistent numeric-range turns are never invented as boundary targets", () => {
  assert.throws(() => chunkDecisionBody({ ...draft(), boundaries: { one: { kind: "chunk_boundary", target: "chunk:chunk-one", action: "split_before", turn: "turn:12" } } }, plan, "key"), /existing source turn/);
});
test("assistant attribution cannot be changed through item or mixed-role identifier scope", () => {
  assert.throws(() => chunkDecisionBody({ ...draft(), approve: true, labels: { one: { kind: "speaker", scope: "item", target: "turn:4", text: "Matt Salem" } } }, plan, "key"), /non-assistant/);
  const mixed = { ...plan, turns: [...plan.turns, turn(30, "assistant")] };
  assert.throws(() => chunkDecisionBody({ ...draft(), approve: true, labels: { one: { kind: "speaker", scope: "identifier", target: "owner-identifier", text: "Matt Salem" } } }, mixed, "key"), /non-assistant/);
});
test("date choices require explicit offset and a real calendar date while null stays null", () => {
  const value = text => ({ ...draft(), approve: true, labels: { one: { kind: "occurred_at", scope: "item", target: "turn:11", text } } });
  assert.throws(() => chunkDecisionBody(value("2026-11-16T13:00:00"), plan, "key"), /offset/);
  assert.throws(() => chunkDecisionBody(value("2026-02-30T13:00:00-05:00"), plan, "key"), /invalid/);
  assert.equal(chunkDecisionBody(value("null"), plan, "key").corrections[0].value, null);
  assert.equal(chunkDecisionBody(value("2026-11-16T13:00:00-05:00"), plan, "key").corrections[0].value, "2026-11-16T13:00:00-05:00");
});
test("labels require explicit plan approval and never send UI-only text fields", () => {
  const value = { ...draft(), labels: { one: { kind: "speaker", scope: "item", target: "turn:11", text: "Matt Salem" } } };
  assert.throws(() => chunkDecisionBody(value, plan, "key"), /Approve/);
  assert.deepEqual(plain(chunkDecisionBody({ ...value, approve: true }, plan, "key").corrections), [{ kind: "speaker", scope: "item", target: "turn:11", value: "Matt Salem" }]);
});
test("package/file/plan revision pins and relevance target membership are enforced", () => {
  assert.throws(() => chunkDecisionBody({ ...draft(), approve: true, revision: 2 }, plan, "key"), /identity or revision/);
  assert.throws(() => chunkDecisionBody({ ...draft(), approve: true, relevance: { "chunk:other": "relevant" } }, plan, "key"), /not in this plan/);
  const body = chunkDecisionBody({ ...draft(), approve: true, relevance: { [plan.file_key]: "unmarked" } }, plan, "key");
  assert.deepEqual(plain(body.relevance), [{ target: plan.file_key, value: "unmarked" }]);
});
