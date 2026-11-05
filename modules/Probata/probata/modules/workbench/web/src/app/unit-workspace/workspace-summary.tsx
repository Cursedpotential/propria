import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useSourcesCounts } from "@/components/sources/use-sources-counts";
import { contextSourceTitle } from "@/components/context/context-source-metadata";
import { readContextRecords, type ContextSelection, type ContextSourceEnvelope } from "@/lib/context-reader-client";
import { packageProcessParam, readContainerWorkflow, readPackageProcess, runIsOpen } from "@/lib/intake-client";
import type { PreviewSelection } from "@/lib/source-message-preview-client";
import { readWorkspaceChunks } from "./chunk-data";
import type { WorkspaceNativeLocation, WorkspaceSection } from "./workspace-state";

export interface WorkspaceSummaryProps {
  section: WorkspaceSection;
  native: WorkspaceNativeLocation;
  selection: ContextSelection | null;
  source?: ContextSourceEnvelope;
  sourcePending: boolean;
  sourceError?: Error | null;
  raw: PreviewSelection | null;
  handle: string;
  params: URLSearchParams;
  knowledgeView: "proposed" | "completed";
  onKnowledgeView: (view: "proposed" | "completed") => void;
}

/** Render a compact label/value group without hiding full source identifiers from assistive technology. */
export function SummaryFields({ fields }: { fields: Array<[string, ReactNode]> }) {
  return <dl className="pw-field-list">{fields.map(([label, value]) => <div key={label} className="pw-field-row">
    <dt className="pw-field-label">{label}</dt><dd className="pw-field-value" title={typeof value === "string" ? value : undefined}>{value}</dd>
  </div>)}</dl>;
}

/** Show an explicit missing/loading/error state; this component never invents sample records. */
export function SummaryState({ title, children, error = false }: { title: string; children: ReactNode; error?: boolean }) {
  return <div className="pw-summary"><p className={`pw-status${error ? " pw-status--error" : ""}`}>{title}</p>
    <p className="pw-summary-description" role={error ? "alert" : undefined}>{children}</p></div>;
}

function nativeValue(source: ContextSourceEnvelope | undefined, keys: string[]): string | undefined {
  for (const key of keys) {
    const value = source?.source.metadata[key];
    if (typeof value === "string" && value.trim()) return value;
    if (typeof value === "number" && Number.isFinite(value)) return value.toLocaleString();
  }
  return undefined;
}

function count(value: number | null | undefined): string {
  return value === undefined ? "Loading…" : value === null ? "Unavailable" : value.toLocaleString();
}

function sourceTitle(source: ContextSourceEnvelope | undefined, fallback = "Selected source"): string {
  return contextSourceTitle(source, source?.source.source_ref.split("/").at(-1) || fallback);
}

function readableLabel(value: string): string {
  const labels: Record<string, string> = { ai_conversation: "AI conversation", human_messaging: "Human messages", geodata: "Geo data" };
  return labels[value] || value.replaceAll("_", " ").replace(/^\w/, letter => letter.toUpperCase());
}

/** Read the existing global Sources counts with their actual units; neither count implies processing or placement. */
function SourcesSummary({ source, selection, raw, handle, params }: WorkspaceSummaryProps) {
  const counts = useSourcesCounts();
  const selected = !!(selection || raw || handle || params.get("context_unit") || params.get("unit"));
  const title = sourceTitle(source, raw?.key.split("/").at(-1) || (selected ? "Selected package" : "Browse the source catalog"));
  return <div className="pw-summary">
    <p className="pw-summary-title">{title}</p>
    <p className="pw-summary-description">{selected ? "Source selection is retained while you inspect its contents and processing." : "Find files and organize container or package membership before processing."}</p>
    {selected && <SummaryFields fields={[
      ["Source type", source ? readableLabel(source.source.source_kind) : raw ? "Human message backup" : "Not yet loaded"],
      ["Membership", source ? readableLabel(source.catalog.membership_state) : "Status not loaded"],
      ["Placement", "Status not loaded"],
    ]} />}
    <div className="pw-metric-grid" aria-label="Current source inventory">
      <div className="pw-metric"><strong>{count(counts.proposed)}</strong><span>Working containers</span></div>
      <div className="pw-metric"><strong>{count(counts.accepted)}</strong><span>Cataloged units</span></div>
      {raw && <div className="pw-metric"><strong>{raw.byte_length.toLocaleString()}</strong><span>Original bytes</span></div>}
    </div>
    <p className="pw-summary-note">Inventory counts cover the current Sources catalog. Acceptance and physical placement are separate.</p>
  </div>;
}

