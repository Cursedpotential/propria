import "@/donors/dremio/dremio.css";
import "./catalog.css";
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import ResourceTree from "@/donors/dremio/resource-tree";
import CatalogListingView, { EmptyStateContainer } from "@/donors/dremio/catalog-listing";
import CatalogDetailsPanel from "@/donors/dremio/catalog-details-panel";
import BreadCrumbs from "@/donors/dremio/bread-crumbs";
import { PureEntityIcon } from "@/donors/dremio/entity-icon";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { SourcesFrame } from "@/components/sources/sources-shell";
import { findNode } from "./catalog-adapter";
import { buildStudioCatalogTree, listStudioCatalogContainers, readStudioCatalogContainer, studioCatalogEntity, studioCatalogKeys, studioContainerId } from "./studio-catalog-adapter";

/** Wiki and label writes have no route yet; the Dremio controls stay hidden until the platform offers them. */
const CATALOG_CAPABILITIES = { wikiWrite: false, labelsWrite: false } as const;
/** URL parameter holding the open container node; the listing shows its adopted packages. */
const CATALOG_NODE_PARAM = "catalog";

/** Catalog mode of Sources: created containers and adopted packages from Container Studio's native documents.
 * Inputs: URL state (`catalog` = selected container). Output: the existing Dremio tree, listing and details panes.
 * Effects: reads container summaries, then packages only for the selected container; no writes. Opening a package
 * selects its existing Studio package ID in the Activity / Workflow card. Membership never depends on processing or a move.
 */
