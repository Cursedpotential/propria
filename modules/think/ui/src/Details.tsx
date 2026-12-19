import { entryTone, label, reasoningModes } from "./model";
import type { Entry, EntryDetails, GraphSummary, Passage, Relationship, RunProcess, RunResume } from "./model";

export function EntryButton({ entry, chosen, onClick }: { entry: Entry; chosen?: boolean; onClick: () => void }) {
  return <button type="button" className="entry-button" data-current={chosen} onClick={onClick}>
    <i className="type-dot" data-tone={entryTone(entry)} />
    <span><strong>{entry.title}</strong><small>{label(entry.kind)}</small></span>
  </button>;
}

export function StepList({ entries, current, selected, onEntry }: {
  entries: Entry[]; current?: string; selected?: string; onEntry: (id: string) => void;
}) {
  return <ol className="steps" aria-label="Recorded reasoning steps">
    {entries.map((entry) => <li key={entry.id} data-current={current === entry.id}>
      <button type="button" className="step-button" aria-current={current === entry.id ? "step" : undefined}
        aria-pressed={selected === entry.id} onClick={() => onEntry(entry.id)}>
        <span className="step-stage">{label(entry.kind)}{current === entry.id && " · Current"}</span>
        <strong>{entry.title}</strong>
        {(entry.text || entry.preview) && <span className="notebook-text">{entry.text || entry.preview}</span>}
        {entry.created && <time dateTime={entry.created}>{new Date(entry.created).toLocaleString()}</time>}
        {entry.source && <span className="step-source">{entry.source}</span>}
      </button>
    </li>)}
  </ol>;
}

export function RunStatus({ graph, latest, resolved, process, checkedAt, syncError, onEntry }: {
  graph: GraphSummary;
  latest?: Entry;
  resolved?: RunResume;
  process?: RunProcess;
  checkedAt?: Date;
  syncError: boolean;
  onEntry: (id: string) => void;
}) {
  const todos = Object.entries(process?.todos ?? {});
  const attempts = process?.attempts ?? [];
  return <div className="run-status">
    <div><span className="type-dot" data-tone="reason" />
      <strong>{graph.mode ? reasoningModes[graph.mode] : "Reasoning run"}</strong>
      {(process || latest) && <span className="stage-chip" aria-label="Current process stage">{label(process?.stage ?? latest!.kind)}</span>}
      {process && <span>Step {process.sequence}{process.estimated_steps ? ` of ${process.estimated_steps}` : ""}</span>}
      {process?.iteration !== undefined && <span>Iteration {process.iteration}</span>}
      {process && <>
        <span>Structure {process.structure ?? graph.mode}</span>
        {process.react_enabled !== undefined && <span>{process.react_enabled ? "ReAct on" : "ReAct off"}</span>}
        {process.sequential_orchestration !== undefined && <span>{process.sequential_orchestration ? "Orchestrating" : "Orchestration off"}</span>}
      </>}
    </div>
    <div>{(graph.method ?? latest?.method) && <span>{label(graph.method ?? latest!.method!)}</span>}
      {process?.objective && <span className="quiet-chip">Objective: {process.objective}</span>}
      {process?.deliverable && <span className="quiet-chip">Deliverable: {process.deliverable}</span>}
      {resolved?.checkpoint && <button className="text-button" onClick={() => onEntry(resolved.checkpoint!.id)}>Latest checkpoint</button>}
      {syncError ? <span>Refresh delayed</span> : checkedAt && <time dateTime={checkedAt.toISOString()}>Checked {checkedAt.toLocaleTimeString()}</time>}
    </div>
    {process?.decision && process.stage !== "complete" && <p className="next-check">{process.decision.next}</p>}
    {!!resolved?.frontier.length && <div className="frontier"><span>Active</span>
      {resolved.frontier.map((entry) => <button key={entry.id} className="text-button" onClick={() => onEntry(entry.id)}>{entry.title}</button>)}
    </div>}
    {!!todos.length && <details>
      <summary>To-dos ({todos.filter(([, item]) => item.status === "open").length} open)</summary>
      <ul>{todos.map(([id, item]) => <li key={id}>
        <button className="text-button" onClick={() => onEntry(item.step)}>{item.title}</button> · {item.status}
      </li>)}</ul>
    </details>}
    {!!attempts.length && <details>
      <summary>Attempts ({attempts.filter((item) => item.retry_of).length} retries)</summary>
      <ol>{attempts.map((item) => <li key={item.step}>
        <button className="text-button" onClick={() => onEntry(item.step)}>{item.title}</button> · {item.outcome}
        {item.retry_of && <> · <button className="text-button" onClick={() => onEntry(item.retry_of!)}>Previous attempt</button></>}
      </li>)}</ol>
    </details>}
    {!!process?.subtasks?.length && <details>
      <summary>Subtasks ({process.subtasks.filter((item) => item.status === "open").length} open)</summary>
      <ul>{process.subtasks.map((item) => <li key={item.id}>
        <span>{item.title}</span> · {item.status}
        {item.dependencies.length > 0 && <span> · depends: {item.dependencies.join(", ")}</span>}
        {item.verification && <span> · {item.verification}</span>}
      </li>)}</ul>
    </details>}
  </div>;
}

