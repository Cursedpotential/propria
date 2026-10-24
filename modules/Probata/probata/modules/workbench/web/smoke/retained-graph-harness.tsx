// Synthetic component harness; never mounted by the product router.
import { createRoot } from "react-dom/client";
import { useState } from "react";
import { RetainedGraphInspector, type RetainedGraphSupport } from "../src/components/entities/retained-graph-inspector";
import "../src/app/globals.css";

const support: RetainedGraphSupport = {
  master_id: "synthetic-master", generation: 2, unit_id: "unit:a",
  source_refs: [{ source_id: "synthetic-version-2", locator: "/messages/1" }],
  start: 27, end: 70, span_unit: "unicode_codepoint",
};

function Harness() {
  const [opened, setOpened] = useState<RetainedGraphSupport | null>(null);
  const [second, setSecond] = useState(false);
  const unavailable = new URLSearchParams(location.search).has("unavailable");
  return <main className="mx-auto max-w-4xl p-4">
    <RetainedGraphInspector collectionName="Synthetic accounts" lane="evidence" extractor="go-kimi-k3"
      resultVersion="synthetic-version-1" onNextPage={() => setSecond(true)}
      onOpenSource={unavailable ? undefined : async (_row, pin) => { setOpened(pin); }}
      page={{ total: 2, loaded: 1, remaining: second ? 0 : 1, next: second ? null : "/relationships/0", items: [{
        id: second ? "separate-account-b" : "separate-account-a", locator: second ? "/relationships/1" : "/relationships/0",
        family: "relationships", status: "ready", reason: "", candidate: {
          support_quote: second ? "Alex says he will visit tomorrow." : "Zoë says Alex might not visit next Tuesday.",
          predicate: "reports", subject: { text: second ? "Alex" : "Zoë" }, object: { text: "visit" },
          qualifiers: { attribution: second ? "Alex says" : "Zoë says", modality: second ? "will" : "might",
            negation: second ? null : "not", time: second ? "tomorrow" : "next Tuesday" }, source_spans: [support],
        },
      }] }} />
    {opened && <output className="block break-all" aria-label="Exact callback support">{JSON.stringify(opened)}</output>}
  </main>;
}
createRoot(document.getElementById("root")!).render(<Harness />);
