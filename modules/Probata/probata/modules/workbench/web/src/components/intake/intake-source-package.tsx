import "@/donors/dremio/dremio.css";
import "./intake.css";
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import BreadCrumbs from "@/donors/dremio/bread-crumbs";
import CatalogListingView from "@/donors/dremio/catalog-listing";
import FinderNav, { type FinderNavEntry } from "@/donors/dremio/finder-nav";
import ResourceTree, { type SearchResultsPage } from "@/donors/dremio/resource-tree";
import { PureEntityIcon } from "@/donors/dremio/entity-icon";
import { entryToNode, nodeId, pathSegments, rootToNode, treeNodeExpandable } from "@/donors/dremio/adapter";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import { listIntakeContainers, listIntakeRoots, markingRefreshKeys, markingSettled, packageProcessParam, readContainerWorkflow, runIsOpen, searchIntake, type IntakeContainerSummary, type IntakeEntry, type IntakeMark } from "@/lib/intake-client";
import { checkStateFor, itemKey, placeSearchHit, type SelectedItem } from "@/lib/intake-selection";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { ContainerPage } from "./container-page";
import { PackagePage } from "./package-page";
import { IntakeSelectionTray, type MarkedResult } from "./selection-tray";
import { MemberStatusCell } from "./intake-status";
import { S } from "./intake-strings";
import { useIntakeTree } from "./use-intake-tree";
import { usePolledRun } from "./use-polled-run";

/** Read the node's own container mark, if any. */
function containerMarkOf(node: DremioNode): IntakeMark | undefined {
  return ((node.meta?.marks as IntakeMark[] | undefined) ?? []).find((mark) => mark.kind === "container");
}

/** Whether an entry can be checked: everything except a root, and except a node that carries an `unselectableReason` (a catalog key outside every B2 root). */
function isCheckableNode(node: DremioNode): boolean { return node.meta?.kind !== "root" && !!node.meta?.entry && !node.meta?.unselectableReason; }

/** The visible reason a row cannot be checked, from the first row that has one, or undefined. */
function unselectableReasonOf(rows: readonly DremioNode[]): string | undefined {
  const reason = rows.find((row) => row.meta?.unselectableReason)?.meta?.unselectableReason;
  return typeof reason === "string" ? reason : undefined;
}

/** Watch one marking workflow and refresh what the mark changed when it closes.
 * Inputs: the receipt of a Mark container or Mark package (`kind`, ids and `workflowId`) and `onSettled`. Output: nothing rendered.
 * Effects: Mark only starts a Temporal workflow (HTTP 202); the catalog rows exist when it ends. This polls `readContainerWorkflow` for that `workflowId` on the shared 1 s then 3 s schedule
 * (`usePolledRun`), and when the run reaches a closed state (`runIsOpen`) or the read fails it calls `onSettled` once. The container workflow route serves both kinds, so a package's id works too.
 * Choose it once per receipt, keyed by `workflowId`, from the Source Package module.
 */
function MarkingWatcher({ result, onSettled }: { result: MarkedResult; onSettled: (result: MarkedResult) => void }) {
  const containerId = result.kind === "container" ? result.id : result.containerId;
  const run = usePolledRun({ queryKey: ["intake-container-workflow", containerId, result.workflowId], enabled: true, queryFn: (signal) => readContainerWorkflow(containerId, result.workflowId, signal), isOpen: (data) => !data || runIsOpen(data.state) });
  const settled = markingSettled(run.data, !!run.error);
  const reported = useRef(false);
  useEffect(() => {
    if (!settled || reported.current) return;
    reported.current = true;
    onSettled(result);
  }, [settled, result, onSettled]);
  return null;
}

/** Turn a node that carries a tree entry into a selected item. */
function itemOf(node: DremioNode): SelectedItem | undefined {
  const entry = node.meta?.entry as IntakeEntry | undefined;
  return entry ? { root: String(node.meta?.root), entry } : undefined;
}

