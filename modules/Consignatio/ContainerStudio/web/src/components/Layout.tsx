// Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
import { Link, Outlet, useLocation } from "@tanstack/react-router";
import {
  Box,
  Boxes,
  ChartNetwork,
  ChevronRight,
  Database,
  FolderSearch,
  Layers3,
  ListFilter,
  SearchCheck,
  Settings,
  ShieldCheck,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api";

const nav = [
  { to: "/", label: "Overview", icon: Boxes },
  { to: "/discover", label: "Discovery", icon: FolderSearch },
  { to: "/containers", label: "Cells", icon: Layers3 },
  { to: "/packages", label: "Candidate packages & triage", icon: ListFilter },
  { to: "/roster", label: "People roster", icon: ChartNetwork },
  { to: "/findings", label: "Missing links", icon: SearchCheck },
  { to: "/settings", label: "Settings", icon: Settings },
] as const;

export function Layout() {
  const location = useLocation();
  const { data: settings } = useQuery({ queryKey: ["settings"], queryFn: api.settings, retry: false });
  const current = nav.find((v) => v.to === location.pathname);
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-logo">
            <Box size={22} strokeWidth={1.8} />
          </span>
          <div>
            <strong>Cell Studio</strong>
            <small>Source intelligence</small>
          </div>
        </div>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="nav-links">
          {nav.map(({ to, label, icon: Icon }) => (
            <Link
              key={to}
              to={to}
              className="nav-link"
              activeProps={{ className: "nav-link active" }}
              activeOptions={{ exact: true }}
            >
              <Icon size={18} strokeWidth={1.8} />
              <span>{label}</span>
              {location.pathname === to && <ChevronRight className="nav-chevron" size={16} />}
            </Link>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="system-label">
            <Database size={15} />
            <span>DATABASE BACKEND</span>
          </div>
          <div className="system-value">
            <span className={"system-dot " + (settings?.available ? "online" : "offline")}></span>
            <strong>{settings?.database.mode === "hosted" ? "Hosted SurrealDB" : "Embedded SurrealKV"}</strong>
          </div>
          <div className="sidebar-footnote">
            {settings?.database.namespace ?? "container_studio"} / {settings?.database.database ?? "workspace"}
          </div>
          <div className="sidebar-version">BUILD 0.3.0</div>
        </div>
      </aside>
      <div className="main-column">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <ChevronRight size={14} /> <strong>{current?.label ?? "Overview"}</strong>
          </div>
          <div className="topbar-right">
            <span className="read-only">
              <ShieldCheck size={14} /> Sources preserved
            </span>
            <Link className="topbar-action" to="/discover">
              <SearchCheck size={16} /> Run scan
            </Link>
          </div>
        </header>
        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
