/** Selected-source workspace with a right-side Agent Chat dock, source summaries and retained expanded modules.
 * Inputs: exact source pins and workspace navigation. Output: the approved domain overview.
 * Effects: authorized reads and navigation; mutations remain in existing expanded working modules.
 * Container binding (`container=<id>`, Container Studio listing → packages → files): Claude Code · Opus 5.5 · 2026-11-09.
 * Proposals link in the navigation (Matt approves agents' Studio proposals): Claude Code · Opus 5.5 · 2026-11-12.
 */
// Byline: Codex · GPT-6.1 Sol · 2026-11-16 (source-bound Proposed chunk review).
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { QueryClientProvider, useQuery } from "@tanstack/react-query";
import { Activity, Box, ChevronLeft, ChevronRight, Clock3, FileText, FolderOpen, GitBranch, Home, Inbox, Layers3, Lightbulb, Link2, Maximize2, MapPinned, Menu, MessageCircle, MessagesSquare, PanelRightClose, PanelRightOpen, Search, Settings2, Video } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { AppLink, useAppNavigate, useBrowserSearchParams, useCurrentPath } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { queryClient } from "@/lib/query-client";
import { ChunkDecision } from "@/components/review/chunk-decision";
import { WorkspaceChunkReader } from "./chunk-reader";
import { UnitIntakeWorkspace } from "@/components/units/unit-intake-workspace";
import { UnitProcessProgress } from "@/components/units/unit-process-progress";
import { ContextMessageReader } from "@/components/context/context-message-reader";
import { ContextSourceMetadataCard, contextSourceTitle } from "@/components/context/context-source-metadata";
import { contextOriginalUrl, contextSelectionFromParams, readContextSource, type ContextSourceEnvelope } from "@/lib/context-reader-client";
import { useSourcesLive } from "@/components/studio/use-sources-live";
import { SourcesScreen } from "@/components/sources/sources-regions";
import { SourceMessagePreview } from "@/components/sbv/source-message-preview";
import { NativeChatGPTViewer } from "@/components/intake/native-chatgpt-panel";
import type { NativeChatGPTSelection } from "@/lib/native-chatgpt-location";
import { SummaryFields, SummaryState, WorkspaceSummary, type WorkspaceSummaryProps } from "./workspace-summary";
import { GraphModule } from "./graph-module";
import { RetainedContainerContext, RETAINED_CONTEXT_SECTIONS } from "./retained-context";
import { AnalysisTimelineModule } from "./analysis-timeline";
import { GeoModule } from "./geo/geo-module";
import { AgentChat } from "@/components/agent-chat/agent-chat";
import { useAgentWorkspaceTools } from "@/lib/agent-workspace-tools";
import type { AgentChatContext } from "@/lib/agent-chat-client";
import { containerLabel, selectedContainerId, useStudioContainerView } from "./container-data";
import { graphSelection } from "./workspace-summary";
import { rawMessageSelection, workspaceHref, workspaceLocation, workspaceNativeSelectionHref, workspaceNativeSessionKey, workspaceRecordOrdinal, workspaceSection, workspaceView, type WorkspaceSection } from "./workspace-state";
import { WaitingOnYou, type OpenWaiting } from "./waiting-on-you";
import "./workspace.css";

/** The expanded Sources card: the one Sources screen (plan §5, regions A to E). Only the visible module streams live events.
 * Sources plan step 3, Claude Code · Opus 5.5 · 2026-11-21: the Intake | Catalog modes and their tabs are replaced by regions. */
function SourcesView({ active }: { active: boolean }) {
  useSourcesLive(active);
  return <div className="src-module"><div className="src-module__body src-module__body--scroll"><SourcesScreen /></div></div>;
}

