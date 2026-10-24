// Byline: Codex · GPT-6 · 2026-10-12.
// Resizable selection/editor composition follows sbv/message-browser.tsx's RAGFlow-inspired donor.
import { useRouter } from "@tanstack/react-router";
import { useMemo, useState, type ReactNode } from "react";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import { MetadataFieldTable } from "@/components/metadata/metadata-field-table";
import { ErrorBox, Loading } from "@/components/mobile/mobile-ui";
import { PackageItemContent } from "@/components/packages/package-content";
import { PackageItemsGrid } from "@/components/packages/package-items-grid";
import { PackageRelations, PackageTimeline } from "@/components/packages/package-relations";
import { readHref } from "@/components/read/read-location";
import { Button } from "@/components/ui/button";
import { useContextPackage } from "@/hooks/use-context-package";
import { useIsMobile } from "@/hooks/use-mobile";
import type { ContextPackageItem } from "@/lib/context-package-client";
import { reviewedPackageItem } from "@/lib/context-package-review";
import { AppLink, useBrowserSearchParams } from "@/lib/router-compat";
import { ChunkResults } from "@/platform-ui/donors/ragflow/chunk-results";
import { cn } from "@/lib/utils";

/** Compose complete extracted-package review with dynamic source sections and read-only inspection.
 * Inputs: native package handle and optional existing original-source renderer.
 * Output: category breadcrumb, section inventory, Glide/timeline/relations and selected inspector.
 * Effects: bounded section GETs, SELECT-only reads and route navigation.
 * Pick for the native human package inspection release; original
 * viewers and legacy URLs remain reachable without fabricating normalized record IDs.
 */
