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
import type { CatalogEntity } from "@/donors/dremio/adapter";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { catalogUnitsKey, listAllCatalogUnits, type CatalogUnit } from "@/lib/platform-catalog-client";
import { SourcesFrame } from "@/components/sources/sources-shell";
import { buildCatalogTree, containerEntity, findNode, packageEntity, packageWorkspaceParams, spaceEntity } from "./catalog-adapter";

/** Wiki and label writes have no route yet; the Dremio controls stay hidden until the platform offers them. */
const CATALOG_CAPABILITIES = { wikiWrite: false, labelsWrite: false } as const;
/** URL parameter holding the open catalog node (a type folder or container); the listing shows its children. */
const CATALOG_NODE_PARAM = "catalog";

/** Read every accepted unit for the Catalog mode. Live updates arrive by invalidating `catalogUnitsKey()` (see `applyCatalogLiveEvent`). */
function useCatalogUnits() {
  return useQuery({ queryKey: catalogUnitsKey(), queryFn: ({ signal }) => listAllCatalogUnits(signal), staleTime: 30_000 });
}

/** The details entity for any catalog node: a type folder, a container or a package. */
function entityFor(node: DremioNode, units: CatalogUnit[]): CatalogEntity | undefined {
  const kind = node.meta?.kind;
  if (kind === "space") return spaceEntity(node);
  if (kind === "container") return containerEntity(node, units);
  const unit = units.find((entry) => entry.unit_id === node.meta?.unitId);
  return unit ? packageEntity(unit, node) : undefined;
}

/** Catalog mode of the Source Package card: the Dremio view of accepted data (plan D8, D11).
 * Inputs: URL state (`catalog` = open type folder or container). Output: one tree (type folders → containers → packages), a listing
 * with a Type column, and the details panel with wiki, labels, details and lineage. Effects: reads `/api/unit-catalog`; opening a package
 * opens its Activity / Workflow card with the canonical package selected. Nothing is written. Choose it for accepted containers;
 * the Intake mode (Container Studio) is for finding and accepting them.
 */
