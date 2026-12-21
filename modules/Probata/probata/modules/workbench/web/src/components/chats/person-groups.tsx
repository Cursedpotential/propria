import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch } from "@/lib/api-client";

type Member = { id: string; name: string; revision: number; sources: string[] };
type Action = "merge" | "separate" | "undo";
type Side = "a" | "b";
type Pair = {
  id: string; expected: string; members: Record<Side, Member>; rule: string; evidence?: string;
  status: string; eligible: boolean; group?: Member | null;
  history: { request_id: string; action: Action; survivor?: Side; at: string; reason: string }[];
};
const path = "/v1/review/person-groups";
const queryKey = ["review", "person-groups"];

function PairReview({ pair, editable }: { pair: Pair; editable: boolean }) {
  const [reason, setReason] = useState("");
  const [choice, setChoice] = useState<Side | "separate" | "undo" | "">("");
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: () => {
      const merge = choice === "a" || choice === "b";
      return apiFetch<Pair>(path + "/" + pair.id, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ request_id: crypto.randomUUID(), expected: pair.expected,
          action: merge ? "merge" : choice, survivor: merge ? choice : null, reason: reason.trim() }),
      });
    },
    onSettled: () => client.invalidateQueries({ queryKey }),
  });
  const pending = pair.status === "pending";
  const available = pending ? pair.eligible : pair.history.length > 0;
  return <details className="rounded border p-3">
    <summary>{pair.members.a.name} · {pair.members.b.name} · {pair.group ? "Grouped" :
      pending ? "Pending" : pair.status === "reject" ? "Separate" : "Check source revisions"}</summary>
    <p>{pair.rule.replaceAll("_", " ")} · {pair.evidence}</p>
    {(["a", "b"] as const).map(side => {
      const member = pair.members[side];
      return <div key={side} className="my-2">
        <strong>{side.toUpperCase()} · {member.name}</strong> · {member.id.slice(0, 10)} · revision {member.revision}
        <p className="break-all">{member.sources.join(" · ")}</p>
      </div>;
    })}
    {pair.group && <p>Grouped under {pair.group.name} · {pair.group.sources.length} distinct sources</p>}
    {pair.history.map(h => <p key={h.request_id}>{h.at} · {h.action} {h.survivor?.toUpperCase()} · {h.reason}</p>)}
    {editable && available && <fieldset disabled={save.isPending} className="space-y-2">
      <label>Decision
        <select className="block w-full" value={choice} onChange={e => setChoice(e.target.value as typeof choice)}>
          <option value="">Choose a decision</option>
          {pending ? <>
            <option value="a">Group under A</option><option value="b">Group under B</option>
            <option value="separate">Keep separate</option>
          </> : <option value="undo">Undo decision and reopen pair</option>}
        </select>
      </label>
      <label>Reason<textarea className="block w-full" value={reason} onChange={e => setReason(e.target.value)} /></label>
      <button className="pw-button" type="button" disabled={!choice || !reason.trim()}
        onClick={() => save.mutate()}>Save decision</button>
    </fieldset>}
    {save.error && <p role="alert">Could not confirm the decision. Check the refreshed pair and any overlapping groups.</p>}
  </details>;
}

export function PersonGroups() {
  const [open, setOpen] = useState(false);
  const query = useQuery({
    queryKey, enabled: open,
    queryFn: ({ signal }) => apiFetch<{ editable: boolean; items: Pair[] }>(path, { signal }),
  });
  return <details className="my-3 space-y-2" onToggle={e => setOpen(e.currentTarget.open)}>
    <summary>Review duplicate contacts across Analysis</summary>
    <p>These pairs come from the contact registry and may be unrelated to this passage.
      Grouping combines the source list in Analysis. Original people, mentions and approval status stay intact.</p>
    {query.isFetching && <p role="status">Checking pairs…</p>}
    {query.error && <p role="alert">Could not load contact pairs.</p>}
    {query.data?.items.length === 0 && <p>No pairs available.</p>}
    {query.data?.items.map(p => <PairReview key={p.expected} pair={p}
      editable={!!query.data?.editable && !query.isFetching && !query.error} />)}
  </details>;
}
