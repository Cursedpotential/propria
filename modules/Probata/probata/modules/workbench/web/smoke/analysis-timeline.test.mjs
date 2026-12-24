// Byline: Claude Code · Opus 5.5 · 2026-11-22 (MVP Phase 6, timeline-20261122)
// Pure helpers of the Workbench Timeline and Claims: URL state, API query, time display and source pins.
// Transpiles the helpers only; no browser, API, service or corpus access. Not live proof of the Analysis read.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import ts from "typescript";

async function load(path) {
  const source = readFileSync(new URL(path, import.meta.url), "utf8");
  const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
  return import(`data:text/javascript;base64,${Buffer.from(compiled).toString("base64")}`);
}
const timeline = await load("../src/lib/analysis-timeline.ts");
const { retainedReaderHref } = await load("../src/lib/intermediate-client.ts");

test("filters and window survive in the URL without dropping other workspace pins", () => {
  const params = new URLSearchParams("view=timeline&container=c-1&context_unit=u-9");
  const href = timeline.timelineStateHref(params, { from: "2025-03-01", to: "2025-04-01", review: ["reviewed", "candidate"], axis: "said" });
  const next = new URL(href, "https://test.invalid").searchParams;
  assert.equal(next.get("view"), "timeline");
  assert.equal(next.get("container"), "c-1");
  assert.equal(next.get("tl_from"), "2025-03-01");
  assert.equal(next.get("tl_review"), "reviewed,candidate");
  const state = timeline.readTimelineState(next);
  assert.deepEqual([state.from, state.to, state.axis, state.review], ["2025-03-01", "2025-04-01", "said", ["reviewed", "candidate"]]);
  const cleared = new URL(timeline.timelineStateHref(next, { from: "", axis: "occurred" }), "https://test.invalid").searchParams;
  assert.equal(cleared.get("tl_from"), null);
  assert.equal(cleared.get("tl_axis"), "occurred");
  assert.equal(timeline.readTimelineState(cleared).axis, "occurred");
  assert.equal(cleared.get("container"), "c-1");
});

test("malformed date, enumerated filters and axis are dropped while typed person input is preserved", () => {
  const state = timeline.readTimelineState(new URLSearchParams("tl_from=March&tl_review=kept,reviewed&tl_axis=recorded&tl_subject=Example%20Person"));
  assert.deepEqual([state.from, state.review, state.axis, state.subject], ["", ["reviewed"], "occurred", "Example Person"]);
  // TASK-316: keep typed input exactly (including a quoted UUID); /api/timeline validates the person key.
  const subject = "person:⟨12345678-1234-1234-1234-123456789abc⟩";
  const href = timeline.timelineStateHref(new URLSearchParams("container=c-1"), { subject, axis: "discovered" });
  const reopened = timeline.readTimelineState(new URL(href, "https://test.invalid").searchParams);
  assert.equal(reopened.subject, subject);
  assert.equal(reopened.axis, "discovered");
  assert.equal(timeline.timelineQuery("places", reopened).get("subject"), subject);
  assert.equal(timeline.timelineQuery("claims", reopened).get("axis"), "discovered");
});

test("the API query carries the window, axis and filters; the undated view carries no window", () => {
  const state = { ...timeline.readTimelineState(new URLSearchParams()), from: "2025-03-01", to: "2025-04-01", review: ["reviewed"], axis: "said", container: "c-1" };
  const claims = timeline.timelineQuery("claims", state);
  assert.equal(claims.get("view"), "claims");
  assert.equal(claims.get("axis"), "said");
  assert.equal(claims.get("from"), "2025-03-01");
  assert.deepEqual(claims.getAll("review"), ["reviewed"]);
  assert.equal(claims.get("container"), "c-1");
  const undated = timeline.timelineQuery("events", { ...state, undated: true });
  assert.equal(undated.get("view"), "undated");
  assert.equal(undated.get("kind"), "event");
  assert.equal(undated.get("from"), null);
  assert.equal(undated.get("axis"), null, "statement-time axis is a claims option only");
  const places = timeline.timelineQuery("places", { ...state, subject: "katrina_kinzel", lane: "believed" });
  assert.equal(places.get("subject"), "katrina_kinzel");
  assert.equal(places.get("container"), null);
});

test("time bounds keep their precision and stated words", () => {
  assert.equal(timeline.formatTimeBound({ start: "2025-03-01T05:00:00Z", precision: "month", stated_words: "in March" }), '2025-03 (month) ("in March")');
  assert.equal(timeline.formatTimeBound({ precision: "unknown", stated_words: "a while back" }), 'Unknown ("a while back")');
  assert.equal(timeline.formatTimeBound({ precision: "relative", relative_offset: "-P1D", relative_anchor: "event:01J" }), "Relative -P1D to event:01J");
  assert.equal(timeline.formatTimeBound(null), "No time recorded");
});

test("speakers keep their kind; an identifier is never shown as a person", () => {
  assert.equal(timeline.refLabel({ ref: "person:katrina_kinzel", kind: "person", name: "Katrina Kinzel" }), "Katrina Kinzel");
  assert.equal(timeline.refLabel({ ref: "person:katrina_kinzel", kind: "person" }), "person:katrina_kinzel", "no name is invented from the key");
  assert.equal(timeline.refLabel({ ref: "identifier:['phone', '+18105550123']", kind: "identifier" }), "Identifier ['phone', '+18105550123']");
});

test("card bars count dated items by month and skip undated ones", () => {
  const items = [
    { kind: "event", time: { occurred_start: "2025-01-03T00:00:00Z" } },
    { kind: "event", time: { occurred_start: "2025-03-09T00:00:00Z" } },
    { kind: "event", time: { occurred_start: "2025-03-20T00:00:00Z" } },
    { kind: "event", time: { occurred_start: null } },
  ];
  assert.deepEqual(timeline.monthBuckets(items).bars, [1, 0, 2]);
  assert.deepEqual(timeline.monthBuckets([]).bars, []);
});

test("a complete reader pin opens the exact retained source turn", () => {
  const pin = { unit_id: "unit-1", occurrence_id: "occ-1", version_id: "ver-1", generation_id: "a".repeat(64), ordinal: 12, conversation_id: "conv-1" };
  const href = retainedReaderHref(new URLSearchParams("view=timeline&tl_from=2025-03-01"), pin, pin.ordinal, pin.conversation_id);
  const next = new URL(href, "https://test.invalid").searchParams;
  assert.deepEqual([next.get("view"), next.get("context_unit"), next.get("occurrence"), next.get("version"), next.get("generation"), next.get("record"), next.get("conversation")],
    ["context", "unit-1", "occ-1", "ver-1", "a".repeat(64), "12", "conv-1"]);
  assert.equal(next.get("tl_from"), "2025-03-01", "returning keeps the timeline window");
});
