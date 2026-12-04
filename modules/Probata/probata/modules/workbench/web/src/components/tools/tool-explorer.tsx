// Byline: Claude Code · Sonnet (agent) · 2026-07-21 (C2.7: Essentials shelf, retry, full descriptions)
// Byline: Codex · GPT-6 · 2026-10-07 (read-only governed catalog)
"use client";

/**
 * Read-only tool catalog (C2.7 — requirements addendum 8 / owner directive #2):
 *  - a pinned "Essentials" shelf, always first, config-driven via
 *    lib/tools-essentials.ts (isEssential) — flattened across servers, so
 *    it's not itself collapsible/grouped;
 *  - everything else grouped under its own server, collapsed by default,
 *    expandable, and force-expanded while a search is active;
 *  - search matches name OR description, across every section;
 *  - each server card that came back with an `error` gets a Retry button
 *    that re-runs the same GET /api/tools aggregate call;
 *  - descriptions render fully (not truncated) — a 1-line clamp in list
 *    rows (`line-clamp-1`, a native Tailwind v4 utility, no plugin), the
 *    complete text in the detail-pane header.
 */
import { useEffect, useMemo, useState } from "react";
import { ChevronDown, ChevronRight, RotateCw, Search } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { listTools } from "@/lib/api-client";
import { AppLink } from "@/lib/router-compat";
import { cn } from "@/lib/utils";
import { isEssential } from "@/lib/tools-essentials";
import type { McpTool, ToolServerGroup } from "@/lib/shared/types";

interface FlatTool {
  serverKey: string;
  serverLabel: string;
  tool: McpTool;
}

function matchesSearch(tool: McpTool, q: string): boolean {
  if (!q) return true;
  return tool.name.toLowerCase().includes(q) || (tool.description ?? "").toLowerCase().includes(q);
}

/** Browse governed MCP contracts without offering the retired monitor route.
 * Input: the governed catalog. Output: searchable descriptions.
 * Effect: read-only tools/list; use the separate source-pinned form for execution.
 */