/** Present a small page of retained native records, never a count inferred from the preview length. */
function RecordSummary({ domain, selection, source, raw }: WorkspaceSummaryProps & { domain: "messages" | "context" }) {
  const applicable = domain === "context" ? source?.source.source_kind === "ai_conversation" : source?.source.source_kind === "human_messaging";
  const preview = useQuery({
    queryKey: ["workspace-record-preview", selection?.unit_id, selection?.occurrence_id, selection?.version_id, selection?.generation_id],
    queryFn: ({ signal }) => readContextRecords(selection!, -1, 3, signal),
    enabled: applicable && !!selection?.generation_id, retry: false, staleTime: 30_000,
  });
  if (domain === "messages" && raw) return <div className="pw-summary">
    <p className="pw-status">Original selected</p><p className="pw-summary-title">{raw.key.split("/").at(-1)}</p>
    <p className="pw-summary-description">Open Messages to read the bounded preview from this exact original version.</p>
    <SummaryFields fields={[["Source", "Human message backup"], ["Retained processing", "Status not loaded"], ["Original bytes", raw.byte_length.toLocaleString()]]} />
  </div>;
  if (!applicable) return <SummaryState title={source ? "Different source type" : "No source selected"}>
    {domain === "messages" ? "Select a human conversation or message backup to read its messages and attachments. AI conversations have their own Context view."
      : "Select an AI conversation to read its native roles, created works and reference documents."}
  </SummaryState>;
  return <div className="pw-summary">
    <p className="pw-status">{domain === "context" ? "AI context" : "Human communications"}</p>
    <p className="pw-summary-title">{sourceTitle(source)}</p>
    {!selection?.generation_id ? <p className="pw-summary-description">No retained generation is selected. Open the reader to inspect the original source.</p>
      : preview.isPending ? <p className="pw-summary-description" role="status">Reading a source-linked preview…</p>
        : preview.isError ? <p className="pw-summary-description" role="alert">{preview.error.message}</p>
          : <>
            {preview.data?.warnings?.length ? <p className="pw-summary-note" role="status">{preview.data.warnings.join(" ")}</p> : null}
            <div className="pw-preview-list">{preview.data?.items.map(record => <article className="pw-record-preview" key={record.native_id + record.ordinal}>
              <div className="pw-record-meta"><strong>{record.role || record.kind}</strong><span>{record.occurred_at || record.raw_time || `Record ${record.ordinal}`}</span></div>
              <p className="pw-record-body">{record.content?.slice(0, 220) || "No text body in this record"}{record.content && record.content.length > 220 ? "…" : ""}</p>
            </article>)}</div>
            {!preview.data?.items.length && <p className="pw-summary-description">This generation returned no records.</p>}
            <p className="pw-summary-note">First {preview.data?.items.length ?? 0} retained records shown{typeof preview.data?.next_after_ordinal === "number" ? "; more available in the reader" : ""}. Native roles and source positions are preserved.</p>
          </>}
    {domain === "context" && <p className="pw-summary-note">Created works can serve as references while retaining their AI-conversation origin.</p>}
  </div>;
}

