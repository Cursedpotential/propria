import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api-client";
import { chatReaderHref } from "@/lib/ai-chat-reader";
import { chatClaimReviewHref, conversationExtractionApi, conversationExtractionKey } from "@/lib/chat-claim-review";
import type { components } from "@/lib/generated/platform-api";
import { typeLabel } from "@/lib/labels";
import { AppLink } from "@/lib/router-compat";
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

export function ChatExtractionGraph({ runId }: { runId: string }) {
  const [selectedId, setSelectedId] = useState("");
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

    for (const row of candidates) {
      const turn = row.citation.spans[0];
      const sourceId = "source:" + row.citation.occurrence_id + ":" + turn.turn_id;
      if (!sources.has(sourceId)) {
        sources.set(sourceId, row);
        nodes.push({ id: sourceId, label: "Original chat turn", kind: "source" });
      }

      const label = candidateLabel(row);
      nodes.push({
        id: row.id,
        label: label + " · " + row.statement.slice(0, 65),
        kind: row.candidate_type === "event_candidate" ? "event" : "claim",
      });
      links.push({ source: sourceId, target: row.id, label: "source for" });
      if (row.candidate_type === "event_candidate" && row.account_id && ids.has(row.account_id)) {
        links.push({ source: row.account_id, target: row.id, label: "describes" });
      }
    }

    return { candidates, sources, nodes, links };
  }, [aggregate, result.data, runId]);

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
        <GraphModule
          nodes={graph.nodes}
          links={graph.links}
          caption="Proposed events and accounts linked to original chat turns"
          onSelect={(id) => setSelectedId(graph.sources.get(id)?.id ?? id)}
        />
        <aside className="ag-side" aria-label="Selected draft candidate">
          <label>
            Candidate{" "}
            <select value={selected.id} onChange={(event) => setSelectedId(event.target.value)}>
              {graph.candidates.map((item) => (
                <option key={item.id} value={item.id}>{candidateLabel(item)} · {item.statement.slice(0, 64)}</option>
              ))}
            </select>
          </label>
          <p className="ag-type">{candidateLabel(selected)} · {typeLabel(selected.status)}</p>
          {selected.occurrence_year != null && (
            <p className="pw-summary-description">Occurrence · {selected.occurrence_year} · year precision</p>
          )}
          <blockquote className="whitespace-pre-wrap break-words">{selected.exact_text}</blockquote>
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
