/** One app frame: the Workspace's top bar, rail and right-side Agent Chat dock, shared by every desktop screen.
 * Matt, 2026-11-23 03:17 EST ("do the one app shell next"), review item 2A in docs/planning/workbench-review-20261122/REVIEW.md:
 * Search, Proposals and Processing used to open in their own shells and drop the selected cell.
 * `WorkspaceFrame` wraps those screens; the Workspace page composes the same top bar, rail and dock itself because it keeps
 * its own card, focus and expanded-chat state. A selected cell rides along in every rail link (`container=`).
 * Claude Code · Opus 5.5 · 2026-11-23.
 */
import { useEffect, useState, type ReactNode } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Home,
  Inbox,
  Maximize2,
  Menu,
  MessagesSquare,
  PanelRightClose,
  PanelRightOpen,
  Search,
  Settings2,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { AgentChat } from "@/components/agent-chat/agent-chat";
import type { AgentChatContext } from "@/lib/agent-chat-client";
import { useAgentWorkspaceTools } from "@/lib/agent-workspace-tools";
import { queryClient } from "@/lib/query-client";
import { messageTablesHref } from "@/lib/sbv-viewer-link";
import { AppLink, useAppNavigate, useBrowserSearchParams, useCurrentPath } from "@/lib/router-compat";
import { WorkspaceSearchButton } from "@/app/search/workspace-search";
import type { SearchScope } from "@/lib/search-model";
import { containerLabel, selectedContainerId, useStudioContainerView } from "./container-data";
import { navigationSections, navLabels, railGroups } from "./workspace-sections";
import { WaitingOnYou } from "./waiting-on-you";
import { workspaceView, type WorkspaceSection } from "./workspace-state";
import "./workspace.css";

/** A place the rail can show as current: the overview, a Workspace section, or one of the framed screens. */
export type RailPlace = WorkspaceSection | "overview" | "search" | "proposals" | "sms";

/** Link to a rail place, keeping the selected cell. Inputs: place and optional cell id. Output: an app href. */
export function workspaceLink(place: RailPlace, container?: string): string {
  const params = new URLSearchParams();
  if (container) params.set("container", container);
  if (place === "workflow") return `/activity${params.size ? `?${params}` : ""}`;
  if (place === "search" || place === "proposals" || place === "sms")
    return `/${place}${params.size ? `?${params}` : ""}`;
  if (place !== "overview") params.set("view", workspaceView(place));
  return `/workspace${params.size ? `?${params}` : ""}`;
}

const DOCK_KEY = "pw-chat-dock-open";
/** Remember whether the chat dock is open, per browser. Storage can be blocked, so the dock defaults to open. */
export function useChatDockOpen(): [boolean, (open: boolean) => void] {
  const [open, setOpen] = useState(() => {
    try {
      return window.localStorage.getItem(DOCK_KEY) !== "false";
    } catch {
      return true;
    }
  });
  useEffect(() => {
    try {
      window.localStorage.setItem(DOCK_KEY, String(open));
    } catch {
      /* the dock still works without storage */
    }
  }, [open]);
  return [open, setOpen];
}

/** The top bar: navigation toggle (narrow screens), brand, breadcrumb, actions and the signed-in chip. */
export function WorkspaceTopbar({
  navOpen,
  onToggleNav,
  home,
  crumbs,
  actions,
  searchScope = "file_system",
}: {
  navOpen: boolean;
  onToggleNav: () => void;
  home: { href: string; onClick?: () => void };
  crumbs: ReactNode;
  actions?: ReactNode;
  searchScope?: SearchScope | null;
}) {
  const brand = (
    <>
      <img
        className="pw-brand-mark"
        src="/brand/approved-workspace.png"
        width={30}
        height={32}
        alt=""
        aria-hidden="true"
        draggable={false}
      />
      <span>PROPRIA</span>
    </>
  );
  return (
    <header className="pw-topbar">
      <button
        type="button"
        className="pw-navigation-toggle"
        aria-controls="pw-workspace-navigation"
        aria-expanded={navOpen}
        onClick={onToggleNav}
      >
        <Menu size={20} />
        <span>Navigation</span>
      </button>
      {home.onClick ? (
        <button type="button" onClick={home.onClick} className="pw-brand" aria-label="Propria workspace">
          {brand}
        </button>
      ) : (
        <AppLink href={home.href} className="pw-brand" aria-label="Propria workspace">
          {brand}
        </AppLink>
      )}
      <nav className="pw-breadcrumb" aria-label="Source breadcrumb">
        {crumbs}
      </nav>
      <div className="pw-top-actions">
        {searchScope && <WorkspaceSearchButton className="pw-icon-button" scope={searchScope} />}
        {actions}
        <span className="pw-avatar-chip" aria-label="Signed in as Matt Salem" title="Matt Salem">
          MS
        </span>
      </div>
    </header>
  );
}

