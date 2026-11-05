/** Unified Propria workspace. Empty sections never imply a processing result.
 * Inputs: browser navigation and section selection. Output: the selected-unit shell.
 * Effects: updates the active section only; source operations use existing routes.
 */
import { useState } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { Activity, Box, Braces, ChevronLeft, ChevronRight, Clock3, FileText, FolderOpen, GitBranch, Home, Layers3, Lightbulb, Link2, Search, Settings2, ShieldCheck } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { AppLink, useAppNavigate, useBrowserSearchParams, useCurrentPath } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { queryClient } from "@/lib/query-client";
import { WorkspaceChunkReader } from "./chunk-reader";
import { UnitIntakeWorkspace } from "@/components/units/unit-intake-workspace";
import { UnitProcessProgress } from "@/components/units/unit-process-progress";
import { ContextMessageReader } from "@/components/context/context-message-reader";
import { ContextSourceMetadataCard } from "@/components/context/context-source-metadata";
import { contextSelectionFromParams } from "@/lib/context-reader-client";
import { CatalogMode } from "@/components/catalog/catalog-mode";
import { IntakeMode, IntakeToolbar } from "@/components/studio/intake-mode";
import { useSourcesLive } from "@/components/studio/use-sources-live";
import { SourcesCompactCard, SourcesModule, type SourcesMode } from "@/components/sources/sources-shell";
import "./workspace.css";

/** URL parameters that belong to the open Sources module; any of them deep-links straight into it. */
const SOURCES_PARAMS = ["source_mode", "catalog", "studio_view", "studio_container", "studio_root", "studio_path"] as const;

/** The Sources mode from the URL (`source_mode=intake|catalog`); Intake is the default. The mode is always written, so a reload or a
 * shared link reopens the module in the same mode. */
function useSourcesMode(): [SourcesMode, (next: SourcesMode) => void] {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const mode: SourcesMode = params.get("source_mode") === "catalog" ? "catalog" : "intake";
  return [mode, (next) => void navigate.replace(intakeWorkspaceHref(params, { source_mode: next }))];
}

/** The collapsed Sources card on the workspace grid (plan D11): counts and Open for each mode. */
function SourcesCard({ onOpen }: { onOpen: () => void }) {
  const [, setMode] = useSourcesMode();
  return <SourcesCompactCard onOpen={(mode) => { setMode(mode); onOpen(); }} />;
}

/** The expanded Sources module (plan D11, owner mockup 2026-11-04): header with the Intake | Catalog tabs over the three-pane frame.
 * Intake is Container Studio on /api/studio (`IntakeMode`, phase C3); Catalog is the Dremio view of accepted containers and packages
 * (`CatalogMode`). While open, one /api/live stream keeps both current (`useSourcesLive`, plan D10).
 */
function SourcesView({ onBack }: { onBack: () => void }) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const [mode, setMode] = useSourcesMode();
  useSourcesLive(true);
  /** Leaving the module drops its URL state, so a reload stays on the workspace grid. */
  const back = () => { void navigate.replace(intakeWorkspaceHref(params, Object.fromEntries(SOURCES_PARAMS.map((key) => [key, null])))); onBack(); };
  return <SourcesModule mode={mode} onMode={setMode} onBack={back} toolbar={mode === "intake" ? <IntakeToolbar /> : undefined}>{mode === "catalog" ? <CatalogMode /> : <IntakeMode showToolbar={false} />}</SourcesModule>;
}

const sections: { id: string; title: string; icon: LucideIcon; empty: string; detail: string }[] = [
  { id: "package", title: "Source Package", icon: Box, empty: "Open a source to begin", detail: "The original package, its files and attachments stay together here." },
  { id: "metadata", title: "Metadata", icon: FileText, empty: "No source selected", detail: "Source type, provider, version and retained file details will appear here." },
  { id: "provenance", title: "Provenance", icon: Link2, empty: "Source history stays with the source", detail: "Exact original locators, versions and processing lineage will appear here." },
  { id: "viewer", title: "Conversation / Viewer", icon: Braces, empty: "Your source content belongs here", detail: "Read conversations, documents and media in the same selected-unit workspace." },
  { id: "chunks", title: "RAGFlow Chunks", icon: Layers3, empty: "No chunks loaded", detail: "Source-linked passages and created works will appear after processing." },
  { id: "timeline", title: "Timeline", icon: Clock3, empty: "No timeline loaded", detail: "Events retain their source, time precision and unresolved alternatives." },
  { id: "claims", title: "Claims & Knowledge", icon: Lightbulb, empty: "No assertions loaded", detail: "Review source-supported assertions, competing accounts and knowledge together." },
  { id: "graph", title: "Graph Relationships", icon: GitBranch, empty: "No graph loaded", detail: "Explore source-linked people, events and relationships without losing your place." },
  { id: "workflow", title: "Activity / Workflow", icon: Activity, empty: "No activity loaded", detail: "Actual processing steps, results and recoverable failures will appear here." },
];

/** Present the screenshot-directed shell with working section expand/return navigation. */
export default function UnitWorkspacePage() {
  return <QueryClientProvider client={queryClient}><SelectedUnitWorkspace /></QueryClientProvider>;
}

/** Keep the native selected package in the URL while expanding the retained chunk reader.
 * Inputs: router query. Output: existing workspace with source-bound chunk reads.
 * Effects: section state only; child readers own their abortable requests.
 */