/** `compact` is the short name used on the overview card and in the menu when the full title is long (owner 2026-11-12: "Compact view can just be GPS"). */
interface WorkspaceCard { id: WorkspaceSection; title: string; compact?: string; icon: LucideIcon; detail: string }
const sections: WorkspaceCard[] = [
  { id: "package", title: "Sources", icon: Box, detail: "Inspect sources, organize membership, and keep physical placement separate." },
  { id: "metadata", title: "Metadata", icon: FileText, detail: "Original source fields and shared, attributable annotations." },
  { id: "provenance", title: "Provenance", icon: Link2, detail: "Follow original locators, source revisions and retained generations." },
  { id: "viewer", title: "Messages", icon: MessageCircle, detail: "Read human communications and attachments in their source context." },
  { id: "chat", title: "Agent Chat", icon: MessagesSquare, detail: "Work with an agent, follow its actions, and return to saved conversations." },
  { id: "chunks", title: "Knowledge Processing", icon: Layers3, detail: "Keep proposed processing separate from completed chunks, created works and retrieval." },
  { id: "timeline", title: "Timeline", icon: Clock3, detail: "Inspect source-linked events, time ranges and unresolved time information." },
  { id: "geo", title: "GPS Location Data", compact: "GPS", icon: MapPinned, detail: "Inspect recorded points, derived paths, visits and their processing." },
  { id: "graph", title: "Graph Relationships", icon: GitBranch, detail: "Explore source-linked entities, assertions and relationships." },
  { id: "claims", title: "Claims & Knowledge", icon: Lightbulb, detail: "Develop working assertions, source support, conflicts and open questions." },
  { id: "workflow", title: "Activity & Workflow", icon: Activity, detail: "Inspect actual processing runs, results and recoverable failures." },
  { id: "media", title: "Audio & Video", icon: Video, detail: "Read recordings alongside generated and corrected transcripts." },
];
const documentSection: WorkspaceCard = { id: "document", title: "Document Reader", icon: FileText, detail: "Inspect the selected original and retained extraction without changing its source type." };
const contextSection: WorkspaceCard = { id: "context", title: "Context Reader", icon: MessagesSquare, detail: "Read AI conversations, created works and reference documents with their origins intact." };
const allSections = [...sections, documentSection, contextSection];
/* The rail keeps the reference's one-line labels; card titles keep the owner-approved full names. */
const navLabels: Partial<Record<WorkspaceSection, string>> = { context: "Context", chunks: "Knowledge", graph: "Graph", claims: "Claims", workflow: "Activity", media: "Media" };
const navigationSections = [...sections.slice(0, 4), contextSection, ...sections.slice(4)];
/* Right-side chat dock (owner 2026-11-22 19:06 EST, "Go with A: right-side chat dock"): Agent Chat leaves the card grid,
 * so the overview is the other eleven cards in their own order and Metadata is back in the top row. Claude Code · Opus 5.5. */
const overviewSections = sections.filter(section => section.id !== "chat");
const overviewRows = [overviewSections.slice(0, 3), overviewSections.slice(3, 6), overviewSections.slice(6, 9), overviewSections.slice(9)];
const DOCK_KEY = "pw-chat-dock-open";
/** Read the remembered dock state; storage can be blocked, so the dock defaults to open. */
function readDockOpen(): boolean {
  try { return window.localStorage.getItem(DOCK_KEY) !== "false"; } catch { return true; }
}

/** Render one QueryClient-backed source session; a record change does not remount the selected source's editors. */
export default function UnitWorkspacePage() {
  return <QueryClientProvider client={queryClient}><SelectedUnitWorkspace /></QueryClientProvider>;
}

/** Read canonical identity once and share it across compact metadata, provenance and native source previews. */
export function SelectedUnitWorkspace() {
  const params = useBrowserSearchParams();
  const { native, legacyParams } = workspaceLocation(params);
  const selection = contextSelectionFromParams(legacyParams);
  const raw = rawMessageSelection(legacyParams);
  const handle = legacyParams.get("package") || legacyParams.get("preview_handle") || legacyParams.get("resource") || "";
  const source = useQuery({
    queryKey: ["context-reader", selection?.unit_id, selection?.occurrence_id, selection?.version_id, selection?.generation_id ?? null, "source"],
    queryFn: ({ signal }) => readContextSource(selection!, signal),
    enabled: !!selection, retry: false,
  });
  const identity = workspaceNativeSessionKey(native) ?? JSON.stringify([selection, raw, handle, legacyParams.get("context_unit"), legacyParams.get("unit")]);
  return <WorkspaceSession sourceIdentity={identity} source={source.data} sourcePending={!!selection && source.isPending} sourceError={source.error} />;
}