/** The rail. With `onSelect`, Workspace places are buttons handled by the Workspace page; otherwise every entry is a link. */
export function WorkspaceRail({
  open,
  current,
  container,
  messageSourceLinked = false,
  onSelect,
}: {
  open: boolean;
  current: RailPlace | null;
  container?: string;
  messageSourceLinked?: boolean;
  onSelect?: (place: WorkspaceSection | "overview") => void;
}) {
  const byId = new Map(navigationSections.map((section) => [section.id, section]));
  const entry = (place: RailPlace, Icon: LucideIcon, label: string, title?: string) => {
    const active = current === place;
    const externalMessages = place === "viewer" && !messageSourceLinked;
    const shared = {
      className: active ? "pw-nav-active" : "",
      "aria-current": active ? ("page" as const) : undefined,
      title: externalMessages ? "Opens SBV message tables" : title,
    };
    const body = (
      <>
        <Icon size={20} />
        <span>{label}</span>
        {externalMessages && <ArrowUpRight size={14} aria-hidden="true" className="pw-nav-external" />}
      </>
    );
    if (externalMessages) {
      return (
        <a key={place} href={messageTablesHref(container)} {...shared}>
          {body}
        </a>
      );
    }
    if (place === "search" && !active) {
      return (
        <WorkspaceSearchButton key={place} scope={current === "package" ? "external" : "file_system"}>
          {body}
        </WorkspaceSearchButton>
      );
    }
    return onSelect && place !== "search" && place !== "proposals" && place !== "sms" && place !== "workflow" ? (
      <button type="button" key={place} {...shared} onClick={() => onSelect(place)}>
        {body}
      </button>
    ) : (
      <AppLink key={place} href={workspaceLink(place, container)} {...shared}>
        {body}
      </AppLink>
    );
  };
  return (
    <aside
      id="pw-workspace-navigation"
      className="pw-sidebar"
      data-open={String(open)}
      aria-label="Workspace navigation"
    >
      {entry("overview", Home, "Workspace")}
      <WaitingOnYou />
      {railGroups.map((group) => (
        <div key={group.label} className="pw-sidebar-group" role="group" aria-label={group.label}>
          <span className="pw-sidebar-group-label">{group.label}</span>
          {group.ids.map((id) => {
            if (id === "sms") return entry(id, MessagesSquare, "SMS review", "Review threads before export");
            if (id === "proposals") return entry(id, Inbox, "Proposals", "Review and approve what agents propose");
            if (id === "search") return entry(id, Search, "Search", "Search");
            const section = byId.get(id);
            if (!section) return null;
            return entry(
              section.id,
              section.icon,
              navLabels[section.id] ?? section.compact ?? section.title,
              section.title
            );
          })}
        </div>
      ))}
      <div className="pw-sidebar-bottom">
        <AppLink href="/tools">
          <Settings2 size={20} />
          <span>Settings</span>
        </AppLink>
      </div>
    </aside>
  );
}