/** Summarize actual retained chunks independently of the still-unbound proposed-chunk preview. */
function KnowledgeSummary({ handle, selection, knowledgeView, onKnowledgeView }: WorkspaceSummaryProps) {
  const completed = useQuery({ queryKey: ["workspace-chunk-summary", handle], queryFn: ({ signal }) => readWorkspaceChunks(handle, "", signal),
    enabled: !!handle && !selection, retry: false, staleTime: 30_000 });
  const inventory = completed.data?.sections.find(section => section.id === "chunks");
  return <div className="pw-summary">
    <div className="pw-summary-tabs" role="group" aria-label="Knowledge summary view">
      {(["proposed", "completed"] as const).map(view => <button type="button" key={view} aria-pressed={knowledgeView === view} onClick={() => onKnowledgeView(view)}>{view === "proposed" ? "Proposed" : "Completed"}</button>)}
    </div>
    {knowledgeView === "proposed" ? <><p className="pw-status">Preview unavailable</p><p className="pw-summary-description">No proposed chunking preview is available for this source. Choose Completed to inspect existing results.</p></>
      : completed.isError ? <p role="alert" className="pw-summary-description">{completed.error.message}</p>
        : completed.isFetching && !completed.data ? <p role="status" className="pw-summary-description">Reading retained output…</p>
          : completed.data ? <>
            <SummaryFields fields={[["Chunks", typeof inventory?.count === "number" ? inventory.count.toLocaleString() : "Count unavailable"], ["Output revision", String(completed.data.revision)]]} />
            <p className="pw-summary-description">{inventory?.available ? "Open completed results to inspect passages and their source spans." : inventory?.reason || "No chunk output is available for this source."}</p>
          </> : <p className="pw-summary-description">{selection ? selection.generation_id
            ? "A retained generation is selected. Its chunks and created works have not been loaded."
            : "No retained processing generation is selected. Open Sources to inspect this source's processing state."
            : "Select a processed package to inspect its retained chunks and created works."}</p>}
    <p className="pw-summary-note">{knowledgeView === "proposed" ? `Completed: ${completed.data ? `output revision ${completed.data.revision}` : "status not loaded"}.` : "Proposed: preview unavailable."} Retrieval scores are specific to a query, not evidence strength.</p>
  </div>;
}

/** Poll only the URL's explicit existing run; compact summaries contain no process, retry or acceptance commands. */
function WorkflowSummary({ params }: WorkspaceSummaryProps) {
  const packageId = params.get("context_unit") || params.get("unit") || "";
  const workflowId = packageId ? params.get(packageProcessParam(packageId)) || "" : "";
  const containerId = params.get("container") || "";
  const markId = params.get("mark_wf") || "";
  const process = useQuery({ queryKey: ["workspace-process-summary", packageId, workflowId],
    queryFn: ({ signal }) => readPackageProcess(packageId, workflowId, signal), enabled: !!packageId && !!workflowId, retry: false,
    refetchInterval: query => runIsOpen(query.state.data?.state) ? 5000 : false });
  const marking = useQuery({ queryKey: ["workspace-mark-summary", containerId, markId],
    queryFn: ({ signal }) => readContainerWorkflow(containerId, markId, signal), enabled: !!containerId && !!markId, retry: false,
    refetchInterval: query => runIsOpen(query.state.data?.state) ? 5000 : false });
  const selected = workflowId || markId;
  const status = workflowId ? process : marking;
  return <div className="pw-summary">
    <p className="pw-status">{!selected ? "No run selected" : status.isError ? "Status unavailable" : status.isPending ? "Reading run…" : status.data?.state || "Status unknown"}</p>
    {!selected ? <p className="pw-summary-description">Open Activity &amp; Workflow to inspect or start supported processing for the selected package. An absent run in this view does not mean the source was never processed.</p>
      : status.isError ? <p role="alert" className="pw-summary-description">{status.error.message}</p>
        : <>
          <SummaryFields fields={[["Operation", workflowId ? "Package processing" : "Container marking"], ["Run", selected]]} />
          {process.data && <ul className="pw-lineage-list">{process.data.members.slice(0, 3).map(member => <li key={`${member.path}:${member.b2_version}`}><strong>{member.path.split("/").at(-1)}</strong><span>{member.error || member.step}</span></li>)}</ul>}
          {marking.data && !workflowId && <ul className="pw-lineage-list">{marking.data.steps.slice(-3).map(step => <li key={step.name}><strong>{step.name}</strong><span>{step.state}</span></li>)}</ul>}
          {status.dataUpdatedAt > 0 && <p className="pw-summary-note">As of {new Date(status.dataUpdatedAt).toLocaleTimeString()}. Processing state is separate from review.</p>}
        </>}
  </div>;
}

