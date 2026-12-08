// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan §5: one surface, regions A to E, data on top). Create package
// from any search hit or browsed file or folder, preview beside the list (Matt 2026-11-21 01:23-01:26): task searchpkg.
import "@/donors/dremio/dremio.css";
import "@/components/studio/studio.css";
import "./sources.css";
import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import ResourceTree from "@/donors/dremio/resource-tree";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { studioApi, studioKeys } from "@/lib/studio-client";
import { proposalApi, type SelectedItem } from "@/lib/studio-membership-client";
import { searchLane } from "@/lib/search-client";
import { formatSize, type SearchRow } from "@/lib/search-model";
import { INTAKE_PARAMS, studioNodeId } from "@/components/studio/studio-adapter";
import { useStudioTree } from "@/components/studio/use-studio-tree";
import { AssemblyBrowser } from "@/components/studio/assembly-browser";
import { CreateBlocks, PackageMembership, type PackageDraft } from "./create-blocks";
import { DetectFolder } from "./detect";
import { ContainerDetail } from "./container-detail";
import { ContainersListing } from "./containers-listing";
import { StudioVaultFile } from "@/components/studio/package-view";
import { SearchInspector } from "@/app/search/search-inspector";

/** URL parameter for region B's one selector: `search` (default) or `browse`. */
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
  const mode: DataMode = params.get(DATA_MODE_PARAM) === "browse" ? "browse" : "search";
  const go = (changes: Record<string, string | null>) => void navigate.replace(intakeWorkspaceHref(params, changes));
  const [target, setTarget] = useState("");
  const [drafts, setDrafts] = useState<PackageDraft[]>([]);
  const [openKey, setOpenKey] = useState<string | null>(null);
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
          return { ...draft, items: checked ? [...items, item] : items };
        })
      );
    },
    direct: (item) => open?.items.some((entry) => same(entry, item)) ?? false,
    parent: (item) => open?.items.map(selectionPath).find((path) => selectionPath(item).startsWith(`${path}/`)),
  };
  return (
    <div className="src-screen dremio-ui" data-sources-mode="concept-02">
      <header className="src-header">
        <h1>Sources</h1>
        <div className="pw-tabs" role="group" aria-label="Data view">
          {(["search", "browse"] as const).map((entry) => (
            <button
              key={entry}
              type="button"
              aria-pressed={mode === entry}
              onClick={() => go({ [DATA_MODE_PARAM]: entry === "search" ? null : entry })}
            >
              {entry === "search" ? "Search" : "Browse"}
            </button>
          ))}
        </div>
      </header>
      <div className="src-concept">
        {mode === "search" ? (
          <DataSearch
            actions={actions}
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
          <DataBrowse actions={actions} />
        )}
        <section className="src-region src-concept__members" aria-labelledby="src-members-title">
          <div className="src-region__bar">
            <h2 id="src-members-title">Package membership</h2>
            <button type="button" className="pw-button" onClick={() => newDraft([])}>
              New Package
            </button>
          </div>
          <PackageMembership drafts={drafts} onDrafts={setDrafts} openKey={openKey} onOpen={setOpenKey} />
        </section>
        <section className="src-region src-concept__placement" aria-labelledby="src-create-title">
          <div className="src-region__bar">
            <h2 id="src-create-title">Cell and placement</h2>
          </div>
          <CreateBlocks target={target} onTarget={setTarget} drafts={drafts} onDrafts={setDrafts} onOpen={setOpenKey} />
        </section>
      </div>
      <section className="src-region" aria-label="Cells">
        <ContainersListing onOpenContainer={(id) => go({ [INTAKE_PARAMS.container]: id })} />
      </section>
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

function DataSearch({
  actions,
  onOpenFolder,
}: {
  actions: PackageActions;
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
            File type
            <select value={extension} onChange={(event) => setExtension(event.target.value)}>
              <option value="">All file types</option>
              {SOURCE_EXTENSIONS.map((type) => (
                <option key={type} value={type}>
                  {type.toUpperCase()}
                </option>
              ))}
            </select>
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
          <div className="src-table-wrap">
            <table className="studio-browser__files src-table">
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Path</th>
                  <th scope="col">Kind</th>
                  <th scope="col">Size</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const isSelected = selected?.path === row.path;
                  const name = row.filename || row.name || row.path;
                  return (
                    <tr
                      key={row.id ?? row.path}
                      aria-selected={isSelected}
                      className="src-row"
                      onClick={() => setSelected(row)}
                    >
                      <td className="studio-ellipsis" title={name}>
                        {isSelected && located.data && (
                          <PackageCheck
                            item={{ root_id: located.data.root_id, path: located.data.path }}
                            actions={actions}
                            name={name}
                          />
                        )}
                        <button
                          type="button"
                          className="studio-link"
                          onClick={(event) => {
                            event.stopPropagation();
                            setSelected(row);
                          }}
                        >
                          {name}
                        </button>
                        {isSelected && located.isPending && (
                          <small role="status" className="studio-muted">
                            {" "}
                            Locating…
                          </small>
                        )}
                        {isSelected && located.isError && (
                          <small role="alert" className="studio-error">
                            {" "}
                            {located.error instanceof Error ? located.error.message : "Not found under a source root"}
                          </small>
                        )}
                      </td>
                      <td className="studio-ellipsis studio-mono" title={row.path}>
                        {row.path}
                      </td>
                      <td>{row.kind === "directory" ? "Folder" : (row.media_type ?? "File")}</td>
                      <td>{row.size === null ? "—" : formatSize(row.size)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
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
                key={`${located.data.root_id}:${located.data.path}`}
                root={located.data.root_id}
                path={located.data.path}
                onClose={() => setSelected(null)}
              />
            )}
            {located.data?.kind === "directory" && (
              <FolderPreview root={located.data.root_id} path={located.data.path} onClose={() => setSelected(null)} />
            )}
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
        <table className="studio-browser__files">
          <thead>
            <tr>
              <th scope="col">Name</th>
              <th scope="col">Kind</th>
              <th scope="col">Size</th>
            </tr>
          </thead>
          <tbody>
            {listing.data.entries.map((e) => (
              <tr key={e.path}>
                <td className="studio-ellipsis" title={e.path}>
                  {e.name}
                </td>
                <td>{e.kind === "dir" ? "Folder" : "File"}</td>
                <td>{e.size === null ? "—" : formatSize(e.size)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {listing.data?.truncated && (
        <p role="status" className="studio-muted">
          Listing truncated.
        </p>
      )}
    </div>
  );
}

/** Region B, Browse: the authorized roots as the ported Dremio tree beside the open folder's listing, with one filter and one
 * hidden-files toggle for the listing. A selected row shows its preview beside the list (a folder: its listing) and offers
 * Create package. Effects: `GET /scan-roots`, `GET /tree` per opened folder; URL state for the open folder and file.
 */
function DataBrowse({ actions }: { actions: PackageActions }) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  // No abort signal: the workspace remounts this panel about 0.75 s after load, and a cancelled first read could leave the
  // query pending with no fetch running (the stalled "Loading…" of the plan's screenshots). The read is small; let it finish.
  const roots = useQuery({ queryKey: studioKeys.roots(), queryFn: () => studioApi.roots() });
  const tree = useStudioTree(roots.data);
  const [filter, setFilter] = useState("");
  const [hidden, setHidden] = useState(false);
  const [folderPreview, setFolderPreview] = useState<string | null>(null);
  const rootId = params.get(INTAKE_PARAMS.root) ?? "";
  const path = params.get(INTAKE_PARAMS.path) ?? "";
  const file = params.get(INTAKE_PARAMS.file);
  const go = (changes: Record<string, string | null>) => void navigate.replace(intakeWorkspaceHref(params, changes));
  const openFolder = (root: string, folder: string) => {
    setFolderPreview(null);
    go({ [INTAKE_PARAMS.root]: root, [INTAKE_PARAMS.path]: folder, [INTAKE_PARAMS.file]: null });
  };
  const previewing = !!rootId && (!!file || folderPreview !== null);
  return (
    <>
      <section className="src-region src-concept__picker" aria-labelledby="src-picker-title">
        <div className="src-region__bar">
          <h2 id="src-picker-title">Browse files and folders</h2>
        </div>
        <div className="src-concept__browser">
          <div className="src-browse__tree">
            <ResourceTree
              heading="Folders"
              resourceTree={tree.tree}
              isLoading={roots.isLoading}
              loadError={
                roots.isError ? (roots.error instanceof Error ? roots.error.message : "Request failed") : undefined
              }
              onRetry={() => void roots.refetch()}
              emptyText="No folders."
              isNodeExpanded={tree.isExpanded}
              isNodeExpandable={(node) => node.meta?.kind !== "file"}
              formatIdFromNode={(node) => node.id}
              selectedNodeId={rootId ? studioNodeId(rootId, path) : undefined}
              handleSelectedNodeChange={(node: DremioNode, wasExpanded: boolean) => {
                if (node.meta?.exists === false) return;
                if (node.meta?.kind === "file") return;
                openFolder(String(node.meta?.root ?? ""), String(node.meta?.path ?? ""));
                tree.toggle(node, wasExpanded);
              }}
              loadingItems={tree.loading}
              onRetryLoad={tree.retry}
              shouldAllowAdd={false}
            />
          </div>
          <div className="src-browse__list">
            {rootId ? (
              <>
                <div className="studio-toolbar">
                  <input
                    type="search"
                    aria-label="Filter"
                    placeholder="Filter"
                    value={filter}
                    onChange={(event) => setFilter(event.target.value)}
                  />
                  <label>
                    <input type="checkbox" checked={hidden} onChange={(event) => setHidden(event.target.checked)} />{" "}
                    Hidden files
                  </label>
                  <DetectFolder key={`${rootId}:${path}`} root={rootId} folder={path} />
                </div>
                <AssemblyBrowser
                  root={rootId}
                  path={path}
                  filter={filter}
                  hidden={hidden}
                  selected={file ?? folderPreview}
                  onSelect={(entryPath, isFile) => {
                    if (isFile) {
                      setFolderPreview(null);
                      go({ [INTAKE_PARAMS.file]: entryPath });
                    } else {
                      go({ [INTAKE_PARAMS.file]: null });
                      setFolderPreview(entryPath);
                    }
                  }}
                  pick={(entryPath, name) => (
                    <PackageCheck item={{ root_id: rootId, path: entryPath }} actions={actions} name={name} />
                  )}
                  onOpen={(entryPath) => openFolder(rootId, entryPath)}
                />
              </>
            ) : (
              <p className="studio-muted">No folder open.</p>
            )}
          </div>
        </div>
      </section>
      <SourcePreview>
        {previewing && (
          <div className="src-concept__preview-body">
            {file ? (
              <StudioVaultFile
                key={`${rootId}:${file}`}
                root={rootId}
                path={file}
                onClose={() => go({ [INTAKE_PARAMS.file]: null })}
              />
            ) : (
              <FolderPreview root={rootId} path={folderPreview ?? ""} onClose={() => setFolderPreview(null)} />
            )}
          </div>
        )}
      </SourcePreview>
    </>
  );
}