export function ToolExplorer() {
  const [servers, setServers] = useState<ToolServerGroup[]>([]);
  const [loading, setLoading] = useState(true);
  const [retrying, setRetrying] = useState(false);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [selected, setSelected] = useState<{ serverKey: string; tool: McpTool } | null>(null);

  const fetchServers = () => {
    return listTools()
      .then((next) => {
        setServers(next);
        setCatalogError(null);
      })
      .catch(() => {
        setServers([]);
        setSelected(null);
        setCatalogError("The governed tool catalog could not be loaded.");
      });
  };

  useEffect(() => {
    fetchServers().finally(() => setLoading(false));
  }, []);

  const handleRetry = () => {
    setRetrying(true);
    fetchServers().finally(() => setRetrying(false));
  };

  const q = search.trim().toLowerCase();

  const allTools: FlatTool[] = useMemo(
    () => servers.flatMap((s) => (s.tools ?? []).map((tool) => ({ serverKey: s.key, serverLabel: s.label, tool }))),
    [servers]
  );

  const essentialFlat = useMemo(
    () => allTools.filter((f) => isEssential(f.serverKey, f.tool.name) && matchesSearch(f.tool, q)),
    [allTools, q]
  );

  const essentialKeySet = useMemo(
    () => new Set(essentialFlat.map((f) => `${f.serverKey}::${f.tool.name}`)),
    [essentialFlat]
  );

  const groupedServers = useMemo(
    () =>
      servers.map((s) => ({
        ...s,
        tools: (s.tools ?? []).filter((t) => !essentialKeySet.has(`${s.key}::${t.name}`) && matchesSearch(t, q)),
      })),
    [servers, essentialKeySet, q]
  );

  const handleSelect = (serverKey: string, tool: McpTool) => {
    setSelected({ serverKey, tool });
  };

  const toggleExpanded = (key: string) => setExpanded((prev) => ({ ...prev, [key]: !prev[key] }));

  const isExpanded = (key: string) => (q ? true : !!expanded[key]);

  const renderToolButton = (f: FlatTool, showServerBadge: boolean) => (
    <li key={`${f.serverKey}::${f.tool.name}`}>
      <button
        type="button"
        onClick={() => handleSelect(f.serverKey, f.tool)}
        className={cn(
          "w-full rounded-pw-control px-2 py-1.5 text-left text-xs hover:bg-pw-surface-hover",
          selected?.serverKey === f.serverKey &&
            selected?.tool.name === f.tool.name &&
            "bg-pw-surface-hover font-medium"
        )}
      >
        <div className="flex items-center gap-1.5">
          <span className="truncate font-medium">{f.tool.name}</span>
          {showServerBadge && (
            <Badge variant="outline" className="text-[9px] shrink-0">
              {f.serverLabel}
            </Badge>
          )}
        </div>
        {f.tool.description && <p className="line-clamp-1 text-[11px] text-pw-text-muted">{f.tool.description}</p>}
      </button>
    </li>
  );

  return (
    <div className="grid gap-4 lg:grid-cols-[340px_1fr]">
      <Card className="h-fit">
        <CardHeader>
          <CardTitle>Servers &amp; tools</CardTitle>
          <div className="relative mt-2">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-pw-text-muted" />
            <Input
              className="pl-8"
              placeholder="Search tools (name or description)…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {catalogError && (
            <div role="alert" className="flex items-center gap-2 text-xs text-pw-danger">
              <span>{catalogError}</span>
              <Button variant="outline" size="sm" onClick={handleRetry} disabled={retrying}>
                Retry
              </Button>
            </div>
          )}
          {loading ? (
            <div className="space-y-2">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-8 w-full" />
              ))}
            </div>
          ) : (
            <>
              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-semibold">Essentials</p>
                  <Badge variant="outline" className="text-[10px]">
                    {essentialFlat.length}
                  </Badge>
                </div>
                {essentialFlat.length === 0 ? (
                  <p className="text-xs text-pw-text-muted">
                    {q ? "No essentials match your search." : "No essentials configured yet."}
                  </p>
                ) : (
                  <ul className="space-y-0.5">{essentialFlat.map((f) => renderToolButton(f, true))}</ul>
                )}
              </div>

              {groupedServers.length === 0 ? (
                <p className="text-sm text-pw-text-muted">No MCP servers configured.</p>
              ) : (
                groupedServers.map((server) => (
                  <div key={server.key} className="space-y-1.5 border-t pt-3 first:border-t-0 first:pt-0">
                    <div className="flex items-center justify-between">
                      <button
                        type="button"
                        onClick={() => toggleExpanded(server.key)}
                        className="flex items-center gap-1 text-sm font-semibold hover:underline"
                      >
                        {isExpanded(server.key) ? (
                          <ChevronDown className="h-3.5 w-3.5" />
                        ) : (
                          <ChevronRight className="h-3.5 w-3.5" />
                        )}
                        {server.label}
                      </button>
                      {server.error ? (
                        <Badge variant="destructive" className="text-[10px]">
                          error
                        </Badge>
                      ) : (
                        <Badge variant="outline" className="text-[10px]">
                          {server.tools?.length ?? 0}
                        </Badge>
                      )}
                    </div>
                    {server.error ? (
                      <div className="space-y-1.5 rounded-pw-control border border-pw-danger/40 bg-pw-danger/10 p-2">
                        <p className="text-xs text-pw-danger">{server.error}</p>
                        <Button variant="outline" size="sm" onClick={handleRetry} disabled={retrying}>
                          <RotateCw className={cn("h-3.5 w-3.5 mr-1", retrying && "animate-spin")} />
                          {retrying ? "Retrying…" : "Retry"}
                        </Button>
                      </div>
                    ) : isExpanded(server.key) ? (
                      server.tools.length === 0 ? (
                        <p className="text-xs text-pw-text-muted">
                          {q ? "No matches in this server." : "No non-essential tools."}
                        </p>
                      ) : (
                        <ul className="space-y-0.5">
                          {server.tools.map((tool) =>
                            renderToolButton({ serverKey: server.key, serverLabel: server.label, tool }, false)
                          )}
                        </ul>
                      )
                    ) : null}
                  </div>
                ))
              )}
            </>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{selected ? selected.tool.name : "Select a tool"}</CardTitle>
          {selected?.tool.description && (
            <p className="text-sm text-pw-text-muted whitespace-pre-wrap">{selected.tool.description}</p>
          )}
        </CardHeader>
        <CardContent className="space-y-6">
          {selected ? (
            <>
              <div className="space-y-4 text-sm">
                <p>
                  This catalog describes published tools. To run one of the approved source-file actions, use the
                  reviewed source and hash form.
                </p>
                <AppLink
                  href="/tools#source-pinned-action"
                  className="inline-flex rounded-pw-control border px-3 py-2 font-medium hover:bg-pw-surface-hover"
                >
                  Run an approved source action
                </AppLink>
                {selected.tool.inputSchema?.required?.length ? (
                  <p className="text-xs text-pw-text-muted">
                    Catalog inputs: {selected.tool.inputSchema.required.join(", ")}
                  </p>
                ) : null}
              </div>
            </>
          ) : (
            <p className="text-sm text-pw-text-muted">Pick a tool from the left to see its parameters.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
