import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { chatReaderHref } from "@/lib/ai-chat-reader";
import { chatClaimReviewHref, conversationExtractionApi, conversationExtractionKey } from "@/lib/chat-claim-review";
import type { components } from "@/lib/generated/platform-api";
import { typeLabel } from "@/lib/labels";
import { AppLink } from "@/lib/router-compat";
import { ChatCandidateTime } from "./chat-candidate-time";
import { GraphModule } from "./graph-module";
import type { GraphLink, GraphNode } from "./relationship-graph";

type Candidate = components["schemas"]["ChatCandidate"] & {
  form?: string | null;
  occurrence_year?: number | null;
};

const pageSize = 100;
const conversationPageSize = 50;

function candidateLabel(candidate: Candidate) {
  return typeLabel(candidate.form || candidate.reading || candidate.candidate_type);
}

// Wording cues help a reviewer spot possible misclassifications. Keep the saved
// extraction, review decision and source unchanged, including on accepted rows.
function displayLabel(row: Candidate) {
  const original = candidateLabel(row);
  if (row.candidate_type !== "event_candidate" || !["pending", "deferred"].includes(row.status)) {
    return original;
  }
  const text = row.statement.trim().replace(/^["“‘']+\s*/, "");
  if (/^(?:because|cuz)\s/i.test(text)) return "Reason given";
  if (/^(?:i(?:['’]m| am)|we(?:['’]re| are))\s+(?:going to|gonna|planning to)\s+\w|^(?:i|we)\s+(?:plan|intend|hope)\s+to\s+\w/i.test(text)) {
    return "Possible plan";
  }
  return "Possible event";
}

// Leave the full wording in the details pane. Never split a word or a glyph.
function excerpt(statement: string) {
  const text = statement.trim().replace(/\s+/g, " ");
  if (text.length <= 36) return text;
  const boundary = text.lastIndexOf(" ", 35);
  return boundary > 0 ? text.slice(0, boundary) + "…" : "See full wording";
}

export function ChatExtractionGraph({ runId }: { runId: string }) {
  const [selectedId, setSelectedId] = useState("");
  const [focused, setFocused] = useState(true);
  const [offset, setOffset] = useState(0);
  const aggregate = runId.startsWith("chat-conversation-");
  const run = useQuery({
    queryKey: conversationExtractionKey(runId),
    queryFn: ({ signal }) => conversationExtractionApi.run(runId, signal),
    enabled: aggregate,
    refetchInterval: ({ state }) => state.data?.state === "running" ? 3000 : false,
  });
  const receipt = run.data;
  const result = useQuery({
    queryKey: ["chat-extraction-graph", runId, offset],
    enabled: !aggregate || !!receipt?.candidates,
    refetchInterval: receipt?.state === "running" ? 10000 : false,
    queryFn: ({ signal }) => {
      if (aggregate) return conversationExtractionApi.candidates<Candidate>(runId, offset, conversationPageSize, signal);
      const query = new URLSearchParams({ extraction_run_id: runId, limit: String(pageSize) });
      return apiFetch<{ items: Candidate[]; next_offset?: number | null }>("/v1/review/candidates?" + query, { signal });
    },
  });

  const graph = useMemo(() => {
    const candidates = (result.data?.items ?? []).filter(
      (row) => (aggregate || row.extraction_run_id === runId) && row.citation?.spans?.length,
    );
    const ids = new Set(candidates.map((row) => row.id));
    const sources = new Map<string, Candidate>();
    const nodes: GraphNode[] = [];
    const links: GraphLink[] = [];

    const captions = new Map<string, string>();
    for (const [index, row] of candidates.entries()) {
      const turn = row.citation.spans[0];
      const sourceId = "source:" + row.citation.occurrence_id + ":" + turn.turn_id;
      if (!sources.has(sourceId)) {
        sources.set(sourceId, row);
        nodes.push({ id: sourceId, label: "Chat source " + sources.size, kind: "source" });
      }

      const label = displayLabel(row);
      const heading = "#" + (offset + index + 1) + " · " + label;
      const summary = excerpt(row.statement);
      captions.set(row.id, heading + " · " + summary);
      nodes.push({
        id: row.id,
        label: heading + "\n" + summary,
        kind: row.candidate_type === "event_candidate" && (row.status === "accepted" || row.status === "edited") ? "event" : "claim",
      });
      links.push({ source: sourceId, target: row.id, label: "source for" });
      if (row.candidate_type === "event_candidate" && row.account_id && ids.has(row.account_id)) {
        links.push({ source: row.account_id, target: row.id, label: label === "Reason given" || label === "Possible plan" ? "linked to" : "describes" });
      }
    }

    return { candidates, sources, nodes, links, captions };
  }, [aggregate, result.data, runId, offset]);

  const progress = receipt && (
    <p className="pw-summary-description" role="status">
      {receipt.completed} of {receipt.windows} windows complete · {receipt.failed} failed ·{" "}
      {receipt.candidates} candidates · {receipt.model_calls} model calls
    </p>
  );
  const failure = receipt?.state === "failed" && (
    <p className="pw-waiting-note" role="alert">{receipt.error || "Conversation extraction failed."}</p>
  );
  if (aggregate && run.isError) {
    return (
      <div className="pw-waiting-note" role="alert">
        <p>{run.error.message}</p>
        <button className="pw-button" type="button" onClick={() => void run.refetch()}>Retry</button>
      </div>
    );
  }
  if (aggregate && !receipt) return <p role="status">Loading conversation extraction…</p>;
  if (receipt?.state === "running" && !receipt.candidates) return <div>{progress}</div>;
  if (receipt && receipt.candidates === 0) {
    return (
      <div>
        {progress}
        {failure}
        <p className="pw-summary-description">This run produced no draft candidates.</p>
      </div>
    );
  }

  if (result.isPending) return <p role="status">Loading draft extraction…</p>;
  if (result.isError)
    return (
      <div className="pw-waiting-note" role="alert">
        <p>{result.error.message}</p>
        <button className="pw-button" type="button" onClick={() => void result.refetch()}>Retry</button>
      </div>
    );
  const selected = graph.candidates.find((row) => row.id === selectedId) ?? graph.candidates[0];
  const visible = new Set<string>(selected ? [selected.id] : []);
  // Include directly paired accounts/events and the source of each. Sharing a
  // source alone does not make two statements evidence for one another.
  for (const link of graph.links) {
    if (link.source === selected?.id) visible.add(link.target);
    if (link.target === selected?.id) visible.add(link.source);
  }
  for (const link of graph.links) {
    if (visible.has(link.target) && graph.sources.has(link.source)) visible.add(link.source);
  }
  const next = result.data.next_offset;
  const goTo = (pageOffset: number) => {
    setSelectedId("");
    setOffset(pageOffset);
  };

  return (
    <div className="ag">
      {progress}
      {failure}
      {aggregate && (
        <nav className="flex flex-wrap items-center gap-3" aria-label="Conversation candidates">
          <button className="pw-button" type="button" disabled={offset === 0}
            onClick={() => goTo(Math.max(0, offset - conversationPageSize))}>Previous</button>
          <p role="status">
            {result.data.items.length > 0
              ? `Candidates ${offset + 1}–${offset + result.data.items.length} of ${receipt?.candidates}`
              : "No candidates on this page"}
          </p>
          <button className="pw-button" type="button" disabled={next == null}
            onClick={() => { if (next != null) goTo(next); }}>Next</button>
        </nav>
      )}
      {!aggregate && (
        <p className="pw-summary-description">
          Draft extraction · {graph.candidates.length} {graph.candidates.length === 1 ? "candidate" : "candidates"}
          {result.data.items.length === pageSize ? " shown, up to the first 100" : ""}
        </p>
      )}
      {!selected ? (
        <p className="pw-summary-description">No source-linked draft candidates on this page.</p>
      ) : (
      <div className="ag-split">
        <div className="min-w-0">
          <button className="pw-button" type="button" onClick={() => setFocused(!focused)}>
            {focused ? "Show all on this page" : "Focus on selected candidate"}
          </button>
          <GraphModule
            nodes={focused ? graph.nodes.filter((node) => visible.has(node.id)) : graph.nodes}
            links={focused ? graph.links.filter((link) => visible.has(link.source) && visible.has(link.target)) : graph.links}
            caption={focused ? "Selected candidate, linked accounts or events and their sources on this page" : "Candidates and chat sources on this page"}
            onSelect={(id) => {
              const source = graph.sources.get(id);
              if (!source) return setSelectedId(id);
              const target = graph.links.find((link) => link.source === id && link.target === selected.id)
                ?? graph.links.find((link) => link.source === id && (!focused || visible.has(link.target)));
              setSelectedId(target?.target ?? source.id);
            }}
          />
        </div>
        <aside className="ag-side min-w-0 grid-cols-1" aria-label="Selected draft candidate">
          <label className="min-w-0">
            Candidate{" "}
            <select className="w-full min-w-0" value={selected.id} onChange={(event) => setSelectedId(event.target.value)}>
              {graph.candidates.map((item) => (
                <option key={item.id} value={item.id}>{graph.captions.get(item.id)}</option>
              ))}
            </select>
          </label>
          <div aria-live="polite" aria-atomic="true" className="min-w-0">
            <p className="ag-type">{displayLabel(selected)} · {typeLabel(selected.status)}</p>
            {displayLabel(selected) !== candidateLabel(selected) && (
              <p>Extractor label · {candidateLabel(selected)}</p>
            )}
            {selected.statement !== selected.exact_text && (
              <p className="whitespace-pre-wrap">{selected.statement}</p>
            )}
          </div>
          {selected.occurrence_year != null && (
            <p className="pw-summary-description">Occurrence · {selected.occurrence_year} · year precision</p>
          )}
          <ChatCandidateTime candidate={selected} />
          <p className="ag-type">Exact passage</p>
          <blockquote className="min-w-0 whitespace-pre-wrap break-words">{selected.exact_text}</blockquote>
          <AppLink
            className="pw-button"
            href={chatReaderHref(selected.package_id, new URLSearchParams({ citation: JSON.stringify(selected.citation) }))}
          >
            Open exact chat passage
          </AppLink>
          <AppLink className="pw-button" href={chatClaimReviewHref(selected.id)}>Review candidate</AppLink>
        </aside>
      </div>
      )}
    </div>
  );
}
