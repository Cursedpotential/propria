// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan §5: one surface, regions A to E, data on top). Create package
// from any search hit or browsed file or folder, preview beside the list (Matt 2026-11-21 01:23-01:26): task searchpkg.
import "@/donors/dremio/dremio.css";
import "@/components/studio/studio.css";
import "./sources.css";
import { useEffect, useId, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";
import { queryOptions, useQuery, useQueryClient } from "@tanstack/react-query";
import { File, Folder } from "lucide-react";
import ResourceTree from "@/donors/dremio/resource-tree";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import type { PageItem } from "@/donors/dremio/tree-node";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { studioApi, studioKeys, type StudioCandidateSummary } from "@/lib/studio-client";
import { proposalApi, type SelectedItem } from "@/lib/studio-membership-client";
import { searchLane } from "@/lib/search-client";
import { SEARCH_SCOPES, formatSize, type LaneKind, type SearchRow, type SearchScope } from "@/lib/search-model";
import { INTAKE_PARAMS, studioNodeId } from "@/components/studio/studio-adapter";
import { useStudioTree } from "@/components/studio/use-studio-tree";
import {
  CandidateMembership,
  CandidatePackagePicker,
  CreateBlocks,
  PackageMembership,
  type PackageDraft,
} from "./create-blocks";
import { ContainerDetail } from "./container-detail";
import { ContainersListing } from "./containers-listing";
import { StudioPackageView, StudioVaultFile } from "@/components/studio/package-view";
import { SearchInspector } from "@/app/search/search-inspector";

export const DATA_MODE_PARAM = "src_data";
const PACKAGE_PARAM = "studio_package";
const DATA_MODES = { browse: "Browse", search: "Search", cells: "Cells" } as const;
type DataMode = keyof typeof DATA_MODES;

interface PackageActions {
  pick: (item: SelectedItem, checked: boolean) => void;
  direct: (item: SelectedItem) => boolean;
  parent: (item: SelectedItem) => string | undefined;
}

const selectionPath = ({ root_id, path }: SelectedItem) => `${root_id}/${path}`.replace(/\/$/, "");

/** Keeps picker state, Package drafts and the destination Cell while changing modes. */
export function SourcesScreen() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const containerId = params.get(INTAKE_PARAMS.container);
  const packageId = params.get(PACKAGE_PARAM);
  const requestedMode = params.get(DATA_MODE_PARAM);
  const mode: DataMode =
    requestedMode === "search" || requestedMode === "cells" || requestedMode === "browse"
      ? requestedMode
      : containerId
        ? "cells"
        : "browse";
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
  const [candidates, setCandidates] = useState<Map<string, StudioCandidateSummary>>(new Map());
  const open = drafts.find((d) => d.key === openKey) ?? null;
  const selectedPackages = drafts.filter((draft) => draft.items.length > 0).length + candidates.size;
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
  const [revealFolder, setRevealFolder] = useState<{ root: string; path: string } | null>(null);
  const candidatePicker = (
    <CandidatePackagePicker
      picked={candidates}
      onPick={setCandidates}
      folder={params.get(INTAKE_PARAMS.path) ?? ""}
      root={params.get(INTAKE_PARAMS.root) ?? ""}
    />
  );
  return (
    <div className="src-screen dremio-ui" data-sources-mode="concept-02" data-sources-layout="reviewed">
      <header className="src-header">
        <h1>Sources</h1>
        {pickerControls}
        {mode !== "cells" && selectedPackages > 0 && (
          <div className="src-placement-jump">
            <span>
              {selectedPackages} {selectedPackages === 1 ? "Package" : "Packages"} selected
            </span>
            <button type="button" className="pw-button" onClick={toCreate}>
              Go to placement
            </button>
          </div>
        )}
      </header>
      <div className="src-concept" hidden={mode === "cells"}>
        {visited.has("search") && (
          <DataSearch
            active={mode === "search"}
            actions={actions}
            candidates={candidatePicker}
            onOpenFolder={(root, path) => {
              setRevealFolder({ root, path });
              void go({
                [DATA_MODE_PARAM]: "browse",
                [INTAKE_PARAMS.root]: root,
                [INTAKE_PARAMS.path]: path,
                [INTAKE_PARAMS.file]: null,
              });
            }}
          />
        )}
        {visited.has("browse") && (
          <DataBrowse
            moveRevision={moveRevision}
            active={mode === "browse"}
            actions={actions}
            candidates={candidatePicker}
            picks={open?.items.length ?? 0}
            revealFolder={revealFolder}
          />
        )}
        <section className="src-region src-concept__members" aria-labelledby="src-members-title">
          <div className="src-region__bar">
            <h2 id="src-members-title">Package membership</h2>
            <button type="button" className="pw-button" onClick={() => newDraft([])}>
              New Package
            </button>
          </div>
          {drafts.length === 0 && candidates.size === 0 && (
            <p className="studio-muted">Check files or folders in the picker to start a Package.</p>
          )}
          <PackageMembership drafts={drafts} onDrafts={setDrafts} openKey={openKey} onOpen={setOpenKey} />
          {[...candidates.values()].map((candidate) => (
            <CandidateMembership
              key={candidate.candidate_package_id}
              candidate={candidate}
              onRemove={() =>
                setCandidates((current) => {
                  const next = new Map(current);
                  next.delete(candidate.candidate_package_id);
                  return next;
                })
              }
            />
          ))}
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
            picked={candidates}
            onPick={setCandidates}
            onOpenPackage={openCell}
          />
        </section>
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

function locateSource(path: string) {
  return queryOptions({
    queryKey: ["studio", "locate", path],
    queryFn: ({ signal }) => proposalApi.locate(path, signal),
    retry: false,
    staleTime: 60_000,
  });
}

function SearchPackageCheck({ path, actions, name }: { path: string; actions: PackageActions; name: string }) {
  const client = useQueryClient();
  const located = useQuery({ ...locateSource(path), enabled: false });
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const item = located.data;
  const parent = item && actions.parent(item);
  const folder = parent?.split("/").at(-1);
  const label = folder ? `${name} included by ${folder}` : `Include ${name} in Package`;

  const toggle = async (checked: boolean) => {
    setError("");
    if (!checked && item) {
      actions.pick(item, false);
      return;
    }
    setPending(true);
    try {
      const { root_id, path: selectedPath } = await client.fetchQuery(locateSource(path));
      const source = { root_id, path: selectedPath };
      if (!actions.parent(source)) actions.pick(source, checked);
    } catch (error) {
      setError(error instanceof Error ? error.message : "Could not locate source");
    } finally {
      setPending(false);
    }
  };

  return (
    <span className="src-package-check">
      <input
        type="checkbox"
        checked={!!(item && (actions.direct(item) || parent))}
        disabled={!!parent || pending}
        aria-label={label}
        onChange={(event) => void toggle(event.target.checked)}
      />
      {folder && <small>Included by {folder}</small>}
      {pending && <small role="status">Locating…</small>}
      {error && (
        <small className="studio-error" role="alert">
          {name}: {error}
        </small>
      )}
    </span>
  );
}

function SourcePreview({ active, children }: { active: boolean; children?: ReactNode }) {
  const title = useId();
  return (
    <section className="src-region src-concept__preview" aria-labelledby={title} hidden={!active}>
      <div className="src-region__bar">
        <h2 id={title}>Source preview</h2>
      </div>
      {children || <p className="studio-muted">Open a file or folder to inspect it.</p>}
    </section>
  );
}

/** Region B, Search: file names and paths through the search tool (`GET /api/intake/discovery/search`, names lane).
 * Inputs: the typed words. Output: a table of Name, Path, Kind and Size; a selected row shows its preview beside the table
 * and can be checked into the draft. Effects: one read per submit; one locate read per selected row; read-only.
 */
const SOURCE_EXTENSIONS = [
  "xml",
  "json",
  "jsonl",
  "md",
  "html",
  "csv",
  "txt",
  "pdf",
  "docx",
  "xlsx",
  "zip",
  "jpg",
  "png",
  "mp3",
  "mp4",
];

function SourceTypeSelect({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <select value={value} onChange={(event) => onChange(event.target.value)}>
      <option value="">All types</option>
      {SOURCE_EXTENSIONS.map((type) => (
        <option key={type} value={type}>
          {type.toUpperCase()}
        </option>
      ))}
    </select>
  );
}

function DataSearch({
  active,
  actions,
  candidates,
  onOpenFolder,
}: PickerPanels & {
  onOpenFolder: (root: string, path: string) => void;
}) {
  const title = useId();
  const [text, setText] = useState("");
  const [scope, setScope] = useState<SearchScope>("file_system");
  const [kind, setKind] = useState<LaneKind>("names");
  const [submitted, setSubmitted] = useState({ query: "", scope, kind });
  const [extension, setExtension] = useState("");
  const byType = scope === "external" && kind === "names";
  const result = useQuery({
    queryKey: ["sources-search", submitted],
    queryFn: ({ signal }) => searchLane(submitted.query, submitted.kind, 100, signal, "good", submitted.scope),
    enabled: !!submitted.query,
    retry: false,
    staleTime: 30_000,
  });
  const rows = result.data?.items ?? [];
  const unavailable = Object.entries(result.data?.scope_status ?? {})
    .filter(([, status]) => !status.available)
    .map(([name]) => SEARCH_SCOPES[name as SearchScope] ?? name);
  const [selected, setSelected] = useState<SearchRow | null>(null);
  const locate = !!selected && !selected.open_url;
  const located = useQuery({
    ...locateSource(selected?.path ?? ""),
    enabled: locate,
  });
  return (
    <>
      <section className="src-region src-concept__picker" aria-labelledby={title} hidden={!active}>
        <div className="src-region__bar">
          <h2 id={title}>Search files and folders</h2>
        </div>
        <form
          className="src-search"
          role="search"
          onSubmit={(event) => {
            event.preventDefault();
            const term = text.trim();
            const query = byType && extension
              ? ["*." + extension, term.replace(/^\*\.[a-z0-9]+(?:\s+|$)/i, "")].filter(Boolean).join(" ")
              : term;
            setSubmitted({ query, scope, kind });
            setSelected(null);
          }}
        >
          <input
            type="search"
            aria-label="Search"
            placeholder="Search"
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <label>
            Search in
            <select value={scope} onChange={(event) => {
              const next = event.target.value as SearchScope;
              setScope(next);
              if (next === "analysis") setKind("vectors");
            }}>
              {Object.entries(SEARCH_SCOPES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label>
            Match
            <select value={kind} onChange={(event) => setKind(event.target.value as LaneKind)}>
              <option value="names" disabled={scope === "analysis"}>Name or path</option>
              <option value="vectors">Content</option>
            </select>
          </label>
          {byType && (
            <label>
              Type
              <SourceTypeSelect value={extension} onChange={setExtension} />
            </label>
          )}
          <button type="submit" className="pw-button" disabled={!text.trim() && !(byType && extension)}>
            Search
          </button>
        </form>
        {result.isFetching && (
          <p role="status" className="studio-muted">
            Searching…
          </p>
        )}
        {result.isError && (
          <p role="alert" className="studio-error">
            {result.error instanceof Error ? result.error.message : "Search failed"}
          </p>
        )}
        {unavailable.length > 0 && <p role="status" className="studio-muted">Unavailable: {unavailable.join(", ")}</p>}
        {result.data && !rows.length && <p className="studio-muted">No matches.</p>}
        {rows.length > 0 && (
          <ul className="src-result-list" aria-label="Search results">
            {rows.map((row) => {
              const isSelected = selected?.path === row.path;
              const name = row.filename || row.name || row.path;
              const Icon = row.kind === "directory" ? Folder : File;
              return (
                <li key={row.id ?? row.path} data-current={isSelected}>
                  {row.kind !== "record" && <SearchPackageCheck path={row.path} actions={actions} name={name} />}
                  <button type="button" aria-pressed={isSelected} onClick={() => setSelected(row)}>
                    <Icon size={16} aria-hidden="true" />
                    <span>
                      <strong>{name}</strong>
                      <small title={row.path}>{row.path}</small>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
        {active && candidates}
      </section>
      <SourcePreview active={active}>
        {selected && (
          <div className="src-concept__preview-body">
            {located.data && (
              <button
                type="button"
                className="pw-button"
                onClick={() => {
                  const source = located.data;
                  if (!source) return;
                  const { root_id: root, path } = source;
                  onOpenFolder(root, path.split("/").slice(0, -1).join("/"));
                }}
              >
                Open parent folder
              </button>
            )}
            {located.data?.kind === "file" && (
              <StudioVaultFile
                compact
                key={`${located.data.root_id}:${located.data.path}`}
                root={located.data.root_id}
                path={located.data.path}
                onClose={() => setSelected(null)}
              />
            )}
            {located.data?.kind === "directory" && (
              <FolderPreview root={located.data.root_id} path={located.data.path} onClose={() => setSelected(null)} />
            )}
            {locate && located.isPending && <p role="status">Locating source…</p>}
            {(selected.open_url || located.isError) && (
              <SearchInspector
                key={selected.path}
                entry={{ row: selected, chunks: 1 }}
                lane={submitted.kind}
                onClose={() => setSelected(null)}
              />
            )}
          </div>
        )}
      </SourcePreview>
    </>
  );
}

/** A folder's listing in the preview pane: names, kinds and sizes of its direct entries (`GET /tree`; read-only). */
function FolderPreview({ root, path, onClose }: { root: string; path: string; onClose: () => void }) {
  const listing = useQuery({ queryKey: studioKeys.tree(root, path), queryFn: () => studioApi.tree(root, path) });
  const [visible, setVisible] = useState(60);
  const entries = listing.data?.entries.filter((entry) => !entry.name.startsWith(".")) ?? [];
  return (
    <div className="src-folder-preview">
      <div className="studio-toolbar">
        <strong className="studio-ellipsis" title={`${root}/${path}`}>
          {path.split("/").at(-1) || root}
        </strong>
        <button type="button" className="pw-button" onClick={onClose}>
          Close
        </button>
      </div>
      {listing.isPending && <p role="status">Loading…</p>}
      {listing.error && (
        <p role="alert" className="studio-error">
          {listing.error.message}
        </p>
      )}
      {listing.data && (
        <>
          <p className="studio-muted">
            {listing.data.count.toLocaleString()} {listing.data.count === 1 ? "entry" : "entries"}
          </p>
          <ul className="src-folder-entries" aria-label="Folder contents">
            {entries.slice(0, visible).map((entry) => {
              const Icon = entry.kind === "dir" ? Folder : File;
              return (
                <li key={entry.path}>
                  <Icon size={16} aria-hidden="true" />
                  <span title={entry.path}>{entry.name}</span>
                  {entry.size !== null && <small>{formatSize(entry.size)}</small>}
                </li>
              );
            })}
          </ul>
          {entries.length > visible && (
            <button type="button" className="pw-button" onClick={() => setVisible(visible + 60)}>
              Show more entries
            </button>
          )}
        </>
      )}
      {listing.data?.truncated && (
        <p role="status" className="studio-muted">
          Listing truncated.
        </p>
      )}
    </div>
  );
}

type PickerPanels = { active: boolean; actions: PackageActions; candidates: ReactNode };
const TREE_PAGE_SIZE = 80;

function treeItem(node: DremioNode): SelectedItem {
  return { root_id: String(node.meta?.root ?? ""), path: String(node.meta?.path ?? "") };
}

function DataBrowse({
  moveRevision,
  active,
  actions,
  candidates,
  picks,
  revealFolder,
}: PickerPanels & {
  picks: number;
  moveRevision: number;
  revealFolder: { root: string; path: string } | null;
}) {
  const title = useId();
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const roots = useQuery({ queryKey: studioKeys.roots(), queryFn: () => studioApi.roots() });
  const { tree, toggle, reveal, retry, isExpanded, loading, truncated } = useStudioTree(roots.data, moveRevision);
  const [extension, setExtension] = useState("");
  const [location, setLocation] = useState(() => params.get(INTAKE_PARAMS.root) ?? "");
  const [hidden, setHidden] = useState(false);
  const [branchLimits, setBranchLimits] = useState<Record<string, number>>({});
  const rootId = params.get(INTAKE_PARAMS.root) ?? "";
  const path = params.get(INTAKE_PARAMS.path) ?? "";
  const file = params.get(INTAKE_PARAMS.file);
  const currentRoot = roots.data?.find((root) => root.id === rootId && root.exists);
  const go = (changes: Record<string, string | null>) => void navigate.replace(intakeWorkspaceHref(params, changes));

  const [initialLocation] = useState(() => ({ root: rootId, path }));
  const [lastReveal, setLastReveal] = useState(revealFolder);
  if (revealFolder && revealFolder !== lastReveal) {
    setLastReveal(revealFolder);
    if (location && location !== revealFolder.root) setLocation(revealFolder.root);
  }
  const linkedLocation = revealFolder ?? initialLocation;
  const linkedRoot = roots.data?.find((root) => root.id === linkedLocation.root && root.exists);
  useEffect(() => {
    if (linkedRoot) reveal(linkedRoot, linkedLocation.path);
  }, [linkedRoot, linkedLocation.path, reveal]);

  const matches = (node: DremioNode) =>
    (hidden || !node.name.startsWith(".")) &&
    (node.meta?.kind !== "file" || !extension || node.name.toLowerCase().endsWith("." + extension));
  const pageItems: Record<string, PageItem> = {};
  const focusedPath = file ?? path;
  function pageBranch(node: DremioNode): DremioNode {
    if (!node.resources) return node;
    const children = node.resources.filter(matches);
    const limit = branchLimits[node.id] ?? TREE_PAGE_SIZE;
    const shown = children.slice(0, limit);
    if (children.length > limit) {
      pageItems[node.id] = { hasMore: true, loadingMore: false };
      const linked = children.slice(limit).find((child) => {
        const item = treeItem(child);
        return item.root_id === rootId && (focusedPath === item.path || focusedPath.startsWith(item.path + "/"));
      });
      if (linked) shown.push(linked);
    }
    return { ...node, resources: shown.map(pageBranch) };
  }

  const selectedId = rootId ? studioNodeId(rootId, file ?? path) : undefined;
  const visibleTree = tree.filter((node) => !location || node.meta?.root === location).map(pageBranch);
  const note = selectedId ? truncated[studioNodeId(rootId, path)] : undefined;
  const selectNode = (node: DremioNode) => {
    if (node.meta?.exists === false) return;
    const item = treeItem(node);
    const isFile = node.meta?.kind === "file";
    go({
      [INTAKE_PARAMS.root]: item.root_id,
      [INTAKE_PARAMS.path]: isFile ? item.path.split("/").slice(0, -1).join("/") : item.path,
      [INTAKE_PARAMS.file]: isFile ? item.path : null,
    });
  };
  const closePreview = () => go({ [INTAKE_PARAMS.root]: null, [INTAKE_PARAMS.path]: null, [INTAKE_PARAMS.file]: null });

  return (
    <>
      <section className="src-region src-concept__picker" aria-labelledby={title} hidden={!active}>
        <div className="src-region__bar">
          <h2 id={title}>Browse files and folders</h2>
        </div>
        <div className="src-picker-filters">
          <label>
            Type
            <SourceTypeSelect value={extension} onChange={setExtension} />
          </label>
          <label>
            Location
            <select
              value={location}
              onChange={(event) => {
                const root = roots.data?.find((entry) => entry.id === event.target.value);
                setLocation(event.target.value);
                if (root?.exists) reveal(root, "");
              }}
            >
              <option value="">All</option>
              {roots.data?.map((root) => (
                <option key={root.id} value={root.id}>
                  {root.name}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="src-picker-status">
          <span role="status">
            {picks} {picks === 1 ? "manual pick" : "manual picks"}
          </span>
          <label>
            <input type="checkbox" checked={hidden} onChange={(event) => setHidden(event.target.checked)} /> Hidden
            files
          </label>
        </div>
        <div className="src-browse__tree">
          <ResourceTree
            compact
            resourceTree={visibleTree}
            isLoading={roots.isLoading}
            loadError={roots.error instanceof Error ? roots.error.message : undefined}
            onRetry={() => void roots.refetch()}
            emptyText="No source locations available."
            isNodeExpanded={isExpanded}
            isNodeExpandable={(node) => node.meta?.kind !== "file" && node.meta?.exists !== false}
            formatIdFromNode={(node) => node.id}
            selectedNodeId={selectedId}
            handleSelectedNodeChange={selectNode}
            onToggleExpanded={toggle}
            loadingItems={loading}
            pageItems={pageItems}
            onLoadMore={(node) =>
              setBranchLimits((current) => ({
                ...current,
                [node.id]: (current[node.id] ?? TREE_PAGE_SIZE) + TREE_PAGE_SIZE,
              }))
            }
            onRetryLoad={retry}
            shouldAllowAdd={false}
            selection={{
              isCheckable: (node) => !!node.meta?.path,
              isDisabled: (node) => !!actions.parent(treeItem(node)),
              checkState: (node) =>
                actions.direct(treeItem(node)) || actions.parent(treeItem(node)) ? "true" : "false",
              onToggle: (node) => {
                const item = treeItem(node);
                actions.pick(item, !actions.direct(item));
              },
            }}
            renderExtra={(node) => {
              const parent = actions.parent(treeItem(node));
              return parent ? <small className="src-tree-note">Included by {parent.split("/").at(-1)}</small> : null;
            }}
          />
        </div>
        {note && (
          <p className="studio-muted" role="status">
            {note}
          </p>
        )}
        {active && candidates}
      </section>
      <SourcePreview active={active}>
        {currentRoot && (
          <div className="src-concept__preview-body">
            {file ? (
              <StudioVaultFile compact key={selectedId} root={rootId} path={file} onClose={closePreview} />
            ) : (
              <FolderPreview key={selectedId} root={rootId} path={path} onClose={closePreview} />
            )}
          </div>
        )}
      </SourcePreview>
    </>
  );
}
