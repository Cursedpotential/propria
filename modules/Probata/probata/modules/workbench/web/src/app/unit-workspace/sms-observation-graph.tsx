import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { specialistReviewApi } from "@/lib/behavior-review";
import { chatClaimApi, chatClaimReviewHref } from "@/lib/chat-claim-review";
import { graphTime } from "@/lib/graph-time";
import { AppLink } from "@/lib/router-compat";
import { GraphModule } from "./graph-module";
import type { GraphNode } from "./relationship-graph";

export function SmsObservationGraph({ candidateId }: { candidateId: string }) {
  const [selected, setSelected] = useState("");
  const detail = useQuery({
    queryKey: ["sms-observation-graph", candidateId],
    queryFn: ({ signal }) => Promise.all([
      chatClaimApi.detail(candidateId, signal),
      specialistReviewApi.read(candidateId, signal),
    ]),
    retry: false,
  });

  if (detail.isPending) return <p role="status">Loading reviewed observation…</p>;
  if (detail.isError) return <p role="alert">{detail.error.message}</p>;
  const [observation, { receipt }] = detail.data;
  if (observation.candidate_type !== "behavior_observation" ||
      !("turns" in observation) ||
      !observation.published_target ||
      !["accepted", "edited"].includes(observation.status)) {
    return <p role="status">This SMS observation has no published review.</p>;
  }

  if (!receipt) return <p role="status">This observation has no saved specialist results.</p>;
  const observationNode: GraphNode = { id: candidateId, kind: "claim", label: "Reviewed SMS observation" };
  const originals: GraphNode[] = observation.turns.map((turn, index) => ({
    id: turn.source_id,
    kind: "source",
    label: `Original SMS ${index + 1}`,
  }));
  const links = originals.map(({ id }) => ({ source: id, target: candidateId, label: "source for" }));
  const turn = observation.turns.find((source) => source.source_id === selected);

  const stamp = graphTime(turn?.date);

  return (
    <section className="ag" aria-label="Reviewed SMS observation graph">
      <div className="ag-split">
        <GraphModule nodes={[observationNode, ...originals]} links={links}
          caption="Reviewed observation and its original SMS messages" onSelect={setSelected} />
        <aside className="ag-side space-y-3" aria-label="Selected observation or original SMS">
          <div className="flex flex-wrap gap-2" aria-label="Graph nodes">
            <button type="button" className="pw-button" aria-pressed={!turn}
              onClick={() => setSelected(candidateId)}>Observation</button>
            {originals.map(({ id, label }) => (
              <button key={id} type="button" className="pw-button" aria-pressed={id === selected}
                onClick={() => setSelected(id)}>{label}</button>
            ))}
          </div>
          {turn ? (
            <>
              <p>
                <strong>{turn.speaker || turn.direction || "Speaker unknown"}</strong>
                {" · "}{stamp.epochMs == null ? stamp.label : (
                  <time dateTime={turn.date} data-epoch-ms={stamp.epochMs}>{stamp.label}</time>
                )}
              </p>
              <blockquote className="whitespace-pre-wrap break-words">{turn.body}</blockquote>
              <details className="break-all">
                <summary>Source reference</summary>
                <p>{turn.raw_id} · {turn.source_version} · [{turn.cp_start}, {turn.cp_end})</p>
                <p>{turn.source_id} · {turn.revision}</p>
              </details>
            </>
          ) : (
            <>
              <p>Observation revision {receipt.observation_revision}</p>
              <p className="whitespace-pre-wrap break-words">{receipt.reviewed_description}</p>
            </>
          )}
          <AppLink className="pw-button" href={chatClaimReviewHref(candidateId)}>Open review and specialist results</AppLink>
        </aside>
      </div>
    </section>
  );
}
