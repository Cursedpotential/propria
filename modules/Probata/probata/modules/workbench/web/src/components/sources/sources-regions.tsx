// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan §5: one surface, regions A to E, data on top). Create package
// from any search hit or browsed file or folder, preview beside the list (Matt 2026-11-21 01:23-01:26): task searchpkg.
import "@/donors/dremio/dremio.css";
import "@/components/studio/studio.css";
import "./sources.css";
import { useEffect, useId, useMemo, useState, type Dispatch, type SetStateAction } from "react";
import { useQuery } from "@tanstack/react-query";
import { File, Folder } from "lucide-react";
import ResourceTree from "@/donors/dremio/resource-tree";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import type { PageItem } from "@/donors/dremio/tree-node";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { studioApi, studioKeys, type StudioScanRoot, type StudioTreeEntry } from "@/lib/studio-client";
import type { SelectedItem } from "@/lib/studio-membership-client";
import { formatSize } from "@/lib/search-model";
import { INTAKE_PARAMS, studioNodeId } from "@/components/studio/studio-adapter";
import { useStudioTree } from "@/components/studio/use-studio-tree";
import { CreateBlocks, PackageMembership, type PackageDraft } from "./create-blocks";
import { ContainerDetail } from "./container-detail";
import { ContainersListing } from "./containers-listing";
import { StudioPackageView, StudioVaultFile } from "@/components/studio/package-view";

export const DATA_MODE_PARAM = "src_data";
const PACKAGE_PARAM = "studio_package";
const DATA_MODES = { browse: "Files", cells: "Cells" } as const;
type DataMode = keyof typeof DATA_MODES;

interface PackageActions {
  pick: (item: SelectedItem, checked: boolean) => void;
  direct: (item: SelectedItem) => boolean;
  parent: (item: SelectedItem) => string | undefined;
}

const selectionPath = ({ root_id, path }: SelectedItem) => `${root_id}/${path}`.replace(/\/$/, "");

