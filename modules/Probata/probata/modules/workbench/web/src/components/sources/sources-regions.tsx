// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan §5: one surface, regions A to E, data on top).
import "@/donors/dremio/dremio.css";
import "@/components/studio/studio.css";
import "./sources.css";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import ResourceTree from "@/donors/dremio/resource-tree";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import { AppLink, useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { studioApi, studioKeys } from "@/lib/studio-client";
import { searchLane } from "@/lib/search-client";
import { formatSize, type SearchRow } from "@/lib/search-model";
import { INTAKE_PARAMS, studioNodeId } from "@/components/studio/studio-adapter";
import { useStudioTree } from "@/components/studio/use-studio-tree";
import { useStudioAssembly, type StudioAssembly } from "@/components/studio/use-studio-assembly";
import { AssemblyBrowser } from "@/components/studio/assembly-browser";
import { AssemblyPane } from "@/components/studio/assembly-pane";
import { CreateBlocks } from "./create-blocks";
import { DetectFolder } from "./detect";
import { StudioContainerPanel } from "@/components/studio/container-panel";
import { ContainersScreen } from "@/components/studio/intake-mode";
import { StudioVaultFile } from "@/components/studio/package-view";
import { SearchInspector } from "@/app/search/search-inspector";

/** URL parameter for region B's one selector: `search` (default) or `browse`. */
export const DATA_MODE_PARAM = "src_data";
type DataMode = "search" | "browse";

/** The Sources screen (plan §5): A the header, B the data (search or browse), C add to a container, D the containers,
 * E the open container. One surface and one layer; nothing above it changes when the card is expanded.
 * Inputs: URL state (`src_data`, `studio_root`, `studio_path`, `studio_file`, `studio_container`). Output: the screen.
 * Effects: the reads of each region; writes only through region C's own buttons.
 */
export function SourcesScreen() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const assembly = useStudioAssembly();
  const containerId = params.get(INTAKE_PARAMS.container);
  const mode: DataMode = params.get(DATA_MODE_PARAM) === "browse" ? "browse" : "search";
  const go = (changes: Record<string, string | null>) => void navigate.replace(intakeWorkspaceHref(params, changes));
  return <div className="src-screen dremio-ui" data-sources-mode="regions">
    <header className="src-header"><h1>Sources</h1></header>
    <section className="src-region" aria-labelledby="src-data-title">
      <div className="src-region__bar">
        <h2 id="src-data-title">Data</h2>
        <div className="pw-tabs" role="group" aria-label="Data view">
          {(["search", "browse"] as const).map((entry) => <button key={entry} type="button" aria-pressed={mode === entry} onClick={() => go({ [DATA_MODE_PARAM]: entry === "search" ? null : entry })}>{entry === "search" ? "Search" : "Browse"}</button>)}
        </div>
      </div>
      {mode === "search" ? <DataSearch /> : <DataBrowse assembly={assembly} />}
    </section>
    <section className="src-region" aria-labelledby="src-create-title">
      <div className="src-region__bar"><h2 id="src-create-title">Create container</h2></div>
      <CreateBlocks target={assembly.draft.target} onTarget={(id) => assembly.update((draft) => ({ ...draft, target: id }))} />
      {assembly.draft.target && <AssemblyPane assembly={assembly} showTarget={false} />}
    </section>
    <section className="src-region" aria-labelledby="src-containers-title">
      <div className="src-region__bar"><h2 id="src-containers-title">Containers</h2></div>
      <ContainersScreen onOpenContainer={(id) => go({ [INTAKE_PARAMS.container]: id })} />
    </section>
    {containerId && <section className="src-region" aria-label="Container">
      <div className="src-region__bar">
        <button type="button" className="pw-button" onClick={() => go({ [INTAKE_PARAMS.container]: null })}>Close</button>
        <AppLink className="pw-button" href={intakeWorkspaceHref(params, { container: containerId, view: "overview" }, "/workspace")}>Open in Workspace</AppLink>
      </div>
      <StudioContainerPanel id={containerId} full />
    </section>}
  </div>;
}

/** Region B, Search: file names and paths through the search tool (`GET /api/intake/discovery/search`, names lane).
 * Inputs: the typed words. Output: a table of Name, Path, Kind and Size. Effects: one read per submit; read-only.
 */
