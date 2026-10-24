// Synthetic component harness; never mounted by the product router.
import { createRoot } from "react-dom/client";
import { useState } from "react";
import { RetainedGraphInspector, type RetainedGraphRow, type RetainedGraphSupport, type RetainedGraphSelection } from "../src/components/entities/retained-graph-inspector";
import "../src/app/globals.css";

const support: RetainedGraphSupport = {
  master_id: "synthetic-master", generation: 2, unit_id: "unit:a",
  source_refs: [{ source_id: "synthetic-version-2", locator: "/messages/1" }],
  start: 27, end: 70, span_unit: "unicode_codepoint",
};

const selection: RetainedGraphSelection = {
  scope: "synthetic", collection_id: "collection:a", collection_revision: "9007199254740993",
  result_ref: "fixture://result", result_version: "synthetic-version-1", result_sha256: "synthetic-digest",
  generation: "fixture-1", adapter: "retained-graph/v3",
  mapping: { lane: "evidence", database: "synthetic-only", extractor: "go-kimi-k3",
    extractor_version: "retained-window/v2", mapping_revision: "synthetic-v1" },
};

function Harness() {
  const [opened, setOpened] = useState<RetainedGraphSupport | null>(null);
  const [second, setSecond] = useState(false);
  const [callbackSelection, setCallbackSelection] = useState<RetainedGraphSelection | null>(null);
  const unavailable = new URLSearchParams(location.search).has("unavailable");
  const mismatch = new URLSearchParams(location.search).get("mismatch");
  const pagePin = { ...selection };
  if (mismatch === "wrong") pagePin.collection_revision = "9007199254740992";
  if (mismatch === "missing") delete (pagePin as Partial<RetainedGraphSelection>).collection_revision;
  if (mismatch === "number") (pagePin as unknown as Record<string, unknown>).collection_revision = 1;
  if (mismatch === "alias") pagePin.collection_revision = "01";
  if (mismatch === "overflow") pagePin.collection_revision = "9223372036854775808";
  if (mismatch === "legacy") pagePin.adapter = "retained-graph/v2";
  if (mismatch === "result") pagePin.result_version = "different-result";
  if (new URLSearchParams(location.search).has("unsupported")) {
    const values = [null, "unparsed account", 42, false, ["unparsed account"], { source_spans: 7 }];
    return <main className="mx-auto max-w-4xl p-4">
      <RetainedGraphInspector collectionName="Unsupported accounts" selection={selection}
        onNextPage={() => {}} page={{ pin: pagePin,
          total: values.length, loaded: values.length, remaining: 0, next: null,
          items: values.map((candidate, index) => ({ id: `unsupported-${index}`, locator: `/relationships/${index}`,
            family: "relationships", status: "unsupported", reason: "candidate is not supported",
            // Deliberately malformed object also exercises the unsupported-value path.
            candidate: candidate as unknown as RetainedGraphRow["candidate"] })),
        }} />
    </main>;
  }
  return <main className="mx-auto max-w-4xl p-4">
    <RetainedGraphInspector collectionName="Synthetic accounts" selection={selection}
      onNextPage={(_cursor, selected) => { setSecond(true); setCallbackSelection(selected); }}
      onOpenSource={unavailable ? undefined : async (_row, pin, selected) => { setOpened(pin); setCallbackSelection(selected); }}
      page={{ pin: pagePin, total: 2, loaded: 1, remaining: second ? 0 : 1, next: second ? null : "/relationships/0", items: [{
        id: second ? "separate-account-b" : "separate-account-a", locator: second ? "/relationships/1" : "/relationships/0",
        family: "relationships", status: "ready", reason: "", candidate: {
          support_quote: second ? "Alex says he will visit tomorrow." : "Zoë says Alex might not visit next Tuesday.",
          predicate: "reports", subject: { text: second ? "Alex" : "Zoë" }, object: { text: "visit" },
          qualifiers: { attribution: second ? "Alex says" : "Zoë says", modality: second ? "will" : "might",
            negation: second ? null : "not", time: second ? "tomorrow" : "next Tuesday" }, source_spans: [support],
        },
      }] }} />
    {opened && <output className="block break-all" aria-label="Exact callback support">{JSON.stringify(opened)}</output>}
    {callbackSelection && <pre className="whitespace-pre-wrap break-all" aria-label="Exact callback selection">{JSON.stringify(callbackSelection)}</pre>}
  </main>;
}
createRoot(document.getElementById("root")!).render(<Harness />);