/** Keep expanded readers mounted on return, restoring the overview's source, focus and scroll. */
function WorkspaceSession({ sourceIdentity, source, sourcePending, sourceError }: { sourceIdentity: string; source?: ContextSourceEnvelope; sourcePending: boolean; sourceError: Error | null }) {
  const params = useBrowserSearchParams();
  const pathname = useCurrentPath();
  const navigate = useAppNavigate();
  const { native, legacyParams } = workspaceLocation(params);
  const selection = contextSelectionFromParams(legacyParams);
  const raw = rawMessageSelection(legacyParams);
  const handle = legacyParams.get("package") || legacyParams.get("preview_handle") || legacyParams.get("resource") || "";
  const expanded = workspaceSection(params, pathname, source?.source.source_kind);
  const active = allSections.find(section => section.id === expanded);
  const [visited, setVisited] = useState<WorkspaceSection[]>(expanded ? [expanded] : []);
  const [knowledgeView, setKnowledgeView] = useState<"proposed" | "completed">("completed");
  const [navigationOpen, setNavigationOpen] = useState(false);
  const [dockOpen, setDockOpen] = useState(readDockOpen);
  const [dockChatHost, setDockChatHost] = useState<HTMLElement | null>(null);
  const [expandedChatHost, setExpandedChatHost] = useState<HTMLElement | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const origin = useRef<{ section: WorkspaceSection; element: HTMLElement | null; x: number; y: number } | null>(null);
  const previousExpanded = useRef<WorkspaceSection | null | undefined>(undefined);
  const packageId = legacyParams.get("context_unit") || legacyParams.get("unit");
  /* A container binds the Workspace only when no narrower source (native pin, catalog selection, raw message, package) is pinned. */
  const containerId = native.kind === "none" && !(selection || raw || handle || packageId) ? selectedContainerId(legacyParams) : "";
  const containerView = useStudioContainerView(containerId);
  const selected = native.kind !== "none" || !!(selection || raw || handle || packageId || containerId);
  const sourceName = native.kind === "selected" ? "ChatGPT context" : native.kind === "invalid" ? "Selection unavailable"
    : containerId ? (containerView.data ? containerLabel(containerView.data.container) : containerView.isError ? "Container unavailable" : "Reading container…")
    : source ? contextSourceTitle(source, source.source.source_ref.split("/").at(-1))
    : sourceError ? "Source unavailable" : sourcePending ? "Reading source…"
      : raw?.key.split("/").at(-1) || (handle || packageId ? "Selected package" : "No source selected");
  const recordOrdinal = workspaceRecordOrdinal(legacyParams);
  const agentContext: AgentChatContext = {
    source_label: sourceName,
    path: pathname, href: `${pathname}${params.size ? `?${params}` : ""}`,
    container_id: selectedContainerId(legacyParams) || undefined,
    package_id: selection?.unit_id || packageId || handle || undefined,
    source_ref: source?.source.source_ref || raw?.source_ref,
    version_id: selection?.version_id || raw?.provider_version_id || undefined,
    generation_id: selection?.generation_id,
    occurrence_id: selection?.occurrence_id,
    record_ordinal: recordOrdinal,
    ...(native.kind === "selected" ? { native_selection: native.selection } : {}),
  };
  const agentTools = useAgentWorkspaceTools(agentContext);
  const summaryProps = { native, selection, source, sourcePending, sourceError, raw, handle, params: legacyParams, knowledgeView, onKnowledgeView: setKnowledgeView, containerId };
  const open = (section: WorkspaceSection) => {
    if (!expanded) origin.current = { section, element: document.activeElement instanceof HTMLElement ? document.activeElement : null, x: window.scrollX, y: window.scrollY };
    setVisited(current => current.includes(section) ? current : [...current, section]);
    setNavigationOpen(false);
    void navigate.push(workspaceHref(params, section));
  };
  /* "Waiting on you" opens the review with its container selected (Matt 2026-11-22 20:25 EST, review item 1A). */
  const openWaiting: OpenWaiting = (item, section) => {
    if (!item.containerId) return;
    if (section === "chunks") setKnowledgeView("proposed");
    origin.current = { section, element: document.activeElement instanceof HTMLElement ? document.activeElement : null, x: window.scrollX, y: window.scrollY };
    setVisited(current => current.includes(section) ? current : [...current, section]);
    void navigate.push(`/workspace?${new URLSearchParams({ container: item.containerId, view: workspaceView(section) })}`);
  };
  const backToCards = () => {
    if (expanded) setVisited(current => current.includes(expanded) ? current : [...current, expanded]);
    void navigate.push(workspaceHref(params, null));
  };
  useLayoutEffect(() => {
    if (previousExpanded.current === expanded) return;
    const previous = previousExpanded.current;
    previousExpanded.current = expanded;
    const frame = requestAnimationFrame(() => {
      if (expanded) heading.current?.focus({ preventScroll: true });
      else {
        const saved = origin.current;
        const fallback = document.getElementById("pw-open-" + (saved?.section || previous));
        (saved?.element?.isConnected ? saved.element : fallback)?.focus({ preventScroll: true });
        if (saved) window.scrollTo(saved.x, saved.y);
      }
    });
    return () => cancelAnimationFrame(frame);
  }, [expanded]);
  const updateRecord = (ordinal: number) => {
    if (native.kind === "none" && ordinal !== recordOrdinal) void navigate.replace(intakeWorkspaceHref(params, { record: String(ordinal) }, "/workspace"));
  };
  const updateNativeSelection = (next: NativeChatGPTSelection) => void navigate.replace(workspaceNativeSelectionHref(params, next));
  useEffect(() => { try { window.localStorage.setItem(DOCK_KEY, String(dockOpen)); } catch { /* the dock still works without storage */ } }, [dockOpen]);
  /* The full Agent Chat page takes the chat over; the dock steps aside so one surface shows the conversation. */
  const dock = expanded === "chat" ? "hidden" : dockOpen ? "open" : "closed";
  return <div className="pw-shell propria-workspace-v1" data-workspace-view={expanded || "overview"} data-chat-dock={dock}>
    <a className="sr-only focus:not-sr-only" href="#workspace-content">Skip to workspace</a>
    <header className="pw-topbar">
      <button type="button" className="pw-navigation-toggle" aria-controls="pw-workspace-navigation" aria-expanded={navigationOpen} onClick={() => setNavigationOpen(!navigationOpen)}><Menu size={20} /><span>Navigation</span></button>
      <button type="button" onClick={backToCards} className="pw-brand" aria-label="Propria workspace"><img className="pw-brand-mark" src="/brand/approved-workspace.png" width={30} height={32} alt="" aria-hidden="true" draggable={false} /><span>PROPRIA</span></button>
      <nav className="pw-breadcrumb" aria-label="Source breadcrumb">
        <button type="button" onClick={backToCards}>Workspace</button>
        {selected && <><span aria-hidden="true">/</span><strong title={sourceName}>{sourceName}</strong></>}
        {active && <><span aria-hidden="true">/</span><span aria-current="page">{active.title}</span></>}
      </nav>
      <div className="pw-top-actions">
        {/* O5 (Sources plan, default A): Search opens the search page; Review and Export are hidden until they work. Claude Code · Opus 5.5 · 2026-11-21 */}
        <AppLink className="pw-icon-button" href="/search" title="Search" aria-label="Search"><Search size={18} /></AppLink>
        <button type="button" className="pw-button" onClick={() => open("package")}><FolderOpen size={16} />Open Source</button>
        {selection && <a className="pw-button" href={contextOriginalUrl(selection)} target="_blank" rel="noopener noreferrer">Open original</a>}
        <span className="pw-avatar-chip" aria-label="Signed in as Matt Salem" title="Matt Salem">MS</span>
      </div>
    </header>
    <aside id="pw-workspace-navigation" className="pw-sidebar" data-open={String(navigationOpen)} aria-label="Workspace navigation">
      <button type="button" className={!expanded ? "pw-nav-active" : ""} aria-current={!expanded ? "page" : undefined} onClick={backToCards}><Home size={20} /><span>Workspace</span></button>
      {navigationSections.filter(section => !["metadata", "provenance"].includes(section.id)).map(section => {
        const Icon = section.icon;
        return <button type="button" key={section.id} className={expanded === section.id ? "pw-nav-active" : ""} aria-current={expanded === section.id ? "page" : undefined} onClick={() => open(section.id)} title={section.title}><Icon size={20} /><span>{navLabels[section.id] ?? section.compact ?? section.title}</span></button>;
      })}
      <AppLink href="/search" title="Search"><Search size={20} /><span>Search</span></AppLink>
      <AppLink href="/proposals" title="Review and approve what agents propose"><Inbox size={20} /><span>Proposals</span></AppLink>
      <div className="pw-sidebar-bottom">
        <AppLink href="/tools"><Settings2 size={20} /><span>Settings</span></AppLink>
      </div>
    </aside>
    <main className="pw-main" id="workspace-content">
      {/* Sources has one header of its own (Sources plan region A): the workspace heading is not drawn over it. */}
      <div className="pw-heading" hidden={expanded === "package" && native.kind === "none"}>
        <div><h1 ref={heading} tabIndex={-1}>{(expanded === "chat" ? undefined : active?.title) ?? (containerId ? "Container Workspace" : "Workspace")}</h1>
          <p>{(expanded === "chat" ? undefined : active?.detail) ?? "Explore source content, generate knowledge, and build connections — all in one place."}</p></div>
        <div className="pw-unit"><FolderOpen size={24} />
          <div><span>{containerId ? "Selected container" : "Selected source"}</span><strong><span className="pw-source-pin" title={sourceName}>{sourceName}</span>{source && <span className="pw-pill pw-pill--blue">{source.catalog.membership_state.replaceAll("_", " ").toUpperCase()}</span>}</strong></div>
          {native.kind === "selected" && <div><span>Generation</span><strong className="pw-source-pin" title={native.selection.generationId}>{native.selection.generationId}</strong></div>}
          {(selection || raw) && <div><span>{selection ? "Catalog version" : "Original version"}</span><strong className="pw-source-pin" title={selection?.version_id ?? raw?.provider_version_id ?? undefined}>{selection?.version_id ?? raw?.provider_version_id}</strong></div>}
          {containerView.data && <div><span>Container ID</span><strong className="pw-source-pin" title={containerView.data.container.unit_id}>{containerView.data.container.unit_id}</strong></div>}
          {containerView.data && <div><span>Indexed</span><strong className="pw-source-pin" title={containerView.data.container.indexed_at || undefined}>{containerView.data.container.indexed_at || "Not recorded"}</strong></div>}
          {source && <div><span>Acquired</span><strong className="pw-source-pin" title={source.source.acquired_at || source.source.raw_acquired_at || undefined}>{source.source.acquired_at || source.source.raw_acquired_at || "Not supplied"}</strong></div>}
        </div>
      </div>
      {!expanded && native.kind !== "invalid" && <WaitingOnYou onOpen={openWaiting} />}
      {active && expanded !== "chat" && (expanded !== "package" || native.kind !== "none") && <button type="button" className="pw-back" onClick={backToCards}><ChevronLeft size={16} />Back to all cards</button>}
      {source?.warnings?.length ? <p className="pw-summary-note" role="status">{source.warnings.join(" ")}</p> : null}
      {native.kind === "invalid" && !expanded && <div className="pw-module-state">
        <SummaryState title="Selection unavailable" error>{native.message}</SummaryState>
        <AppLink className="pw-button" href="/workspace?view=units">Choose a source</AppLink>
      </div>}
      <div className="pw-grid" hidden={!!expanded || native.kind === "invalid"}>
        {overviewRows.map((row, index) => <div className={"pw-grid-row" + (index >= 2 ? " pw-grid-row--analysis" : "") + (row.length === 2 ? " pw-grid-row--pair" : "")} key={index}>
          {row.map(section => {
            const Icon = section.icon;
            return <section key={section.id} className={"pw-card pw-" + section.id} aria-labelledby={"pw-title-" + section.id}>
              <header className="pw-card-heading"><h2 id={"pw-title-" + section.id}>
                <button type="button" className="pw-card-heading-button" id={"pw-open-" + section.id} aria-label={"Open " + section.title} onClick={() => open(section.id)}><Icon size={20} strokeWidth={1.75} aria-hidden="true" /><span>{section.compact ?? section.title}</span><ChevronRight size={18} aria-hidden="true" /></button></h2></header>
              <WorkspaceSummary {...summaryProps} section={section.id} />
            </section>;
          })}
        </div>)}
      </div>
      {allSections.filter(section => section.id === "chat" || visited.includes(section.id) || expanded === section.id).map(section =>
        <div key={section.id === "chat" ? "chat" : `${section.id}-${sourceIdentity}`} className="pw-module-panel" hidden={expanded !== section.id}>
          {section.id === "chat" ? <div className="pw-grid pw-expanded"><section className="pw-card pw-chat pw-chat-card-expanded" aria-label="Agent Chat">
            <header className="pw-card-heading"><h2><button type="button" className="pw-card-heading-button" aria-label="Collapse Agent Chat" onClick={backToCards}>
              <MessagesSquare size={20} strokeWidth={1.75} aria-hidden="true" /><span>Agent Chat</span><ChevronLeft size={18} aria-hidden="true" />
            </button></h2></header><div className="pw-chat-mount" ref={setExpandedChatHost} />
          </section></div>
            : section.id === "package" && native.kind === "none" ? <SourcesView active={expanded === "package"} />
            : <div className="pw-grid pw-expanded"><section className={"pw-card pw-" + section.id} aria-label={section.title}>
              <ExpandedModule {...summaryProps} section={section.id} selectedOrdinal={recordOrdinal} onSelectRecord={updateRecord} onNativeSelectionChange={updateNativeSelection} onOpen={open} />
            </section></div>}
        </div>)}
    </main>
    <aside className="pw-chat-dock" aria-label="Agent Chat" hidden={dock === "hidden"}>
      {dock === "open" ? <>
        <header className="pw-chat-dock-heading"><MessagesSquare size={18} strokeWidth={1.75} aria-hidden="true" /><h2>Agent Chat</h2>
          <button type="button" className="pw-chat-dock-button" id="pw-open-chat" aria-label="Open full Agent Chat" title="Open full Agent Chat" onClick={() => open("chat")}><Maximize2 size={16} /></button>
          <button type="button" className="pw-chat-dock-button" aria-label="Collapse Agent Chat" title="Collapse Agent Chat" aria-expanded="true" onClick={() => setDockOpen(false)}><PanelRightClose size={16} /></button>
        </header>
        <div className="pw-chat-mount" ref={setDockChatHost} />
      </> : <button type="button" className="pw-chat-dock-reopen" aria-label="Open Agent Chat" title="Open Agent Chat" aria-expanded="false" onClick={() => setDockOpen(true)}>
        <PanelRightOpen size={18} aria-hidden="true" /><span>Agent Chat</span></button>}
    </aside>
    <AgentChat context={agentContext} tools={agentTools} target={expanded === "chat" ? expandedChatHost : dock === "open" ? dockChatHost : null}
      variant={expanded === "chat" ? "expanded" : "docked"} onOpenContext={() => open("context")} />
  </div>;
}

