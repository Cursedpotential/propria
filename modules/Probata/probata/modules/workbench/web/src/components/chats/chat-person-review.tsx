import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch } from "@/lib/api-client";

type Person = { person_id: string; name: string; revision: number; basis: string; score: number; matched: string };
type Mention = { start: number; end: number; text: string; before: string; after: string; exclamation: boolean; options: Person[] };
type Choice = "link" | "separate" | "defer";
type Action = { start: number; end: number; choice: Choice; person_id?: string; expected: string; request_id: string };
type Matches = {
  editable: boolean;
  scanned: boolean;
  expected: string;
  items: Mention[];
  history: (Action & { selected?: Person; at: string })[];
};

function label(action: Matches["history"][number]) {
  if (action.choice === "link") return "Linked to " + action.selected?.name;
  return action.choice === "separate" ? "Kept separate" : "Deferred";
}

export function ChatPersonReview({ id, source }: { id: string; source: string }) {
  const [open, setOpen] = useState(() => typeof window !== "undefined" && new URLSearchParams(window.location.search).get("person_review") === "1");
  const client = useQueryClient();
  const path = "/v1/review/candidates/" + encodeURIComponent(id) + "/person-matches";
  const queryKey = ["chat-person-matches", id];
  const matches = useQuery({
    queryKey, enabled: open,
    queryFn: ({ signal }) => apiFetch<Matches>(path, { signal }),
  });
  const save = useMutation({
    mutationFn: (body: Action) => apiFetch<Matches>(path, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    }),
    onSuccess: (data) => { client.setQueryData(queryKey, data); void client.invalidateQueries({ queryKey: ["chat-person-inbox"] }); },
    onError: () => { void matches.refetch(); },
  });
  const data = matches.data;
  function decide(m: Mention, choice: Choice, person?: Person) {
    if (!data?.editable) return;
    save.mutate({ start: m.start, end: m.end, expected: data.expected, request_id: crypto.randomUUID(),
      choice, person_id: person?.person_id });
  }
  return <details open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
    <summary>Review person matches</summary>
    <p>Each choice applies to one mention in this reading. You can revise it before deciding the reading.
      The person registry and other accounts stay unchanged.</p>
    {matches.isFetching && <p role="status">Checking registered names…</p>}
    {matches.error && <p role="alert">Could not load person matches.</p>}
    {save.error && <p role="alert">Could not confirm this choice. Check the refreshed history.</p>}
    {data?.items.length === 0 && <p>No person mentions detected.</p>}
    {data?.items.map(m => {
      const history = data.history.filter(x => x.start === m.start && x.end === m.end);
      const latest = history[history.length - 1];
      const context = <div><blockquote>{m.before}<mark>{m.text}</mark>{m.after}</blockquote>
        <a className="pw-button" href={source}>Open exact source</a></div>;
      if (m.exclamation) return <div key={m.start + "-" + m.end}>
        <strong>Exclamation · excluded from person matching</strong>{context}</div>;
      return <fieldset className="my-3 space-y-2 rounded border p-3" key={m.start + "-" + m.end}
        disabled={!data.editable || save.isPending || matches.isFetching || !!matches.error}>
        <legend>{m.text} · [{m.start}, {m.end})</legend>
        {context}
        <p role="status">{latest ? label(latest) : "Unresolved"}</p>
        {m.options.length === 0 && <p>No approved name match. Keep this spelling for later review.</p>}
        {m.options.map(p => <div key={p.person_id}>
          <p>{p.name} · {p.basis} “{p.matched}” · reference revision {p.revision}</p>
          {p.basis === "similar spelling" && <p>Spelling similarity alone cannot establish identity.</p>}
          <button className="pw-button" type="button" onClick={() => decide(m, "link", p)}>Link to {p.name}</button>
        </div>)}
        <button className="pw-button" type="button" onClick={() => decide(m, "separate")}>Keep separate</button>{" "}
        <button className="pw-button" type="button" onClick={() => decide(m, "defer")}>Defer</button>
        {history.length > 0 && <details><summary>Review history</summary>
          {history.map(x => <p key={x.request_id}>{label(x)} · {new Date(x.at).toLocaleString()}</p>)}
        </details>}
      </fieldset>;
    })}
    {data?.scanned && <p>Background scan recorded. Options above use the current registry.</p>}
  </details>;
}
