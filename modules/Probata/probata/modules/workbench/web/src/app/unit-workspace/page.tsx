/** Unified Propria workspace. Empty sections never imply a processing result.
 * Inputs: browser navigation and section selection. Output: the selected-unit shell.
 * Effects: updates the active section only; source operations use existing routes.
 */
import { useState } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { Activity, Box, Braces, Database, ChevronLeft, ChevronRight, Clock3, FileText, FolderOpen, GitBranch, Home, Layers3, Lightbulb, Link2, Search, Settings2, ShieldCheck } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { AppLink, useAppNavigate, useBrowserSearchParams, useCurrentPath } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { queryClient } from "@/lib/query-client";
import { WorkspaceChunkReader } from "./chunk-reader";
import { UnitIntakeWorkspace } from "@/components/units/unit-intake-workspace";
import { UnitProcessProgress } from "@/components/units/unit-process-progress";
import { CatalogMode } from "@/components/catalog/catalog-mode";
import "./workspace.css";

/** Container Studio, the hosted source-intake app (owner, 2026-11-04): it replaces the retired Sources screen. */
const CONTAINER_STUDIO_URL = import.meta.env.VITE_CONTAINER_STUDIO_URL || "https://ovh-files.tilapia-skilift.ts.net:8767";

/** The Source Package card body, in two modes (plan D11). Intake: Container Studio (find, reassemble, triage, accept containers and packages);
 * today the hosted app in an iframe until its screens move in. Catalog: the Dremio view of accepted containers and packages (`CatalogMode`).
 * The mode lives in the URL (`source_mode=catalog`); Intake is the default. Collapsed: a short description and Open for each mode. */
function ContainerStudioPanel({ expanded, onOpen }: { expanded: boolean; onOpen: () => void }) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const mode = params.get("source_mode") === "catalog" ? "catalog" : "intake";
  const setMode = (next: "intake" | "catalog") => void navigate.replace(intakeWorkspaceHref(params, { source_mode: next === "catalog" ? "catalog" : null }));
  if (expanded) {
    const modeSwitch = <div className="source-mode-switch" role="group" aria-label="Source Package mode">
      <button type="button" aria-pressed={mode === "intake"} onClick={() => setMode("intake")}>Intake</button>
      <button type="button" aria-pressed={mode === "catalog"} onClick={() => setMode("catalog")}>Catalog</button>
    </div>;
    if (mode === "catalog") return <div className="flex min-h-0 flex-col"><div className="flex px-2 pb-2">{modeSwitch}</div><CatalogMode /></div>;
    return <div className="flex min-h-0 flex-col" style={{ height: "calc(100vh - 230px)" }}>
      <div className="flex justify-between px-2 pb-2">{modeSwitch}<a className="pw-button" href={CONTAINER_STUDIO_URL} target="_blank" rel="noopener noreferrer"><FolderOpen size={16} /> Open in a new tab</a></div>
      <iframe title="Container Studio" src={CONTAINER_STUDIO_URL} className="min-h-0 w-full flex-1 rounded border-0" />
    </div>;
  }
  return <div className="pw-empty"><div className="pw-empty-symbol"><Box size={29} strokeWidth={1.25} /></div><h3>Container Studio</h3>
    <p>Find containers and packages in the vault, put split exports back together, triage and accept them. Catalog shows what has been accepted.</p>
    <div className="flex gap-2"><button className="pw-button pw-primary" onClick={() => { setMode("intake"); onOpen(); }}><FolderOpen size={16} /> Open</button><button className="pw-button" onClick={() => { setMode("catalog"); onOpen(); }}><Database size={16} /> Catalog</button></div></div>;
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
  const handle = params.get("package") || params.get("preview_handle") || params.get("resource") || "";
  const requestedView = params.get("view");
  const datasetRoute = useCurrentPath() === "/datasets";
  const requestedSection = requestedView === "units" || params.has("source_selection") ? "package"
    : requestedView === "reader" ? "viewer"
    : params.has("dataset") || requestedView === "datasets" || datasetRoute ? "chunks" : null;
  const selectionKey = JSON.stringify([handle, params.get("context_unit"), params.get("occurrence"), params.get("version"), params.get("generation"), requestedView, params.get("dataset"), params.get("source_selection")]);
  const initialSection = requestedSection || (handle ? "chunks" : null);
  const [layout, setLayout] = useState<{ handle: string; section: string | null }>(() => ({ handle: selectionKey, section: initialSection }));
  const expanded = layout.handle === selectionKey ? layout.section : initialSection;
  const setExpanded = (section: string | null) => setLayout({ handle: selectionKey, section });
  const active = sections.find((section) => section.id === expanded);
  return (
    <div className="pw-shell">
      <header className="pw-topbar">
        <AppLink href="/workspace" className="pw-brand" aria-label="Propria workspace"><Box size={29} /><span>PROPRIA</span></AppLink>
        <div className="pw-breadcrumb">Unit Workspace <span>/</span> <span className="pw-muted">{params.get("context_unit") || params.get("unit") || handle || "No source selected"}</span></div>
        <div className="pw-top-actions"><button className="pw-button" onClick={() => setExpanded("package")}><FolderOpen size={16} /> Open Source</button><button disabled title="Select a source before reviewing"><ShieldCheck size={16} /> Review</button><button className="pw-export" disabled title="Select source content before exporting">Export</button></div>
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
        <div className="pw-heading"><div><h1>{active?.title ?? "Unit Workspace"}</h1><p>Explore source content, generate knowledge, and build connections — all in one place.</p></div><div className="pw-unit"><FolderOpen size={24} /><div><span>Selected source package</span><strong className="break-all">{params.get("context_unit") || params.get("unit") || handle || "No source selected"}</strong></div><div><span>Version</span><strong>{params.get("version") || params.get("source_version") || "Read from source"}</strong></div></div></div>
        {active && <button className="pw-back" onClick={() => setExpanded(null)}><ChevronLeft size={16} /> Back to workspace</button>}
        <div className={active ? "pw-grid pw-expanded" : "pw-grid"}>
          {sections.map((section) => {
            const Icon = section.icon;
            return <section key={section.id} className={`pw-card pw-${section.id}`} hidden={!!active && active.id !== section.id} aria-labelledby={`pw-title-${section.id}`}>
              <button className="pw-card-heading" aria-expanded={expanded === section.id} onClick={() => setExpanded(expanded === section.id ? null : section.id)}><Icon size={21} /><h2 id={`pw-title-${section.id}`}>{section.title}</h2><ChevronRight size={18} /></button>
              {section.id === "package" ? <ContainerStudioPanel expanded={expanded === "package"} onOpen={() => setExpanded("package")} />
                : expanded === section.id && section.id === "viewer" ? <UnitIntakeWorkspace embedded initialView="reader" />
                : expanded === section.id && section.id === "chunks" ? handle && !params.has("context_unit") ? <WorkspaceChunkReader key={handle} handle={handle} /> : <UnitIntakeWorkspace embedded initialView="datasets" />
                : section.id === "workflow" ? <UnitProcessProgress />
                : <div className="pw-empty"><div className="pw-empty-symbol"><Icon size={29} strokeWidth={1.25} /></div><h3>{section.empty}</h3><p>{section.detail}</p></div>}

            </section>;
          })}
        </div>
      </main>
    </div>
  );
}
