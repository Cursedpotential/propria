/** Selected-source workspace with a right-side Agent Chat dock, source summaries and retained expanded modules.
 * Inputs: exact source pins and workspace navigation. Output: the approved domain overview.
 * Effects: authorized reads and navigation; mutations remain in existing expanded working modules.
 * Container binding (`container=<id>`, Container Studio listing → packages → files): Claude Code · Opus 5.5 · 2026-11-09.
 * Proposals link in the navigation (Matt approves agents' Studio proposals): Claude Code · Opus 5.5 · 2026-11-12.
 */
// Byline: Codex · GPT-6.1 Sol · 2026-11-16 (source-bound Proposed chunk review).
import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { QueryClientProvider, useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, FolderOpen, MessagesSquare } from "lucide-react";
import { AppLink, useAppNavigate, useBrowserSearchParams, useCurrentPath } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { queryClient } from "@/lib/query-client";
import { ChunkDecision } from "@/components/review/chunk-decision";
import { WorkspaceChunkReader } from "./chunk-reader";
import { UnitIntakeWorkspace } from "@/components/units/unit-intake-workspace";
import { UnitProcessProgress } from "@/components/units/unit-process-progress";
import { ActivityPage } from "@/components/activity/activity-page";
import { KnowledgeBrowser } from "@/components/knowledge/knowledge-browser";
import { ContextMessageReader } from "@/components/context/context-message-reader";
import { TanStackMessageViewer } from "./tanstack-message-viewer";
import { MessageWorkspace } from "./message-workspace";
import { ContextSourceMetadataCard, contextSourceTitle } from "@/components/context/context-source-metadata";
import {
  contextOriginalUrl,
  contextReaderKey,
  contextSelectionFromParams,
  readContextSource,
  type ContextSourceEnvelope,
} from "@/lib/context-reader-client";
import { useSourcesLive } from "@/components/studio/use-sources-live";
import { SourcesScreen } from "@/components/sources/sources-regions";
import { SourceMessagePreview } from "@/components/sbv/source-message-preview";
import { NativeChatGPTViewer } from "@/components/intake/native-chatgpt-panel";
import type { NativeChatGPTSelection } from "@/lib/native-chatgpt-location";
import {
  isSectionUnwired,
  SummaryFields,
  SummaryState,
  WorkspaceSummary,
  type WorkspaceSummaryProps,
} from "./workspace-summary";
import { AnalysisGraph } from "./analysis-graph";
import { RetainedContainerContext, RETAINED_CONTEXT_SECTIONS } from "./retained-context";
import { AnalysisTimelineModule } from "./analysis-timeline";
import { GeoModule } from "./geo/geo-module";
import { AgentChat } from "@/components/agent-chat/agent-chat";
import { useAgentWorkspaceTools } from "@/lib/agent-workspace-tools";
import { useMessageAiTools, type MessageAiRunScope, type MessageAiScope } from "@/lib/message-ai-tools";
import type { AgentChatContext } from "@/lib/agent-chat-client";
import { EndpointRegistryCard } from "@/components/endpoint-registry/EndpointRegistryCard";
import { containerLabel, selectedContainerId, useStudioContainerView } from "./container-data";
import {
  rawMessageSelection,
  isSystemSection,
  messageReaderLinked,
  workspaceHref,
  workspaceNavigationHref,
  workspaceLocation,
  workspaceNativeSelectionHref,
  workspaceNativeSessionKey,
  workspaceRecordOrdinal,
  workspaceSection,
  type WorkspaceSection,
} from "./workspace-state";
import { allSections, sections } from "./workspace-sections";
import { ChatDock, WorkspaceRail, WorkspaceTopbar, useChatDockOpen } from "./workspace-chrome";
import "./workspace.css";

/** The expanded Sources card: the one Sources screen (plan §5, regions A to E). Only the visible module streams live events.
 * Sources plan step 3, Claude Code · Opus 5.5 · 2026-11-21: the Intake | Catalog modes and their tabs are replaced by regions. */
function SourcesView({ active }: { active: boolean }) {
  useSourcesLive(active);
  return <SourcesScreen active={active} />;
}

/* The owner moved Agent Chat from the card grid into a right-side dock on 2026-11-22. */
const overviewSections = sections.filter((section) => section.id !== "chat");