/** Render domain-specific read-only information from current contracts, with unavailable states kept distinct from zero. */
export function WorkspaceSummary(props: WorkspaceSummaryProps) {
  const { section, native, selection, source, raw, sourcePending, sourceError } = props;
  if (native.kind === "invalid") return <SummaryState title="Selection unavailable" error>{native.message}</SummaryState>;
  if (native.kind === "selected" && ["package", "metadata", "provenance", "viewer", "context", "chunks", "workflow"].includes(section)) return <NativeSummary {...props} />;
  if (section === "package") return <SourcesSummary {...props} />;
  if (section === "workflow") return <WorkflowSummary {...props} />;
  if (section === "chunks") return <KnowledgeSummary {...props} />;
  if (selection && sourceError && ["metadata", "provenance", "viewer", "context"].includes(section)) return <SummaryState title="Source unavailable" error>{sourceError.message}</SummaryState>;
  if (selection && sourcePending && ["metadata", "provenance", "viewer", "context"].includes(section)) return <SummaryState title="Reading selected source…">The source identity and revision are retained while metadata loads.</SummaryState>;
  if (section === "viewer") return <RecordSummary {...props} domain="messages" />;
  if (section === "context") return <RecordSummary {...props} domain="context" />;
  if (section === "metadata") return <div className="pw-summary"><SummaryFields fields={[
    ["Source type", source ? readableLabel(source.source.source_kind) : raw ? "Human message backup" : "No source selected"],
    ["Platform / provider", nativeValue(source, ["platform", "provider", "export_platform"]) || "Not supplied"],
    [source?.source.provider_version_id || raw?.provider_version_id ? "Original version" : "Catalog version", source?.source.provider_version_id || raw?.provider_version_id || selection?.version_id || "No version selected"],
    ["Acquired", source?.source.acquired_at || source?.source.raw_acquired_at || "Not supplied"],
    ["Metadata state", source ? readableLabel(source.catalog.metadata_state) : "Not loaded"],
    ["Unresolved fields", source ? source.catalog.missing_metadata.map(readableLabel).join(", ") || "None recorded" : "Not loaded"],
  ]} /><p className="pw-summary-note">Original source fields remain separate from shared annotations.</p></div>;
  if (section === "provenance") return <div className="pw-summary"><SummaryFields fields={[
    ["Original locator", source?.source.source_ref || raw?.source_ref || "No source selected"],
    [selection ? "Catalog version" : "Original version", selection?.version_id || raw?.provider_version_id || "Not selected"],
    ["Generation", selection?.generation_id || "No generation selected"],
    ["Catalog revision", source ? String(source.catalog.revision) : "Not loaded"],
  ]} /><p className="pw-summary-note">Exact source and version links are retained. Verification and placement status are not inferred.</p></div>;
  const unavailable: Partial<Record<WorkspaceSection, { title: string; fields: Array<[string, string]>; note: string }>> = {
    timeline: { title: "Event summary not loaded", fields: [["Events", "Count unavailable"], ["Time range", "Not loaded"], ["Timezone", "Source-dependent"]], note: "Source-linked events and time uncertainty appear when a timeline is available." },
    geo: { title: "Geo summary not loaded", fields: [["Recorded points", "Count unavailable"], ["Derived paths", "Count unavailable"], ["Visits", "Count unavailable"]], note: "Points, paths and visits retain distinct source and processing definitions." },
    graph: { title: "Relationship summary not loaded", fields: [["Entities", "Count unavailable"], ["Relationships", "Count unavailable"], ["Source scope", native.kind === "selected" ? "ChatGPT context" : source ? sourceTitle(source) : "No source selected"]], note: "Each relationship needs its assertion, source and uncertainty; no graph is inferred from this selection." },
    claims: { title: "Analysis summary not loaded", fields: [["Working claims", "Count unavailable"], ["Conflicts / gaps", "Not loaded"], ["Review state", "Not loaded"]], note: "Working assertions, contrary material and open questions remain linked to their sources." },
    media: { title: "Media summary not loaded", fields: [["Recordings", "Count unavailable"], ["Transcript coverage", "Not loaded"], ["Duration", "Unavailable"]], note: "Original recordings, generated transcripts and corrected transcripts remain separate." },
  };
  const empty = unavailable[section];
  return empty ? <div className="pw-summary"><p className="pw-status">{empty.title}</p><SummaryFields fields={empty.fields} /><p className="pw-summary-note">{empty.note}</p></div> : null;
}

