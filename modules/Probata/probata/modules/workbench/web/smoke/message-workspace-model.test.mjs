import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const toModule = (source) =>
  "data:text/javascript;base64," +
  Buffer.from(
    ts.transpileModule(source, {
      compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 },
    }).outputText
  ).toString("base64");
const base = new URL("../src/app/unit-workspace/", import.meta.url);
const geo = toModule(await readFile(new URL("geo/geo-scope.ts", base), "utf8"));
const phone = toModule(await readFile(new URL("../src/lib/message-phone-display.ts", import.meta.url), "utf8"));
const model = await readFile(new URL("message-workspace-model.ts", base), "utf8");
const {
  rowKey,
  selectRows,
  selectedGroups,
  pageOffset,
  easternDateBoundary,
  contactNumbers,
  contactLabel,
  messageContactLabel,
  messageActorLabel,
  parseMessageJump,
  peerNumber,
  messageChronologicalSort,
  messagePageDelta,
  messageDirection,
  windowOffsets,
  easternDateTime,
  indexMessageWindows,
  reindexRows,
  loadedSelectionState,
  parseSearchMode,
  wantsRelevance,
  messageSearchSort,
  messageSearchLabel,
  usPhoneDisplay,
  displayContactNumbers,
} = await import(
  toModule(
    model
      .replace('"./geo/geo-scope"', JSON.stringify(geo))
      .replaceAll('"@/lib/message-phone-display"', JSON.stringify(phone))
  )
);

test("source-qualified selections survive pagination, duplicate ids and unrelated deselection", () => {
  const a = selectRows(new Map(), "message", ["message:same", "message:page1"], true);
  const b = selectRows(a, "raw_sms", ["message:same"], true);
  const c = selectRows(b, "message", ["message:page2", "message:page1"], true);
  const d = selectRows(c, "raw_sms", ["message:same"], false);
  assert.equal(b.size, 3);
  assert.equal(c.size, 4);
  assert.notEqual(rowKey("raw_sms", "message:same"), rowKey("message", "message:same"));
  assert.deepEqual(selectedGroups(d), [{ table: "message", ids: ["message:same", "message:page1", "message:page2"] }]);
  assert.equal(c.size, 4);
  assert.deepEqual(selectedGroups(b), [
    { table: "message", ids: ["message:same", "message:page1"] },
    { table: "raw_sms", ids: ["message:same"] },
  ]);
});
test("bounded pages address 168,001 records without allocating the corpus", () => {
  assert.equal(pageOffset(99999, 168001, 250), 168000);
  assert.equal(pageOffset(888, 168001, 200), 168000);
  assert.equal(pageOffset(-1, 168001, 200), 0);
  assert.equal(pageOffset(1, 0, 200), 0);
});
test("calendar date filters use Eastern start and exclusive next day, preserving DST", () => {
  assert.equal(easternDateBoundary("2026-01-15"), "2026-01-15T05:00:00.000Z");
  assert.equal(easternDateBoundary("2026-07-15", true), "2026-07-16T04:00:00.000Z");
  assert.equal(easternDateBoundary("invalid"), undefined);
});
test("contact display preserves exact stored addresses alongside phone numbers", () => {
  assert.equal(
    contactNumbers({
      id: "m:1",
      sender_number: "+1 555 0100",
      counterpart: "+1 555 0100",
      addresses: [{ normalized_value: "+1 555 0101" }, "legacy"],
    }),
    "+1 555 0100, +1 555 0101, legacy"
  );
});