function chunkOverviewRows<T>(items: T[]): T[][] {
  const rows: T[][] = [];
  for (let i = 0; i < items.length; i += 3) rows.push(items.slice(i, i + 3));
  return rows;
}

/** Render one QueryClient-backed source session; a record change does not remount the selected source's editors. */
export default function UnitWorkspacePage() {
  return (
    <QueryClientProvider client={queryClient}>
      <SelectedUnitWorkspace />
    </QueryClientProvider>
  );
}

/** Read canonical identity once and share it across compact metadata, provenance and native source previews. */
export function SelectedUnitWorkspace() {
  const params = useBrowserSearchParams();
  const { native, legacyParams } = workspaceLocation(params);
  const selection = contextSelectionFromParams(legacyParams);
  const raw = rawMessageSelection(legacyParams);
  const handle =
    legacyParams.get("package") || legacyParams.get("preview_handle") || legacyParams.get("resource") || "";
  const source = useQuery({
    queryKey: [...contextReaderKey(selection), "source"],
    queryFn: ({ signal }) => readContextSource(selection!, signal),
    enabled: !!selection,
    retry: false,
  });
  const identity =
    workspaceNativeSessionKey(native) ??
    JSON.stringify([selection, raw, handle, legacyParams.get("context_unit"), legacyParams.get("unit")]);
  return (
    <WorkspaceSession
      sourceIdentity={identity}
      source={source.data}
      sourcePending={!!selection && source.isPending}
      sourceError={source.error}
    />
  );
}

