import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { specialistReviewApi } from "@/lib/behavior-review";
import { AppLink } from "@/lib/router-compat";

const headNames: Record<string, string> = {
  multilabel: "Multilabel behavior",
  sentiment: "Sentiment",
  darvo: "DARVO regression",
  boundary: "Boundary classification",
  nli: "Natural language inference",
};

export function SmsSpecialistReview({ id }: { id: string }) {
  const client = useQueryClient();
  const key = ["sms-specialist-review", id];
  const saved = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => specialistReviewApi.read(id, signal),
    retry: false,
  });
  const run = useMutation({
    mutationFn: () => specialistReviewApi.run(id),
    onSuccess: (result) => client.setQueryData(key, result),
  });
  const receipt = saved.data?.receipt;
  return (
    <section aria-label="Specialist analysis" className="min-w-0 space-y-3 border-t border-pw-border-subtle pt-4">
      <h3 className="font-semibold">Specialist analysis</h3>
      {saved.isPending && <p role="status">Checking saved analysis…</p>}
      {saved.error && (
        <div role="alert">
          <p>{saved.error.message}</p>
          <button className="pw-button" type="button" onClick={() => void saved.refetch()}>Refresh analysis</button>
        </div>
      )}
      {saved.isSuccess && !receipt && (
        <button className="pw-button" type="button" disabled={run.isPending} onClick={() => run.mutate()}>
          {run.isPending ? "Running specialists…" : "Run specialist analysis"}
        </button>
      )}
      {run.error && <p role="alert">{run.error.message}</p>}
      {receipt && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p role="status">Saved specialist results · Observation revision {receipt.observation_revision}</p>
            <AppLink className="pw-button" href={`/workspace?${new URLSearchParams({ view: "graph", sms_review: id })}`}>
              Open observation in Graph
            </AppLink>
          </div>
          <p className="text-sm">Uncalibrated scores are shown per model and source turn. Natural language inference checks each turn against the reviewed description.</p>
          <blockquote>{receipt.reviewed_description}</blockquote>
          <ol className="space-y-2">
            {receipt.turns.map((turn, i) => (
              <li key={turn.source_id} className="space-y-1">
                <details>
                  <summary>Turn {i + 1} · {Object.keys(turn.models).length} model receipts</summary>
                  <dl className="space-y-2 py-2">
                    {Object.entries(turn.models).map(([name, model]) => (
                      <div key={name} className="space-y-1">
                        <dt className="font-medium">{headNames[name] || name}</dt>
                        <dd className="break-all text-sm">{model.model} · {model.revision}</dd>
                        {model.abstain && <dd>Abstained · {model.abstain}</dd>}
                        {model.error && <dd>{model.error}</dd>}
                        {model.scores && <dd className="text-sm">
                          {Object.entries(model.scores).map(([label, value]) => label + " " + value.toFixed(3)).join(" · ")}
                        </dd>}
                        {model.regression !== null && <dd>Raw regression score {model.regression.toFixed(3)}</dd>}
                      </div>
                    ))}
                  </dl>
                  {turn.lexical_hints.length > 0 && <p>Lexical hints · {turn.lexical_hints.join(", ")}</p>}
                  <p className="break-all text-sm">Source {turn.source_id} · Version {turn.source_version} · [{turn.cp_start}, {turn.cp_end})</p>
                </details>
              </li>
            ))}
          </ol>
          <details open>
            <summary>Source requirements</summary>
            <ul className="list-disc space-y-1 pl-5">
              {receipt.gates.map(gate => (
                <li key={gate.candidate_type}>{gate.candidate_type} · {gate.reason}</li>
              ))}
            </ul>
          </details>
        </>
      )}
    </section>
  );
}
