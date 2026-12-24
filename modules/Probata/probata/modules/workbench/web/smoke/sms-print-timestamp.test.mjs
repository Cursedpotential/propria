import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import ts from "typescript";

const source = await readFile(new URL("../src/app/sms/print-presentation.ts", import.meta.url), "utf8");
const phone = ts.transpileModule(
  await readFile(new URL("../src/lib/message-phone-display.ts", import.meta.url), "utf8"),
  {
    compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 },
  }
).outputText;
const js = ts.transpileModule(
  source.replace(
    '"@/lib/message-phone-display"',
    JSON.stringify("data:text/javascript;base64," + Buffer.from(phone).toString("base64"))
  ),
  {
    compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 },
  }
).outputText;
const {
  printTimestamp,
  evidencePrint,
  printContactName,
  printPhoneNumbers,
  printAttachmentLabel,
  printParticipants,
  printDateSpan,
  printImageReadiness,
  isPrintableImage,
} = await import("data:text/javascript;base64," + Buffer.from(js).toString("base64"));

test("prints the three-character Eastern weekday, date, and time", () => {
  assert.equal(printTimestamp("2025-08-26T13:27:00Z"), "Tue 8/26/2025 9:27 AM");
  assert.equal(printTimestamp("2026-01-01T04:30:07Z"), "Wed 12/31/2025 11:30 PM");
  assert.equal(printTimestamp("2026-01-15T14:00:00Z"), "Thu 1/15/2026 9:00 AM");
});
test("missing and unparseable timestamps are not fabricated", () => {
  assert.equal(printTimestamp(undefined), "Unknown date");
  assert.equal(printTimestamp("unavailable"), "unavailable");
});
test("print keeps snapshot order and exact datetime value", async () => {
  const page = await readFile(new URL("../src/app/sms/print-page.tsx", import.meta.url), "utf8");
  assert.match(page, /data\.items\.map/);
  assert.match(page, /<time dateTime=\{message\.date\}>\s*\{printTimestamp\(message\.date\)\}\s*<\/time>/);
});

test("standard print retains human contact and real phone without internal record IDs", () => {
  const uuid = "116b3dc1-eda3-4d0d-a8ab-f361845df8c1";
  const message = {
    contact_name: "person:" + uuid,
    sender: "A Real Person",
    sender_number: "+1 555 010 1234",
    counterpart: uuid,
    addresses: [
      { name: "person:" + uuid, normalized_value: "+1 555 010 1234" },
      "message:abc",
      "0123456789abcdef0123456789abcdef",
    ],
  };
  assert.equal(printContactName(message), "A Real Person");
  assert.equal(printPhoneNumbers(message), "5550101234");
  assert.equal(printContactName({ sender: uuid }), "Unknown contact");
  assert.equal(printAttachmentLabel("image/jpeg", "0123456789abcdef0123456789abcdef.jpg"), "Image attachment");
  assert.equal(printAttachmentLabel("audio/mpeg", "voice memo.mp3"), "Audio attachment: voice memo.mp3");
});
test("only explicitly flagged evidence preview renders source lineage", async () => {
  assert.equal(evidencePrint(undefined), false);
  assert.equal(evidencePrint("false"), false);
  assert.equal(evidencePrint("true"), true);
  assert.equal(evidencePrint(true), true);
  const page = await readFile(new URL("../src/app/sms/print-page.tsx", import.meta.url), "utf8");
  assert.match(page, /\{evidence\s*&&\s*\(?\s*<div className="text-xs break-all">\s*\{message\.id\}/);
  assert.match(page, /isPrintableImage\(part\)/);
});

test("From/To use actual participants and device line only in the correct direction", () => {
  const out = printParticipants({
    direction: "sent",
    sender: "Matt",
    device_line: "+1 555 010 1234",
    counterpart: "+1 555 010 2222",
    addresses: [{ name: "Katrina", normalized_value: "+1 555 010 2222" }],
  });
  assert.deepEqual(out, { direction: "sent", from: "Matt, 5550101234", to: "Katrina, 5550102222" });
  const incoming = printParticipants({
    direction: "received",
    sender_name: "Katrina",
    sender_number: "+1 555 010 2222",
    device_line: "+1 555 010 1234",
  });
  assert.deepEqual(incoming, { direction: "received", from: "Katrina, 5550102222", to: "5550101234" });
  assert.deepEqual(printParticipants({ sender: "person:gone" }), {
    direction: "unknown",
    from: "Unknown sender",
    to: "Unknown recipient",
  });
});
test("print header uses actual min/max Eastern day, not creation timestamp", () => {
  assert.equal(
    printDateSpan([{ date: "2025-08-27T14:00:00Z" }, { date: "2025-08-26T13:27:00Z" }]),
    "Tue 8/26/2025 - Wed 8/27/2025"
  );
  assert.equal(printDateSpan([]), "Dates unavailable");
});

test("only streamable image previews gate normal print; each actual load or error settles readiness", () => {
  const image = { mime: "image/png", href: "/media/fixture", streamable: true };
  assert.equal(isPrintableImage(image), true);
  assert.equal(isPrintableImage({ ...image, mime: "audio/mpeg" }), false);
  assert.equal(isPrintableImage({ ...image, streamable: false }), false);
  assert.deepEqual(printImageReadiness(["a", "b"], {}), { pending: ["a", "b"], failed: [], ready: false });
  assert.deepEqual(printImageReadiness(["a", "b"], { a: "loaded" }), { pending: ["b"], failed: [], ready: false });
  assert.deepEqual(printImageReadiness(["a", "b"], { a: "loaded", b: "failed" }), {
    pending: [],
    failed: ["b"],
    ready: true,
  });
});
test("print readiness requires actual loaded pixels and explicit omission before native print", async () => {
  const page = await readFile(new URL("../src/app/sms/print-page.tsx", import.meta.url), "utf8");
  assert.match(page, /disabled=\{!readiness\.ready\}/);
  assert.match(page, /naturalWidth\s*>\s*0/);
  assert.match(page, /Print without pending images/);
  assert.match(page, /flushSync\(\(\)\s*=>\s*setOmittedImages/);
  assert.match(page, /Retry failed images/);
  assert.match(page, /not included: preview still loading/);
});

test("standard print keeps social account identifiers out of phone display and formats verified phone labels", () => {
  assert.equal(printPhoneNumbers({ platform: "facebook", sender_number: "18105550123" }), "");
  assert.equal(printPhoneNumbers({ platform: "sms", sender_number: "18105550123" }), "8105550123");
  assert.equal(printPhoneNumbers({ platform: "sms", sender_number: "+442071234567" }), "+442071234567");
});

test("verified dial alias prints only the canonical peer, original stays evidence-only", () => {
  const raw = {
    platform: "sms",
    direction: "received",
    sender: "*67+18105550123",
    sender_number: "*67+18105550123",
    original_address: "*67+18105550123",
    addresses: ["+18105550123"],
  };
  assert.equal(printParticipants(raw).from, "8105550123");
  assert.equal(printPhoneNumbers(raw), "8105550123");
});