/** Keeps picker state, Package drafts and the destination Cell while changing modes. */
export function SourcesScreen({ active = true }: { active?: boolean } = {}) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const containerId = params.get(INTAKE_PARAMS.container);
  const packageId = params.get(PACKAGE_PARAM);
  const requestedMode = params.get(DATA_MODE_PARAM);
  const mode: DataMode = requestedMode === "cells" || (!requestedMode && containerId) ? "cells" : "browse";
  const go = (changes: Record<string, string | null>) => navigate.push(intakeWorkspaceHref(params, changes));
  const [visited, setVisited] = useState(() => new Set([mode]));
  if (!visited.has(mode)) setVisited(new Set([...visited, mode]));
  const [target, setTarget] = useState("");
  const [moveRevision, setMoveRevision] = useState(0);
  const [{ drafts, openKey }, setPackageDrafts] = useState<{ drafts: PackageDraft[]; openKey: string | null }>({
    drafts: [],
    openKey: null,
  });
  const setDrafts: Dispatch<SetStateAction<PackageDraft[]>> = (next) =>
    setPackageDrafts((current) => ({ ...current, drafts: typeof next === "function" ? next(current.drafts) : next }));
  const setOpenKey = (key: string | null) => setPackageDrafts((current) => ({ ...current, openKey: key }));
  const open = drafts.find((d) => d.key === openKey) ?? null;
  const selectedPackages = drafts.filter((draft) => draft.items.length > 0).length;
  const toCreate = () => {
    const title = document.getElementById("src-create-title");
    title?.focus({ preventScroll: true });
    title?.scrollIntoView({ block: "start" });
  };
  const cellHref = (cellId: string | null, packageId: string | null = null) =>
    intakeWorkspaceHref(params, {
      [DATA_MODE_PARAM]: "cells",
      [INTAKE_PARAMS.container]: cellId,
      [PACKAGE_PARAM]: packageId,
    });
  const openCell = (cellId: string | null, packageId: string | null = null) =>
    void navigate.push(cellHref(cellId, packageId));
  const newDraft = (items: SelectedItem[]) => {
    const key = crypto.randomUUID();
    setPackageDrafts((current) => ({
      drafts: [...current.drafts, { key, items, label: "", package_format: "" }],
      openKey: key,
    }));
  };
  const same = (a: SelectedItem, b: SelectedItem) => selectionPath(a) === selectionPath(b);
  const actions: PackageActions = {
    pick: (item, checked) => {
      const key = open?.key ?? crypto.randomUUID();
      setPackageDrafts((current) => {
        const draft = current.drafts.find((entry) => entry.key === (open?.key ?? current.openKey));
        if (!draft) {
          if (!checked || open) return current;
          return {
            drafts: [...current.drafts, { key, items: [item], label: "", package_format: "" }],
            openKey: key,
          };
        }
        const items = draft.items.filter((entry) => !same(entry, item));
        return {
          ...current,
          drafts: current.drafts.map((entry) =>
            entry.key === draft.key
              ? { ...draft, items: checked ? [...items, item] : items, boundaryBefore: undefined }
              : entry
          ),
        };
      });
    },
    direct: (item) => open?.items.some((entry) => same(entry, item)) ?? false,
    parent: (item) => open?.items.map(selectionPath).find((path) => selectionPath(item).startsWith(`${path}/`)),
  };
  const pickerControls = (
    <nav className="src-picker-mode pw-tabs" aria-label="Sources views">
      {(Object.keys(DATA_MODES) as DataMode[]).map((entry) => (
        <button
          key={entry}
          type="button"
          aria-pressed={mode === entry}
          onClick={() => {
            if (mode !== entry) void go({ [DATA_MODE_PARAM]: entry });
          }}
        >
          {DATA_MODES[entry]}
        </button>
      ))}
    </nav>
  );
  return (
    <div className="src-screen dremio-ui" data-sources-mode="filesystem">
      <header className="src-header">
        <h1>Sources</h1>
        {pickerControls}
        {mode !== "cells" && selectedPackages > 0 && (
          <div className="src-placement-jump">
            <span>
              {selectedPackages} {selectedPackages === 1 ? "Package" : "Packages"} selected
            </span>
            <button type="button" className="pw-button" onClick={toCreate}>
              Choose Cell
            </button>
          </div>
        )}
      </header>
      <div className="src-concept" hidden={mode === "cells"}>
        {visited.has("browse") && (
          <DataBrowse moveRevision={moveRevision} active={active && mode === "browse"} actions={actions} />
        )}
        {(drafts.length > 0 || target) && (
          <>
            <section className="src-region src-concept__members" aria-label="Package selection">
              <div className="src-region__bar">
                <h2>Package</h2>
                <button type="button" className="pw-button" onClick={() => newDraft([])}>
                  New Package
                </button>
              </div>
              <PackageMembership drafts={drafts} onDrafts={setDrafts} openKey={openKey} onOpen={setOpenKey} />
            </section>
            <section className="src-region src-concept__placement" aria-labelledby="src-create-title">
              <div className="src-region__bar">
                <h2 id="src-create-title" tabIndex={-1}>
                  Cell and placement
                </h2>
              </div>
              <CreateBlocks
                onPlaced={() => setMoveRevision((value) => value + 1)}
                target={target}
                onTarget={setTarget}
                drafts={drafts}
                onDrafts={setDrafts}
                onOpen={setOpenKey}
                onOpenPackage={openCell}
              />
            </section>
          </>
        )}
      </div>
      {visited.has("cells") && (
        <div className="src-cells" hidden={mode !== "cells"}>
          <section className="src-region" aria-label="Cells" hidden={!!containerId}>
            <ContainersListing onOpenContainer={openCell} />
          </section>
          {containerId && (
            <CellsDetail
              key={containerId}
              id={containerId}
              packageId={packageId}
              onList={() => openCell(null)}
              onClosePackage={() => openCell(containerId)}
              packageHref={(packageId) => cellHref(containerId, packageId)}
              onAddPackages={() => {
                setTarget(containerId);
                void go({ [DATA_MODE_PARAM]: "browse" }).then(() => requestAnimationFrame(toCreate));
              }}
            />
          )}
        </div>
      )}
    </div>
  );
}

function CellsDetail({
  id,
  packageId,
  onList,
  onClosePackage,
  packageHref,
  onAddPackages,
}: {
  id: string;
  packageId: string | null;
  onList: () => void;
  onClosePackage: () => void;
  packageHref: (packageId: string) => string;
  onAddPackages: () => void;
}) {
  const listing = useQuery({ queryKey: studioKeys.listing(), queryFn: () => studioApi.containerListing() });
  const cell = listing.data?.containers.find((entry) => entry.container_id === id);
  const pkg = useQuery({
    queryKey: studioKeys.package(packageId ?? ""),
    queryFn: ({ signal }) => studioApi.package(packageId ?? "", signal),
    enabled: !!packageId,
    retry: false,
  });
  return (
    <>
      <nav className="src-cell-breadcrumb" aria-label="Cell location">
        <button type="button" className="studio-link" onClick={onList}>
          Cells
        </button>
        <span aria-hidden="true">/</span>
        {packageId ? (
          <>
            <button type="button" className="studio-link" onClick={onClosePackage}>
              {cell?.label || id}
            </button>
            <span aria-hidden="true">/</span>
            <span aria-current="page">{pkg.data?.group_key || packageId}</span>
          </>
        ) : (
          <span aria-current="page">{cell?.label || id}</span>
        )}
      </nav>
      {packageId && (
        <section className="src-region" aria-label="Package contents">
          {pkg.isPending && (
            <p role="status" className="studio-muted">
              Loading Package…
            </p>
          )}
          {pkg.isError && (
            <p role="alert" className="studio-error">
              {pkg.error.message}
            </p>
          )}
          {pkg.data && pkg.data.container_id !== id && (
            <p role="alert" className="studio-error">
              This Package is no longer in this Cell.
            </p>
          )}
          {pkg.data?.container_id === id && (
            <StudioPackageView key={packageId} pkg={pkg.data} onClose={onClosePackage} />
          )}
        </section>
      )}
      <section className="src-region" aria-label="Cell">
        <ContainerDetail
          id={id}
          packageId={packageId}
          packageHref={packageHref}
          onClose={onList}
          onAddPackages={onAddPackages}
        />
      </section>
    </>
  );
}

