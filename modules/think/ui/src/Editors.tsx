import { useEffect, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { tool } from "./bridge";
import {
  label, preferredMethod, relations, stepKinds, structures, thinkingModes, techniques,
} from "./model";
import type { Depth, Entry, GraphSummary, Method, ReasoningMode, RunProcess, Structure, ThinkingMode, Technique, ToolArguments, ViewMode, WorkflowPreset } from "./model";
import { WORKFLOW_PRESETS } from "./model";

export type Editor =
  | { type: "create"; method?: string; preset?: string; initial?: ToolArguments }
  | { type: "entry" }
  | { type: "revision"; entry: Entry }
  | { type: "relation"; from?: string; to?: string }
  | { type: "step"; parent?: string }
  | { type: "checkpoint" }
  | { type: "export" };

interface EditorProps {
  editor: Editor;
  mode: ViewMode;
  entries: Entry[];
  graphs: GraphSummary[];
  methods: Method[];
  sourceGraph?: string;
  process?: RunProcess;
  frontier: string[];
  busy: boolean;
  onSave: (operation: string, args: ToolArguments) => void;
  onCancel: () => void;
}

const editorTitles = {
  create: "New graph", entry: "Add to graph", revision: "Revise node", relation: "Add relationship",
  step: "Record step", checkpoint: "Save checkpoint", export: "Export graph",
};

function Footer({ busy, onCancel, children }: { busy: boolean; onCancel: () => void; children: ReactNode }) {
  return <div className="editor-actions">
    <button type="button" className="quiet-button" onClick={onCancel} disabled={busy}>Cancel</button>
    <button type="submit" className="primary" disabled={busy}>{busy ? "Saving…" : children}</button>
  </div>;
}

export function GraphEditor({ editor, mode, entries, graphs, methods, sourceGraph, process, frontier, busy, onSave, onCancel }: EditorProps) {
  const [kind, setKind] = useState("node");
  const [chosenStep, setChosenStep] = useState("");
  const initialPreset = editor.type === "create" && editor.preset
    ? WORKFLOW_PRESETS.find((preset) => preset.id === editor.preset)
    : undefined;
  const initialFromArgs = editor.type === "create" ? (editor.initial ?? {}) : {};
  const validStructure = (value: unknown): Structure | undefined =>
    typeof value === "string" && value in structures ? (value as Structure) : undefined;
  const validModes = (value: unknown): ThinkingMode[] =>
    Array.isArray(value)
      ? value.filter((item): item is ThinkingMode => typeof item === "string" && item in thinkingModes)
      : [];
  const validTechniques = (value: unknown): Technique[] =>
    Array.isArray(value)
      ? value.filter((item): item is Technique => typeof item === "string" && item in techniques)
      : [];
  const [structure, setStructure] = useState<Structure>(() => {
    if (initialPreset) return initialPreset.structure;
    const fromArgs = validStructure(initialFromArgs.structure);
    if (fromArgs) return fromArgs;
    const selected = editor.type === "create"
      ? editor.method ?? (typeof initialFromArgs.method === "string" ? initialFromArgs.method : undefined)
      : undefined;
    if (!selected || selected === "graph-thinking" || selected === "decide") return "network";
    if (selected === "evaluate") return "tree";
    if (["verify-claim", "debug", "thinking-scientific-method", "thinking-five-whys-plus"].includes(selected)) return "chain";
    return "sequential";
  });
  const [modeForStructure] = useState<Record<Structure, ReasoningMode>>({
    chain: "graph-of-thoughts",
    sequential: "sequential-thinking",
    tree: "tree-of-thoughts",
    forest: "graph-of-thoughts",
    dag: "graph-of-thoughts",
    network: "graph-of-thoughts",
    cognitive_orchestration: "graph-of-thoughts",
  });
  const [method, setMethod] = useState(() => {
    if (editor.type !== "create") return "";
    return editor.method ?? (typeof initialFromArgs.method === "string" ? initialFromArgs.method : "");
  });
  const [reactEnabled, setReactEnabled] = useState(() => {
    if (initialPreset) return initialPreset.react_enabled;
    if (initialFromArgs.react_enabled !== undefined) return Boolean(initialFromArgs.react_enabled);
    return true;
  });
  const [sequentialOrchestration, setSequentialOrchestration] = useState(() => {
    if (initialPreset) return initialPreset.sequential_orchestration;
    if (initialFromArgs.sequential_orchestration !== undefined) return Boolean(initialFromArgs.sequential_orchestration);
    return true;
  });
  const [thinkingModesSelected, setThinkingModesSelected] = useState<ThinkingMode[]>(() => {
    if (initialPreset) return initialPreset.thinking_modes;
    return validModes(initialFromArgs.thinking_modes);
  });
  const [techniquesSelected, setTechniquesSelected] = useState<Technique[]>(() => {
    if (initialPreset) return initialPreset.techniques;
    return validTechniques(initialFromArgs.techniques);
  });
  const [depth, setDepth] = useState<Depth>(() => {
    if (initialPreset) return initialPreset.depth;
    const fromArgs = initialFromArgs.depth;
    if (typeof fromArgs === "string" && (fromArgs === "adaptive" || fromArgs === "micro" || fromArgs === "focused" || fromArgs === "full")) return fromArgs;
    return "focused";
  });
  const [manualLock, setManualLock] = useState(() => {
    if (initialFromArgs.manual_lock !== undefined) return Boolean(initialFromArgs.manual_lock);
    return false;
  });
  const [preset, setPreset] = useState(initialPreset ? initialPreset.id : "");
  const [objective, setObjective] = useState("");
  const [deliverable, setDeliverable] = useState("");
  const [constraints, setConstraints] = useState("");
  const [successCriteria, setSuccessCriteria] = useState("");
  const [subtasks, setSubtasks] = useState("");

  useEffect(() => {
    const chosen = preset ? WORKFLOW_PRESETS.find((item) => item.id === preset) : undefined;
    if (!chosen) return;
    setStructure(chosen.structure);
    setThinkingModesSelected(chosen.thinking_modes);
    setTechniquesSelected(chosen.techniques);
    setReactEnabled(chosen.react_enabled);
    setSequentialOrchestration(chosen.sequential_orchestration);
    setDepth(chosen.depth);
  }, [preset]);
  const choices = methods.filter(item => item.group === "core" || item.id === method);
  const [startSource, setStartSource] = useState("");
  const isStart = editor.type === "create" && mode === "reasoning";
  const availableSteps: readonly string[] = process ? process.allowed : stepKinds.filter((step) => step !== "thought");
  const stepKind = availableSteps.includes(chosenStep) ? chosenStep : availableSteps[0] ?? "";
  const autoParents = !!process?.decision && ["branch", "merge", "conclusion"].includes(stepKind);
  const workTracking = isStart || (editor.type === "step" && Boolean(process));
  const attempts = process?.attempts?.filter((item) => item.outcome !== "succeeded") ?? [];
  const [todoId, setTodoId] = useState("");
  const [retryOf, setRetryOf] = useState("");
  const reasoningEntries = entries.filter((entry) => entry.family === "reason");
  const evidenceEntries = entries.filter((entry) => entry.family !== "reason" && entry.family !== "checkpoint");
  const revision = editor.type === "revision" ? editor.entry : null;
  const editorTitle = isStart ? "Start reasoning run" : editorTitles[editor.type];

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const read = (key: string) => String(form.get(key) ?? "");
    const title = read("title").trim();
    const text = read("text");
    const source = read("source");
    const evidence = [...new Set(form.getAll("evidence"))];
    const parent = read("parent");
    const otherParent = read("otherParent");
    const todoTitle = read("todo_title").trim();
    const todos = workTracking && (todoId || todoTitle) ? [{
      id: todoId || crypto.randomUUID(), ...(todoTitle ? { title: todoTitle } : {}), status: read("todo_status"),
    }] : undefined;
    const outcome = read("attempt_outcome");
    const retry = read("retry_of");
    const estimated = read("estimated_steps");
    switch (editor.type) {
      case "create":
        onSave(isStart ? "think_step" : "graph_create", isStart ? {
          title, text, kind: "start", mode: modeForStructure[structure], structure,
          method: read("method"), depth,
          thinking_modes: thinkingModesSelected,
          techniques: techniquesSelected,
          react_enabled: reactEnabled,
          sequential_orchestration: sequentialOrchestration,
          manual_lock: manualLock,
          objective, deliverable,
          ...(constraints.trim() ? { constraints: constraints.split(/\s*,\s*/).filter(Boolean) } : {}),
          ...(successCriteria.trim() ? { success_criteria: successCriteria.split(/\s*,\s*/).filter(Boolean) } : {}),
          ...(subtasks.trim() ? {
            subtasks: subtasks.split(/\s*,\s*/).map((title, index) => ({
              id: `subtask-${index}`, title, status: "open", dependencies: [], revision: 0, verification: "",
            })),
          } : {}),
          ...(read("graph") ? { graph: read("graph") } : {}),
          ...(evidence.length ? { evidence } : {}),
          ...(todos ? { todos } : {}),
          ...(estimated ? { estimated_steps: Number(estimated) } : {}),
        } : { title });
        break;
      case "entry":
        onSave({ node: "graph_write_node", memory: "memory_write", document: "document_write" }[kind]!, {
          title, text, ...(source ? { source } : {}), ...(evidence.length ? { evidence } : {}),
        });
        break;
      case "revision":
        onSave("graph_revise_node", { id: editor.entry.id, title, text, source });
        break;
      case "relation":
        onSave("graph_link", { from: read("from"), to: read("to"), relation: read("relation") });
        break;
      case "step":
        onSave("think_step", {
          kind: stepKind, title, text, ...(!autoParents ? {parents: [parent, ...(otherParent ? [otherParent] : [])]} : {}),
          ...(source ? { source } : {}), ...(evidence.length ? { evidence } : {}),
          ...(todos ? { todos } : {}),
          ...(outcome ? { attempt: { outcome, ...(retry ? { retry_of: retry } : {}) } } : {}),
          ...(process?.stage && stepKind === "critique" && read("disposition") ? {
            assessment: { disposition: read("disposition") },
          } : {}),
        });
        break;
      case "checkpoint":
        onSave("think_checkpoint", { summary: text, frontier: form.getAll("frontier"), evidence });
        break;
      case "export":
        onSave("graph_export", {});
        break;
    }
  }

  return (
    <form className="graph-editor" aria-label={editorTitle} onSubmit={submit}>
      <h2>{editorTitle}</h2>
      {isStart && <>
        <label>Structure
          <select value={structure} onChange={(event) => {
            setStructure(event.target.value as Structure);
            // A user-selected method is independent of the semantic structure.
          }}>{Object.entries(structures).map(([structureId, title]) => <option key={structureId} value={structureId}>{title}</option>)}</select>
        </label>
        <label>Workflow preset
          <select value={preset} onChange={(event) => setPreset(event.target.value)}>
            <option value="">None</option>
            {WORKFLOW_PRESETS.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>
        {preset && <p className="muted compact">{WORKFLOW_PRESETS.find((item) => item.id === preset)?.description}</p>}
        <label>Thinking modes
          <select multiple value={thinkingModesSelected} onChange={(event) => {
            setThinkingModesSelected(Array.from(event.target.selectedOptions, (option) => option.value as ThinkingMode));
          }} size={4}>
            {Object.entries(thinkingModes).map(([modeId, title]) => <option key={modeId} value={modeId}>{title}</option>)}
          </select>
        </label>
        <label>Techniques
          <select multiple value={techniquesSelected} onChange={(event) => {
            setTechniquesSelected(Array.from(event.target.selectedOptions, (option) => option.value as Technique));
          }} size={4}>
            {Object.entries(techniques).map(([techniqueId, title]) => <option key={techniqueId} value={techniqueId}>{title}</option>)}
          </select>
        </label>
        <label><input type="checkbox" checked={reactEnabled} onChange={(event) => setReactEnabled(event.target.checked)} /> ReAct loop (default on; orthogonal to structure)</label>
        <label><input type="checkbox" checked={sequentialOrchestration} onChange={(event) => setSequentialOrchestration(event.target.checked)} /> Sequential orchestration (share one run state; never duplicate runs)</label>
        <label><input type="checkbox" checked={manualLock} onChange={(event) => setManualLock(event.target.checked)} /> Manual lock (the router never overrides a manual choice)</label>
        <label>Depth<select name="depth" value={depth} onChange={(event) => setDepth(event.target.value as Depth)}>
          <option>adaptive</option><option>micro</option><option>focused</option><option>full</option></select></label>
        <label>Thinking method
          <select name="method" required value={method || preferredMethod(modeForStructure[structure], choices)} onChange={(event) => setMethod(event.target.value)}>
            {!choices.length && <option value="">No methods available</option>}
            {choices.map((entry) => <option key={entry.id} value={entry.id}>{label(entry.id)}</option>)}
          </select>
        </label>
        {methods.find((entry) => entry.id === (method || preferredMethod(modeForStructure[structure], choices)))?.description &&
          <p className="muted compact">{methods.find((entry) => entry.id === (method || preferredMethod(modeForStructure[structure], choices)))?.description}</p>}
        <label>Depth<select name="depth" defaultValue="focused"><option>micro</option><option>focused</option><option>full</option></select></label>
        {structure === "sequential" && <label>Estimated steps (optional)<input name="estimated_steps" type="number" min="1" /></label>}
        <label>Source graph<select name="graph" value={startSource} onChange={(event) => setStartSource(event.target.value)}><option value="">No source graph</option>
          {graphs.map((graph) => <option key={graph.id} value={graph.id}>{graph.title}</option>)}
        </select></label>
        <label>Objective<textarea name="objective" defaultValue={objective} onChange={(event) => setObjective(event.target.value)} maxLength={2000} /></label>
        <label>Deliverable<textarea name="deliverable" defaultValue={deliverable} onChange={(event) => setDeliverable(event.target.value)} maxLength={2000} /></label>
        <label>Constraints (comma separated)<input name="constraints" defaultValue={constraints} onChange={(event) => setConstraints(event.target.value)} maxLength={1000} /></label>
        <label>Success criteria (comma separated)<input name="success_criteria" defaultValue={successCriteria} onChange={(event) => setSuccessCriteria(event.target.value)} maxLength={1000} /></label>
        <label>Subtasks (comma separated, revisable)<textarea name="subtasks" defaultValue={subtasks} onChange={(event) => setSubtasks(event.target.value)} rows={2} maxLength={2000} /></label>
      </>}
      {editor.type === "entry" && <label>Entry type<select value={kind} onChange={(event) => setKind(event.target.value)}>
        <option value="node">Node</option><option value="memory">Memory</option><option value="document">Source document</option>
      </select></label>}
      {editor.type === "step" && <>
        <label>Stage<select required value={stepKind} onChange={(event) => setChosenStep(event.target.value)}>
          {availableSteps.map((value) => <option key={value}>{value}</option>)}
        </select></label>
        {!autoParents && <label>Parent step<select key={stepKind} name="parent" defaultValue={editor.parent ?? ""} required>
          <option value="">Select a step</option>
          {process?.decision ? process.decision.options
            .filter(item => stepKind === "revision" || item.next === stepKind)
            .map(item => <option key={item.tip} value={item.tip}>{item.title} · {item.stage}</option>)
            : <EntryOptions entries={reasoningEntries} />}
        </select></label>}
        {!autoParents && stepKind === "merge" && <label>Second parent<select name="otherParent" required><option value="">Select a step</option><EntryOptions entries={reasoningEntries} /></select></label>}
        {stepKind === "critique" && process?.mode === "tree-of-thoughts" &&
          <label>Candidate decision<select name="disposition" defaultValue="keep"><option value="keep">Keep</option><option value="prune">Prune</option></select></label>}
      </>}
      {["create", "entry", "revision", "step"].includes(editor.type) && <label>Title
        <input name="title" defaultValue={revision?.title ?? ""} required maxLength={2000} />
      </label>}
      {(isStart || ["entry", "revision", "step", "checkpoint"].includes(editor.type)) && <label>
        {isStart ? "Objective" : editor.type === "checkpoint" ? "Findings, open questions and next steps" : "Text"}
        <textarea name="text" required defaultValue={revision?.text ?? ""} rows={5} maxLength={editor.type === "checkpoint" ? 15000 : kind === "document" ? 900000 : 100000} />
      </label>}
      {["entry", "revision", "step"].includes(editor.type) && <label>Exact source reference{editor.type === "step" && stepKind === "observation" && process?.decision ? " or linked evidence required" : kind !== "document" && " (optional)"}
        <input name="source" required={kind === "document"} maxLength={2048} defaultValue={revision?.source ?? ""} />
      </label>}
      {editor.type === "revision" && <p className="muted compact">Saving creates a linked revision and preserves the previous node.</p>}
      {editor.type === "export" && <p className="muted compact">Save a copy in graph memory with its source links.</p>}
      {editor.type === "relation" && <>
        <label>From<select name="from" defaultValue={editor.from ?? ""} required><option value="">Select a node</option><EntryOptions entries={entries} /></select></label>
        <label>Relationship<select name="relation">{relations.map((value) => <option key={value} value={value}>{label(value)}</option>)}</select></label>
        <label>To<select name="to" defaultValue={editor.to ?? ""} required><option value="">Select a node</option><EntryOptions entries={entries} /></select></label>
      </>}
      {editor.type === "checkpoint" && reasoningEntries.length > 0 && <label>Active frontier
        <select name="frontier" multiple defaultValue={frontier} size={Math.min(4, reasoningEntries.length)}><EntryOptions entries={reasoningEntries}/></select>
      </label>}
      {workTracking && <details>
        <summary>Track work</summary>
        {Object.keys(process?.todos ?? {}).length > 0 && <label>To-do
          <select value={todoId} onChange={(event) => setTodoId(event.target.value)}>
            <option value="">New to-do</option>
            {Object.entries(process?.todos ?? {}).map(([id, item]) => <option key={id} value={id}>{item.title}</option>)}
          </select>
        </label>}
        <label>{todoId ? "Rename to-do (optional)" : "New to-do (optional)"}<input name="todo_title" maxLength={500} /></label>
        <label>To-do status<select key={todoId} name="todo_status" defaultValue={process?.todos?.[todoId]?.status ?? "open"}>
          <option value="open">Open</option><option value="done">Done</option><option value="cancelled">Cancelled</option>
        </select></label>
        {editor.type === "step" && stepKind !== "conclusion" && <>
          <label>Attempt result<select name="attempt_outcome" required={Boolean(retryOf)}><option value="">No attempt</option>
            <option value="succeeded">Succeeded</option><option value="failed">Failed</option><option value="blocked">Blocked</option>
          </select></label>
          {!!attempts.length && <label>Retry of<select name="retry_of" value={retryOf} onChange={(event) => setRetryOf(event.target.value)}><option value="">First attempt</option>
            {attempts.map((item) => <option key={item.step} value={item.step}>{item.title}</option>)}
          </select></label>}
        </>}
      </details>}
      {["entry", "step", "checkpoint"].includes(editor.type) && evidenceEntries.length > 0 && <label>Linked evidence (optional)
        <select name="evidence" multiple size={Math.min(4, evidenceEntries.length)}><EntryOptions entries={evidenceEntries} /></select>
      </label>}
      {isStart && startSource && <SourceEvidence key={startSource} graph={startSource} />}
      {(editor.type === "step" || editor.type === "checkpoint") && sourceGraph && <SourceEvidence key={sourceGraph} graph={sourceGraph} />}
      <Footer busy={busy} onCancel={onCancel}>{editor.type === "relation" ? "Save relationship" : editor.type === "export" ? "Export to graph memory" : editor.type === "create" ? isStart ? "Start run" : "Create graph" : editor.type === "step" ? "Save step" : editor.type === "checkpoint" ? "Save checkpoint" : "Save node"}</Footer>
    </form>
  );
}

function EntryOptions({ entries }: { entries: Entry[] }) {
  return entries.map((entry) => <option key={entry.id} value={entry.id}>{entry.title}</option>);
}

function SourceEvidence({ graph }: { graph: string }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Entry[]>();
  const [selected, setSelected] = useState<Record<string, Entry>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function find() {
    if (!query.trim() || loading) return;
    setLoading(true);
    setError("");
    try {
      setResults((await tool<{ items: Entry[] }>("graph_search", { graph, query: query.trim(), limit: 20 })).items);
    } catch (error) {
      setError(error instanceof Error ? error.message : String(error));
    } finally {
      setLoading(false);
    }
  }

  const choices = new Map([...(results ?? []), ...Object.values(selected)].map((entry) => [entry.id, entry]));
  return <fieldset className="source-chooser">
    <legend>Evidence from source graph</legend>
    <div className="source-query"><input aria-label="Search source graph" type="search" value={query} maxLength={512}
      onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => {
        if (event.key === "Enter") { event.preventDefault(); void find(); }
      }}/><button type="button" onClick={() => void find()} disabled={loading || !query.trim()}>{loading ? "…" : "Find"}</button></div>
    {error && <p role="alert" className="compact">{error}</p>}
    {results?.length === 0 && <p className="muted compact">No matching entries.</p>}
    {choices.size > 0 && <ul>{[...choices.values()].map((entry) => <li key={entry.id}><label>
      <input type="checkbox" name="evidence" value={entry.id} checked={!!selected[entry.id]} onChange={(event) => {
        const checked = event.target.checked;
        setSelected((old) => {
          const next = { ...old };
          if (checked) next[entry.id] = entry;
          else delete next[entry.id];
          return next;
        });
      }}/><span>{entry.title}</span>
    </label></li>)}</ul>}
  </fieldset>;
}