/** Keep expanded readers mounted on return, restoring the overview's source, focus and scroll. */
function WorkspaceSession({
  sourceIdentity,
  source,
  sourcePending,
  sourceError,
}: {
  sourceIdentity: string;
  source?: ContextSourceEnvelope;
  sourcePending: boolean;
  sourceError: Error | null;
}) {
  const params = useBrowserSearchParams();
  const pathname = useCurrentPath();
  const navigate = useAppNavigate();
  const { native, legacyParams } = workspaceLocation(params);
  const selection = contextSelectionFromParams(legacyParams);
  const raw = rawMessageSelection(legacyParams);
  const handle =
    legacyParams.get("package") || legacyParams.get("preview_handle") || legacyParams.get("resource") || "";
  const expanded = workspaceSection(params, source?.source.source_kind);
  const active = allSections.find((section) => section.id === expanded);
  const [visited, setVisited] = useState<WorkspaceSection[]>(expanded ? [expanded] : []);
  const [knowledgeView, setKnowledgeView] = useState<"proposed" | "completed">("completed");
  const [navigationOpen, setNavigationOpen] = useState(false);
  const [dockOpen, setDockOpen] = useChatDockOpen();
  const [dockChatHost, setDockChatHost] = useState<HTMLElement | null>(null);
  const [expandedChatHost, setExpandedChatHost] = useState<HTMLElement | null>(null);
  const [messageAiHost, setMessageAiHost] = useState<HTMLDivElement | null>(null);
  const [messageAiScope, setMessageAiScope] = useState<MessageAiScope | null>(null);
  const [messageAiAll, setMessageAiAll] = useState(false);
  const messageAiRunScope = useRef<MessageAiRunScope | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const origin = useRef<{ section: WorkspaceSection; element: HTMLElement | null; x: number; y: number } | null>(null);
  const previousExpanded = useRef<WorkspaceSection | null | undefined>(undefined);
  const packageId = legacyParams.get("context_unit") || legacyParams.get("unit");
  /* A cell binds the Workspace only when no narrower source (native pin, catalog selection, raw message, package) is pinned. */
  const containerId =
    native.kind === "none" && !(selection || raw || handle || packageId) ? selectedContainerId(legacyParams) : "";
  const containerView = useStudioContainerView(containerId);
  const selected = native.kind !== "none" || !!(selection || raw || handle || packageId || containerId);
  const sourceName =
    native.kind === "selected"
      ? "ChatGPT context"
      : native.kind === "invalid"
        ? "Selection unavailable"
        : containerId
          ? containerView.data
            ? containerLabel(containerView.data.container)
            : containerView.isError
              ? "Cell unavailable"
              : "Reading cell…"
          : source
            ? contextSourceTitle(source, source.source.source_ref.split("/").at(-1))
            : sourceError
              ? "Source unavailable"
              : sourcePending
                ? "Reading source…"
                : raw?.key.split("/").at(-1) || (handle || packageId ? "Selected package" : "No source selected");
  const recordOrdinal = workspaceRecordOrdinal(legacyParams);
  const agentContext: AgentChatContext = {
    source_label: sourceName,
    path: pathname,
    href: `${pathname}${params.size ? `?${params}` : ""}`,
    container_id: selectedContainerId(legacyParams) || undefined,
    package_id: selection?.unit_id || packageId || handle || undefined,
    source_ref: source?.source.source_ref || raw?.source_ref,
    version_id: selection?.version_id || raw?.provider_version_id || undefined,
    generation_id: selection?.generation_id,
    occurrence_id: selection?.occurrence_id,
    record_ordinal: recordOrdinal,
    ...(native.kind === "selected" ? { native_selection: native.selection } : {}),
  };
  const workspaceTools = useAgentWorkspaceTools(agentContext);
  const messageTools = useMessageAiTools(messageAiScope, messageAiAll, messageAiRunScope);
  const agentTools = useMemo(() => [...workspaceTools, ...messageTools], [workspaceTools, messageTools]);
  const summaryProps = {
    native,
    selection,
    source,
    sourcePending,
    sourceError,
    raw,
    handle,
    params: legacyParams,
    knowledgeView,
    onKnowledgeView: setKnowledgeView,
    containerId,
  };
  const messageSourceLinked = messageReaderLinked(legacyParams);
  const readerContext =
    selected &&
    expanded !== null &&
    !isSystemSection(expanded) &&
    expanded !== "chat" &&
    expanded !== "package" &&
    (expanded !== "viewer" || messageSourceLinked);
  const open = (section: WorkspaceSection, sourceLocal = false) => {
    if (!expanded)
      origin.current = {
        section,
        element: document.activeElement instanceof HTMLElement ? document.activeElement : null,
        x: window.scrollX,
        y: window.scrollY,
      };
    setVisited((current) => (current.includes(section) ? current : [...current, section]));
    setNavigationOpen(false);
    void navigate.push(sourceLocal ? workspaceHref(params, section) : workspaceNavigationHref(params, section));
  };
  const backToCards = () => {
    if (expanded) setVisited((current) => (current.includes(expanded) ? current : [...current, expanded]));
    void navigate.push(workspaceNavigationHref(params, null));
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
    if (native.kind === "none" && ordinal !== recordOrdinal)
      void navigate.replace(intakeWorkspaceHref(params, { record: String(ordinal) }, "/workspace"));
  };
  const updateNativeSelection = (next: NativeChatGPTSelection) =>
    void navigate.replace(workspaceNativeSelectionHref(params, next));
  /* The full Agent Chat page takes the chat over; the dock steps aside so one surface shows the conversation. */
  const dock = expanded === "chat" ? "hidden" : dockOpen ? "open" : "closed";
  return (
    <div className="pw-shell propria-workspace-v1" data-workspace-view={expanded || "overview"} data-chat-dock={dock}>
      <a className="sr-only focus:not-sr-only" href="#workspace-content">
        Skip to workspace
      </a>
      <WorkspaceTopbar
        navOpen={navigationOpen}
        onToggleNav={() => setNavigationOpen(!navigationOpen)}
        home={{ href: "/workspace", onClick: backToCards }}
        searchScope={expanded === "package" ? "external" : "file_system"}
        crumbs={
          <>
            <button type="button" onClick={backToCards}>
              Workspace
            </button>
            {readerContext && (
              <>
                <span aria-hidden="true">/</span>
                <strong title={sourceName}>{sourceName}</strong>
              </>
            )}
            {active && (
              <>
                <span aria-hidden="true">/</span>
                <span aria-current="page">{active.title}</span>
              </>
            )}
          </>
        }
        actions={
          readerContext && selection ? (
            <a className="pw-button" href={contextOriginalUrl(selection)} target="_blank" rel="noopener noreferrer">
              Open original
            </a>
          ) : undefined
        }
      />
      <WorkspaceRail
        open={navigationOpen}
        current={expanded ?? "overview"}
        container={containerId}
        onSelect={(place) => (place === "overview" ? backToCards() : open(place))}
      />
      <main className="pw-main" id="workspace-content">
        {/* Sources has one header of its own (Sources plan region A): the workspace heading is not drawn over it. */}
        <div className="pw-heading" hidden={expanded === "package" && native.kind === "none"}>
          <div>
            <h1 ref={heading} tabIndex={-1}>
              {(expanded === "chat" ? undefined : active?.title) ?? (containerId ? "Cell Workspace" : "Workspace")}
            </h1>
            <p>
              {(expanded === "chat" ? undefined : active?.detail) ??
                "Browse messages, knowledge, activity, and system operations."}
            </p>
          </div>
          {readerContext && (
            <div className="pw-unit">
              <FolderOpen size={24} />
              <div>
                <span>{containerId ? "Selected cell" : "Selected source"}</span>
                <strong>
                  <span className="pw-source-pin" title={sourceName}>
                    {sourceName}
                  </span>
                  {source && (
                    <span className="pw-pill pw-pill--blue">
                      {source.catalog.membership_state.replaceAll("_", " ").toUpperCase()}
                    </span>
                  )}
                </strong>
              </div>
              {native.kind === "selected" && (
                <div>
                  <span>Generation</span>
                  <strong className="pw-source-pin" title={native.selection.generationId}>
                    {native.selection.generationId}
                  </strong>
                </div>
              )}
              {(selection || raw) && (
                <div>
                  <span>{selection ? "Catalog version" : "Original version"}</span>
                  <strong
                    className="pw-source-pin"
                    title={selection?.version_id ?? raw?.provider_version_id ?? undefined}
                  >
                    {selection?.version_id ?? raw?.provider_version_id}
                  </strong>
                </div>
              )}
              {containerView.data && (
                <div>
                  <span>Cell ID</span>
                  <strong className="pw-source-pin" title={containerView.data.container.unit_id}>
                    {containerView.data.container.unit_id}
                  </strong>
                </div>
              )}
              {containerView.data && (
                <div>
                  <span>Indexed</span>
                  <strong className="pw-source-pin" title={containerView.data.container.indexed_at || undefined}>
                    {containerView.data.container.indexed_at || "Not recorded"}
                  </strong>
                </div>
              )}
              {source && (
                <div>
                  <span>Acquired</span>
                  <strong
                    className="pw-source-pin"
                    title={source.source.acquired_at || source.source.raw_acquired_at || undefined}
                  >
                    {source.source.acquired_at || source.source.raw_acquired_at || "Not supplied"}
                  </strong>
                </div>
              )}
            </div>
          )}
        </div>
        {expanded === "geo" ? (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <button type="button" className="pw-back" onClick={backToCards}>
              <ChevronLeft size={16} />
              Back to all cards
            </button>
          </div>
        ) : (
          active &&
          expanded !== "chat" &&
          (expanded !== "package" || native.kind !== "none") && (
            <button type="button" className="pw-back" onClick={backToCards}>
              <ChevronLeft size={16} />
              Back to all cards
            </button>
          )
        )}
        {readerContext && source?.warnings?.length ? (
          <p className="pw-summary-note" role="status">
            {source.warnings.join(" ")}
          </p>
        ) : null}
        {native.kind === "invalid" && !expanded && (
          <div className="pw-module-state">
            <SummaryState title="Selection unavailable" error>
              {native.message}
            </SummaryState>
            <AppLink className="pw-button" href="/workspace?view=units">
              Choose a source
            </AppLink>
          </div>
        )}
        {(() => {
          const activeOverview = overviewSections.filter((section) => !isSectionUnwired(section.id));
          const unwiredOverview = overviewSections.filter((section) => isSectionUnwired(section.id));
          const renderCard = (section: (typeof overviewSections)[number]) => {
            const Icon = section.icon;
            return (
              <section
                key={section.id}
                className={"pw-card pw-" + section.id}
                aria-labelledby={"pw-title-" + section.id}
              >
                <header className="pw-card-heading">
                  <h2 id={"pw-title-" + section.id}>
                    <button
                      type="button"
                      className="pw-card-heading-button"
                      id={"pw-open-" + section.id}
                      aria-label={"Open " + section.title}
                      onClick={() => open(section.id)}
                    >
                      <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
                      <span>{section.compact ?? section.title}</span>
                      <ChevronRight size={18} aria-hidden="true" />
                    </button>
                  </h2>
                </header>
                <WorkspaceSummary {...summaryProps} section={section.id} />
              </section>
            );
          };
          return (
            <div className="pw-grid" hidden={!!expanded}>
              {chunkOverviewRows(activeOverview).map((row, index) => (
                <div
                  className={
                    "pw-grid-row" +
                    (index >= 2 ? " pw-grid-row--analysis" : "") +
                    (row.length === 2 ? " pw-grid-row--pair" : "")
                  }
                  key={index}
                >
                  {row.map(renderCard)}
                </div>
              ))}
              {unwiredOverview.length > 0 && (
                <details className="pw-unwired-disclosure">
                  <summary>Not yet connected ({unwiredOverview.length})</summary>
                  <div className="pw-unwired-grid">{unwiredOverview.map(renderCard)}</div>
                </details>
              )}
            </div>
          );
        })()}
        {allSections
          .filter((section) => section.id === "chat" || visited.includes(section.id) || expanded === section.id)
          .map((section) => (
            <div
              key={section.id === "chat" ? "chat" : `${section.id}-${sourceIdentity}`}
              className="pw-module-panel"
              hidden={expanded !== section.id}
            >
              {section.id === "chat" ? (
                <div className="pw-grid pw-expanded">
                  <section className="pw-card pw-chat pw-chat-card-expanded" aria-label="Agent Chat">
                    <header className="pw-card-heading">
                      <h2>
                        <button
                          type="button"
                          className="pw-card-heading-button"
                          aria-label="Collapse Agent Chat"
                          onClick={backToCards}
                        >
                          <MessagesSquare size={20} strokeWidth={1.75} aria-hidden="true" />
                          <span>Agent Chat</span>
                          <ChevronLeft size={18} aria-hidden="true" />
                        </button>
                      </h2>
                    </header>
                    <div className="pw-chat-mount" ref={setExpandedChatHost} />
                  </section>
                </div>
              ) : section.id === "viewer" && !messageSourceLinked ? (
                params.get("mw_legacy") === "1" ? (
                  <TanStackMessageViewer selection={null} />
                ) : (
                  <MessageWorkspace aiHostRef={setMessageAiHost} onAiScopeChange={setMessageAiScope} />
                )
              ) : section.id === "package" && native.kind === "none" ? (
                <SourcesView active={expanded === "package"} />
              ) : (
                <div className="pw-grid pw-expanded">
                  <section className={"pw-card pw-" + section.id} aria-label={section.title}>
                    <ExpandedModule
                      {...summaryProps}
                      section={section.id}
                      selectedOrdinal={recordOrdinal}
                      onSelectRecord={updateRecord}
                      onNativeSelectionChange={updateNativeSelection}
                      onOpen={(next, sourceLocal) => open(next, sourceLocal)}
                    />
                  </section>
                </div>
              )}
            </div>
          ))}
      </main>
      <ChatDock
        state={dock}
        onOpen={() => setDockOpen(true)}
        onCollapse={() => setDockOpen(false)}
        onExpand={() => open("chat")}
        hostRef={setDockChatHost}
      />
      <AgentChat
        context={agentContext}
        tools={agentTools}
        target={expanded === "chat" ? expandedChatHost : dock === "open" ? dockChatHost : null}
        variant={expanded === "chat" ? "expanded" : "docked"}
        onOpenContext={() => open("context")}
        messageQuickBar={
          expanded === "viewer" && messageAiHost && messageAiScope
            ? {
                target: messageAiHost,
                scope: messageAiScope,
                allMessages: messageAiAll,
                onAllMessages: (value) => {
                  messageAiRunScope.current = null;
                  setMessageAiAll(value);
                },
                onOpenChat: () => setDockOpen(true),
                onCaptureScope: () => {
                  messageAiRunScope.current = { scope: messageAiScope, allMessages: messageAiAll };
                },
              }
            : undefined
        }
      />
    </div>
  );
}