export function SelectedUnitWorkspace() {
  const params = useBrowserSearchParams();
  const contextSelection = contextSelectionFromParams(params);
  const handle = params.get("package") || params.get("preview_handle") || params.get("resource") || "";
  const requestedView = params.get("view");
  const datasetRoute = useCurrentPath() === "/datasets";
  const requestedSection = requestedView === "units" || params.has("source_selection") || SOURCES_PARAMS.some((key) => params.has(key)) ? "package"
    : requestedView === "reader" ? "viewer"
    : requestedView === "process" ? "workflow"
    : params.has("dataset") || requestedView === "datasets" || datasetRoute ? "chunks" : null;
  const selectionKey = JSON.stringify([handle, params.get("context_unit"), params.get("occurrence"), params.get("version"), params.get("generation"), requestedView, params.get("dataset"), params.get("source_selection")]);
  const initialSection = requestedSection || (handle ? "chunks" : null);
  const [layout, setLayout] = useState<{ handle: string; section: string | null }>(() => ({ handle: selectionKey, section: initialSection }));
  const expanded = layout.handle === selectionKey ? layout.section : initialSection;
  const setExpanded = (section: string | null) => setLayout({ handle: selectionKey, section });
  const active = sections.find((section) => section.id === expanded);
  const reading = expanded === "viewer" && contextSelection;
  return (
    <div className={reading ? "pw-shell pw-reading" : "pw-shell"}>
      <header className="pw-topbar">
        <AppLink href="/workspace" className="pw-brand" aria-label="Propria workspace"><Box size={29} /><span>PROPRIA</span></AppLink>
        <div className="pw-breadcrumb">{reading ? "Source reader" : <>Unit Workspace <span>/</span> <span className="pw-muted">{params.get("context_unit") || params.get("unit") || handle || "No source selected"}</span></>}</div>
        <div className="pw-top-actions"><button className="pw-button" onClick={() => setExpanded("package")}><FolderOpen size={16} /> Open Source</button>{!reading && <><button disabled title="Select a source before reviewing"><ShieldCheck size={16} /> Review</button><button className="pw-export" disabled title="Select source content before exporting">Export</button></>}</div>
      </header>
      <aside className="pw-sidebar" aria-label="Workspace navigation">
        <button className={!expanded ? "pw-nav-active" : ""} onClick={() => setExpanded(null)}><Home size={20} /><span>Workspace</span></button>
        <button className={expanded === "package" ? "pw-nav-active" : ""} onClick={() => setExpanded("package")}><FileText size={20} /><span>Sources</span></button>
        {(["chunks", "timeline", "graph", "claims"] as const).map((id) => {
          const section = sections.find((entry) => entry.id === id)!;
          const Icon = section.icon;
          return <button key={id} className={expanded === id ? "pw-nav-active" : ""} onClick={() => setExpanded(id)}><Icon size={20} /><span>{id === "chunks" ? "RAGFlow" : id === "claims" ? "Claims" : section.title.replace(" Relationships", "")}</span></button>;
        })}
        <AppLink href="/read"><Search size={20} /><span>Search & Read</span></AppLink>
        <AppLink href="/activity"><Activity size={20} /><span>Activity</span></AppLink>
        <div className="pw-sidebar-bottom"><AppLink href="/tools"><Settings2 size={20} /><span>Tools</span></AppLink></div>
      </aside>
      <main className="pw-main" id="workspace-content">
        {reading ? <ContextMessageReader selection={reading} /> : expanded === "package" ? <SourcesView onBack={() => setExpanded(null)} /> : <>
        <div className="pw-heading"><div><h1>{active?.title ?? "Unit Workspace"}</h1><p>Explore source content, generate knowledge, and build connections — all in one place.</p></div><div className="pw-unit"><FolderOpen size={24} /><div><span>Selected source package</span><strong className="break-all">{params.get("context_unit") || params.get("unit") || handle || "No source selected"}</strong></div><div><span>Version</span><strong>{params.get("version") || params.get("source_version") || "Read from source"}</strong></div></div></div>
        {active && <button className="pw-back" onClick={() => setExpanded(null)}><ChevronLeft size={16} /> Back to workspace</button>}
        <div className={active ? "pw-grid pw-expanded" : "pw-grid"}>
          {sections.map((section) => {
            const Icon = section.icon;
            return <section key={section.id} className={`pw-card pw-${section.id}`} hidden={!!active && active.id !== section.id} aria-labelledby={`pw-title-${section.id}`}>
              <button className="pw-card-heading" aria-expanded={expanded === section.id} onClick={() => setExpanded(expanded === section.id ? null : section.id)}><Icon size={21} /><h2 id={`pw-title-${section.id}`}>{section.title}</h2><ChevronRight size={18} /></button>
              {section.id === "package" ? <SourcesCard onOpen={() => setExpanded("package")} />
                : section.id === "metadata" && contextSelection ? <ContextSourceMetadataCard selection={contextSelection} expanded={expanded === "metadata"} />
                : expanded === section.id && section.id === "viewer" ? <UnitIntakeWorkspace embedded initialView="reader" />
                : expanded === section.id && section.id === "chunks" ? handle && !params.has("context_unit") ? <WorkspaceChunkReader key={handle} handle={handle} /> : <UnitIntakeWorkspace embedded initialView="datasets" />
                : section.id === "workflow" ? <UnitProcessProgress />
                : <div className="pw-empty"><div className="pw-empty-symbol"><Icon size={29} strokeWidth={1.25} /></div><h3>{section.empty}</h3><p>{section.detail}</p></div>}

            </section>;
          })}
        </div>
        </>}
      </main>
    </div>
  );
}
