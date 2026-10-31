/** Dataset workspace entry; starts exclusively from the empty native dataset registry.
 * Inputs: dataset/view/document/chunk URL parameters. Output: dataset workflows.
 * Effects: scoped API calls through child views; no historical catalog fallback.
 */
import { useState } from "react";
import { QueryClientProvider, useQuery } from "@tanstack/react-query";
import { Activity, ArrowLeft, BookOpen, Database, FileText, Layers, Plus, Search, Settings2, Tags } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { queryClient } from "@/lib/query-client";
import { useOperatingMode } from "@/lib/fixed-case-context";
import { AppLink, useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { datasetsClient } from "@/lib/datasets-client";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { Empty, Field, FormDialog, More, RequestError, dateText, useDatasetAction, useDatasetPages } from "./shared";
import { DocumentsView } from "./documents";
import { ChunksView } from "./chunks";
import { SettingsView, MetadataView } from "./settings";
import { ArtifactsView, LogsView, RetrievalView } from "./analysis";
import "./datasets.css";

const sections = [ { id: "documents", label: "Files", icon: FileText }, { id: "chunks", label: "Chunks", icon: Layers }, { id: "metadata", label: "Metadata", icon: Tags }, { id: "retrieval", label: "Retrieval testing", icon: Search }, { id: "artifacts", label: "Artifacts", icon: BookOpen }, { id: "logs", label: "Logs", icon: Activity }, { id: "settings", label: "Configuration", icon: Settings2 } ];

/** Whether the retained curation panels have a live backend. The standalone `/api/datasets`
 * backend was removed (owner ADR-0101: a dataset is not a separate object), so this stays
 * false until the panels are rewired to the canonical unit path.
 */
const CURATION_BACKEND_CONNECTED: boolean = false;

/** Show the retained RAGFlow-style curation panels, or an explicit not-connected state.
 * Inputs: none. Output: the panels when a backend is connected, otherwise an honest notice.
 * Effects: none while not connected; no request is sent to the removed `/api/datasets` routes.
 */
export function DatasetPanels() {
  const mode = useOperatingMode();
  if (!CURATION_BACKEND_CONNECTED) return <p role="status" className="p-4 text-sm">Not connected: pending rewiring to the canonical unit path (ADR-0101). The curation panels are retained, but no standalone dataset backend exists, so nothing is loaded or saved here.</p>;
  return mode === "LIVE" ? <QueryClientProvider client={queryClient}><DatasetWorkspace /></QueryClientProvider> : <p role="alert" className="p-4 text-sm">Collection operations require the unavailable Dev isolation lifecycle. The selected mode and case identity were not changed.</p>;
}

/** Keep complete dataset/document/chunk identity in navigable URL state. */
function DatasetWorkspace() {
  const params = useBrowserSearchParams(); const navigate = useAppNavigate();
  const datasetId = params.get("dataset") || ""; const view = params.get("view") || "documents";
  const documentId = params.get("document") || ""; const chunkId = params.get("chunk") || "";
  const dataset = useQuery({ queryKey: ["datasets", datasetId], queryFn: ({ signal }) => datasetsClient.get(datasetId, signal), enabled: !!datasetId, refetchInterval: 5000 });
  function go(next: string, doc?: string, chunk?: string, pin?: { generationId: string; chunkRevision?: number }) {
    const changes: Record<string, string | null | undefined> = { dataset: datasetId, view: next, document: doc || null, chunk: chunk || null, chunk_generation: pin?.generationId || null, chunk_revision: pin?.chunkRevision === undefined ? null : String(pin.chunkRevision) };
    void navigate.push(intakeWorkspaceHref(params, changes));
  }
  if (!datasetId) return <DatasetList />;
  const record = dataset.data;
  return <div className="ds-app"><header className="ds-top"><AppLink href={intakeWorkspaceHref(params, { view: "datasets", dataset: null, document: null, chunk: null, chunk_generation: null, chunk_revision: null })} className="ds-back"><ArrowLeft size={18} />Datasets</AppLink><span className="ds-top-divider" /><Database size={19} /><strong>{record?.name || "Dataset"}</strong>{record && <span className="ds-revision">Revision {record.revision}</span>}<AppLink className="ds-workspace-link" href={intakeWorkspaceHref(params, { view: "units" })}>Workspace</AppLink></header><div className="ds-workspace"><aside className="ds-sidebar"><div className="ds-dataset-title"><div className="ds-avatar"><Database size={25} /></div><h1>{record?.name || "Loading dataset"}</h1><p>{record?.description || "Documents and source-linked knowledge"}</p></div><nav aria-label="Dataset sections">{sections.map(({ id, label, icon: Icon }) => <button key={id} aria-current={view === id ? "page" : undefined} onClick={() => go(id)}><Icon size={17} />{label}{record && id in record.counts && <span>{record.counts[id as keyof typeof record.counts]}</span>}</button>)}</nav>{record && <div className="ds-sidebar-foot"><span>{record.counts.documents} files</span><span>{record.counts.chunks} chunks</span><small>Updated {dateText(record.updated_at)}</small></div>}</aside><main className="ds-content"><RequestError error={dataset.error} retry={() => void dataset.refetch()} />{dataset.isPending ? <Empty title="Loading dataset…" busy /> : record ? record.status === "deleted" ? <Empty title="This dataset was removed"><AppLink href={intakeWorkspaceHref(params, { view: "datasets", dataset: null, document: null, chunk: null, chunk_generation: null, chunk_revision: null })}>Return to datasets</AppLink></Empty> : <div key={`${datasetId}:${view}:${documentId}:${chunkId}`}>
    {view === "documents" && <DocumentsView dataset={record} onNavigate={go} canonicalMode />}
    {view === "chunks" && <ChunksView dataset={record} documentId={documentId} initialChunkId={chunkId} initialGeneration={params.get("chunk_generation") || (!params.has("context_unit") ? params.get("generation") || undefined : undefined)} initialRevision={params.has("chunk_revision") ? Number(params.get("chunk_revision")) : undefined} onNavigate={go} />}
    {view === "metadata" && <MetadataView dataset={record} onNavigate={go} />}
    {view === "settings" && <SettingsView dataset={record} onNavigate={go} />}
    {view === "retrieval" && <RetrievalView dataset={record} onNavigate={go} />}
    {view === "artifacts" && <ArtifactsView dataset={record} onNavigate={go} />}
    {view === "logs" && <LogsView dataset={record} onNavigate={go} />}
    {!sections.some((section) => section.id === view) && <Empty title="Unknown dataset section"><Button onClick={() => go("documents")}>Open files</Button></Empty>}
  </div> : null}</main></div></div>;
}

/** List only actual native datasets; creating a dataset does not import historical material. */
function DatasetList() {
  const data = useDatasetPages(["datasets", "list"], (cursor, signal) => datasetsClient.list(cursor, signal));
  const params = useBrowserSearchParams(); 
  const [filter, setFilter] = useState(""); const [creating, setCreating] = useState(false); const action = useDatasetAction(); const navigate = useAppNavigate();
  const items = data.data?.pages.flatMap((page) => page.items).filter((item) => item.status !== "deleted") || [];
  const visible = items.filter((item) => `${item.name} ${item.description}`.toLocaleLowerCase().includes(filter.toLocaleLowerCase()));
  return <div className="ds-app ds-list-page"><header className="ds-top"><AppLink href={intakeWorkspaceHref(params, { view: "units" })} className="ds-back"><ArrowLeft size={18} />Workspace</AppLink><span className="ds-top-divider" /><Database size={19} /><strong>Datasets</strong></header><main className="ds-list-main"><div className="ds-heading"><div><h1>Datasets</h1><p>Organize canonical Intake sources and curate their retained passages.</p></div><Button onClick={() => setCreating(true)}><Plus size={16} />Create dataset</Button></div><div className="ds-toolbar"><div className="ds-search"><Search size={17} /><Input aria-label="Search loaded datasets" placeholder="Find a dataset…" value={filter} onChange={(event) => setFilter(event.target.value)} /></div><span>{items.length} loaded</span></div><RequestError error={data.error} retry={() => void data.refetch()} />{data.isPending ? <Empty title="Loading datasets…" busy /> : !visible.length ? <Empty title={filter ? "No matching datasets" : "Your first dataset starts here"}><p>{filter ? "Try another name or load more datasets." : "Create a collection, choose its canonical sources in Intake, then inspect retained chunks and retrieval results."}</p>{!filter && <Button onClick={() => setCreating(true)}><Plus size={16} />Create dataset</Button>}</Empty> : <div className="ds-dataset-grid">{visible.map((item) => <AppLink className="ds-dataset-card" href={intakeWorkspaceHref(params, { dataset: item.id, view: "documents", document: null, chunk: null, chunk_generation: null, chunk_revision: null })} key={item.id}><div className="ds-avatar"><Database size={23} /></div><h2>{item.name}</h2><p>{item.description || "No description"}</p><div className="ds-card-counts"><span><FileText size={15} />{item.counts.documents} files</span><span><Layers size={15} />{item.counts.chunks} chunks</span></div><small>Created {dateText(item.created_at)}</small></AppLink>)}</div>}<More more={data.hasNextPage} busy={data.isFetchingNextPage} load={() => void data.fetchNextPage()} /></main>{creating && <FormDialog title="Create dataset" description="Start an empty collection. Choose its sources in Intake; original unit and version identities remain canonical." pending={action.pending} error={action.error} onClose={() => setCreating(false)} submit="Create dataset" onSubmit={(event) => { event.preventDefault(); const form = new FormData(event.currentTarget); void action.run(async () => { const created = await datasetsClient.create({ name: String(form.get("name")).trim(), description: String(form.get("description")).trim() }); void navigate.push(intakeWorkspaceHref(params, { dataset: created.id, view: "settings", attach: null })); }, () => setCreating(false)); }}><Field label="Name"><Input name="name" required autoFocus maxLength={200} /></Field><Field label="Description"><Textarea name="description" rows={3} placeholder="What belongs in this collection?" /></Field></FormDialog>}</div>;
}
