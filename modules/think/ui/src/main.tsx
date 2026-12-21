import { createRoot } from "react-dom/client";
import { useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import { useLiveQuery } from "@tanstack/react-db";
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import { bridge, connect, listGraphs, tool, unpack } from "./bridge";
import { attachEntry, entries as graphEntries, mergeGraphPage, relationships as graphRelationships, replaceGraph } from "./collections";
import { EdgeDetails, EntryButton, NodeDetails, RunStatus, StepList } from "./Details";
import { Comparison, MethodList } from "./Decision";
import { GraphEditor } from "./Editors";
import type { Editor } from "./Editors";
import { GraphCanvas } from "./GraphCanvas";
import { GraphChat } from "./GraphChat";
import { CommandMenu } from "./CommandMenu";
import { label } from "./model";
import type {
  Command, Entry, EntryDetails, GraphData, GraphSummary, Method, Passage, Relationship, RunResume, ToolArguments, ViewMode,
} from "./model";
import "./styles.css";

const views = { compare: "Compare", graph: "Graph", tree: "Tree", steps: "Notebook" } as const;
type CanvasView = keyof typeof views;
type GraphList = { graphs: GraphSummary[] };
const errorText = (error: unknown) => error instanceof Error ? error.message : String(error);
const queryClient = new QueryClient();
const runQueryKey = (id: string | undefined) => ["think", "run", id];

function graphOptionLabel(graph: GraphSummary) {
  const date = Date.parse(graph.updated_at ?? "");
  return [
    graph.title,
    graph.stage && label(graph.stage),
    Number.isFinite(date) && new Date(date).toLocaleString(undefined, { dateStyle: "short", timeStyle: "short" }),
  ].filter(Boolean).join(" · ");
}

function ThinkGraph() {
  const client = useQueryClient();
  const [ready, setReady] = useState(false);
  const [graphs, setGraphs] = useState<GraphSummary[]>([]);
  const [graph, setGraph] = useState<GraphSummary>();
  const [mode, setMode] = useState<ViewMode>("memory");
  const [view, setView] = useState<CanvasView>("graph");
  // Layout is purely visual: toggling it never mutates edges, only node positions.
  const [layout, setLayout] = useState<"tree" | "list">("tree");
  const [chatOpen, setChatOpen] = useState(false);
  const [library, setLibrary] = useState(false);
  const [commandMenu, setCommandMenu] = useState(false);
  const [methods, setMethods] = useState<Method[]>(() => {
    const catalog = document.getElementById("think-method-catalog")?.textContent;
    if (!catalog) return [];
    try {
      const entries: unknown = JSON.parse(catalog);
      return Array.isArray(entries) ? entries : [];
    } catch {
      return [];
    }
  });
  const [layoutVersion, setLayoutVersion] = useState(0);
  const [snapshot, setSnapshot] = useState<GraphData>();
  const [editor, setEditor] = useState<Editor>();
  const [selected, setSelected] = useState<string>();
  const [selectedEdge, setSelectedEdge] = useState<Relationship>();
  const [details, setDetails] = useState<EntryDetails>();
  const [passage, setPassage] = useState<Passage>();
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState("graph");
  const [searchResults, setSearchResults] = useState<Entry[]>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loadingGraph, setLoadingGraph] = useState(false);
  const [loadingEntry, setLoadingEntry] = useState(false);
  const [loadingPassage, setLoadingPassage] = useState(false);
  const [searching, setSearching] = useState(false);
  const [saving, setSaving] = useState(false);
  const [host, setHost] = useState<{ fullscreen: boolean; canExpand: boolean; canMessage: boolean }>({
    fullscreen: false, canExpand: false, canMessage: false,
  });
  const graphRequest = useRef(0);
  const pageOffset = useRef(0);
  const activeGraph = useRef("");
  const activeEntry = useRef("");
  const readyRef = useRef(false);
  const initialGraph = useRef("");
  const searchRequest = useRef(0);
  const mutation = useRef(false);
  const inspector = useRef<HTMLElement>(null);
  const { data: entries = [] } = useLiveQuery((query) => query.from({ entries: graphEntries }));
  const { data: edges = [] } = useLiveQuery((query) => query.from({ edges: graphRelationships }));
  const steps = useMemo(() => entries.filter((entry) => entry.family === "reason")
    .sort((left, right) => left.sequence !== undefined && right.sequence !== undefined
      ? left.sequence - right.sequence
      : (left.created ?? "").localeCompare(right.created ?? "")), [entries]);
  const currentStep = steps.at(-1);
  const chosenGraphType = graph?.storage === "run" ? "reasoning" : "memory";
  const availableGraphs = graphs.filter((item) => (item.storage === "run" ? "reasoning" : "memory") === mode);
  const runID = graph?.storage === "run" ? graph.id : undefined;
  const runQuery = useQuery({
    queryKey: runQueryKey(runID),
    enabled: Boolean(runID) && !saving && !loadingGraph,
    queryFn: async () => {
      const [data, resume] = await Promise.all([
        tool<GraphData>("graph_read", { graph: runID }),
        tool<RunResume>("think_resume", { graph: runID, run: runID }),
      ]);
      return { data, resume };
    },
    retry: false,
    refetchOnWindowFocus: false,
    refetchInterval: (query) => query.state.data?.resume.process?.stage === "complete" ? false : 12_000,
  });
  const resume = runQuery.data?.resume;
  const savedProcess = snapshot?.process;
  const recentProcess = resume?.process;
  const process = recentProcess && recentProcess.sequence >= (savedProcess?.sequence ?? 0) ? recentProcess : savedProcess;
  const complete = process?.stage === "complete";

  function clearSelection() {
    activeEntry.current = "";
    setSelected(undefined);
    setSelectedEdge(undefined);
    setDetails(undefined);
    setPassage(undefined);
    setLoadingEntry(false);
    setLoadingPassage(false);
  }

  function clearSearch() {
    searchRequest.current++;
    setQuery("");
    setScope("graph");
    setSearchResults(undefined);
    setSearching(false);
  }

  async function refreshWorkspace(id: string) {
    const catalog = listGraphs<GraphList>();
    const current = openGraph(id, { keepSelection: true });
    try {
      const [updated] = await Promise.all([catalog, current]);
      setGraphs(updated.graphs);
    } catch (error) {
      setError(errorText(error));
    }
  }

  async function loadWorkspace() {
    setError("");
    try {
      const runs = await listGraphs<GraphList>("run");
      setGraphs((previous) => [...runs.graphs, ...previous.filter((item) => item.storage !== "run")]);
      readyRef.current = true;
      setReady(true);
      const first = initialGraph.current || runs.graphs[0]?.id;
      if (first && !activeGraph.current) void openGraph(first, { switchMode: true });
      try {
        const catalog = await listGraphs<GraphList>();
        setGraphs(catalog.graphs);
        if (!first && !activeGraph.current && catalog.graphs[0]) void openGraph(catalog.graphs[0].id, { switchMode: true });
      } catch (error) {
        setNotice(`Saved graph catalog refresh delayed. ${errorText(error)}`);
      }
    } catch (error) {
      setError(errorText(error));
    }
  }

  async function openGraph(id: string, options: { switchMode?: boolean; keepSelection?: boolean } = {}) {
    if (!id) return;
    const request = ++graphRequest.current;
    const switching = activeGraph.current !== id;
    activeGraph.current = id;
    setError("");
    if (!options.keepSelection) clearSelection();
    if (switching) {
      setGraph(undefined);
      setSnapshot(undefined);
      setEditor(undefined);
      setLayoutVersion((value) => value + 1);
      clearSearch();
      replaceGraph([], []);
    }
    setLoadingGraph(true);
    try {
      const result = await tool<GraphData>("graph_read", { graph: id });
      if (request !== graphRequest.current) return;
      replaceGraph(result.entries, result.edges);
      if (options.keepSelection && details && activeEntry.current === details.entry.id) attachEntry(details.entry, details.edges);
      pageOffset.current = 0;
      setSnapshot(result);
      setGraph(result.graph);
      if (options.switchMode || switching) {
        setMode(result.graph.storage === "run" ? "reasoning" : "memory");
        setView(result.graph.mode === "tree-of-thoughts" ? "tree" : result.graph.mode === "sequential-thinking" ? "steps" : result.process?.decision && result.graph.storage === "run" ? "compare" : "graph");
      }
    } catch (error) {
      if (request === graphRequest.current) setError(errorText(error));
    } finally {
      if (request === graphRequest.current) setLoadingGraph(false);
    }
  }

  useEffect(() => {
    void connect({
      onHost(context) {
        setHost({
          fullscreen: context.displayMode === "fullscreen",
          canExpand: context.availableDisplayModes?.includes("fullscreen") === true,
          canMessage: Boolean(bridge.getHostCapabilities()?.message),
        });
      },
      onResult(result) {
        try {
          const payload = unpack<{ graph_id?: string }>(result);
          if (!payload.graph_id) return;
          initialGraph.current = payload.graph_id;
          if (readyRef.current) void openGraph(payload.graph_id, { switchMode: true });
        } catch (error) {
          setError(errorText(error));
        }
      },
    }).then(loadWorkspace).catch((error: unknown) => setError(errorText(error)));
  }, []);

  useEffect(() => {
    const latest = runQuery.data?.data;
    if (latest && latest.graph.id === activeGraph.current) mergeGraphPage(latest.entries, latest.edges);
  }, [runQuery.data]);

  useEffect(() => {
    if (editor && window.matchMedia("(max-width: 880px)").matches) {
      inspector.current?.scrollIntoView({ block: "nearest" });
    }
  }, [editor]);

  function switchMode(next: ViewMode) {
    if (next === mode) return;
    setMode(next);
    setView("graph");
    setEditor(undefined);
    setNotice("");
    setError("");
    clearSelection();
    clearSearch();
    const first = graphs.find((item) => (item.storage === "run" ? "reasoning" : "memory") === next);
    if (first) {
      void openGraph(first.id);
    } else {
      graphRequest.current++;
      activeGraph.current = "";
      setGraph(undefined);
      setSnapshot(undefined);
      setLoadingGraph(false);
      replaceGraph([], []);
    }
  }

  async function loadPassage(id: string, start: number) {
    const graphId = activeGraph.current;
    setLoadingPassage(true);
    try {
      const result = await tool<Passage>("document_read", { graph: graphId, id, start, limit: 24 });
      if (graphId === activeGraph.current && id === activeEntry.current) setPassage(result);
    } catch (error) {
      if (graphId === activeGraph.current && id === activeEntry.current) setError(errorText(error));
    } finally {
      if (graphId === activeGraph.current && id === activeEntry.current) setLoadingPassage(false);
    }
  }

  async function inspect(id: string) {
    if (id === activeEntry.current) return;
    const graphId = activeGraph.current;
    activeEntry.current = id;
    setSelected(id);
    setSelectedEdge(undefined);
    setDetails(undefined);
    setPassage(undefined);
    setLoadingPassage(false);
    setEditor(undefined);
    setLoadingEntry(true);
    setError("");
    try {
      const result = await tool<EntryDetails>("graph_read_node", { graph: graphId, id });
      if (graphId !== activeGraph.current || activeEntry.current !== id) return;
      attachEntry(result.entry, result.edges);
      setDetails(result);
      if (result.entry.kind === "document") void loadPassage(id, 1);
    } catch (error) {
      if (graphId === activeGraph.current && activeEntry.current === id) {
        activeEntry.current = "";
        setError(errorText(error));
      }
    } finally {
      if (graphId === activeGraph.current && (!activeEntry.current || activeEntry.current === id)) setLoadingEntry(false);
    }
  }

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim()) { setSearchResults(undefined); return; }
    const id = activeGraph.current;
    const request = ++searchRequest.current;
    setSearching(true);
    setError("");
    try {
      const result = await tool<{ items: Entry[] }>(scope === "memory" ? "memory_recall" : "graph_search", { graph: id, query: query.trim(), limit: 50 });
      if (id === activeGraph.current && request === searchRequest.current) setSearchResults(result.items);
    } catch (error) {
      if (id === activeGraph.current && request === searchRequest.current) setError(errorText(error));
    } finally {
      if (id === activeGraph.current && request === searchRequest.current) setSearching(false);
    }
  }

  async function nextPage() {
    if (!snapshot || !graph) return;
    const { next_offset: offset, next_edge_offset: edgeOffset } = snapshot;
    const id = activeGraph.current;
    const request = ++graphRequest.current;
    setLoadingGraph(true);
    setError("");
    try {
      const requestedOffset = edgeOffset !== undefined ? pageOffset.current : (offset ?? 0);
      const result = await tool<GraphData>("graph_read", { graph: id, offset: requestedOffset, edge_offset: edgeOffset });
      if (request !== graphRequest.current) return;
      pageOffset.current = requestedOffset;
      mergeGraphPage(result.entries, result.edges);
      setSnapshot(result);
    } catch (error) {
      if (request === graphRequest.current) setError(errorText(error));
    } finally {
      if (request === graphRequest.current) setLoadingGraph(false);
    }
  }

  async function showMethods() {
    try {
      if (!methods.some((method) => method.group !== "core")) {
        const result = await tool<{ methods: Method[] }>("think_methods", { query: "all" });
        setMethods(result.methods);
      }
      setLibrary(true);
    } catch (error) { setError(errorText(error)); }
  }

  async function newGraph() {
    setError("");
    setEditor({ type: "create" });
    if (mode === "reasoning" && !methods.length) {
      try {
        const result = await tool<{ methods: Method[] }>("think_methods");
        setMethods(result.methods);
      } catch (error) {
        setError(errorText(error));
      }
    }
  }

  async function applyCommand(command: Command) {
    setError("");
    const { target } = command;
    try {
      if (target.kind === "operation") {
        if (!methods.length) {
          try {
            const result = await tool<{ methods: Method[] }>("think_methods");
            setMethods(result.methods);
          } catch (error) { setError(errorText(error)); }
        }
        setMode("reasoning");
        const initial = typeof target.args === "string" ? JSON.parse(target.args) as ToolArguments : target.args;
        setEditor({ type: "create", initial });
        setNotice("");
        return;
      }
      if (target.kind === "preset") {
        setMode("reasoning");
        setEditor({ type: "create", preset: target.name });
        return;
      }
      if (target.name === "open_graph") {
        switchMode("memory");
        return;
      }
      if (target.name === "resume_latest") {
        const latest = [...graphs].sort((left, right) =>
          (right.updated_at ?? right.created ?? "").localeCompare(left.updated_at ?? left.created ?? "")).find((item) => item.storage === "run");
        if (!latest) { setNotice("No runs to resume."); return; }
        await tool<RunResume>("think_resume", { graph: latest.id, run: latest.id });
        await openGraph(latest.id, { switchMode: true });
        return;
      }
      if (target.name === "list_runs") {
        switchMode("reasoning");
        return;
      }
      if (target.name === "open_menu") {
        setCommandMenu((open) => !open);
        return;
      }
    } catch (error) {
      setError(errorText(error));
    }
  }

  async function save(operation: string, args: ToolArguments) {
    if (mutation.current) return;
    const id = activeGraph.current;
    const startingRun = operation === "think_step" && args.kind === "start";
    const creating = startingRun || operation === "graph_create";
    const savingCheckpoint = operation === "think_checkpoint";
    mutation.current = true;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const result = await tool<{ graph?: string | GraphSummary; entry?: Entry }>(operation, {
        ...(!creating ? { graph: id } : {}), ...(savingCheckpoint ? { run: id } : {}), ...args,
      });
      const newId = typeof result.graph === "string" ? result.graph : result.graph?.id;
      setEditor(undefined);
      if (newId && (creating || operation === "graph_export")) {
        await openGraph(newId, { switchMode: true });
        try { setGraphs((await listGraphs<GraphList>()).graphs); }
        catch (error) { setError(errorText(error)); }
      } else {
        await openGraph(id);
        if (result.entry) await inspect(result.entry.id);
      }
      if (startingRun || chosenGraphType === "reasoning") {
        void client.invalidateQueries({ queryKey: runQueryKey(startingRun ? newId : id) });
      }
      setNotice(operation === "graph_export" ? "Graph exported to memory." : savingCheckpoint ? "Checkpoint saved." : "Saved to Think.");
    } catch (error) {
      setError(errorText(error));
    } finally {
      mutation.current = false;
      setSaving(false);
    }
  }

  function inspectEdge(edge: Relationship) {
    clearSelection();
    setEditor(undefined);
    setSelectedEdge(edge);
  }

  async function changeDisplay() {
    try {
      const result = await bridge.requestDisplayMode({ mode: host.fullscreen ? "inline" : "fullscreen" });
      setHost((previous) => ({ ...previous, fullscreen: result.mode === "fullscreen" }));
    } catch (error) { setError(errorText(error)); }
  }

  async function continueInChat() {
    if (!graph) return;
    try {
      const result = await bridge.sendMessage({ role: "user", content: [{ type: "text", text:
        `Continue my Think reasoning run ${graph.id}. Use Unified Thinking in code mode. Resume this run, read the selected method and current process, then check the next unresolved option before deciding.`,
      }] });
      if (result.isError) throw new Error("The host could not send the reasoning request.");
      setNotice("Reasoning request sent to this chat. Refresh the run to inspect new steps.");
    } catch (error) { setError(errorText(error)); }
  }

  const reasoning = mode === "reasoning" && chosenGraphType === "reasoning";
  const graphReady = !!graph && chosenGraphType === mode;
  const legacy = graph?.storage === "legacy";
  const sidebarTitle = searchResults ? "Search results" : "Nodes";
  const sidebarEntries = searchResults ?? [...entries].sort((left, right) => left.title.localeCompare(right.title));

  return <main className="application" data-expanded={host.fullscreen}>
    <header className="topbar">
      <div className="brand"><span className="brand-mark" aria-hidden="true"><i/><i/><i/></span><h1>Think</h1></div>
      <div className="mode-tabs" role="group" aria-label="Workspace mode">
        <button aria-pressed={mode === "memory"} disabled={!ready || saving} onClick={() => switchMode("memory")}>Memory</button>
        <button aria-pressed={mode === "reasoning"} disabled={!ready || saving} onClick={() => switchMode("reasoning")}>Runs</button>
      </div>
      <button className="methods-toggle" aria-pressed={library} disabled={!ready || saving} onClick={() => library ? setLibrary(false) : void showMethods()}>Methods</button>
      <button className="quiet-button" aria-pressed={commandMenu} onClick={() => setCommandMenu((o) => !o)}>Commands</button>
      {host.canExpand && <button className="quiet-button expand" onClick={() => void changeDisplay()}>{host.fullscreen ? "Collapse" : "Expand"}</button>}
    </header>
    {error && <div className="banner error" role="alert"><span>{error}</span>{!ready && <button onClick={() => void loadWorkspace()}>Retry loading runs</button>}<button aria-label="Dismiss error" onClick={() => setError("")}>×</button></div>}
    {notice && <div className="banner notice" role="status"><span>{notice}</span><button aria-label="Dismiss status" onClick={() => setNotice("")}>×</button></div>}
    {library && <MethodList methods={methods} close={() => setLibrary(false)} choose={method => {
      setLibrary(false);
      setMode("reasoning");
      clearSelection();
      setEditor({ type: "create", method });
    }}/>}
    <div className="workspace" hidden={library} data-inspecting={!!(editor || selected || selectedEdge)}>
      <aside className="navigator" aria-label="Graphs and search">
        <label className="graph-choice">{mode === "memory" ? "Saved graphs" : "Reasoning runs"}
          <select disabled={!ready || saving} value={graphReady ? graph.id : ""} onChange={(event) => void openGraph(event.target.value)}>
            {!graphReady && <option value="">{availableGraphs.length ? "Choose a graph" : mode === "memory" ? "No graphs" : "No runs"}</option>}
            {availableGraphs.map((item) => <option key={item.id} value={item.id}>{graphOptionLabel(item)}</option>)}
            {graphReady && !availableGraphs.some((item) => item.id === graph.id) && <option value={graph.id}>{graph.title}</option>}
          </select>
        </label>
        <button className="primary new" onClick={() => void newGraph()} disabled={!ready || saving}>{mode === "memory" ? "+ New graph" : "+ New reasoning run"}</button>
        {graphReady && <>
          <form className="search" onSubmit={(event) => void search(event)}>
            <label htmlFor="graph-query">Search {reasoning ? "run" : "graph"}</label>
            <div><input id="graph-query" type="search" value={query} maxLength={512} required onChange={(event) => {
              setQuery(event.target.value);
              if (!event.target.value) clearSearch();
            }} /><button type="submit" disabled={searching}>{searching ? "…" : "Go"}</button></div>
            {!reasoning && <select aria-label="Search scope" value={scope} onChange={(event) => setScope(event.target.value)}><option value="graph">All entries</option><option value="memory">Memories</option></select>}
          </form>
          <div className="entry-index">
            <div className="index-heading"><h2>{sidebarTitle}</h2><span>{sidebarEntries.length}</span></div>
            {searchResults && <button className="text-button" onClick={clearSearch}>Clear search</button>}
            {searchResults?.length === 0 && <p className="muted compact">No matching entries.</p>}
            <ul>{sidebarEntries.map((entry) => <li key={entry.id}><EntryButton entry={entry} chosen={selected === entry.id} onClick={() => void inspect(entry.id)}/></li>)}</ul>
          </div>
        </>}
      </aside>
      <section className="board" aria-label="Graph workspace">
        <header className="board-header">
          <div className="graph-heading"><h2>{graphReady ? graph.title : mode === "memory" ? "Graph & memory" : "Reasoning"}</h2>
            {graphReady && <span>{entries.length} {entries.length === 1 ? "node" : "nodes"} in view</span>}</div>
          {graphReady && <div className="board-actions">
            <button disabled={loadingGraph || saving} onClick={() => void refreshWorkspace(graph.id)}>Refresh</button>
            {!reasoning && !legacy && <button onClick={() => setEditor({ type: "relation" })} disabled={saving || entries.length < 2}>Connect</button>}
            {legacy || (reasoning && complete)
              ? <button className="primary" onClick={() => setEditor({ type: "export" })} disabled={saving}>Export to memory</button>
              : <button className="primary" onClick={() => setEditor(reasoning ? { type: "step", parent: currentStep?.id } : { type: "entry" })} disabled={saving || (reasoning && !currentStep)}>{reasoning ? "+ Record step" : "+ Add node"}</button>}
          </div>}
        </header>
        {graphReady && reasoning && <><RunStatus graph={graph} latest={currentStep} resolved={resume} process={process}
          checkedAt={runQuery.dataUpdatedAt ? new Date(runQuery.dataUpdatedAt) : undefined} syncError={runQuery.isError} onEntry={(id) => void inspect(id)}/>
          <div className="reasoning-actions">
            <div className="mode-tabs" role="group" aria-label="Reasoning view">{(Object.keys(views) as CanvasView[]).map((choice) =>
              <button key={choice} aria-pressed={view === choice} onClick={() => setView(choice)}>{views[choice]}</button>)}</div>
            {host.canMessage && !complete && <button onClick={() => void continueInChat()}>Continue in chat</button>}
            <button onClick={() => setLayout((current) => (current === "tree" ? "list" : "tree"))}>{layout === "tree" ? "List layout" : "Tree layout"}</button>
            <button onClick={() => setEditor({ type: "checkpoint" })} disabled={!currentStep || saving}>Checkpoint</button>
            {!complete && <button onClick={() => setEditor({ type: "export" })} disabled={saving}>Export to memory</button>}
          </div>
        </>}
        {graphReady && reasoning && view === "compare" && <Comparison steps={steps} edges={edges}
          decision={process?.decision} inspect={id => void inspect(id)}/>}
        <div className={`canvas ${view === "compare" && reasoning ? "overview" : ""} ${view === "steps" && reasoning ? "sequence" : ""}`}>
          {!graphReady || !entries.length ? <div className="empty-state">
            <span className="empty-mark" aria-hidden="true"><i/><i/><i/></span>
            <h3>{loadingGraph ? "Opening graph…" : !ready && !error ? "Connecting to Think…" : graphReady ? "This graph is empty" : mode === "memory" ? "Open a graph" : "Open a reasoning run"}</h3>
            {ready && !loadingGraph && <p>{graphReady ? "Add a node, a memory, or a source document." : mode === "memory" ? "Choose a saved graph or create a new one." : "Choose a run or start one to record and explore its steps."}</p>}
          </div> : view === "steps" && reasoning
            ? <StepList entries={steps} current={currentStep?.id} selected={selected} onEntry={(id) => void inspect(id)}/>
            : <GraphCanvas key={`${graph.id}/${view}/${layoutVersion}`} entries={entries} relationships={edges}
              layout={layout} reasoning={reasoning} selectedEntry={selected} selectedEdge={selectedEdge?.id}
              editable={!reasoning && !legacy && !saving} onEntry={(id) => void inspect(id)} onEdge={inspectEdge}
              onClear={() => { if (!editor) clearSelection(); }} onLink={(from, to) => setEditor({ type: "relation", from, to })} />}
        </div>
        {graphReady && <footer className="board-footer">
          <div className="legend" aria-label="Graph legend">
            {!reasoning && <><span><i className="type-dot" data-tone="node"/>Node</span><span><i className="type-dot" data-tone="memory"/>Memory</span></>}
            {reasoning && <span><i className="type-dot" data-tone="reason"/>Recorded step</span>}
            <span><i className="type-dot" data-tone="source"/>Source</span>
          </div>
          {(snapshot?.next_offset !== undefined || snapshot?.next_edge_offset !== undefined) && <button className="text-button" disabled={loadingGraph} onClick={() => void nextPage()}>{loadingGraph ? "Loading…" : snapshot?.next_edge_offset !== undefined ? "Load more relationships" : "Load older nodes"}</button>}
          {!!entries.length && <button className="text-button" onClick={() => setLayoutVersion((value) => value + 1)} hidden={view === "steps" && reasoning}>Reset layout</button>}
        </footer>}
      </section>
      <aside ref={inspector} className="inspector" aria-label="Graph inspector">
        {!editor && <button className="close-detail" onClick={clearSelection}>Close details</button>}
        {editor ? <GraphEditor key={`${mode}/${editor.type}/${editor.type === "create" ? JSON.stringify([editor.method, editor.preset, editor.initial]) : ""}`} editor={editor} mode={mode} entries={entries} graphs={graphs}
          methods={methods} sourceGraph={graph?.source_graph} process={process} frontier={resume?.frontier.map((entry) => entry.id) ?? (currentStep ? [currentStep.id] : [])}
          busy={saving} onSave={(operation, arguments_) => void save(operation, arguments_)} onCancel={() => setEditor(undefined)}/>
          : loadingEntry ? <p className="muted" role="status">Reading node…</p>
            : details ? <NodeDetails details={details} entries={entries} passage={passage} loadingPassage={loadingPassage}
              onPassage={(start) => void loadPassage(details.entry.id, start)} onEntry={(id) => void inspect(id)}
              onOpenLink={(url) => void bridge.openLink({ url }).then((result) => { if (result.isError) setError("The host could not open that source link."); }).catch((error: unknown) => setError(errorText(error)))}
              onRevise={!reasoning && !legacy && ["node", "memory"].includes(details.entry.kind) ? () => setEditor({ type: "revision", entry: details.entry }) : undefined}
              onAddStep={reasoning && !complete && details.entry.family === "reason" ? () => setEditor({ type: "step", parent: details.entry.id }) : undefined}/>
              : selectedEdge ? <EdgeDetails edge={selectedEdge} entries={entries} onEntry={(id) => void inspect(id)}/>
                : <div className="inspector-empty"><h2>Inspector</h2><p>Select a node or relationship to see its details.</p>
                  {graphReady && <dl className="metadata"><dt>{reasoning ? "Run ID" : "Graph ID"}</dt><dd><code>{graph.id}</code></dd>
                    {graph.source_graph && <><dt>Source graph</dt><dd><button className="text-button" onClick={() => void openGraph(graph.source_graph!, { switchMode: true })}>{graphs.find((item) => item.id === graph.source_graph)?.title ?? graph.source_graph}</button></dd></>}
                    {graph.method && <><dt>Method</dt><dd>{label(graph.method)}</dd></>}
                  </dl>}
                </div>}
      </aside>
      <GraphChat graph={graphReady ? graph : undefined} runID={runID} selectedEntry={selected} selectedEdge={selectedEdge} open={chatOpen} onToggle={() => setChatOpen((o) => !o)} onEntry={(id) => void inspect(id)} />
      <CommandMenu open={commandMenu} onToggle={() => setCommandMenu((o) => !o)} onCommand={applyCommand} />
    </div>
  </main>;
}

createRoot(document.getElementById("root")!).render(<QueryClientProvider client={queryClient}><ThinkGraph /></QueryClientProvider>);
