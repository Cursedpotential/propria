// Byline: Codex · GPT-6 · 2026-10-23. Pure command-contract checks; no API writes.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const source = await readFile(new URL("../src/lib/bulk-review-client.ts", import.meta.url), "utf8");
const compiled = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 } }).outputText;
const { parseReviewScalar, planReviewField, submitReviewCommands } = await import(`data:text/javascript;base64,${Buffer.from(compiled).toString("base64")}`);

/** Create two selected subjects and one excluded state with independent field revisions. */
function fixture() {
  const subjects = ["a", "b", "excluded"].map((name) => ({ source_version_ref: name, source_ref: `fixture://${name}`, scope: "source", locator: "$" }));
  const selection = { members: subjects.slice(0, 2), request: { excluded_versions: ["excluded"] } };
  const states = subjects.map((subject, index) => ({ subject, evidence_candidate_eligible: false, fields: {
    "metadata:score": { value: index, revision: `score-${index}`, receipt_ref: "fixture://old" },
    "mark:evidence_candidate": { value: false, revision: `mark-${index}`, receipt_ref: "fixture://old" },
  } }));
  let id = 0;
  return { selection, states, id: () => `command-${++id}` };
}

test("typed scalar values retain zero, false, null and empty text", () => {
  assert.equal(parseReviewScalar("number", "0"), 0);
  assert.equal(parseReviewScalar("number", "-1.25e2"), -125);
  assert.equal(parseReviewScalar("boolean", "false"), false);
  assert.equal(parseReviewScalar("boolean", "true"), true);
  assert.equal(parseReviewScalar("null", "ignored"), null);
  assert.equal(parseReviewScalar("text", ""), "");
  for (const text of ["", " ", "0x10", "NaN", "Infinity", "1e999", "01", ".2"]) assert.throws(() => parseReviewScalar("number", text));
  assert.throws(() => parseReviewScalar("boolean", "0"));
});

test("field planning freezes membership, edits and independent field revisions", () => {
  const f = fixture();
  const edit = { kind: "metadata", field: "score", change: { action: "set", value: 0 }, note: { action: "set", value: "original" } };
  const plan = planReviewField(f.selection, f.states, edit, f.id);
  assert.deepEqual(plan.commands.map((command) => command.subject.source_version_ref), ["a", "b"]);
  assert.deepEqual(plan.commands.map((command) => command.expected_revision), ["score-0", "score-1"]);
  edit.note.value = "changed draft";
  f.selection.members[0].source_ref = "changed pin";
  assert.equal(plan.commands[0].note.value, "original");
  assert.equal(plan.commands[0].subject.source_ref, "fixture://a");
});

test("note-only mark edits preserve value and do not request AI evidence promotion", () => {
  const f = fixture();
  const plan = planReviewField(f.selection, f.states, { kind: "mark", field: "evidence_candidate", change: { action: "leave" }, note: { action: "set", value: "context only" } }, f.id);
  assert.equal(plan.refused.length, 0);
  assert.deepEqual(plan.commands.map((command) => command.expected_revision), ["mark-0", "mark-1"]);
  assert.ok(plan.commands.every((command) => command.change.action === "leave"));
});

test("clear and explicit null differ; invalid or unavailable fields cannot dispatch", () => {
  const f = fixture();
  const edit = { kind: "metadata", field: "score", change: { action: "clear" }, note: { action: "leave" } };
  assert.deepEqual(planReviewField(f.selection, f.states, edit, f.id).commands[0].change, { action: "clear" });
  assert.deepEqual(planReviewField(f.selection, f.states, { ...edit, change: { action: "set", value: null } }, f.id).commands[0].change, { action: "set", value: null });
  assert.equal(planReviewField(f.selection, f.states, { ...edit, change: { action: "leave" } }, f.id).commands.length, 0);
  for (const value of [{}, [], undefined, Infinity]) assert.throws(() => planReviewField(f.selection, f.states, { ...edit, change: { action: "set", value } }, f.id));
  assert.throws(() => planReviewField(f.selection, f.states, { ...edit, field: "Bad name" }, f.id));
  assert.throws(() => planReviewField(f.selection, f.states, { ...edit, note: { action: "set", value: "x".repeat(4001) } }, f.id));
  assert.throws(() => planReviewField(f.selection, f.states, { ...edit, kind: "mark", field: "hindsight" }, f.id));
  f.states[0].subject = { ...f.states[0].subject, locator: "different" };
  const plan = planReviewField(f.selection, f.states.slice(0, 1), edit, f.id);
  assert.equal(plan.commands.length, 0);
  assert.equal(plan.refused.length, 2);
});

test("lost-response recovery replays the exact command and skips terminal outcomes", async () => {
  const f = fixture();
  const { commands } = planReviewField(f.selection, f.states, { kind: "metadata", field: "score", change: { action: "set", value: false }, note: { action: "clear" } }, f.id);
  const calls = [];
  let first = true;
  const api = { apply: async (command) => {
    calls.push(structuredClone(command));
    if (command.command_id === "command-1" && first) { first = false; throw new Error("Committed; response lost"); }
    return command.command_id === "command-2" ? { command_id: command.command_id, status: "rejected", detail: "stale field revision" } : { command_id: command.command_id, status: "applied", revision: "new", receipt_ref: "fixture://receipt" };
  } };
  const prior = await submitReviewCommands(commands, api);
  assert.deepEqual(prior.map((result) => result.status), ["unknown", "rejected"]);
  const reopened = JSON.parse(JSON.stringify({ commands, outcomes: prior }));
  const after = await submitReviewCommands(reopened.commands, api, reopened.outcomes);
  assert.deepEqual(after.map((result) => result.status), ["applied", "rejected"]);
  assert.equal(calls.length, 3);
  assert.deepEqual(calls[0], calls[2]);
});

test("mismatched and incomplete receipts remain unknown", async () => {
  const f = fixture();
  const { commands } = planReviewField(f.selection, f.states, { kind: "metadata", field: "score", change: { action: "clear" }, note: { action: "leave" } }, f.id);
  for (const outcome of [{ command_id: "another", status: "applied", revision: "r", receipt_ref: "receipt" }, { command_id: commands[0].command_id, status: "applied" }]) {
    assert.equal((await submitReviewCommands(commands.slice(0, 1), { apply: async () => outcome }))[0].status, "unknown");
  }
});
