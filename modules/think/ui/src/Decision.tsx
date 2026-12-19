import { useState } from "react";
import type { Entry, Method, Relationship, RunProcess } from "./model";
import { label } from "./model";

const display = (id: string) => label(id.replace(/^thinking-/, ""));

export function MethodList({ methods, choose, close }: {
  methods: Method[]; choose: (id: string) => void; close: () => void;
}) {
  const [search, setSearch] = useState("");
  const [group, setGroup] = useState("Core");
  const term = search.toLowerCase().trim();
  const found = methods.filter(m => term ? [display(m.id), m.id, m.description, m.family]
    .some(value => value.toLowerCase().includes(term)) :
    group === "All" || (group === "Workflows" ? m.family === "workflows" : m.group === "core"));
  return <section className="methods" aria-label="Method library">
    <header><h2>Thinking methods</h2><button onClick={close}>Close</button></header>
    <input autoFocus type="search" placeholder="Search every method and workflow" aria-label="Search methods"
      value={search} onChange={e => setSearch(e.target.value)} />
    <div className="mode-tabs">{["Core", "Workflows", "All"].map(name =>
      <button key={name} aria-pressed={group === name && !term} onClick={() => {setGroup(name); setSearch("");}}>{name}</button>)}</div>
    <span className="muted"> {found.length} {found.length === 1 ? "result" : "results"}</span>
    <div className="method-list">{found.map(item =>
      <button key={item.id} onClick={() => choose(item.id)}>
        <small>{item.family}</small><strong>{display(item.id)}</strong><span>{item.description}</span>
      </button>)}</div>
  </section>;
}

export function Comparison({ steps, edges, decision, inspect }: {
  steps: Entry[]; edges: Relationship[]; decision?: RunProcess["decision"]; inspect: (id: string) => void;
}) {
  const byId = new Map(steps.map(step => [step.id, step]));
  const summary = steps.find(step => step.kind === "conclusion");
  // A legacy graph can contain topics and hypotheses at different levels.
  // Never label a topic a tested option just because it has a branch edge.
  const options = decision?.options ?? steps.filter(s => s.kind === "branch")
    .map(s => ({branch: s.id, tip: s.id, title: s.title}));
  return <section className="comparison" aria-label="Compare options">
    {!decision && <p className="muted">Recorded branches · This run has no structured option reviews.</p>}
    {!options.length && <p>Options will appear here as the run progresses.</p>}
    <div className="alternatives">{options.map((option, i) => {
      const path: Entry[] = [];
      const seen = new Set<string>();
      let current = byId.get(option.tip);
      while (current && !seen.has(current.id)) {
        seen.add(current.id);
        path.unshift(current);
        if (current.id === option.branch) break;
        const child = current.id;
        const prior = edges.find(e => e.in === child && byId.has(e.out) && e.relation !== "grounded_in");
        current = prior && byId.get(prior.out);
      }
      const last = (kind: string) => path.filter(e => e.kind === kind).at(-1);
      const updated = last("revision");
      const review = last("critique");
      const check = last("observation");
      const fresh = (e?: Entry) => e && (!updated || (e.sequence ?? 0) > (updated.sequence ?? 0)) ? e : undefined;
      const row = (title: string, entry?: Entry) => entry && <button onClick={() => inspect(entry.id)}>
        <small>{title}</small><span>{entry.text || entry.preview || entry.title}</span></button>;
      return <article key={option.branch}>
        <button onClick={() => inspect(option.branch)}><small>{decision ? "Option" : "Branch"} {i+1}</small>
          <strong>{option.title}</strong></button>
        {row(updated ? "Revision" : decision ? "Expected effects" : "Recorded", updated || byId.get(option.branch))}
        {row("Observed", fresh(check))}
        {row("What changes", fresh(review))}
        {decision && !fresh(review) && <small>Review pending</small>}
      </article>;
    })}</div>
    {summary && <button className="finding" onClick={() => inspect(summary.id)}><small>Recorded result</small>
      <span>{summary.text || summary.preview || summary.title}</span></button>}
  </section>;
}
