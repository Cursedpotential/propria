// Byline: Codex · GPT-6 · 2026-10-28.
import type { ReactNode } from "react";
import { Activity, FileText, Link2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatBytes } from "./source-state";
import { SourceWorkspaceSession } from "./source-workspace-session";
import type { CatalogProvenance, ProfferProposalResource, ProfferSourceObject, ProfferSourcePreview } from "@/lib/shared/types";

/** Read state is independent of returned data: a failed refresh may retain earlier details. */
export interface WorkspaceReadState {
  loading: boolean;
  error: string | null;
  retry: () => void;
}
export interface SourceWorkspaceReads {
  manifest: WorkspaceReadState;
  provenance: WorkspaceReadState;
  runs: WorkspaceReadState;
}

/** Target sections have no invented routes or runtime availability claims.
 * Inputs: none. Output: typed integration inventory for the wider H06 composition.
 * Effects: none. Use when connecting verified adapters; do not render these as working modules.
 */
export const SOURCE_WORKSPACE_TARGETS = [
  { kind: "source", title: "Source Package / Original", integration: "existing-source-panel" },
  { kind: "metadata", title: "Metadata", integration: "existing-source-panel" },
  { kind: "provenance", title: "Provenance", integration: "existing-source-panel" },
  { kind: "viewer", title: "Conversation / Viewer", integration: "existing-reader-specific" },
  { kind: "chunks", title: "RAGFlow Chunks", integration: "adapter-required" },
  { kind: "timeline", title: "Timesketch Timeline", integration: "adapter-required" },
  { kind: "claims", title: "Claims & Knowledge", integration: "adapter-required" },
  { kind: "graph", title: "Graph Relationships", integration: "adapter-required" },
  { kind: "workflow", title: "Processing / Workflow", integration: "existing-source-panel" },
  { kind: "files", title: "SurrealFS Files", integration: "adapter-required" },
  { kind: "catalog", title: "Dremio Catalog", integration: "adapter-required" },
  { kind: "brain", title: "INITE Brain", integration: "adapter-required" },
  { kind: "investigation", title: "Synapse / Taro Investigation", integration: "adapter-required" },
] as const;

/** Bind UI state to the selected source, listing observation and actual inspection version.
 * Inputs: selected object and returned inspection. Output: collision-safe React session key.
 * Effects: none. Never substitutes an object path or ETag for an absent provider version.
 */
export function sourceWorkspaceKey(object: ProfferSourceObject, inspection: ProfferSourcePreview | null): string {
  return JSON.stringify([object.source_ref, object.etag ?? null, object.byte_length,
    inspection?.root_id ?? null, inspection?.matter_mode ?? null, inspection?.source_ref ?? null,
    inspection?.provider_version_id ?? null, inspection?.etag ?? null]);
}

/** Show a query's loading/error state without collapsing failure into a successful empty result.
 * Input: query state and label. Output: independent notice/retry. Effects: explicit retry callback only.
 */
export function WorkspaceReadNotice({ state, label }: { state?: WorkspaceReadState; label: string }) {
  if (!state) return null;
  return <>
    {state.loading && <p role="status" className="text-xs text-slate-400">Loading {label}…</p>}
    {state.error && <div role="alert" className="space-y-2 text-xs text-rose-300">
      <p>{label} unavailable: {state.error}</p>
      <Button size="sm" variant="outline" disabled={state.loading} onClick={state.retry}>Retry {label}</Button>
    </div>}
  </>;
}

/** Compose real selected-source summaries with complete retained original, metadata and workflow panels.
 * Inputs: existing returned source DTOs, independent query states, current controls and full panels.
 * Output: compact Unit Workspace. Effects: existing link/retry/control actions only; no new API calls.
 * Choose for Sources selection; wider donor tools require their actual scoped adapters first.
 */
export function SourceWorkspaceOverview({ object, inspection, inspectionState, provenance, reads, runs,
  original, metadata, workflow, handler, originalActions, status, packageWorkspace }: {
  object: ProfferSourceObject;
  inspection: ProfferSourcePreview | null;
  inspectionState: WorkspaceReadState;
  provenance: CatalogProvenance | null;
  reads?: SourceWorkspaceReads;
  runs: readonly ProfferProposalResource[];
  original: ReactNode; metadata: ReactNode; workflow: ReactNode;
  handler: ReactNode; originalActions: ReactNode; status: ReactNode;
  packageWorkspace?: ReactNode;
}) {
  const latest = runs[0];
  return <div className="dark min-h-0 flex-1 overflow-auto bg-[#11151b] text-slate-100 [--primary:#7dd3fc] [--primary-foreground:#082f49] [--background:#11151b] [--foreground:#f1f5f9] [--border:#334155] [--muted:#1e293b] [--muted-foreground:#94a3b8] [--accent:#1e293b] [--accent-foreground:#f1f5f9] [--ring:#38bdf8]"
    data-source-workspace-pin={sourceWorkspaceKey(object, inspection)}>
    <header className="space-y-1 border-b border-slate-700/70 px-3 py-3">
      <h2 className="text-base font-semibold">Unit Workspace</h2>
      <p className="break-all text-xs text-slate-300">{object.name}</p>
      {status}
    </header>
    <SourceWorkspaceSession panels={[
      { id: "original", title: "Source Package / Original", icon: <FileText className="h-4 w-4" />, content: original,
        summary: <>
          <p className="font-medium">{inspection?.content_type || object.media_type || object.file_kind} · {formatBytes(object.byte_length)}</p>
          <p className="break-all font-mono text-[10px] text-slate-400">{object.source_ref}</p>
          <WorkspaceReadNotice state={inspectionState} label="source inspection" />
          {!inspection && !inspectionState.loading && !inspectionState.error && <p>Source inspection has not returned.</p>}
          {originalActions}
        </> },
      { id: "metadata", title: "Metadata / Provenance", icon: <Link2 className="h-4 w-4" />, content: metadata,
        summary: <>
          <dl className="space-y-2">
            <div><dt className="text-slate-400">Provider version</dt><dd className="break-all font-mono text-[10px]">{inspection?.provider_version_id ?? "Not supplied"}</dd></div>
            <div><dt className="text-slate-400">ETag</dt><dd className="break-all font-mono text-[10px]">{inspection?.etag ?? object.etag ?? "Not supplied"}</dd></div>
            <div><dt className="text-slate-400">Detected format</dt><dd>{inspection?.parser_preflight.declared_format || "Not inspected"}</dd></div>
          </dl>
          <WorkspaceReadNotice state={reads?.provenance} label="catalog provenance" />
          {provenance && <p>{provenance.occurrences.toLocaleString()} catalog occurrence(s){provenance.items_truncated ? " · partial listing" : ""}</p>}
          {!provenance && !reads?.provenance.loading && !reads?.provenance.error && <p className="text-slate-400">Catalog provenance has not returned.</p>}
        </> },
      { id: "workflow", title: "Processing / Workflow", icon: <Activity className="h-4 w-4" />, content: workflow,
        summary: <>
          <WorkspaceReadNotice state={reads?.runs} label="processing history" />
          {latest ? <p>Latest matching receipt: <strong>{latest.lifecycle.replaceAll("_", " ")}</strong></p>
            : !reads?.runs.loading && !reads?.runs.error && <p className="text-slate-400">{inspection?.provider_version_id ? "No matching run in returned history." : "Provider version unavailable; history cannot be matched."}</p>}
          {handler}
        </> },
    ]} />
    {packageWorkspace && <div className="px-3 pb-3">{packageWorkspace}</div>}
  </div>;
}