test("simplified contact labels suppress internal UUID references and keep human values", () => {
  const uuid = "116b3dc1-eda3-4d0d-a8ab-f361845df8c1";
  assert.equal(contactLabel("person:" + uuid, uuid, "Contact Name"), "Contact Name");
  assert.equal(contactLabel(uuid, "thread:record"), "");
  assert.equal(
    messageContactLabel({ id: "m:1", sender: "person:" + uuid, sender_number: "+1 555 0100" }),
    "+1 555 0100"
  );
  assert.equal(contactNumbers({ id: "m:2", counterpart: uuid, sender_number: "+1 555 0100" }), "+1 555 0100");
  assert.equal(messageContactLabel({ id: "m:3", sender: uuid }), "Unknown contact");
});
test("bubble labels actual actor and recipients rather than peer annotation", () => {
  const outgoing = {id:"m:1", sender:"Owner", recipient_names:["Peer"], contact_name:"Peer", direction:"sent", annotation:{display_name:"Alias"}};
  assert.equal(messageActorLabel(outgoing), "Owner → Peer");
  assert.equal(messageContactLabel(outgoing), "Alias");
  assert.equal(messageActorLabel({id:"m:2",sender:"Peer",recipient_names:["Owner","Third"],direction:"received"}), "Peer → Owner, Third");
  assert.equal(messageActorLabel({id:"m:3", sender:"person:abc", direction:"unknown", counterpart:"Peer"}), "Unknown sender → Unknown recipient");
  assert.equal(messageActorLabel({id:"raw:1", platform:"sms",direction:"sent", original_address:"+18105550123", sender:"Peer", device_line:"+18105550111", addresses:["+18105550123"]}), "8105550111 → 8105550123");
});
test("conversation sorts server pages ascending; detailed grid keeps explicit and default sort", () => {
  assert.equal(messageChronologicalSort("simplified"), "asc");
  assert.equal(messageChronologicalSort("simplified", true), "asc");
  assert.equal(messageChronologicalSort("detailed"), "desc");
  assert.equal(messageChronologicalSort("detailed", false), "asc");
  assert.equal(messageChronologicalSort("detailed", true), "desc");
  const fixture = Array.from({length: 401}, (_, i) => ({id: "m:" + i, date: i}));
  const ordered = fixture.sort((a,b) => messageChronologicalSort("simplified") === "asc" ? a.date-b.date : b.date-a.date);
  const {positions} = indexMessageWindows([{offset:0,items:ordered.slice(0,200)},{offset:200,items:ordered.slice(200,400)}]);
  assert.equal(positions.get("m:0"),0);
  assert.equal(positions.get("m:200"),200);
  assert.equal(messagePageDelta("PageDown", 600),600);
  assert.equal(messagePageDelta("PageUp", 600),-600);
  assert.equal(messagePageDelta("ArrowDown", 600),0);
});
test("both directions and unknown can use established bubble and stripes independently", () => {
  assert.equal(messageDirection("received"), "incoming");
  assert.equal(messageDirection("sent"), "outgoing");
  assert.equal(messageDirection("other"), "unknown");
});

test("continuous virtual windows cross the first 200 and return without loading the corpus", () => {
  assert.deepEqual(windowOffsets(0, 15, 163001), [0, 200]);
  assert.deepEqual(windowOffsets(195, 212, 163001), [0, 200, 400]);
  assert.deepEqual(windowOffsets(405, 430, 163001), [200, 400, 600]);
  assert.deepEqual(windowOffsets(0, 15, 163001), [0, 200]);
  assert.deepEqual(windowOffsets(162995, 163000, 163001), [162600, 162800, 163000]);
  assert.deepEqual(windowOffsets(0, 15, 0), []);
  const first = selectRows(new Map(), "message", ["message:one"], true);
  const beyond = selectRows(first, "message", ["message:201"], true);
  assert.deepEqual(selectedGroups(beyond), [{ table: "message", ids: ["message:one", "message:201"] }]);
});
test("date and time jump uses Eastern UTC conversion in winter and summer", () => {
  assert.equal(easternDateTime("2026-01-15", "14:45"), "2026-01-15T19:45:00.000Z");
  assert.equal(easternDateTime("2026-07-15", "14:45"), "2026-07-15T18:45:00.000Z");
  assert.equal(easternDateTime("2026-03-08", "02:30"), undefined);
  assert.equal(easternDateTime("2026-11-01", "01:30"), "2026-11-01T05:30:00.000Z");
  assert.equal(easternDateTime("2026-02-30", "14:45"), undefined);
});

test("virtual ordinal follows exact server date order even after reactive collection sorts IDs", () => {
  const fetched = [
    { id: "message:z", date: "2025-08-23T00:00:00Z" },
    { id: "message:a", date: "2025-08-24T00:00:00Z" },
    { id: "message:m", date: "2025-08-26T00:00:00Z" },
  ];
  const { positions, rows } = indexMessageWindows([{ offset: 200, items: fetched }]);
  const reactive = [...rows].sort((a, b) => a.id.localeCompare(b.id));
  const byOrdinal = reindexRows(reactive, positions, (row) => row.id);
  assert.deepEqual(
    [200, 201, 202].map((index) => byOrdinal.get(index)?.id),
    fetched.map((row) => row.id)
  );
});