/** The expanded Source Package module: choose what to mark, mark it, and follow processing.
 * Inputs: none; the selected container and package and their workflow ids live in the workspace URL (`container`, `unit`, `mark_wf`, `wf_<package>`), so a reload resumes the same runs.
 * Output: three panes. Left: Roots and Containers navigation and the checkable Dremio storage tree with search. Centre: the folder listing, a container page (manifest status, packages, members, wiki, labels)
 * or a package page (Process and per-member progress). Right: the selection tray with Mark container and Mark package.
 * Effects: GETs `/api/intake/roots`, `/tree`, `/search`, `/containers`; marking and processing POST through the tray and package page. Nothing is moved, copied, deleted, split or format-picked.
 * Choose it as the body of the Source Package card in place of the removed vault picker and unit browser.
 */
export function IntakeSourcePackage() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const queryClient = useQueryClient();
  const rootRef = useRef<HTMLDivElement>(null);
  const rootsQuery = useQuery({ queryKey: ["intake-roots"], queryFn: ({ signal }) => listIntakeRoots(signal), retry: false });
  const containersQuery = useInfiniteQuery({
    queryKey: ["intake-containers"], initialPageParam: "", retry: false,
    queryFn: ({ pageParam, signal }) => listIntakeContainers(pageParam || undefined, signal), getNextPageParam: (page) => page.next_cursor || undefined,
  });
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = containersQuery;
  useEffect(() => { if (hasNextPage && !isFetchingNextPage) void fetchNextPage(); }, [hasNextPage, isFetchingNextPage, fetchNextPage]);
  const containers: IntakeContainerSummary[] = useMemo(() => containersQuery.data?.pages.flatMap((page) => page.items) ?? [], [containersQuery.data]);

  const tree = useIntakeTree(rootsQuery.data);
  const [selected, setSelected] = useState<Map<string, SelectedItem>>(new Map());
  const [focusNode, setFocusNode] = useState<DremioNode | undefined>(undefined);
  const [filter, setFilter] = useState("");
  const [searchResults, setSearchResults] = useState<{ q: string; nodes: DremioNode[] } | null>(null);
  const [detailsContainerId, setDetailsContainerId] = useState<string | undefined>(undefined);
  const [trayOpen, setTrayOpen] = useState(false);
  const [navCollapsed, setNavCollapsed] = useState({ roots: false, containers: false });
  const [marking, setMarking] = useState<MarkedResult[]>([]);

  const containerId = params.get("container") || "";
  const packageId = params.get("unit") || "";
  const markWorkflow = params.get("mark_wf") || undefined;
  const processWorkflow = packageId ? params.get(packageProcessParam(packageId)) || undefined : undefined;
  const readerHref = useCallback((reader: Record<string, string>) => intakeWorkspaceHref(params, reader), [params]);
  const go = useCallback((changes: Record<string, string | null>) => { void navigate.replace(intakeWorkspaceHref(params, changes)); }, [navigate, params]);

  // The focused node keeps its identity in the index so its children (listing rows) stay current as pages load.
  const liveFocus = focusNode ? tree.index.get(focusNode.id) ?? focusNode : undefined;
  const focusRows = useMemo(() => {
    const rows = liveFocus ? tree.children[liveFocus.id] ?? [] : [];
    const needle = filter.trim().toLowerCase();
    return needle ? rows.filter((row) => row.name.toLowerCase().includes(needle)) : rows;
  }, [liveFocus, tree.children, filter]);

  const roots = rootsQuery.data;
  const rootNodes = useMemo(() => (roots ?? []).map(rootToNode), [roots]);
  const firstCheckRef = useRef(false);
  useEffect(() => { if (selected.size > 0 && !firstCheckRef.current) setTrayOpen(true); firstCheckRef.current = selected.size > 0; }, [selected.size]);

  const open = useCallback((node: DremioNode) => {
    setSearchResults(null);
    setFilter("");
    const mark = containerMarkOf(node);
    if (mark) go({ container: mark.id, unit: null });
    else go({ container: null, unit: null });
    if (treeNodeExpandable(node)) {
      setFocusNode(node);
      if (!tree.expanded.has(node.id) && tree.children[node.id] === undefined) tree.toggle(node, false);
    } else if (!mark) setFocusNode(node);
  }, [go, tree]);

  const handleSelectedNodeChange = useCallback((node: DremioNode, isExpanded: boolean) => {
    if (treeNodeExpandable(node)) tree.toggle(node, isExpanded);
    open(node);
  }, [tree, open]);

  const toggleNode = useCallback((node: DremioNode) => {
    const item = itemOf(node);
    if (!item) return;
    const key = itemKey(item.root, item.entry.path);
    setSelected((previous) => { const next = new Map(previous); if (next.has(key)) next.delete(key); else next.set(key, item); return next; });
  }, []);
  const selection = useMemo(() => ({
    checkState: (node: DremioNode) => { const item = itemOf(node); return item ? checkStateFor(item.root, item.entry.path, selected) : "false" as const; },
    onToggle: toggleNode, isCheckable: isCheckableNode,
  }), [selected, toggleNode]);
  const listingSelection = useMemo(() => ({
    isChecked: (node: DremioNode) => selection.checkState(node) === "true", isCheckable: isCheckableNode, onToggle: toggleNode,
  }), [selection, toggleNode]);
  const rangeSelect = useCallback((ids: string[]) => {
    setSelected((previous) => {
      const next = new Map(previous);
      for (const id of ids) { const node = tree.index.get(id); const item = node && isCheckableNode(node) ? itemOf(node) : undefined; if (item) next.set(itemKey(item.root, item.entry.path), item); }
      return next;
    });
  }, [tree.index]);

  // Mark returns 202 after the workflow starts, not after the catalog is written: keep the workflow id and refresh when it closes.
  const onMarked = useCallback((result: MarkedResult) => {
    setSelected(new Map());
    setMarking((previous) => (previous.some((item) => item.workflowId === result.workflowId) ? previous : [...previous, result]));
    if (result.kind === "container") go({ mark_wf: result.workflowId });
  }, [go]);
  const refreshTree = tree.refresh;
  const onMarkSettled = useCallback((result: MarkedResult) => {
    refreshTree();
    for (const queryKey of markingRefreshKeys(result)) void queryClient.invalidateQueries({ queryKey });
    setMarking((previous) => previous.filter((item) => item.workflowId !== result.workflowId));
  }, [refreshTree, queryClient]);
  const onOpenMarked = useCallback((result: MarkedResult) => {
    if (result.kind === "container") go({ container: result.id, unit: null, mark_wf: result.workflowId });
    else go({ container: result.containerId, unit: null });
  }, [go]);

  // An unscoped search returns full bucket keys under root "catalog". Each hit is mapped back to the B2 root that holds it, with that root's prefix removed,
  // so the checked path is the one Mark accepts. A hit outside every configured B2 root stays visible but cannot be checked, and says why.
  // A page that ends with a next_cursor offers the next page ("More matches"), so a long result list is never presented as complete.
  const search = useCallback((q: string, signal: AbortSignal): Promise<SearchResultsPage> => {
    const known = roots ?? [];
    const catalogRoot = known.find((root) => root.kind === "catalog") ?? known[0];
    const read = async (cursor: string | undefined, readSignal: AbortSignal): Promise<SearchResultsPage> => {
      const page = await searchIntake({ q, cursor }, readSignal);
      const results = page.entries.flatMap((hit) => {
        const placed = placeSearchHit(hit, page.root, known);
        const root = placed.root ?? catalogRoot;
        if (!root) return [];
        const parent = { id: nodeId(root.id, ""), fullPath: [root.label, ...pathSegments(placed.entry.path).slice(0, -1)], meta: { ancestors: [] as string[] } };
        return [entryToNode(placed.entry, root, parent, placed.root ? {} : { unselectableReason: S.hitOutsideRoots })];
      });
      const next = page.next_cursor;
      return { results, next: next ? (nextSignal) => read(next, nextSignal) : undefined };
    };
    return read(undefined, signal);
  }, [roots]);
  const onSearchSelect = useCallback((node: DremioNode) => {
    const mark = containerMarkOf(node);
    if (mark) { go({ container: mark.id, unit: null }); return; }
    if (treeNodeExpandable(node) || node.type === "FOLDER") { go({ container: null, unit: null }); setSearchResults(null); setFocusNode(node); tree.toggle(node, false); return; }
    go({ container: null, unit: null });
    setSearchResults({ q: node.name, nodes: [node] });
  }, [go, tree]);

  const navRoots: FinderNavEntry[] = rootNodes.map((node) => ({ id: node.id, name: node.name, entityType: "SOURCE", sourceStatus: "good" }));
  const navContainers: FinderNavEntry[] = containers.map((container) => ({ id: container.container_id, name: container.label || container.path, entityType: "SPACE", count: container.package_count, locked: container.manifest_status === "credential_missing" }));

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey) return;
    const target = event.target as HTMLElement;
    if (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName) || target.isContentEditable) return;
    event.preventDefault();
    rootRef.current?.querySelector<HTMLInputElement>("[data-intake-search]")?.focus();
  };

  const trail = (node: DremioNode) => node.fullPath.map((_, index) => {
    const ancestors = (node.meta?.ancestors as string[] | undefined) ?? [];
    return index < ancestors.length ? ancestors[index] : node.id;
  });
  const centre = (() => {
    if (packageId) {
      return <PackagePage packageId={packageId} containerId={containerId || undefined} workflowId={processWorkflow} readerHref={readerHref}
        onWorkflow={(workflowId) => go({ [packageProcessParam(packageId)]: workflowId })} onOpenContainer={() => go({ unit: null })} />;
    }
    if (containerId) {
      return <ContainerPage containerId={containerId} summary={containers.find((container) => container.container_id === containerId)} markWorkflowId={markWorkflow}
        onOpenPackage={(id, owner) => go({ unit: id, container: owner })} />;
    }
    const rows = searchResults ? searchResults.nodes : focusRows;
    const focus = liveFocus;
    const loadInfo = focus ? tree.loading[focus.id] : undefined;
    const reason = unselectableReasonOf(rows);
    const reasonText = reason ? <span role="note" className="intake-field__help intake-listing__reason">{reason}</span> : null;
    const title = focus ? (
      <>
        <PureEntityIcon entityType={focus.type} style={{ width: 24, height: 24 }} />
        <h3 className="container-page__title"><BreadCrumbs fullPath={focus.fullPath} showCopyButton copyText={`${String(focus.meta?.root ?? "")}:${String(focus.meta?.path ?? "")}`}
          onNavigate={(index) => { const target = tree.index.get(trail(focus)[index]); if (target) open(target); }} /></h3>
        {reasonText}
      </>
    ) : <><h3 className="container-page__title">{searchResults ? `Search results for “${searchResults.q}”` : "Choose a root or folder"}</h3>{reasonText}</>;
    return (
      <CatalogListingView title={title} rows={rows} isLoading={!!focus && !!loadInfo?.isInProgress && rows.length === 0 && tree.children[focus.id] === undefined}
        error={loadInfo?.isFailed ? `Couldn't list ${String(focus?.meta?.path || focus?.name)}: ${loadInfo.error}` : undefined} onRetry={() => focus && tree.retry(focus)}
        emptyTitle={focus ? `No objects under ${String(focus.meta?.path || "") || "/"} (${String(focus.meta?.root ?? "")})` : "Choose a root or folder in the tree to list its contents."}
        onFilter={focus ? setFilter : undefined} selectedId={undefined} selection={listingSelection}
        onOpen={(node) => { if (treeNodeExpandable(node) || containerMarkOf(node)) { open(node); if (treeNodeExpandable(node)) tree.toggle(node, false); } }}
        onDetails={(node) => { const mark = containerMarkOf(node); if (mark) setDetailsContainerId(mark.id); }}
        onTagClick={(tag, node) => {
          const marks = (node.meta?.marks as IntakeMark[] | undefined) ?? [];
          const mark = marks.find((candidate) => tag === `${candidate.kind === "container" ? "Container" : "Package"}: ${candidate.name}`);
          if (mark?.kind === "container") go({ container: mark.id, unit: null });
          else if (mark?.kind === "package") go({ unit: mark.id });
        }}
        hasMore={!!focus && !!tree.paging[focus.id]?.hasMore && !searchResults} loadingMore={!!focus && !!tree.paging[focus.id]?.loadingMore} onLoadMore={() => focus && tree.loadMore(focus)}
        renderStatus={(node) => (node.meta?.status ? <MemberStatusCell status={node.meta.status as "ok" | "changed" | "missing"} b2Version={String(node.meta.b2_version ?? "")} /> : <span className="status-badge">{String(node.meta?.manifestStatus ?? "").replace(/_/g, " ")}</span>)} />
    );
  })();

  return (
    <div className="intake-workspace dremio-ui" ref={rootRef} onKeyDown={onKeyDown} data-intake-workspace="selection">
      {marking.map((result) => <MarkingWatcher key={result.workflowId} result={result} onSettled={onMarkSettled} />)}
      <aside className="intake-workspace__left" aria-label="Storage">
        <FinderNav title="Roots" navItems={navRoots} isInProgress={rootsQuery.isPending} isCollapsible isCollapsed={navCollapsed.roots} onToggle={() => setNavCollapsed((value) => ({ ...value, roots: !value.roots }))}
          onSelect={(item) => { const node = rootNodes.find((candidate) => candidate.id === item.id); if (node) { const live = tree.index.get(node.id) ?? node; handleSelectedNodeChange(live, tree.expanded.has(node.id)); } }} noMarginTop emptyText="No roots available." />
        {rootsQuery.isError && <div role="alert" className="intake-alert">{`Couldn't list roots: ${rootsQuery.error instanceof Error ? rootsQuery.error.message : "request failed"}`}<button type="button" className="intake-btn intake-btn--secondary" onClick={() => void rootsQuery.refetch()}>Retry</button></div>}
        <FinderNav title="Containers" navItems={navContainers} selectedId={containerId} isInProgress={containersQuery.isPending} isCollapsible isCollapsed={navCollapsed.containers} onToggle={() => setNavCollapsed((value) => ({ ...value, containers: !value.containers }))}
          onSelect={(item) => { setSearchResults(null); go({ container: item.id, unit: null }); }} emptyText="No containers marked yet." />
        {containersQuery.isError && <div role="alert" className="intake-alert">{`Couldn't list containers: ${containersQuery.error instanceof Error ? containersQuery.error.message : "request failed"}`}<button type="button" className="intake-btn intake-btn--secondary" onClick={() => void containersQuery.refetch()}>Retry</button></div>}
        <div className="intake-workspace__tree">
          <ResourceTree resourceTree={tree.tree} isNodeExpanded={(node) => tree.expanded.has(node.id)} isNodeExpandable={treeNodeExpandable} formatIdFromNode={(node) => node.id}
            selectedNodeId={liveFocus?.id} handleSelectedNodeChange={handleSelectedNodeChange} loadingItems={tree.loading} pageItems={tree.paging} onLoadMore={tree.loadMore} onRetryLoad={tree.retry}
            openDatasetDetails={(node) => { const mark = containerMarkOf(node); if (mark) setDetailsContainerId(mark.id); }} selection={selection} onRangeSelect={rangeSelect}
            search={search} onSearchSelect={onSearchSelect} isLoading={rootsQuery.isPending} loadError={rootsQuery.isError ? "Roots unavailable" : undefined} onRetry={() => void rootsQuery.refetch()} />
        </div>
      </aside>
      <main className="intake-workspace__centre" aria-label="Contents">
        {centre}
        {detailsContainerId && !containerId && !packageId && (
          <div className="intake-workspace__details"><ContainerPage panel containerId={detailsContainerId} summary={containers.find((container) => container.container_id === detailsContainerId)} onOpenPackage={(id, owner) => { setDetailsContainerId(undefined); go({ unit: id, container: owner }); }} onClose={() => setDetailsContainerId(undefined)} /></div>
        )}
      </main>
      <div className={`intake-workspace__tray${trayOpen ? " is-open" : ""}`}>
        <button type="button" className="intake-workspace__tray-toggle" aria-expanded={trayOpen} onClick={() => setTrayOpen((value) => !value)}>{`Selection (${selected.size.toLocaleString("en-US")})`}</button>
        <IntakeSelectionTray selection={[...selected.values()]} containers={containers} onRemove={(key) => setSelected((previous) => { const next = new Map(previous); next.delete(key); return next; })}
          onClear={() => setSelected(new Map())} onMarked={onMarked} onOpenMarked={onOpenMarked} />
      </div>
    </div>
  );
}
