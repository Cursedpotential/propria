// Byline: Claude Code · Sonnet (agent) · 2026-07-22 (C3: Records/Evidence Queue/Schemas page titles)
// Byline: Codex · GPT-5 · 2026-08-16 (Knowledge + Surreal projection page titles)
// Byline: Codex · GPT-5 · 2026-08-28 (unified product header)
// Byline: Codex · GPT-5 · 2026-08-29 (remove legacy dependency strip)
// Byline: Codex · GPT-5 · 2026-08-29 (fixed single-case scope)
// Byline: Codex · GPT-5 · 2026-08-29 (approved full-width case-context header)
// Byline: Codex · GPT-5.6-Sol · 2026-08-30 (surface navigation title registry)
"use client";
// Byline: Codex · GPT-6 · 2026-10-06 (Probata Workbench workflow identity).
// Byline: Claude Code · Opus 5.5 · 2026-11-10 (light/dark toggle removed; the workspace is dark only)

import { AlertTriangle, Loader2, ShieldCheck } from "lucide-react";
import { WorkspaceSearchButton } from "@/app/search/workspace-search";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { useFixedCase } from "@/lib/fixed-case-context";
import { navigationTitle } from "@/platform-ui/navigation";
import { useCurrentPath } from "@/lib/router-compat";

export function Header() {
  const pathname = useCurrentPath();
  const { matter, primaryCourtCase, loading, error } = useFixedCase();
  const pageTitle = navigationTitle(pathname) || "Probata Workbench";

  return (
    <header className="relative z-20 grid h-[74px] shrink-0 grid-cols-[14.5rem_minmax(0,1fr)_auto] items-stretch bg-pw-chrome text-pw-text-primary">
      <div className="flex items-center gap-3 border-r border-pw-border-subtle px-4">
        <SidebarTrigger className="text-pw-text-primary/70 hover:bg-pw-text-primary/10 hover:text-pw-text-primary" />
        <div className="grid h-9 w-9 place-items-center border border-pw-border-control bg-pw-surface-raised font-mono text-lg font-semibold">
          P
        </div>
        <div className="min-w-0">
          <strong className="block truncate text-sm">Probata</strong>
          <span className="block truncate text-[10px] text-pw-text-muted">Workbench</span>
        </div>
      </div>
      <div className="flex min-w-0 flex-col justify-center border-r border-pw-border-subtle px-5">
        {loading ? (
          <span className="flex items-center gap-2 text-xs text-pw-text-muted">
            <Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading fixed case
          </span>
        ) : matter ? (
          <>
            <strong className="truncate text-sm">{matter.title}</strong>
            <span className="truncate text-[11px] text-pw-text-muted">
              {primaryCourtCase?.court_name || primaryCourtCase?.caption || "Primary proceeding unavailable"}
              {primaryCourtCase?.case_type ? ` · ${primaryCourtCase.case_type.replaceAll("_", " ")}` : ""}
            </span>
          </>
        ) : (
          <span role="alert" className="flex items-center gap-2 text-xs text-pw-danger">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" />{" "}
            <span className="truncate" title={error ?? undefined}>
              Fixed case unavailable{error ? `: ${error}` : ""}
            </span>
          </span>
        )}
      </div>
      <div className="flex items-center gap-4 px-5">
        {pathname !== "/search" && <WorkspaceSearchButton className="pw-icon-button" />}
        <div className="hidden min-w-0 text-right lg:block">
          <strong className="block truncate text-xs">{pageTitle}</strong>
          <span className="flex items-center justify-end gap-1 text-[10px] text-pw-positive">
            <ShieldCheck className="h-3 w-3" /> Fixed scope
          </span>
        </div>
      </div>
    </header>
  );
}