test("US phone display strips country code only from verified phone contexts without changing raw identifiers", () => {
  assert.equal(usPhoneDisplay("+18105550123"), "8105550123");
  assert.equal(usPhoneDisplay("18105550123", true), "8105550123");
  assert.equal(usPhoneDisplay("18105550123"), "18105550123");
  assert.equal(usPhoneDisplay("+442071234567", true), "+442071234567");
  assert.equal(usPhoneDisplay("*67+18105550123", true), "*67+18105550123");
  const raw = { id: "raw:1", platform: "sms", sender_number: "+18105550123", counterpart: "18105550123" };
  assert.equal(displayContactNumbers(raw), "8105550123");
  assert.equal(contactNumbers(raw), "+18105550123, 18105550123");
  assert.equal(displayContactNumbers({ id: "raw:2", platform: "facebook", counterpart: "18105550123" }), "18105550123");
});
test("All checkbox is tri-state for loaded matching rows and deselecting leaves unrelated rows selected", () => {
  const unrelated = selectRows(new Map(), "other", ["raw:outside"], true);
  const partial = selectRows(unrelated, "current", ["raw:a"], true);
  assert.equal(loadedSelectionState(partial, "current", ["raw:a", "raw:b"]), "indeterminate");
  const full = selectRows(partial, "current", ["raw:a", "raw:b"], true);
  assert.equal(loadedSelectionState(full, "current", ["raw:a", "raw:b"]), true);
  assert.equal(
    loadedSelectionState(selectRows(full, "current", ["raw:a", "raw:b"], false), "current", ["raw:a", "raw:b"]),
    false
  );
  assert.equal(selectRows(full, "current", ["raw:a", "raw:b"], false).has(rowKey("other", "raw:outside")), true);
});
test("source table and conversation panels are distinct, All appears instead of Select loaded", async () => {
  const page = await readFile(new URL("message-workspace.tsx", base), "utf8");
  assert.match(page, /className="mw-panel mw-source-box"/);
  assert.match(page, /className="mw-panel mw-conversation-box"/);
  assert.match(page, /className="mw-select-all"/);
  assert.doesNotMatch(page, />Select loaded</);
});

test("source-proven private-dial alias displays canonical peer while retaining exact original", () => {
  const raw = {
    id: "raw:alias",
    platform: "sms",
    sender: "*67+18105550123",
    original_address: "*67+18105550123",
    sender_number: "*67+18105550123",
    addresses: ["+18105550123"],
  };
  assert.equal(displayContactNumbers(raw), "8105550123");
  assert.equal(messageContactLabel(raw), "8105550123");
  assert.equal(raw.original_address, "*67+18105550123");
});

test("native full-text remains chronological by default; relevance requires explicit query, standard mode and BM25", () => {
  const standard = { q: "court order", mode: "standard", order: "chronological" };
  const requested = { ...standard, order: "relevance" };
  assert.equal(parseSearchMode("literal"), "literal");
  assert.equal(parseSearchMode("fuzzy"), "fuzzy");
  assert.equal(parseSearchMode("unknown"), "standard");
  assert.equal(messageSearchSort(standard, "bm25", "desc"), "desc");
  assert.equal(wantsRelevance(requested), true);
  assert.equal(messageSearchSort(requested, "bm25", "asc"), "relevance");
  assert.equal(messageSearchSort(requested, "literal_fallback", "asc"), "asc");
  assert.equal(messageSearchSort({ ...requested, mode: "literal" }, "bm25", "desc"), "desc");
  assert.equal(messageSearchSort({ ...requested, mode: "fuzzy" }, "bm25", "desc"), "desc");
  assert.equal(messageSearchSort({ ...requested, q: "" }, "bm25", "desc"), "desc");
  assert.equal(messageSearchLabel("literal_fallback", false), "Literal fallback (full-text index not ready)");
  assert.equal(messageSearchLabel("bm25", true), "BM25 relevance");
  assert.equal(messageSearchLabel("fuzzy", false), "Typo-tolerant text (native scan)");
  assert.equal(messageSearchLabel("fuzzy_indexed", false), "Typo-tolerant text (indexed match)");
});

test("Enter jump resolves clocks against the visible Eastern day and rejects invalid wall time", () => {
  assert.deepEqual(parseMessageJump("8:05 PM", "2026-05-13T01:00:00Z"), {day:"2026-05-12", time:"20:05"});
  assert.deepEqual(parseMessageJump("12/26/26 0912"), {day:"2026-12-26", time:"09:12"});
  assert.deepEqual(parseMessageJump("2026-11-03"), {day:"2026-11-03", time:"00:00"});
  assert.equal(parseMessageJump("2026-03-08 02:30"), undefined);
  assert.equal(parseMessageJump("27:10"), undefined);
});
test("compact peer label preserves direction and excludes account ids", () => {
  const out = {platform:"sms", direction:"sent", sender_number:"+13135550100", counterpart:"+13135550101"};
  assert.equal(peerNumber(out), "(313) 555-0101");
  assert.equal(peerNumber({...out, counterpart:null}), "");
  assert.equal(peerNumber({platform:"facebook", counterpart:"123456789012345"}), "");
});

test("raw source link verifies identity and remains in the existing TanStack route", async () => {
  const page = await readFile(new URL("message-workspace.tsx", base), "utf8");
  assert.match(page, /<RawMessageLink row=\{row\} label=\{platform\}/);
  assert.match(page, /raw\.id !== expected/);
  assert.match(page, /enabled: open && !!href/);
  assert.match(page, /singleRaw=\{!!activeThread\}/);
  assert.match(page, /visibleDate=\{visibleRow\?\.date\}/);
});