export function CatalogMode() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const openId = params.get(CATALOG_NODE_PARAM) ?? undefined;
  const containerId = studioContainerId(openId);
  const query = useQuery({ queryKey: studioCatalogKeys.containers(), queryFn: ({ signal }) => listStudioCatalogContainers(signal), staleTime: 30_000, retry: false });
  const containerQuery = useQuery({ queryKey: studioCatalogKeys.container(containerId), queryFn: ({ signal }) => readStudioCatalogContainer(containerId, signal), enabled: !!containerId, staleTime: 30_000, retry: false });
  const containers = useMemo(() => query.data ?? [], [query.data]);
  const document = containerQuery.data;
  const tree = useMemo(() => buildStudioCatalogTree(containers, document), [containers, document]);
  const [detailsId, setDetailsId] = useState<string>();
  const [filter, setFilter] = useState("");

  const [collapsed, setCollapsed] = useState<Set<string>>(() => new Set());
  const open = findNode(tree, openId);
  const isExpanded = (id: string) => !collapsed.has(id) && id === openId;
  const toggleNode = (id: string, wasExpanded: boolean) => {
    setCollapsed((current) => { const next = new Set(current); if (wasExpanded) next.add(id); else next.delete(id); return next; });
  };
  const details = findNode(tree, detailsId);
  const rows = useMemo(() => {
    const children = open ? open.resources ?? [] : tree;
    const needle = filter.trim().toLowerCase();
    return needle ? children.filter((node) => node.name.toLowerCase().includes(needle)) : children;
  }, [open, tree, filter]);

  const go = (changes: Record<string, string | null>) => void navigate.replace(intakeWorkspaceHref(params, changes));
  const openPackage = (node: DremioNode) => {
    const pkg = document?.packages.find((entry) => entry.package_id === node.meta?.packageId);
    if (!pkg) return;
    void navigate.push(intakeWorkspaceHref(params, {
      context_unit: pkg.package_id, occurrence: null, version: null, generation: null,
      view: "process", source_mode: null, [CATALOG_NODE_PARAM]: null,
      studio_view: null, studio_container: null, studio_root: null, studio_path: null,
      unit: null, package: null, preview_handle: null, resource: null, source_selection: null, dataset: null,
    }));
  };
  const openNode = (node: DremioNode) => {
    if (node.meta?.kind === "package") return openPackage(node);
    setCollapsed((current) => new Set([...current].filter((id) => id !== node.id)));
    setDetailsId(undefined);
    go({ [CATALOG_NODE_PARAM]: node.id });
  };

  const crumbs = open ? open.fullPath : [];
  const title = (
    <div className="flex items-center gap-1 min-w-0">
      <PureEntityIcon entityType={open?.type ?? "HOME"} style={{ width: 24, height: 24 }} />
      <BreadCrumbs fullPath={["Catalog", ...crumbs]} showCopyButton={crumbs.length > 0} copyText={crumbs.join("/")} onNavigate={(index) => {
        if (index === 0) { setDetailsId(undefined); return go({ [CATALOG_NODE_PARAM]: null }); }
        if (open) go({ [CATALOG_NODE_PARAM]: open.id });
      }} />
    </div>
  );

  const loadError = query.isError ? `Couldn't read Container Studio containers: ${query.error.message}` : undefined;
  const packageError = containerId && containerQuery.isError ? `Couldn't read this container's packages: ${containerQuery.error.message}` : undefined;
  const empty = !query.isLoading && !query.isError && containers.length === 0;
  const retry = () => { void query.refetch(); if (containerId) void containerQuery.refetch(); };
  const showDetails = (node: DremioNode) => { if (node.meta?.kind === "container") go({ [CATALOG_NODE_PARAM]: node.id }); setDetailsId(node.id); };

  const treePane = (
        <ResourceTree
          heading="Catalog"
          resourceTree={tree}
          isLoading={query.isLoading}
          loadError={loadError || packageError}
          onRetry={retry}
          emptyText="No containers yet."
          isNodeExpanded={(node) => isExpanded(node.id)}
          isNodeExpandable={(node) => node.meta?.kind === "container"}
          formatIdFromNode={(node) => node.id}
          selectedNodeId={openId}
          handleSelectedNodeChange={(node, wasExpanded) => {
            if (node.meta?.kind === "package") return openPackage(node);
            toggleNode(node.id, wasExpanded);
            go({ [CATALOG_NODE_PARAM]: node.id });
          }}
          openDatasetDetails={showDetails}
          shouldAllowAdd={false}
        />
  );
  const centre = (
      <div className="catalog-mode__centre">
        {empty ? (
          <div className="catalog-mode__empty" role="status">
            <EmptyStateContainer title="No containers yet">
              <p>Create a container in Intake and adopt its packages. They appear here before processing or consolidation.</p>
            </EmptyStateContainer>
          </div>
        ) : (
          <CatalogListingView
            title={title}
            rows={rows}
            isLoading={query.isLoading || (!!containerId && containerQuery.isPending)}
            error={loadError || packageError}
            onRetry={retry}
            onFilter={setFilter}
            selectedId={detailsId}
            onOpen={openNode}
            onDetails={showDetails}
            typeOf={(node) => String(node.meta?.typeLabel ?? "")}
            emptyTitle={filter ? "No results." : "This folder is empty."}
          />
        )}
        {open && document?.packages_truncated && <p role="status">Showing {document.packages.length} of {document.container.package_count} adopted packages. This container's package list is incomplete.</p>}
      </div>
  );
  /** The right pane stays in place (owner mockup): the details panel for the chosen item, or a short hint until one is chosen. */
  const right = details ? (
    <CatalogDetailsPanel
      entity={studioCatalogEntity(details, containers, document)}
      title={details.name}
      iconName={details.type === "SPACE" ? "entities/space" : details.type === "FOLDER" ? "entities/blue-folder" : "entities/dataset-view"}
      onClose={() => setDetailsId(undefined)}
      focusOnOpen
      capabilities={CATALOG_CAPABILITIES}
    >
      {details.meta?.kind === "package" && <div className="catalog-mode__open"><button type="button" className="pw-button pw-primary" onClick={() => openPackage(details)}>Open package workspace</button></div>}
    </CatalogDetailsPanel>
  ) : (
    <div className="src-pane-hint">
      <h3>Details</h3>
      <p>Choose a container or package to see its membership, recorded home, source locator and processing.</p>
    </div>
  );

  return (
    <div className="catalog-mode dremio-ui" data-catalog-mode="created">
      <SourcesFrame left={treePane} centre={centre} right={right} labels={{ left: "Catalog tree", centre: "Catalog listing", right: "Details" }} />
    </div>
  );
}