function ExpandedModule(
  props: WorkspaceSummaryProps & {
    selectedOrdinal?: number;
    onSelectRecord: (ordinal: number) => void;
    onNativeSelectionChange: (selection: NativeChatGPTSelection) => void;
    onOpen: (section: WorkspaceSection, sourceLocal?: boolean) => void;
  }
) {
  const {
    section,
    native,
    selection,
    source,
    raw,
    handle,
    knowledgeView,
    onKnowledgeView,
    selectedOrdinal,
    onSelectRecord,
    onNativeSelectionChange,
    onOpen,
  } = props;
  if (section === "endpoints") return <EndpointRegistryPanel />;
  if (section === "geo") return <GeoModule />;
  if (section === "graph")
    return (
      <div className="pw-module-content">
        <AnalysisGraph
          containerId={props.params.get("tl_container") || ""}
          packageId={props.params.get("tl_package") || ""}
        />
      </div>
    );
  if (section === "timeline" || section === "claims")
    return (
      <AnalysisTimelineModule
        section={section}
        containerId={props.params.get("tl_container") || ""}
        packageId={props.params.get("tl_package") || ""}
      />
    );
  if (section === "media")
    return (
      <SummaryState title="Media browser unavailable" unavailable>
        A system-wide recording and transcript inventory is not connected yet.
      </SummaryState>
    );
  if (native.kind === "invalid")
    return (
      <div className="pw-module-content">
        <SummaryState title="Selection unavailable" error>
          {native.message}
        </SummaryState>
        <AppLink className="pw-button" href="/workspace?view=units">
          Browse Sources
        </AppLink>
      </div>
    );
  if (section === "workflow" && !(props.params.get("context_unit") || props.params.get("unit") || props.containerId))
    return (
      <div className="pw-module-content">
        <ActivityPage />
      </div>
    );
  if (section === "chunks" && !(props.containerId || selection || handle || native.kind === "selected"))
    return (
      <div className="pw-module-content">
        <KnowledgeBrowser />
      </div>
    );
  if (props.containerId && RETAINED_CONTEXT_SECTIONS.has(section))
    return (
      <div className="pw-module-content">
        <RetainedContainerContext containerId={props.containerId} section={section} params={props.params} expanded />
      </div>
    );
  if (native.kind === "selected") {
    if (section === "context") {
      const origin = native.returnTo ? new URL(native.returnTo, "https://workbench.invalid") : undefined;
      const searchOrigin = origin?.pathname === "/search" || origin?.pathname === "/m/search";
      const sourcesOrigin =
        origin?.pathname === "/sources" ||
        (origin?.pathname === "/workspace" && origin.searchParams.get("view") === "units");
      return (
        <div className="pw-module-content pw-native-context">
          {native.returnTo && (
            <AppLink className="pw-back" href={native.returnTo}>
              {searchOrigin ? "Back to search results" : sourcesOrigin ? "Back to Sources" : "Back to previous view"}
            </AppLink>
          )}
          <NativeChatGPTViewer selection={native.selection} onSelectionChange={onNativeSelectionChange} />
        </div>
      );
    }
    return (
      <div className="pw-module-content">
        <WorkspaceSummary {...props} />
        <button type="button" className="pw-button" onClick={() => onOpen("context", true)}>
          Open Context
        </button>
        <AppLink className="pw-button" href="/workspace?view=units">
          Choose another source
        </AppLink>
      </div>
    );
  }
  if (section === "metadata" && selection)
    return (
      <div className="pw-module-content">
        <WorkspaceSummary {...props} />
        <ContextSourceMetadataCard selection={selection} expanded />
      </div>
    );
  if (section === "workflow") return <UnitProcessProgress />;
  if (section === "provenance")
    return (
      <div className="pw-module-content">
        <WorkspaceSummary {...props} />
        {source && (
          <SummaryFields
            fields={[
              ["Package", source.selection.unit_id],
              ["Occurrence", source.selection.occurrence_id],
              ["Membership", source.catalog.membership_state],
            ]}
          />
        )}
        {selection && (
          <a className="pw-button" href={contextOriginalUrl(selection)} target="_blank" rel="noopener noreferrer">
            Open exact original
          </a>
        )}
      </div>
    );
  if (section === "viewer" || section === "context" || section === "document") {
    if (selection && props.sourcePending)
      return (
        <SummaryState title="Reading source type…">
          The source reader opens after its native type and version are available.
        </SummaryState>
      );
    if (selection && props.sourceError)
      return (
        <SummaryState title="Source unavailable" error>
          {props.sourceError.message}
        </SummaryState>
      );
    const expected = section === "context" ? "ai_conversation" : section === "viewer" ? "human_messaging" : undefined;
    if (selection && source && expected && source.source.source_kind !== expected)
      return (
        <div className="pw-module-state">
          <SummaryState title="Different source type">
            The selected source is {source.source.source_kind.replaceAll("_", " ")}. Its original type is preserved.
          </SummaryState>
          <button
            type="button"
            className="pw-button"
            onClick={() =>
              onOpen(
                source.source.source_kind === "ai_conversation"
                  ? "context"
                  : source.source.source_kind === "human_messaging"
                    ? "viewer"
                    : "document",
                true
              )
            }
          >
            Open selected source reader
          </button>
        </div>
      );
    if (selection) {
      const rawStart = props.params.get("context_start"),
        start = rawStart === null ? undefined : Number(rawStart);
      return (
        <ContextMessageReader
          selection={selection}
          conversationId={section === "context" ? props.params.get("conversation") || undefined : undefined}
          startOrdinal={start !== undefined && Number.isSafeInteger(start) && start >= 0 ? start : undefined}
          selectedOrdinal={selectedOrdinal}
          onSelectRecord={onSelectRecord}
        />
      );
    }
    if (section === "viewer" && raw)
      return (
        <div className="pw-module-content">
          <SourceMessagePreview selection={raw} />
        </div>
      );
    if (section === "viewer") {
      if (["raw_message_source", "occurrence", "version", "generation"].some((key) => props.params.has(key))) {
        return (
          <SummaryState title="Source selection unavailable" error>
            Open this source with its complete version and occurrence coordinates from Sources.
          </SummaryState>
        );
      }
      return <UnitIntakeWorkspace />;
    }
    return (
      <div className="pw-module-state">
        <SummaryState title={section === "context" ? "Browse retained context" : "Browse documents"}>
          {section === "context"
            ? "Search ingested content to open a conversation and its original or retained works."
            : "Search for documents, then inspect the original and retained extraction."}
        </SummaryState>
        <div className="flex flex-wrap gap-2">
          <AppLink className="pw-button" href="/search?scope=platform">
            Search ingested content
          </AppLink>
          <button className="pw-button" type="button" onClick={() => onOpen("package")}>
            Browse Sources
          </button>
        </div>
      </div>
    );
  }
  if (section === "chunks")
    return (
      <div className="pw-module-content">
        <div className="pw-summary-tabs pw-module-tabs" role="group" aria-label="Knowledge Processing view">
          {(["proposed", "completed"] as const).map((view) => (
            <button
              type="button"
              key={view}
              aria-pressed={knowledgeView === view}
              onClick={() => onKnowledgeView(view)}
            >
              {view === "proposed" ? "Proposed" : "Completed"}
            </button>
          ))}
        </div>
        <div hidden={knowledgeView !== "proposed"}>
          {props.containerId ? (
            <ChunkDecision containerId={props.containerId} expanded />
          ) : (
            <SummaryState title="Select a cell">Choose the package&apos;s cell in Sources.</SummaryState>
          )}
        </div>
        <div hidden={knowledgeView !== "completed"}>
          {handle && !selection ? (
            <WorkspaceChunkReader key={handle} handle={handle} />
          ) : (
            <SummaryState title="Select a package">
              Choose a package in Sources to read its completed chunks.
            </SummaryState>
          )}
        </div>
      </div>
    );
  return (
    <div className="pw-module-state">
      <WorkspaceSummary {...props} />
      <p className="pw-summary-description">
        This reader is not connected to a source-specific record here. Browse Sources to open an exact original.
      </p>
      <button type="button" className="pw-button" onClick={() => onOpen("package")}>
        Browse Sources
      </button>
    </div>
  );
}

/** Endpoint registry panel for workspace - shows all endpoints by category */
function EndpointRegistryPanel() {
  return (
    <div className="pw-module-content">
      <EndpointRegistryCard />
    </div>
  );
}