/** The right-side dock: open with the chat mounted in `hostRef`, collapsed to a strip, or hidden. */
export function ChatDock({
  state,
  onOpen,
  onCollapse,
  onExpand,
  hostRef,
}: {
  state: "open" | "closed" | "hidden";
  onOpen: () => void;
  onCollapse: () => void;
  onExpand: () => void;
  hostRef: (element: HTMLElement | null) => void;
}) {
  return (
    <aside className="pw-chat-dock" aria-label="Agent Chat" hidden={state === "hidden"}>
      {state === "open" ? (
        <>
          <header className="pw-chat-dock-heading">
            <MessagesSquare size={18} strokeWidth={1.75} aria-hidden="true" />
            <h2>Agent Chat</h2>
            <button
              type="button"
              className="pw-chat-dock-button"
              id="pw-open-chat"
              aria-label="Open full Agent Chat"
              title="Open full Agent Chat"
              onClick={onExpand}
            >
              <Maximize2 size={16} />
            </button>
            <button
              type="button"
              className="pw-chat-dock-button"
              aria-label="Collapse Agent Chat"
              title="Collapse Agent Chat"
              aria-expanded="true"
              onClick={onCollapse}
            >
              <PanelRightClose size={16} />
            </button>
          </header>
          <div className="pw-chat-mount" ref={hostRef} />
        </>
      ) : (
        <button
          type="button"
          className="pw-chat-dock-reopen"
          aria-label="Open Agent Chat"
          title="Open Agent Chat"
          aria-expanded="false"
          onClick={onOpen}
        >
          <PanelRightOpen size={18} aria-hidden="true" />
          <span>Agent Chat</span>
        </button>
      )}
    </aside>
  );
}

/** Wrap a non-Workspace screen in the one app frame. `crumbs` is the breadcrumb after Workspace and the selected cell. */
export function WorkspaceFrame({
  current,
  crumbs,
  children,
}: {
  current: RailPlace;
  crumbs: ReactNode;
  children: ReactNode;
}) {
  return (
    <QueryClientProvider client={queryClient}>
      <Frame current={current} crumbs={crumbs}>
        {children}
      </Frame>
    </QueryClientProvider>
  );
}

function Frame({ current, crumbs, children }: { current: RailPlace; crumbs: ReactNode; children: ReactNode }) {
  const params = useBrowserSearchParams();
  const pathname = useCurrentPath();
  const navigate = useAppNavigate();
  const container = selectedContainerId(params);
  const view = useStudioContainerView(container);
  const containerName = !container
    ? ""
    : view.data
      ? containerLabel(view.data.container)
      : view.isError
        ? "Cell unavailable"
        : "Reading cell…";
  const [navOpen, setNavOpen] = useState(false);
  const [dockOpen, setDockOpen] = useChatDockOpen();
  const [host, setHost] = useState<HTMLElement | null>(null);
  const pathPackageMatch = pathname.match(/^\/package\/([^/]+)/);
  const framePackageId =
    (pathPackageMatch ? decodeURIComponent(pathPackageMatch[1]) : "") ||
    params.get("package") ||
    params.get("context_unit") ||
    params.get("unit") ||
    params.get("chat_package") ||
    "";
  const context: AgentChatContext = {
    source_label: containerName || "No source selected",
    path: pathname,
    href: `${pathname}${params.size ? `?${params}` : ""}`,
    container_id: container || undefined,
    package_id: framePackageId || undefined,
  };
  const tools = useAgentWorkspaceTools(context);
  return (
    <div
      className="pw-shell propria-workspace-v1"
      data-workspace-view={current}
      data-chat-dock={dockOpen ? "open" : "closed"}
    >
      <a className="sr-only focus:not-sr-only" href="#workspace-content">
        Skip to workspace
      </a>
      <WorkspaceTopbar
        navOpen={navOpen}
        onToggleNav={() => setNavOpen(!navOpen)}
        home={{ href: workspaceLink("overview", container) }}
        searchScope={current === "search" ? null : "file_system"}
        crumbs={
          <>
            <AppLink href={workspaceLink("overview", container)}>Workspace</AppLink>
            {container && (
              <>
                <span aria-hidden="true">/</span>
                <strong title={containerName}>{containerName}</strong>
              </>
            )}
            <span aria-hidden="true">/</span>
            {crumbs}
          </>
        }
      />
      <WorkspaceRail open={navOpen} current={current} container={container} />
      <main className="pw-main pw-main--framed" id="workspace-content">
        {children}
      </main>
      <ChatDock
        state={dockOpen ? "open" : "closed"}
        onOpen={() => setDockOpen(true)}
        onCollapse={() => setDockOpen(false)}
        onExpand={() => void navigate.push(workspaceLink("chat", container))}
        hostRef={setHost}
      />
      <AgentChat
        context={context}
        tools={tools}
        target={dockOpen ? host : null}
        variant="docked"
        onOpenContext={() => void navigate.push(workspaceLink("context", container))}
      />
    </div>
  );
}