export function CatalogMode() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const query = useCatalogUnits();
  const units = useMemo(() => query.data?.items ?? [], [query.data]);
  const tree = useMemo(() => buildCatalogTree(units), [units]);
  const [expanded, setExpanded] = useState<Set<string>>(() => new Set());
  const [detailsId, setDetailsId] = useState<string>();
  const [filter, setFilter] = useState("");

  const [collapsed, setCollapsed] = useState<Set<string>>(() => new Set());
  const openId = params.get(CATALOG_NODE_PARAM) ?? undefined;
  const open = findNode(tree, openId);
  /** A deep-linked node opens with its type folder expanded; the user can still collapse it. */
  const autoOpen = useMemo(() => new Set(open ? [open.id, ...(open.meta?.kind === "container" ? [`space::${open.meta.space}`] : [])] : []), [open]);
  const isExpanded = (id: string) => !collapsed.has(id) && (expanded.has(id) || autoOpen.has(id));
  const toggleNode = (id: string, wasExpanded: boolean) => {
    setExpanded((current) => { const next = new Set(current); if (wasExpanded) next.delete(id); else next.add(id); return next; });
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
    const unit = units.find((entry) => entry.unit_id === node.meta?.unitId);
    if (!unit) return;
    void navigate.push(intakeWorkspaceHref(params, {
      ...packageWorkspaceParams(unit), view: "process", source_mode: null, [CATALOG_NODE_PARAM]: null,
      studio_view: null, studio_container: null, studio_root: null, studio_path: null,
      unit: null, package: null, preview_handle: null, resource: null, source_selection: null, dataset: null,
    }));
  };
  const openNode = (node: DremioNode) => {
    if (node.meta?.kind === "package") return openPackage(node);
    const ids = [node.id, ...(node.meta?.kind === "container" ? [`space::${node.meta?.space}`] : [])];
    setCollapsed((current) => new Set([...current].filter((id) => !ids.includes(id))));
    go({ [CATALOG_NODE_PARAM]: node.id });
  };

  const crumbs = open ? open.fullPath : [];
  const title = (
    <div className="flex items-center gap-1 min-w-0">
      <PureEntityIcon entityType={open?.type ?? "HOME"} style={{ width: 24, height: 24 }} />
      <BreadCrumbs fullPath={["Catalog", ...crumbs]} showCopyButton={crumbs.length > 0} copyText={crumbs.join("/")} onNavigate={(index) => {
        if (index === 0) return go({ [CATALOG_NODE_PARAM]: null });
        const target = index === 1 ? `space::${crumbs[0]}` : open?.id;
        if (target) go({ [CATALOG_NODE_PARAM]: target });
      }} />
    </div>
  );

  const loadError = query.isError ? `Couldn't read the platform catalog: ${query.error instanceof Error ? query.error.message : "request failed"}` : undefined;
  const empty = !query.isLoading && !query.isError && units.length === 0;

  const treePane = (
        <ResourceTree
          heading="Catalog"
          resourceTree={tree}
          isLoading={query.isLoading}
          loadError={loadError}
          onRetry={() => void query.refetch()}
          emptyText="No accepted containers yet."
          isNodeExpanded={(node) => isExpanded(node.id)}
          isNodeExpandable={(node) => node.meta?.kind === "space" || node.meta?.kind === "container"}
          formatIdFromNode={(node) => node.id}
          selectedNodeId={openId}
          handleSelectedNodeChange={(node, wasExpanded) => {
            if (node.meta?.kind === "package") return openPackage(node);
            toggleNode(node.id, wasExpanded);
            go({ [CATALOG_NODE_PARAM]: node.id });
          }}
          openDatasetDetails={(node) => setDetailsId(node.id)}
          shouldAllowAdd={false}
        />
  );
  const centre = (
      <div className="catalog-mode__centre">
        {empty ? (
          <div className="catalog-mode__empty" role="status">
            <EmptyStateContainer title="No accepted containers yet">
              <p>The catalog lists containers after they are accepted in Intake and moved into the Case Vault. Switch to Intake to find, reassemble and accept them.</p>
            </EmptyStateContainer>
          </div>
        ) : (
          <CatalogListingView
            title={title}
            rows={rows}
            isLoading={query.isLoading}
            error={loadError}
            onRetry={() => void query.refetch()}
            onFilter={setFilter}
            selectedId={detailsId}
            onOpen={openNode}
            onDetails={(node) => setDetailsId(node.id)}
            typeOf={(node) => String(node.meta?.typeLabel ?? "")}
            emptyTitle={filter ? "No results." : "This folder is empty."}
          />
        )}
      </div>
  );
  /** The right pane stays in place (owner mockup): the details panel for the chosen item, or a short hint until one is chosen. */
  const right = details ? (
    <CatalogDetailsPanel
      entity={entityFor(details, units)}
      title={details.name}
      iconName={details.type === "SPACE" ? "entities/space" : details.type === "FOLDER" ? "entities/blue-folder" : "entities/dataset-view"}
      onClose={() => setDetailsId(undefined)}
      focusOnOpen
      capabilities={CATALOG_CAPABILITIES}
    >
      {details.meta?.kind === "package" && <div className="catalog-mode__open"><button type="button" className="pw-button pw-primary" onClick={() => openPackage(details)}>Open in unit workspace</button></div>}
    </CatalogDetailsPanel>
  ) : (
    <div className="src-pane-hint">
      <h3>Details</h3>
      <p>Choose a type folder, container or package to see its wiki, labels, details and lineage: each member's original vault/v1 path, its B2 version and its processing.</p>
    </div>
  );

  return (
    <div className="catalog-mode dremio-ui" data-catalog-mode="accepted">
      <SourcesFrame left={treePane} centre={centre} right={right} labels={{ left: "Catalog tree", centre: "Catalog listing", right: "Details" }} />
    </div>
  );
}