/** Native return pins describe reader identity and position, not source metadata or processing completion. */
function NativeSummary({ section, native, knowledgeView, onKnowledgeView }: WorkspaceSummaryProps) {
  if (native.kind !== "selected") return null;
  const pin = native.selection;
  const identity: Array<[string, ReactNode]> = [["Unit", pin.unitId], ["Member", pin.memberId], ["Generation", pin.generationId]];
  if (section === "context") {
    const position: Array<[string, ReactNode]> = [];
    if (pin.conversationIndex !== undefined) position.push(["Conversation position", String(pin.conversationIndex + 1)]);
    if (pin.branchHead !== undefined) position.push(["Branch", pin.branchHead || "All mapping nodes"]);
    if (pin.messageNode !== undefined) position.push(["Message node", pin.messageNode]);
    if (pin.mode !== undefined) position.push(["View", { original: "Original", ingested: "Readable", "side-by-side": "Twin" }[pin.mode]]);
    return <div className="pw-summary"><p className="pw-status">AI context</p><p className="pw-summary-title">ChatGPT context</p><SummaryFields fields={position} /><p className="pw-summary-note">Open Context to resume this selection. Exact source and generation identifiers remain in Provenance.</p></div>;
  }
  if (section === "package") return <div className="pw-summary"><p className="pw-summary-title">ChatGPT context selected</p><SummaryFields fields={identity} /><p className="pw-summary-note">Membership, physical placement and catalog status have not been loaded for this selection.</p></div>;
  if (section === "metadata") return <div className="pw-summary"><SummaryFields fields={[["Reader", "ChatGPT context"], ["Source filename", "Not loaded"], ["Source metadata", "Not loaded"], ["Catalog status", "Not loaded"]]} /><p className="pw-summary-note">Open Context to read this exact selection; these reader pins do not supply source metadata.</p></div>;
  if (section === "provenance") return <div className="pw-summary"><SummaryFields fields={[...identity, ["Original locator", "Not loaded"], ["Original version", "Not loaded"]]} /><p className="pw-summary-note">The reader selection preserves this generation identifier. Source verification status has not been loaded.</p></div>;
  if (section === "viewer") return <SummaryState title="AI context selected">Open Context for this ChatGPT selection. Messages reads human communications.</SummaryState>;
  if (section === "workflow") return <SummaryState title="Processing status unavailable">The selected reader generation does not establish the status of a processing run. Open Context to inspect its available content.</SummaryState>;
  return <div className="pw-summary"><div className="pw-summary-tabs" role="group" aria-label="Knowledge summary view">{(["proposed", "completed"] as const).map(view => <button type="button" key={view} aria-pressed={knowledgeView === view} onClick={() => onKnowledgeView(view)}>{view === "proposed" ? "Proposed" : "Completed"}</button>)}</div><p className="pw-status">{knowledgeView === "proposed" ? "Preview unavailable" : "Inventory unavailable"}</p><p className="pw-summary-description">{knowledgeView === "proposed" ? "No proposed chunking preview is available for this selection." : "The selected reader generation does not supply a chunk or created-work inventory."}</p><p className="pw-summary-note">{knowledgeView === "proposed" ? "Completed: inventory not loaded." : "Proposed: preview unavailable."} Open Context to inspect the retained conversation.</p></div>;
}
