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
import { ContextSourceMetadataCard, contextSourceTitle, useContextSource } from "@/components/context/context-source-metadata";
import { contextSelectionFromParams, type ContextSelection } from "@/lib/context-reader-client";
import { CatalogMode } from "@/components/catalog/catalog-mode";
import { IntakeMode, IntakeToolbar } from "@/components/studio/intake-mode";
import { useSourcesLive } from "@/components/studio/use-sources-live";
import { SourcesCompactCard, SourcesModule, type SourcesMode } from "@/components/sources/sources-shell";
import { SourceMessagePreview } from "@/components/sbv/source-message-preview";
import type { PreviewSelection } from "@/lib/source-message-preview-client";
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
  const [mode, setMode] = useSourcesMode();
  useSourcesLive(true);
  return <SourcesModule mode={mode} onMode={setMode} onBack={onBack} toolbar={mode === "intake" ? <IntakeToolbar /> : undefined}>{mode === "catalog" ? <CatalogMode /> : <IntakeMode showToolbar={false} />}</SourcesModule>;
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

function SelectedSourceName({ selection }: { selection: ContextSelection }) {
  const source = useContextSource(selection);
  if (!source.data) return source.isError ? "Source unavailable" : "Reading source…";
  const original = source.data.source;
  return source.data.annotation?.title || contextSourceTitle(source.data, original.source_ref.split("/").at(-1));
}

/** The pre-ingestion SBV link carries pins issued by the existing source inspection service. */
function rawMessageSelection(params: URLSearchParams): PreviewSelection | null {
  const source_ref = params.get("raw_message_source");
  const root_id = params.get("root");
  const key = params.get("key");
  const etag = params.get("etag");
  const provider_version_id = params.get("source_version");
  const byte_length = Number(params.get("bytes"));
  if (!source_ref || !root_id || !key || !etag || !provider_version_id || provider_version_id === "null" ||
      !Number.isSafeInteger(byte_length) || byte_length <= 0) return null;
  return { source_ref, root_id, key, etag, provider_version_id, byte_length };
}

/** Keep the native selected package in the URL while expanding the retained chunk reader.
 * Inputs: router query. Output: existing workspace with source-bound chunk reads.
 * Effects: section state only; child readers own their abortable requests.
 */