function selectName(id: string, entries: Entry[]) {
  return entries.find((entry) => entry.id === id)?.title ?? id;
}

export function EdgeDetails({ edge, entries, onEntry }: {
  edge: Relationship; entries: Entry[]; onEntry: (id: string) => void;
}) {
  return <section className="details">
    <p className="detail-type">Relationship</p>
    <h2>{label(edge.relation)}</h2>
    <dl className="metadata">
      <dt>From</dt><dd><button className="text-button" onClick={() => onEntry(edge.in)}>{selectName(edge.in, entries)}</button></dd>
      <dt>To</dt><dd><button className="text-button" onClick={() => onEntry(edge.out)}>{selectName(edge.out, entries)}</button></dd>
      <dt>Relationship ID</dt><dd><code>{edge.id}</code></dd>
    </dl>
  </section>;
}

export function NodeDetails(props: {
  details: EntryDetails;
  entries: Entry[];
  passage?: Passage;
  loadingPassage: boolean;
  onPassage: (start: number) => void;
  onEntry: (id: string) => void;
  onOpenLink: (url: string) => void;
  onRevise?: () => void;
  onAddStep?: () => void;
}) {
  const { entry, edges } = props.details;
  const { passage, loadingPassage, onPassage } = props;
  const isDocument = entry.kind === "document";
  return <section className="details">
    <p className="detail-type"><i className="type-dot" data-tone={entryTone(entry)} />{label(entry.kind)}</p>
    <h2>{entry.title}</h2>
    {(props.onRevise || props.onAddStep) && <div className="detail-actions">
      {props.onRevise && <button onClick={props.onRevise}>Revise node</button>}
      {props.onAddStep && <button onClick={props.onAddStep}>Add next step</button>}
    </div>}
    {entry.text && <div className="entry-body">{entry.text}</div>}
    {isDocument && <div className="document">
      <h3>Exact source text</h3>
      {loadingPassage && <p className="muted" role="status">Reading source…</p>}
      {passage && <>
        <div className="document-controls">
          <button aria-label="Previous source lines" disabled={loadingPassage || passage.start <= 1} onClick={() => onPassage(Math.max(1, passage.start - 24))}>‹</button>
          <span>{passage.start}–{passage.end} of {passage.total_lines}</span>
          <button aria-label="Next source lines" disabled={loadingPassage || passage.end >= passage.total_lines} onClick={() => onPassage(passage.end + 1)}>›</button>
        </div>
        <div className="source-lines">{passage.text.split("\n").map((line, index) =>
          <div key={index}><span aria-hidden="true">{passage.start + index}</span><span>{line}</span></div>)}</div>
      </>}
    </div>}
    <dl className="metadata">
      {entry.source && <><dt>Source</dt><dd className="source-ref">{entry.source}
        {/^https?:\/\//i.test(entry.source) && <button type="button" className="text-button" onClick={() => props.onOpenLink(entry.source!)}>Open source</button>}
      </dd></>}
      {entry.version && <><dt>Source version</dt><dd><code>{entry.version}</code></dd></>}
      {entry.digest && <><dt>Content SHA-256</dt><dd><code>{entry.digest}</code></dd></>}
      {entry.occurred && <><dt>Occurred</dt><dd><time dateTime={entry.occurred}>{entry.occurred}</time></dd></>}
      {entry.created && <><dt>Recorded</dt><dd><time dateTime={entry.created}>{new Date(entry.created).toLocaleString()}</time></dd></>}
      <dt>Entry ID</dt><dd><code>{entry.id}</code></dd>
    </dl>
    {edges.length > 0 && <div className="related">
      <h3>Relationships</h3>
      <ul>{edges.map((edge) => {
        const pointsOut = edge.in === entry.id;
        const neighbor = pointsOut ? edge.out : edge.in;
        return <li key={edge.id}>
          <span>{pointsOut ? "→" : "←"} {label(edge.relation)}</span>
          <button className="text-button" onClick={() => props.onEntry(neighbor)}>{selectName(neighbor, props.entries)}</button>
        </li>;
      })}</ul>
    </div>}
  </section>;
}