function DataSearch() {
  const [text, setText] = useState("");
  const [submitted, setSubmitted] = useState("");
  const result = useQuery({
    queryKey: ["sources-search", submitted],
    queryFn: ({ signal }) => searchLane(submitted, "names", 100, signal),
    enabled: !!submitted, retry: false, staleTime: 30_000,
  });
  const rows = result.data?.items ?? [];
  const [open, setOpen] = useState<SearchRow | null>(null);
  return <div className={open ? "src-data src-data--preview" : "src-data"}>
    <form className="src-search" role="search" onSubmit={(event) => { event.preventDefault(); setSubmitted(text.trim()); }}>
      <input type="search" aria-label="Search" placeholder="Search" value={text} onChange={(event) => setText(event.target.value)} />
      <button type="submit" className="pw-button" disabled={!text.trim()}>Search</button>
    </form>
    {result.isFetching && <p role="status" className="studio-muted">Searching…</p>}
    {result.isError && <p role="alert" className="studio-error">{result.error instanceof Error ? result.error.message : "Search failed"}</p>}
    {result.data && !rows.length && <p className="studio-muted">No matches.</p>}
    {rows.length > 0 && <div className="src-split">
      <SearchTable rows={rows} open={open} onOpen={setOpen} />
      {open && <aside className="src-preview" aria-label="Preview"><SearchInspector key={open.path} entry={{ row: open, chunks: 1 }} lane="names" onClose={() => setOpen(null)} /></aside>}
    </div>}
  </div>;
}

/** The search results table: Name, Path, Kind, Size; long values truncate with the full text in the title. A name opens the
 * row in the preview beside the table (plan step 4); the table stays visible. */
function SearchTable({ rows, open, onOpen }: { rows: SearchRow[]; open: SearchRow | null; onOpen: (row: SearchRow) => void }) {
  return <div className="src-table-wrap"><table className="studio-browser__files src-table">
    <thead><tr><th scope="col">Name</th><th scope="col">Path</th><th scope="col">Kind</th><th scope="col">Size</th></tr></thead>
    <tbody>{rows.map((row) => <tr key={row.id ?? row.path} aria-selected={open?.path === row.path}>
      <td className="studio-ellipsis" title={row.filename}><button type="button" className="studio-link" onClick={() => onOpen(row)}>{row.filename || row.name}</button></td>
      <td className="studio-ellipsis studio-mono" title={row.path}>{row.path}</td>
      <td>{row.kind === "directory" ? "Folder" : row.media_type ?? "File"}</td>
      <td>{row.size === null ? "—" : formatSize(row.size)}</td>
    </tr>)}</tbody>
  </table></div>;
}

/** Region B, Browse: the authorized roots as the ported Dremio tree beside the open folder's listing, with one filter and one
 * hidden-files toggle for the listing. Effects: `GET /scan-roots`, `GET /tree` per opened folder; URL state for the open folder.
 */
function DataBrowse({ assembly }: { assembly: StudioAssembly }) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  // No abort signal: the workspace remounts this panel about 0.75 s after load, and a cancelled first read could leave the
  // query pending with no fetch running (the stalled "Loading…" of the plan's screenshots). The read is small; let it finish.
  const roots = useQuery({ queryKey: studioKeys.roots(), queryFn: () => studioApi.roots() });
  const tree = useStudioTree(roots.data);
  const [filter, setFilter] = useState("");
  const [hidden, setHidden] = useState(false);
  const rootId = params.get(INTAKE_PARAMS.root) ?? "";
  const path = params.get(INTAKE_PARAMS.path) ?? "";
  const file = params.get(INTAKE_PARAMS.file);
  const go = (changes: Record<string, string | null>) => void navigate.replace(intakeWorkspaceHref(params, changes));
  const openFolder = (root: string, folder: string) => go({ [INTAKE_PARAMS.root]: root, [INTAKE_PARAMS.path]: folder, [INTAKE_PARAMS.file]: null });
  return <div className={file && rootId ? "src-browse src-browse--preview" : "src-browse"}>
    <div className="src-browse__tree">
      <ResourceTree
        heading="Folders"
        resourceTree={tree.tree}
        isLoading={roots.isLoading}
        loadError={roots.isError ? (roots.error instanceof Error ? roots.error.message : "Request failed") : undefined}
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
      {rootId ? <>
        <div className="studio-toolbar">
          <input type="search" aria-label="Filter" placeholder="Filter" value={filter} onChange={(event) => setFilter(event.target.value)} />
          <label><input type="checkbox" checked={hidden} onChange={(event) => setHidden(event.target.checked)} /> Hidden files</label>
          <DetectFolder key={`${rootId}:${path}`} root={rootId} folder={path} />
        </div>
        <AssemblyBrowser root={rootId} path={path} assembly={assembly} filter={filter} hidden={hidden}
          onOpen={(entryPath, file) => file ? go({ [INTAKE_PARAMS.file]: entryPath }) : openFolder(rootId, entryPath)} />
      </> : <p className="studio-muted">No folder open.</p>}
    </div>
    {file && rootId && <aside className="src-preview" aria-label="Preview">
      <StudioVaultFile key={`${rootId}:${file}`} root={rootId} path={file} onClose={() => go({ [INTAKE_PARAMS.file]: null })} />
    </aside>}
  </div>;
}