export function ContextPackageWorkspace({ handle, original, headerActions, renderSourceAction }: {
  handle: string;
  original?: ReactNode;
  /** Reader-owned navigation independent of extraction loading or review writes. */
  headerActions?: ReactNode;
  /** Host maps exact retained source references; no normalized-turn inference here. */
  renderSourceAction?: (item: ContextPackageItem) => ReactNode;
}) {
  const params = useBrowserSearchParams();
  const phone = useIsMobile();
  const router = useRouter();
  const sectionId = params.get("section") ?? "";
  const query = useContextPackage(handle, sectionId);
  const [view, setView] = useState<"table" | "results" | "timeline" | "relations">("table");
  const snapshot = query.data?.pages.at(-1);
  const items = useMemo(() => {
    const byId = new Map<string, ContextPackageItem>();
    for (const page of query.data?.pages ?? []) for (const item of page.items) byId.set(item.id, item);
    return [...byId.values()].map(reviewedPackageItem);
  }, [query.data]);
  const selectedId = params.get("item") ?? items[0]?.id ?? null;
  const selected = items.find((item) => item.id === selectedId) ?? null;
  const activeSection = snapshot?.sections.find((section) => section.id === sectionId) ?? (!sectionId ? snapshot?.sections.find((section) => section.available) : undefined);
  const originalSelected = params.get("display") === "original" && Boolean(original);

  /** Navigate through the existing route while retaining source/mode compatibility parameters.
   * Input: explicit route replacements. Output: router navigation. Effects: explicit URL change.
   * Pick for every section/item/view selection and exact source coordinates remain reopenable.
   */
  const navigate = (changes: Record<string, string | null>) => { void router.navigate({ href: readHref(params, changes) }); };
  const select = (id: string) => navigate({ item: id, display: null });

  return <main className="flex min-h-[40rem] flex-col gap-3 p-3 lg:p-4" aria-label="Extracted package review" data-testid="context-package-workspace">
    <header className="flex flex-wrap items-start justify-between gap-2">
      <div className="min-w-0"><AppLink className="text-xs underline underline-offset-4" href={`/read?${new URLSearchParams({ mode: params.get("mode") ?? "LIVE" })}`}>Back to Read</AppLink>
        <p className="mt-2 text-xs text-muted-foreground">{snapshot?.placement?.domain ?? snapshot?.domain ?? "Domain unresolved"} / {snapshot?.placement?.category ?? snapshot?.category ?? "Category unresolved"}</p>
        <h1 className="mt-1 break-all text-lg font-semibold">{snapshot?.source_ref.split("/").at(-1) ?? "Extracted package"}</h1>
        <p className="mt-1 text-xs text-muted-foreground">{snapshot?.source_type} · {items.length} loaded items{activeSection ? ` in ${activeSection.label}` : ""}</p>
      </div>
      <div className="flex gap-2"><Button size="sm" variant="outline" disabled={query.isFetching} onClick={() => void query.refetch()}>Refresh package</Button>
        {original && <Button size="sm" variant="outline" aria-pressed={originalSelected} onClick={() => navigate({ display: originalSelected ? null : "original" })}>{originalSelected ? "Extracted package" : "Original viewer"}</Button>}
      </div>
    </header>
    {headerActions}
    {query.isError && <ErrorBox error={query.error} onRetry={() => void query.refetch()} />}
    {query.isPending && !originalSelected && <Loading label="Loading extracted package" />}
    {originalSelected ? original : snapshot && <>
      <details className="rounded border bg-card px-3 py-2 text-xs"><summary className="cursor-pointer">Package metadata, placement and source identity</summary>
        <dl className="my-3 grid gap-1 break-all"><dt className="font-medium">Package</dt><dd>{snapshot.package_ref}</dd><dt className="font-medium">Source</dt><dd>{snapshot.source_ref}</dd><dt className="font-medium">Source version</dt><dd>{snapshot.source_version_ref}</dd><dt className="font-medium">Revision</dt><dd>{snapshot.revision}</dd></dl>
        <MetadataFieldTable rows={Object.entries(snapshot.metadata).map(([fieldKey, value]) => ({ fieldKey, label: fieldKey, value }))} corrections={new Map()} correctable={false} pendingField={null} onSubmit={async () => false} />
        <pre className="mt-3 whitespace-pre-wrap break-all">{JSON.stringify({ placement: snapshot.placement, domain: snapshot.domain, category: snapshot.category, path: snapshot.path, classification_basis: snapshot.classification_basis }, null, 2)}</pre>
      </details>
      <div className="flex min-h-[33rem] flex-1 flex-col overflow-hidden rounded border bg-card lg:h-[calc(100dvh-16rem)] lg:flex-row">
        <nav className="flex shrink-0 gap-1 overflow-auto border-b p-2 lg:w-48 lg:flex-col lg:border-b-0 lg:border-r" aria-label="Package sections">
          {snapshot.sections.map((section) => <Button key={section.id} variant="ghost" className={cn("h-auto min-h-9 justify-between gap-2 whitespace-normal text-left text-xs", section.id === activeSection?.id && "bg-accent text-accent-foreground")}
            aria-current={section.id === activeSection?.id ? "page" : undefined} title={section.reason ?? undefined} onClick={() => navigate({ section: section.id, item: null, display: null })}>
            <span>{section.label}{!section.available && <span className="mt-1 block font-normal text-muted-foreground">{section.reason || "Not available"}</span>}</span><span>{section.count ?? "?"}</span>
          </Button>)}
        </nav>
        <div className="flex min-h-0 min-w-0 flex-1 flex-col">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2">
            <div role="group" aria-label="Package item view" className="flex flex-wrap gap-1">{(["table", "results", "timeline", "relations"] as const).map((mode) => <Button key={mode} size="sm" variant={view === mode ? "secondary" : "ghost"} aria-pressed={view === mode} onClick={() => setView(mode)}>{mode === "table" ? "Items" : mode === "results" ? "Results" : mode === "timeline" ? "Timeline" : "Relationships / graph"}</Button>)}</div>
            <span className="text-xs text-muted-foreground">{activeSection?.count ?? items.length} recorded · {items.length} loaded</span>
          </div>
          {!activeSection?.available && activeSection && <p className="border-b px-4 py-3 text-sm">{activeSection.reason ?? "This section is not currently available."}</p>}
          {Boolean(query.data?.pageParams[0]) && <div className="flex items-center justify-between gap-2 border-b px-3 py-2 text-xs"><span>Earlier pages were unloaded to keep this review bounded.</span><Button size="sm" variant="outline" disabled={query.isFetching} onClick={() => void query.restart()}>First section page</Button></div>}
          <PanelGroup direction={phone ? "vertical" : "horizontal"} autoSaveId={phone ? "context-package-review-phone" : "context-package-review"} className="min-h-[28rem] flex-1">
            <Panel defaultSize={52} minSize={30}><div className="flex h-full min-h-0 flex-col">
              <div className="min-h-0 flex-1 overflow-auto">
                {!items.length ? <p className="p-4 text-sm text-muted-foreground">No items returned in this section.</p> : view === "table" ? <PackageItemsGrid rows={items} selectedId={selectedId} onSelect={select} /> : view === "results" ? <ChunkResults items={items} selectedId={selectedId} onSelect={select} /> : view === "timeline" ? <PackageTimeline items={items} onSelect={select} /> : <PackageRelations items={items} onSelect={select} />}
              </div>
              {query.hasNextPage && <Button className="m-3" size="sm" variant="outline" disabled={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>{query.isFetchingNextPage ? "Loading…" : "Load next section page"}</Button>}
            </div></Panel>
            <PanelResizeHandle className={cn(phone ? "h-px" : "w-px", "bg-border data-[resize-handle-state=drag]:bg-primary")} />
            <Panel defaultSize={48} minSize={25}><div className="h-full overflow-auto">
              {selected && renderSourceAction?.(selected)}
              {selected ? <aside className="space-y-5 p-4" aria-label="Selected item inspector" data-testid="package-item-inspector">
                <PackageItemContent item={selected} />
                <MetadataFieldTable rows={Object.entries(selected.fields).map(([fieldKey, value]) => ({ fieldKey, label: fieldKey, value }))} corrections={new Map()} correctable={false} pendingField={null} onSubmit={async () => false} />
                <PackageRelations items={[selected]} selected={selected} onSelect={select} />
                <details className="rounded border p-3 text-xs"><summary className="cursor-pointer">Complete item record and review history</summary><pre className="mt-2 whitespace-pre-wrap break-all">{JSON.stringify(selected, null, 2)}</pre></details>
              </aside> : <p className="p-4 text-sm text-muted-foreground">{params.has("item") ? "The linked item is not in the loaded section page. Load the next page or select its section." : "Select an item to inspect its complete fields and source locators."}</p>}
            </div></Panel>
          </PanelGroup>
        </div>
      </div>
    </>}
    {!originalSelected && query.isError && original && <Button variant="outline" onClick={() => navigate({ display: "original" })}>Open existing original viewer</Button>}

  </main>;
}
