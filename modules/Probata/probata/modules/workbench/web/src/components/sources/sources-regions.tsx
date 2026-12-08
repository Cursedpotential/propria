// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan §5: one surface, regions A to E, data on top). Create package
// from any search hit or browsed file or folder, preview beside the list (Matt 2026-11-21 01:23-01:26): task searchpkg.
import "@/donors/dremio/dremio.css";
import "@/components/studio/studio.css";
import "./sources.css";
import { useEffect, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { File, Folder } from "lucide-react";
import ResourceTree from "@/donors/dremio/resource-tree";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import type { PageItem } from "@/donors/dremio/tree-node";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { studioApi, studioKeys, type StudioCandidateSummary } from "@/lib/studio-client";
import { proposalApi, type SelectedItem } from "@/lib/studio-membership-client";
import { searchLane } from "@/lib/search-client";
import { formatSize, type SearchRow } from "@/lib/search-model";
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
import { StudioVaultFile } from "@/components/studio/package-view";
import { SearchInspector } from "@/app/search/search-inspector";

export const DATA_MODE_PARAM = "src_data";
type DataMode = "search" | "browse";

interface PackageActions {
  pick: (item: SelectedItem, checked: boolean) => void;
  direct: (item: SelectedItem) => boolean;
  parent: (item: SelectedItem) => string | undefined;
}

const selectionPath = ({ root_id, path }: SelectedItem) => `${root_id}/${path}`.replace(/\/$/, "");

/** Keeps package drafts and the destination Cell while the operator moves between Search and Browse. */
export function SourcesScreen() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const containerId = params.get(INTAKE_PARAMS.container);
  const mode: DataMode = params.get(DATA_MODE_PARAM) === "search" ? "search" : "browse";
  const go = (changes: Record<string, string | null>) => void navigate.replace(intakeWorkspaceHref(params, changes));
  const [target, setTarget] = useState("");
  const [drafts, setDrafts] = useState<PackageDraft[]>([]);
  const [openKey, setOpenKey] = useState<string | null>(null);
  const [candidates, setCandidates] = useState<Map<string, StudioCandidateSummary>>(new Map());
  const open = drafts.find((d) => d.key === openKey) ?? null;
  const toCreate = () => document.getElementById("src-create-title")?.scrollIntoView({ block: "start" });
  const newDraft = (items: SelectedItem[]) => {
    const key = crypto.randomUUID();
    setDrafts((current) => [...current, { key, items, label: "", package_format: "" }]);
    setOpenKey(key);
  };
  const same = (a: SelectedItem, b: SelectedItem) => selectionPath(a) === selectionPath(b);
  const actions: PackageActions = {
    pick: (item, checked) => {
      if (!open) {
        if (checked) newDraft([item]);
        return;
      }
      setDrafts((current) =>
        current.map((draft) => {
          if (draft.key !== open.key) return draft;
          const items = draft.items.filter((entry) => !same(entry, item));
          return { ...draft, items: checked ? [...items, item] : items, boundaryBefore: undefined };
        })
      );
    },
    direct: (item) => open?.items.some((entry) => same(entry, item)) ?? false,
    parent: (item) => open?.items.map(selectionPath).find((path) => selectionPath(item).startsWith(`${path}/`)),
  };
  const pickerControls = (
    <div className="src-picker-mode pw-tabs" role="group" aria-label="Find sources">
      {(["browse", "search"] as const).map((entry) => (
        <button
          key={entry}
          type="button"
          aria-pressed={mode === entry}
          onClick={() => go({ [DATA_MODE_PARAM]: entry })}
        >
          {entry === "search" ? "Search" : "Browse"}
        </button>
      ))}
    </div>
  );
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
      </header>
      <div className="src-concept">
        {mode === "search" ? (
          <DataSearch
            actions={actions}
            controls={pickerControls}
            candidates={candidatePicker}
            onOpenFolder={(root, path) =>
              go({
                [DATA_MODE_PARAM]: "browse",
                [INTAKE_PARAMS.root]: root,
                [INTAKE_PARAMS.path]: path,
                [INTAKE_PARAMS.file]: null,
              })
            }
          />
        ) : (
          <DataBrowse
            actions={actions}
            controls={pickerControls}
            candidates={candidatePicker}
            picks={open?.items.length ?? 0}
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
            <h2 id="src-create-title">Cell and placement</h2>
          </div>
          <CreateBlocks
            target={target}
            onTarget={setTarget}
            drafts={drafts}
            onDrafts={setDrafts}
            onOpen={setOpenKey}
            picked={candidates}
            onPick={setCandidates}
          />
        </section>
      </div>
      <details className="src-region src-cells-library" aria-label="Cells" open={containerId ? true : undefined}>
        <summary>Cells</summary>
        <ContainersListing onOpenContainer={(id) => go({ [INTAKE_PARAMS.container]: id })} />
      </details>
      {containerId && (
        <section className="src-region" aria-label="Cell">
          <ContainerDetail
            key={containerId}
            id={containerId}
            onClose={() => go({ [INTAKE_PARAMS.container]: null })}
            onAddPackages={() => {
              setTarget(containerId);
              toCreate();
            }}
          />
        </section>
      )}
    </div>
  );
}

function PackageCheck({ item, actions, name }: { item: SelectedItem; actions: PackageActions; name: string }) {
  const parent = actions.parent(item);
  const inherited = parent !== undefined;
  const folder = parent?.split("/").at(-1) || item.root_id;
  return (
    <span className="src-package-check" onClick={(event) => event.stopPropagation()}>
      <input
        type="checkbox"
        checked={actions.direct(item) || inherited}
        disabled={inherited}
        aria-label={inherited ? `${name} included by ${folder}` : `Include ${name} in Package`}
        onChange={(event) => actions.pick(item, event.target.checked)}
      />
      {inherited && <small>Included by {folder}</small>}
    </span>
  );
}

function SourcePreview({ children }: { children?: ReactNode }) {
  return (
    <section className="src-region src-concept__preview" aria-labelledby="src-source-preview-title">
      <div className="src-region__bar">
        <h2 id="src-source-preview-title">Source preview</h2>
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
  actions,
  controls,
  candidates,
  onOpenFolder,
}: PickerPanels & {
  onOpenFolder: (root: string, path: string) => void;
}) {
  const [text, setText] = useState("");
  const [submitted, setSubmitted] = useState("");
  const [extension, setExtension] = useState("");
  const result = useQuery({
    queryKey: ["sources-search", submitted],
    queryFn: ({ signal }) => searchLane(submitted, "names", 100, signal, "good", "external"),
    enabled: !!submitted,
    retry: false,
    staleTime: 30_000,
  });
  const rows = result.data?.items ?? [];
  const [selected, setSelected] = useState<SearchRow | null>(null);
  const located = useQuery({
    queryKey: ["studio", "locate", selected?.path ?? ""],
    queryFn: ({ signal }) => proposalApi.locate(selected?.path ?? "", signal),
    enabled: !!selected,
    retry: false,
    staleTime: 60_000,
  });
  return (
    <>
      <section className="src-region src-concept__picker" aria-labelledby="src-picker-title">
        <div className="src-region__bar">
          <h2 id="src-picker-title">Search files and folders</h2>
        </div>
        {controls}
        <form
          className="src-search"
          role="search"
          onSubmit={(event) => {
            event.preventDefault();
            const term = text.trim();
            setSubmitted(
              extension
                ? ["*." + extension, term.replace(/^\*\.[a-z0-9]+(?:\s+|$)/i, "")].filter(Boolean).join(" ")
                : term
            );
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
            Type
            <SourceTypeSelect value={extension} onChange={setExtension} />
          </label>
          <button type="submit" className="pw-button" disabled={!text.trim() && !extension}>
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
        {result.data && !rows.length && <p className="studio-muted">No matches.</p>}
        {rows.length > 0 && (
          <ul className="src-result-list" aria-label="Search results">
            {rows.map((row) => {
              const isSelected = selected?.path === row.path;
              const name = row.filename || row.name || row.path;
              const Icon = row.kind === "directory" ? Folder : File;
              return (
                <li key={row.id ?? row.path} data-current={isSelected}>
                  {isSelected && located.data && (
                    <PackageCheck
                      item={{ root_id: located.data.root_id, path: located.data.path }}
                      actions={actions}
                      name={name}
                    />
                  )}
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
        {candidates}
      </section>
      <SourcePreview>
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
            {located.isPending && <p role="status">Locating source…</p>}
            {located.isError && (
              <SearchInspector
                key={selected.path}
                entry={{ row: selected, chunks: 1 }}
                lane="names"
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

type PickerPanels = { actions: PackageActions; controls: ReactNode; candidates: ReactNode };
const TREE_PAGE_SIZE = 80;

function treeItem(node: DremioNode): SelectedItem {
  return { root_id: String(node.meta?.root ?? ""), path: String(node.meta?.path ?? "") };
}

function DataBrowse({ actions, controls, candidates, picks }: PickerPanels & { picks: number }) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const roots = useQuery({ queryKey: studioKeys.roots(), queryFn: () => studioApi.roots() });
  const { tree, toggle, reveal, retry, isExpanded, loading, truncated } = useStudioTree(roots.data);
  const [extension, setExtension] = useState("");
  const [location, setLocation] = useState(() => params.get(INTAKE_PARAMS.root) ?? "");
  const [hidden, setHidden] = useState(false);
  const [branchLimits, setBranchLimits] = useState<Record<string, number>>({});
  const rootId = params.get(INTAKE_PARAMS.root) ?? "";
  const path = params.get(INTAKE_PARAMS.path) ?? "";
  const file = params.get(INTAKE_PARAMS.file);
  const currentRoot = roots.data?.find((root) => root.id === rootId && root.exists);
  const go = (changes: Record<string, string | null>) => void navigate.replace(intakeWorkspaceHref(params, changes));

  // Reveal linked ancestors once for an incoming URL, including a return from Search.
  const [linkedLocation] = useState(() => ({ root: rootId, path }));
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
      <section className="src-region src-concept__picker" aria-labelledby="src-picker-title">
        <div className="src-region__bar">
          <h2 id="src-picker-title">Browse files and folders</h2>
        </div>
        {controls}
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
        {candidates}
      </section>
      <SourcePreview>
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
