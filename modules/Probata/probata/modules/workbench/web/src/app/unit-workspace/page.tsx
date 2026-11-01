/** Unified Propria workspace. Empty sections never imply a processing result.
 * Inputs: browser navigation and section selection. Output: the selected-unit shell.
 * Effects: updates the active section only; source operations use existing routes.
 */
import { useState } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { Activity, Box, Braces, ChevronLeft, ChevronRight, FileText, FolderOpen, Home, Layers3, Search, Settings2 } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { AppLink, useBrowserSearchParams, useCurrentPath } from "@/lib/router-compat";
import { queryClient } from "@/lib/query-client";
import { WorkspaceChunkReader } from "./chunk-reader";
import { UnitIntakeWorkspace } from "@/components/units/unit-intake-workspace";
import { IntakeCompactCard } from "@/components/intake/intake-compact-card";
import { UnitProcessProgress } from "@/components/units/unit-process-progress";
import "./workspace.css";

/** Only wired sections are listed; metadata, provenance, timeline, claims and graph return when their data is wired (ADR: no placeholders). */
const sections: { id: string; title: string; icon: LucideIcon; empty: string; detail: string }[] = [
  { id: "package", title: "Source Package", icon: Box, empty: "Open a source to begin", detail: "The original package, its files and attachments stay together here." },
  { id: "viewer", title: "Conversation / Viewer", icon: Braces, empty: "Your source content belongs here", detail: "Read conversations, documents and media in the same selected-unit workspace." },
  { id: "chunks", title: "RAGFlow Chunks", icon: Layers3, empty: "No chunks loaded", detail: "Source-linked passages and created works will appear after processing." },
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
        <div className="pw-top-actions"><AppLink href="/sources" className="pw-button"><FolderOpen size={16} /> Open Source</AppLink></div>
      </header>
      <aside className="pw-sidebar" aria-label="Workspace navigation">
        <button className={!expanded ? "pw-nav-active" : ""} onClick={() => setExpanded(null)}><Home size={20} /><span>Workspace</span></button>
        <AppLink href="/sources"><FileText size={20} /><span>Sources</span></AppLink>
        {(["chunks"] as const).map((id) => {
          const section = sections.find((entry) => entry.id === id)!;
          const Icon = section.icon;
          return <button key={id} className={expanded === id ? "pw-nav-active" : ""} onClick={() => setExpanded(id)}><Icon size={20} /><span>{"RAGFlow"}</span></button>;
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
              {expanded === section.id && section.id === "package" ? <UnitIntakeWorkspace embedded initialView="units" />
                : expanded === section.id && section.id === "viewer" ? <UnitIntakeWorkspace embedded initialView="reader" />
                : expanded === section.id && section.id === "chunks" ? handle && !params.has("context_unit") ? <WorkspaceChunkReader key={handle} handle={handle} /> : <UnitIntakeWorkspace embedded initialView="datasets" />
                : section.id === "package" ? <IntakeCompactCard onOpen={() => setExpanded("package")} />
                : section.id === "workflow" ? <UnitProcessProgress />
                : <div className="pw-empty"><div className="pw-empty-symbol"><Icon size={29} strokeWidth={1.25} /></div><h3>{section.empty}</h3><p>{section.detail}</p></div>}

            </section>;
          })}
        </div>
      </main>
    </div>
  );
}