function FolderFiles({
  root,
  path,
  onOpen,
  actions,
}: {
  root: StudioScanRoot;
  path: string;
  onOpen: (entry: StudioTreeEntry) => void;
  actions: PackageActions;
}) {
  const listing = useQuery({
    queryKey: studioKeys.tree(root.id, path),
    queryFn: ({ signal }) => studioApi.tree(root.id, path, signal),
  });
  const [visible, setVisible] = useState(100);
  const entries = listing.data?.entries ?? [];
  return (
    <>
      {listing.isPending && <p role="status">Loading files…</p>}
      {listing.error && (
        <div role="alert" className="studio-error">
          {listing.error.message}{" "}
          <button type="button" className="pw-button" onClick={() => void listing.refetch()}>
            Retry
          </button>
        </div>
      )}
      {listing.data && !entries.length && <p className="studio-muted">This folder is empty.</p>}
      {entries.length > 0 && (
        <table className="src-file-table">
          <thead>
            <tr>
              <th scope="col">Name</th>
              <th scope="col">Size</th>
            </tr>
          </thead>
          <tbody>
            {entries.slice(0, visible).map((entry) => {
              const Icon = entry.kind === "dir" ? Folder : File;
              const item = { root_id: root.id, path: entry.path };
              const parent = actions.parent(item);
              return (
                <tr key={entry.path}>
                  <td>
                    <div className="src-file-name">
                      {(root.id.startsWith("filestash:") || root.can_adopt !== false) && (
                      <>
                      {root.can_adopt !== false && (
                        <input
                          type="checkbox"
                          aria-label={`Select ${entry.name}`}
                          checked={!!parent || actions.direct(item)}
                          disabled={!!parent}
                          onChange={(event) => actions.pick(item, event.target.checked)}
                        />
                      )}
                      <Icon size={16} aria-hidden="true" />
                      <button type="button" className="studio-link" title={entry.name} onClick={() => onOpen(entry)}>
                        {entry.name}
                      </button>
                      </>
                      )}
                    </div>
                  </td>
                  <td>{entry.size === null ? "—" : formatSize(entry.size)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      {entries.length > visible && (
        <button type="button" className="pw-button" onClick={() => setVisible(visible + 100)}>
          Show more files
        </button>
      )}
      {listing.data?.truncated && (
        <p role="status" className="studio-muted">
          This folder listing was truncated.
        </p>
      )}
    </>
  );
}

function treeItem(node: DremioNode): SelectedItem {
  return { root_id: String(node.meta?.root ?? ""), path: String(node.meta?.path ?? "") };
}

function DataBrowse({
  moveRevision,
  active,
  actions,
}: {
  moveRevision: number;
  active: boolean;
  actions: PackageActions;
}) {
  const title = useId();
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const roots = useQuery({ queryKey: studioKeys.roots(), queryFn: ({ signal }) => studioApi.roots(signal) });
  const storage = useQuery({
    queryKey: [...studioKeys.roots(), "filestash"],
    queryFn: ({ signal }) => studioApi.fileBrowserRoots(signal),
    retry: false,
  });
  const locations = useMemo(() => [...(storage.data ?? []), ...(roots.data ?? [])], [storage.data, roots.data]);
  const { tree, toggle, reveal, retry, isExpanded, loading } = useStudioTree(locations, moveRevision);
  const rootId = params.get(INTAKE_PARAMS.root) ?? "";
  const path = params.get(INTAKE_PARAMS.path) ?? "";
  const file = params.get(INTAKE_PARAMS.file);
  const currentRoot = locations.find((root) => root.id === rootId);
  const selectedId = studioNodeId(rootId, path);
  const [limits, setLimits] = useState<Record<string, number>>({});
  const pages: Record<string, PageItem> = {};

  useEffect(() => {
    if (active && currentRoot?.exists) reveal(currentRoot, path);
  }, [active, currentRoot, path, reveal]);

  const initialRoot = active && !rootId ? locations.find((root) => root.exists && root.start_here) : null;
  useEffect(() => {
    if (!initialRoot) return;
    void navigate.replace(
      intakeWorkspaceHref(params, {
        [INTAKE_PARAMS.root]: initialRoot.id,
        [INTAKE_PARAMS.path]: null,
        [INTAKE_PARAMS.file]: null,
      })
    );
  }, [initialRoot, navigate, params]);

  function folders(node: DremioNode): DremioNode {
    if (!node.resources) return node;
    const children = node.resources.filter((entry) => entry.meta?.kind !== "file");
    const limit = limits[node.id] ?? 80;
    const shown = children.slice(0, limit);
    if (children.length > limit) {
      pages[node.id] = { hasMore: true, loadingMore: false };
      const selected = children.slice(limit).find((entry) => {
        const item = treeItem(entry);
        return item.root_id === rootId && (item.path === path || path.startsWith(item.path + "/"));
      });
      if (selected) shown.push(selected);
    }
    return { ...node, resources: shown.map(folders) };
  }

  const open = (root: string, folder: string, selected: string | null = null) =>
    void navigate.push(
      intakeWorkspaceHref(params, {
        [DATA_MODE_PARAM]: "browse",
        [INTAKE_PARAMS.root]: root,
        [INTAKE_PARAMS.path]: folder,
        [INTAKE_PARAMS.file]: selected,
      })
    );
  const parts = path.split("/").filter(Boolean);
  return (
    <>
      <section className="src-region src-concept__picker" aria-labelledby={title} hidden={!active}>
        <div className="src-region__bar">
          <h2 id={title}>Locations</h2>
        </div>
        <div className="src-browse__tree">
          <ResourceTree
            compact
            resourceTree={tree.map(folders)}
            isLoading={roots.isPending && storage.isPending}
            loadError={!locations.length ? (storage.error ?? roots.error)?.message : undefined}
            onRetry={() => {
              void roots.refetch();
              void storage.refetch();
            }}
            emptyText="No connected storage."
            isNodeExpanded={isExpanded}
            isNodeExpandable={(node) => node.meta?.exists !== false}
            formatIdFromNode={(node) => node.id}
            selectedNodeId={selectedId}
            handleSelectedNodeChange={(node) => {
              const item = treeItem(node);
              open(item.root_id, item.path);
            }}
            onToggleExpanded={toggle}
            loadingItems={loading}
            pageItems={pages}
            onLoadMore={(node) => setLimits((current) => ({ ...current, [node.id]: (current[node.id] ?? 80) + 80 }))}
            onRetryLoad={retry}
            shouldAllowAdd={false}
          />
        </div>
        {storage.isError && locations.length > 0 && (
          <button type="button" className="pw-button" onClick={() => void storage.refetch()}>
            Retry Filestash
          </button>
        )}
      </section>
      <section className="src-region src-concept__preview src-directory" aria-label="Files" hidden={!active}>
        {!currentRoot && <p className="studio-muted">Choose a storage location.</p>}
        {currentRoot && (
          <>
            <nav className="src-file-path" aria-label="Folder path">
              <button type="button" className="studio-link" onClick={() => open(rootId, "")}>
                {currentRoot.name}
              </button>
              {parts.map((part, i) => (
                <span key={i}>
                  <span aria-hidden="true">/</span>
                  <button
                    type="button"
                    className="studio-link"
                    onClick={() => open(rootId, parts.slice(0, i + 1).join("/"))}
                  >
                    {part}
                  </button>
                </span>
              ))}
            </nav>
            {!currentRoot.exists ? (
              <p role="status">This storage location is unavailable.</p>
            ) : file && currentRoot.can_adopt !== false ? (
              <StudioVaultFile compact key={file} root={rootId} path={file} onClose={() => open(rootId, path)} />
            ) : file ? (
              <div className="src-read-only-file">
                <strong>{file.split("/").at(-1)}</strong>
                <a
                  className="pw-button"
                  href={studioApi.fileBrowserOpen(rootId, file)}
                  target="_blank"
                  rel="noreferrer"
                >
                  Open in Filestash
                </a>
                <button type="button" className="pw-button" onClick={() => open(rootId, path)}>
                  Back to folder
                </button>
              </div>
            ) : (
              <FolderFiles
                key={selectedId}
                root={currentRoot}
                path={path}
                actions={actions}
                onOpen={(entry) => (entry.kind === "dir" ? open(rootId, entry.path) : open(rootId, path, entry.path))}
              />
            )}
          </>
        )}
      </section>
    </>
  );
}