/** Reuse complete existing readers and operational panels only in expanded mode; unavailable bindings stay explicit. */
function ExpandedModule(props: WorkspaceSummaryProps & { selectedOrdinal?: number; onSelectRecord: (ordinal: number) => void; onNativeSelectionChange: (selection: NativeChatGPTSelection) => void; onOpen: (section: WorkspaceSection) => void }) {
  const { section, native, selection, source, raw, handle, knowledgeView, onKnowledgeView, selectedOrdinal, onSelectRecord, onNativeSelectionChange, onOpen } = props;
  if (native.kind === "invalid") return <div className="pw-module-content"><SummaryState title="Selection unavailable" error>{native.message}</SummaryState><AppLink className="pw-button" href="/workspace?view=units">Choose a source</AppLink></div>;
  if (section === "geo") return <GeoModule />;
  /* Timeline and Claims read Analysis (MVP Phase 6); a selected container's retained-context counts stay below them
   * until the duplicate is retired after live acceptance. */
  if (section === "timeline" || section === "claims") return <>
    <AnalysisTimelineModule section={section} containerId={props.containerId || selectedContainerId(props.params)} packageId={selection?.unit_id || props.params.get("context_unit") || props.params.get("unit") || ""} />
    {props.containerId && <div className="pw-module-content"><RetainedContainerContext containerId={props.containerId} section={section} params={props.params} expanded /></div>}
  </>;
  if (props.containerId && RETAINED_CONTEXT_SECTIONS.has(section)) return <div className="pw-module-content"><RetainedContainerContext containerId={props.containerId} section={section} params={props.params} expanded /></div>;
  if (native.kind === "selected") {
    if (section === "context") {
      const origin = native.returnTo ? new URL(native.returnTo, "https://workbench.invalid") : undefined;
      const searchOrigin = origin?.pathname === "/search" || origin?.pathname === "/m/search";
      const sourcesOrigin = origin?.pathname === "/sources" || (origin?.pathname === "/workspace" && origin.searchParams.get("view") === "units");
      return <div className="pw-module-content pw-native-context">
        {native.returnTo && <AppLink className="pw-back" href={native.returnTo}>{searchOrigin ? "Back to search results" : sourcesOrigin ? "Back to Sources" : "Back to previous view"}</AppLink>}
        <NativeChatGPTViewer selection={native.selection} onSelectionChange={onNativeSelectionChange} />
      </div>;
    }
    return <div className="pw-module-content"><WorkspaceSummary {...props} /><button type="button" className="pw-button" onClick={() => onOpen("context")}>Open Context</button><AppLink className="pw-button" href="/workspace?view=units">Choose another source</AppLink></div>;
  }
  if (section === "metadata" && selection) return <div className="pw-module-content">
    <WorkspaceSummary {...props} />
    <ContextSourceMetadataCard selection={selection} expanded />
  </div>;
  if (section === "workflow") return <UnitProcessProgress />;
  if (section === "graph") { const graph = graphSelection(props); return <div className="pw-module-content"><GraphModule nodes={graph.nodes} links={graph.links} caption={graph.caption} /></div>; }
  if (section === "provenance") return <div className="pw-module-content">
    <WorkspaceSummary {...props} />
    {source && <SummaryFields fields={[["Package", source.selection.unit_id], ["Occurrence", source.selection.occurrence_id], ["Membership", source.catalog.membership_state]]} />}
    {selection && <a className="pw-button" href={contextOriginalUrl(selection)} target="_blank" rel="noopener noreferrer">Open exact original</a>}
  </div>;
  if (section === "viewer" || section === "context" || section === "document") {
    if (selection && props.sourcePending) return <SummaryState title="Reading source type…">The source reader opens after its native type and version are available.</SummaryState>;
    if (selection && props.sourceError) return <SummaryState title="Source unavailable" error>{props.sourceError.message}</SummaryState>;
    const expected = section === "context" ? "ai_conversation" : section === "viewer" ? "human_messaging" : undefined;
    if (selection && source && expected && source.source.source_kind !== expected) return <div className="pw-module-state">
      <SummaryState title="Different source type">The selected source is {source.source.source_kind.replaceAll("_", " ")}. Its original type is preserved.</SummaryState>
      <button type="button" className="pw-button" onClick={() => onOpen(source.source.source_kind === "ai_conversation" ? "context" : source.source.source_kind === "human_messaging" ? "viewer" : "document")}>Open selected source reader</button>
    </div>;
    if (selection) {
      const rawStart = props.params.get("context_start"), start = rawStart === null ? undefined : Number(rawStart);
      return <ContextMessageReader selection={selection} conversationId={section === "context" ? props.params.get("conversation") || undefined : undefined} startOrdinal={start !== undefined && Number.isSafeInteger(start) && start >= 0 ? start : undefined} selectedOrdinal={selectedOrdinal} onSelectRecord={onSelectRecord} />;
    }
    if (section === "viewer" && raw) return <div className="pw-module-content"><SourceMessagePreview selection={raw} /></div>;
    if (section === "viewer") return <UnitIntakeWorkspace embedded initialView="reader" />;
    return <div className="pw-module-state"><SummaryState title="Select a source">{section === "context"
      ? "Choose an AI conversation in Sources to view its original and any retained content."
      : "Select a source document to inspect its original and retained extraction."}</SummaryState><button className="pw-button" type="button" onClick={() => onOpen("package")}>Open Sources</button></div>;
  }
  if (section === "chunks") return <div className="pw-module-content">
    <div className="pw-summary-tabs pw-module-tabs" role="group" aria-label="Knowledge Processing view">
      {(["proposed", "completed"] as const).map(view => <button type="button" key={view} aria-pressed={knowledgeView === view} onClick={() => onKnowledgeView(view)}>{view === "proposed" ? "Proposed" : "Completed"}</button>)}
    </div>
    <div hidden={knowledgeView !== "proposed"}>{props.containerId ? <ChunkDecision containerId={props.containerId} expanded /> : <SummaryState title="Select a container">Choose the package's container in Sources.</SummaryState>}</div>
    <div hidden={knowledgeView !== "completed"}>{handle && !selection ? <WorkspaceChunkReader key={handle} handle={handle} /> : <UnitIntakeWorkspace embedded initialView="datasets" />}</div>
  </div>;
  return <div className="pw-module-state">
    <WorkspaceSummary {...props} />
    <p className="pw-summary-description">The selected-source {allSections.find(entry => entry.id === section)?.title.toLocaleLowerCase()} view is not connected yet. Its status is unknown; no results or counts have been inferred.</p>
    <button type="button" className="pw-button" onClick={() => onOpen("package")}>Inspect source in Sources</button>
  </div>;
}