export function SelectedUnitWorkspace() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const contextSelection = contextSelectionFromParams(params);
  const rawMessage = rawMessageSelection(params);
  const sourceName = contextSelection ? <SelectedSourceName selection={contextSelection} />
    : rawMessage ? rawMessage.key.split("/").at(-1) : "No source selected";
  const handle = params.get("package") || params.get("preview_handle") || params.get("resource") || "";
  const requestedView = params.get("view");
  const datasetRoute = useCurrentPath() === "/datasets";
  const requestedSection = requestedView === "overview" ? null : requestedView === "reader" ? "viewer" : requestedView === "units" || params.has("source_selection") || SOURCES_PARAMS.some((key) => params.has(key)) ? "package"
    : requestedView === "process" ? "workflow"
    : params.has("dataset") || requestedView === "datasets" || datasetRoute ? "chunks" : null;
  const selectionKey = JSON.stringify([handle, params.get("context_unit"), params.get("occurrence"), params.get("version"), params.get("generation"), requestedView, params.get("dataset"), params.get("source_selection")]);
  const initialSection = requestedSection || (requestedView !== "overview" && handle ? "chunks" : null);
  const [layout, setLayout] = useState<{ handle: string; section: string | null }>(() => ({ handle: selectionKey, section: initialSection }));
  const expanded = layout.handle === selectionKey ? layout.section : initialSection;
  const setExpanded = (section: string | null) => setLayout({ handle: selectionKey, section });
  const active = sections.find((section) => section.id === expanded);
  const backToCards = () => {
    setExpanded(null);
    void navigate.replace(intakeWorkspaceHref(params, { view: "overview" }, "/workspace"));
  };
  const openViewer = () => {
    setExpanded("viewer");
    void navigate.replace(intakeWorkspaceHref(params, { view: "reader" }, "/workspace"));
  };
  const rawOrdinal = params.get("record");
  const parsedOrdinal = rawOrdinal !== null && /^\d+$/.test(rawOrdinal) ? Number(rawOrdinal) : undefined;
  const recordOrdinal = Number.isSafeInteger(parsedOrdinal) ? parsedOrdinal : undefined;
  const updateRecord = (ordinal: number) => {
    if (ordinal !== recordOrdinal) void navigate.replace(intakeWorkspaceHref(params, { record: String(ordinal) }, "/workspace"));
  };
  return (
    <div className="pw-shell">
      <header className="pw-topbar">
        <button type="button" onClick={backToCards} className="pw-brand" aria-label="Propria workspace"><Box size={29} /><span>PROPRIA</span></button>
        <nav className="pw-breadcrumb" aria-label="Source breadcrumb">
          <button type="button" onClick={backToCards}>Unit Workspace</button>
          {(contextSelection || rawMessage) && <><span aria-hidden="true">/</span><strong>{sourceName}</strong></>}
          {active && <><span aria-hidden="true">/</span><span aria-current="page">{active.title}</span></>}
        </nav>
        <div className="pw-top-actions"><button className="pw-button" onClick={() => setExpanded("package")}><FolderOpen size={16} /> Open Source</button>
          <button disabled title="Select a source before reviewing"><ShieldCheck size={16} /> Review</button>
          <button className="pw-export" disabled title="Select source content before exporting">Export</button>
        </div>
      </header>
      <aside className="pw-sidebar" aria-label="Workspace navigation">
        <button className={!expanded ? "pw-nav-active" : ""} onClick={backToCards}><Home size={20} /><span>Workspace</span></button>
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
        <div className="pw-heading">
          <div><h1>{active?.title ?? "Unit Workspace"}</h1>
            <p>{active?.detail ?? "Explore source content, generate knowledge, and build connections."}</p>
          </div>
          <div className="pw-unit"><FolderOpen size={24} />
            <div><span>Selected source</span><strong>{sourceName}</strong></div>
            {(contextSelection || rawMessage) && <div><span>Source version</span>
              <strong className="pw-source-pin" title={contextSelection?.version_id ?? rawMessage?.provider_version_id ?? undefined}>
                {contextSelection?.version_id ?? rawMessage?.provider_version_id}
              </strong>
            </div>}
          </div>
        </div>
        {active && <button className="pw-back" onClick={backToCards}><ChevronLeft size={16} /> Back to all cards</button>}
        {expanded === "package" ? <SourcesView onBack={backToCards} /> : <>
        <div className={active ? "pw-grid pw-expanded" : "pw-grid"}>
          {sections.map((section) => {
            const Icon = section.icon;
            return <section key={section.id} className={`pw-card pw-${section.id}`} hidden={!!active && active.id !== section.id} aria-labelledby={`pw-title-${section.id}`}>
              <button className="pw-card-heading" aria-expanded={expanded === section.id} onClick={() => expanded === section.id ? backToCards() : section.id === "viewer" ? openViewer() : setExpanded(section.id)}><Icon size={21} /><h2 id={`pw-title-${section.id}`}>{section.title}</h2><ChevronRight size={18} /></button>
              {section.id === "package" && (contextSelection || rawMessage)
                ? <div className="pw-source-summary"><strong>{sourceName}</strong><p>{contextSelection ? "Selected source version" : "Original message backup"}</p><button className="pw-button" onClick={openViewer}>Open viewer</button></div>
                : section.id === "package" ? <SourcesCard onOpen={() => setExpanded("package")} />
                : section.id === "metadata" && contextSelection ? <ContextSourceMetadataCard selection={contextSelection} expanded={expanded === "metadata"} />
                : expanded === section.id && section.id === "viewer" ? contextSelection
                  ? <ContextMessageReader selection={contextSelection} selectedOrdinal={recordOrdinal} onSelectRecord={updateRecord} />
                  : rawMessage ? <div className="space-y-3 p-4"><p className="text-sm text-muted-foreground">Original file · SMS Backup &amp; Restore XML</p>
                    <SourceMessagePreview selection={rawMessage} /></div>
                  : <UnitIntakeWorkspace embedded initialView="reader" />
                : section.id === "viewer" && (contextSelection || rawMessage)
                  ? <div className="pw-source-summary"><strong>{sourceName}</strong><p>Read messages and open their original file.</p><button className="pw-button" onClick={openViewer}>Open viewer</button></div>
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
