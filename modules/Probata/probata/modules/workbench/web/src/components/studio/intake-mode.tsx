import "@/donors/dremio/dremio.css";
import "./studio.css";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Check, ScanLine } from "lucide-react";
import ResourceTree from "@/donors/dremio/resource-tree";
import CatalogListingView from "@/donors/dremio/catalog-listing";
import BreadCrumbs from "@/donors/dremio/bread-crumbs";
import { PureEntityIcon } from "@/donors/dremio/entity-icon";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { STUDIO_KEY, studioApi, studioKeys, type StudioListing, type StudioScanResult } from "@/lib/studio-client";
import { StudioContainerPanel } from "./container-panel";
import { StudioFindingList } from "./findings";
import { PackageTriageTable } from "./package-triage";
import { containerRow, PROVIDER_OPTIONS, providerName, scanSummary, scopeLabel, shortId, studioNodeId } from "./studio-adapter";
import { useStudioTree } from "./use-studio-tree";

/** The Intake mode's screens, as in the standalone app: Discovery, Containers, Packages & triage, Missing links. */
export const INTAKE_VIEWS = [
  { id: "discover", label: "Discover" },
  { id: "containers", label: "Containers" },
  { id: "packages", label: "Packages" },
  { id: "findings", label: "Missing links" },
] as const;
export type IntakeView = (typeof INTAKE_VIEWS)[number]["id"];
/** URL parameters that hold the Intake mode's place, so a reload or a shared link returns to it. */
export const INTAKE_PARAMS = { view: "studio_view", container: "studio_container", root: "studio_root", path: "studio_path" } as const;

/** Read the open Intake screen from the URL; an open container means the Containers screen. */
export function intakeView(params: URLSearchParams): IntakeView {
  if (params.get(INTAKE_PARAMS.container)) return "containers";
  const view = params.get(INTAKE_PARAMS.view);
  return INTAKE_VIEWS.some((entry) => entry.id === view) ? (view as IntakeView) : "discover";
}

/** Intake mode of the Source Package card: Container Studio inside the Workbench (plan D9 to D11, phase C3).
 * Inputs: URL state (`studio_view`, `studio_container`, `studio_root`, `studio_path`). Output: the screen tabs and the open screen.
 * Effects: reads and writes Container Studio through `/api/studio`; scans and triage change its working tables only, never a source.
 * Choose it to find, reassemble and triage containers and packages; the Catalog mode shows what has been accepted.
 */
export function IntakeMode() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const view = intakeView(params);
  const containerId = params.get(INTAKE_PARAMS.container);
  const go = (changes: Record<string, string | null>) => void navigate.replace(intakeWorkspaceHref(params, changes));
  const openContainer = (id: string) => void navigate.push(intakeWorkspaceHref(params, { [INTAKE_PARAMS.container]: id, [INTAKE_PARAMS.view]: "containers" }));

  return (
    <div className="studio-intake dremio-ui" data-source-mode="intake">
      <nav className="studio-tabs" aria-label="Intake screens">
        {INTAKE_VIEWS.map((entry) => (
          <button key={entry.id} type="button" aria-current={view === entry.id ? "page" : undefined} onClick={() => go({ [INTAKE_PARAMS.view]: entry.id === "discover" ? null : entry.id, [INTAKE_PARAMS.container]: null })}>{entry.label}</button>
        ))}
      </nav>
      <div className="studio-intake__body">
        {view === "discover" && <DiscoverScreen onOpenContainer={openContainer} />}
        {view === "containers" && (containerId
          ? <div className="studio-scroll"><button type="button" className="pw-back" onClick={() => go({ [INTAKE_PARAMS.container]: null })}><ArrowLeft size={15} /> All containers</button><StudioContainerPanel id={containerId} full /></div>
          : <ContainersScreen onOpenContainer={openContainer} />)}
        {view === "packages" && <PackagesScreen onOpenContainer={openContainer} />}
        {view === "findings" && <FindingsScreen onOpenContainer={openContainer} />}
      </div>
    </div>
  );
}

/** Discovery: the vault tree on the left; pick a folder, choose how it is listed, and scan it; results appear in place below the form.
 * Effects: `GET /scan-roots`, `/superindex`, `/tree` per opened folder; `POST /reassemble` (Superindex listing, with reassembly across
 * the bucket) or `POST /scans` (vault mount). Both are read-only on the sources and write Container Studio's working tables.
 */
function DiscoverScreen({ onOpenContainer }: { onOpenContainer: (id: string) => void }) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const client = useQueryClient();
  const roots = useQuery({ queryKey: studioKeys.roots(), queryFn: ({ signal }) => studioApi.roots(signal) });
  const superindex = useQuery({ queryKey: studioKeys.superindex(), queryFn: ({ signal }) => studioApi.superindex(signal), retry: false });
  const tree = useStudioTree(roots.data);
  const [provider, setProvider] = useState("auto");
  const [listingChoice, setListingChoice] = useState<StudioListing | "">("");
  const [recursive, setRecursive] = useState(true);
  const [inspectZip, setInspectZip] = useState(false);
  const [result, setResult] = useState<StudioScanResult | null>(null);

  const siConfigured = !!superindex.data?.configured;
  const listing: StudioListing = listingChoice || (siConfigured ? "si" : "mount");
  const rootId = params.get(INTAKE_PARAMS.root) ?? "";
  const subpath = params.get(INTAKE_PARAMS.path) ?? "";
  const picked = !!rootId && params.has(INTAKE_PARAMS.path);
  const pickedRoot = roots.data?.find((root) => root.id === rootId);

  const scan = useMutation({
    mutationFn: () => studioApi.scan({ rootId, subpath, provider, listing, recursive, inspectZip }),
    onMutate: () => setResult(null),
    onSuccess: async (data) => { setResult(data); await client.invalidateQueries({ queryKey: STUDIO_KEY, predicate: (query) => query.queryKey[1] !== "tree" }); },
  });

  const pick = (node: DremioNode) => void navigate.replace(intakeWorkspaceHref(params, { [INTAKE_PARAMS.root]: String(node.meta?.root ?? ""), [INTAKE_PARAMS.path]: String(node.meta?.path ?? "") }));
  const rootsError = roots.isError ? `Couldn't list the scan roots: ${roots.error instanceof Error ? roots.error.message : "request failed"}` : undefined;
  const scanError = scan.error instanceof Error ? scan.error.message : scan.isError ? "Scan failed" : "";

  return (
    <div className="studio-discover">
      <aside className="studio-discover__tree" aria-label="Vault folders">
        <ResourceTree
          heading="Vault"
          resourceTree={tree.tree}
          isLoading={roots.isLoading}
          loadError={rootsError}
          onRetry={() => void roots.refetch()}
          emptyText="No authorized scan roots. Set CS_SCAN_ROOTS_JSON on the Platform API to register folders."
          isNodeExpanded={tree.isExpanded}
          isNodeExpandable={(node) => node.meta?.kind !== "file"}
          formatIdFromNode={(node) => node.id}
          selectedNodeId={picked ? studioNodeId(rootId, subpath) : undefined}
          handleSelectedNodeChange={(node, wasExpanded) => {
            if (node.meta?.kind === "file") return;
            if (node.meta?.exists === false) return;
            pick(node);
            tree.toggle(node, wasExpanded);
          }}
          loadingItems={tree.loading}
          onRetryLoad={tree.retry}
          shouldAllowAdd={false}
          renderExtra={(node) => (tree.truncated[node.id] ? <small className="studio-count">{tree.truncated[node.id]}</small> : node.meta?.exists === false ? <small className="studio-count">unavailable</small> : null)}
        />
      </aside>
      <div className="studio-scroll">
        <form className="studio-scan-form" onSubmit={(event) => { event.preventDefault(); if (picked) scan.mutate(); }}>
          <div className="studio-scan-form__intro">
            <ScanLine size={20} aria-hidden />
            <div><h3>Selected folder</h3><p className="studio-mono">{picked ? scopeLabel(pickedRoot?.name ?? rootId, subpath) : "Click a folder in the tree"}</p></div>
          </div>
          <label>Provider detector
            <select value={provider} onChange={(event) => setProvider(event.target.value)}>
              {PROVIDER_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
            </select>
          </label>
          <label>Listing from
            <select value={listing} onChange={(event) => setListingChoice(event.target.value as StudioListing)}>
              <option value="si" disabled={!siConfigured}>Superindex catalog, with reassembly{siConfigured ? "" : " (not configured)"}</option>
              <option value="mount">Files in the vault mount</option>
            </select>
          </label>
          {listing === "mount" && (
            <>
              <label className="studio-toggle"><input type="checkbox" checked={recursive} onChange={(event) => setRecursive(event.target.checked)} /><span><strong>Include subfolders</strong><small>Off scans only the loose files directly in this folder</small></span></label>
              <label className="studio-toggle"><input type="checkbox" checked={inspectZip} onChange={(event) => setInspectZip(event.target.checked)} /><span><strong>Inspect archive directories</strong><small>List ZIP members without extracting the archive</small></span></label>
            </>
          )}
          {listing === "si" && <p className="studio-muted">The Superindex lists the folder with its sizes and pinned B2 versions; every file an export's own index expects is then looked for across the whole bucket.</p>}
          <button type="submit" className="pw-button pw-primary" disabled={!picked || scan.isPending}>{scan.isPending ? "Scanning…" : "Scan this folder"}<ArrowRight size={16} /></button>
          {scanError && <p role="alert" className="studio-error">{scanError}</p>}
          {result && <p role="status" className="studio-success"><Check size={16} /><span><strong>Scanned {result.source_label}</strong> {scanSummary(result)}</span></p>}
        </form>
        {result && (
          <div className="studio-results" aria-label="Scan results">
            {result.container_ids.length === 0 && <p className="studio-muted">Nothing was grouped into a container. The findings below list the files that were seen.</p>}
            {result.container_ids.map((id) => <StudioContainerPanel key={id} id={id} onOpen={onOpenContainer} />)}
            {result.scope_findings.length > 0 && (
              <section className="studio-panel" aria-label="Findings outside any container">
                <h4 className="studio-subtitle">Findings outside any container</h4>
                <StudioFindingList findings={result.scope_findings.map((finding) => ({ code: finding.code, payload: finding }))} />
              </section>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/** Containers: every container a scan proposed, in the ported Dremio listing (Type = provider, Status = match), newest first.
 * Effects: `GET /containers` and `GET /packages` (for the package counts). Opening a row opens the container in place.
 */
function ContainersScreen({ onOpenContainer }: { onOpenContainer: (id: string) => void }) {
  const containers = useQuery({ queryKey: studioKeys.containers(), queryFn: ({ signal }) => studioApi.containers(signal) });
  const packages = useQuery({ queryKey: studioKeys.packages(), queryFn: ({ signal }) => studioApi.packages(undefined, signal) });
  const [filter, setFilter] = useState("");
  const [provider, setProvider] = useState("all");
  const counts = useMemo(() => {
    if (!packages.data) return undefined;
    const byContainer = new Map<string, number>();
    for (const pkg of packages.data) byContainer.set(pkg.container_id, (byContainer.get(pkg.container_id) ?? 0) + 1);
    return byContainer;
  }, [packages.data]);
  const providers = useMemo(() => [...new Set((containers.data ?? []).map((container) => container.provider))].sort(), [containers.data]);
  const rows = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    return (containers.data ?? [])
      .filter((container) => (provider === "all" || container.provider === provider)
        && (!needle || `${container.export_key} ${container.provider} ${container.source_label} ${container.account_id ?? ""} ${container.unit_id}`.toLowerCase().includes(needle)))
      .sort((a, b) => (b.indexed_at || "").localeCompare(a.indexed_at || ""))
      .map((container) => containerRow(container, counts ? counts.get(container.unit_id) ?? 0 : undefined));
  }, [containers.data, provider, filter, counts]);
  const error = containers.isError ? `Couldn't list containers: ${containers.error instanceof Error ? containers.error.message : "request failed"}` : undefined;
  const title = (
    <div className="flex items-center gap-1 min-w-0">
      <PureEntityIcon entityType="HOME" style={{ width: 24, height: 24 }} />
      <BreadCrumbs fullPath={["Intake", "Containers"]} />
    </div>
  );
  return (
    <div className="studio-listing">
      <CatalogListingView
        title={title}
        rows={rows}
        isLoading={containers.isLoading}
        error={error}
        onRetry={() => void containers.refetch()}
        onFilter={setFilter}
        leftHeaderButtons={(
          <select value={provider} onChange={(event) => setProvider(event.target.value)} aria-label="Filter provider">
            <option value="all">All providers</option>
            {providers.map((value) => <option key={value} value={value}>{providerName(value)}</option>)}
          </select>
        )}
        onOpen={(node) => onOpenContainer(String(node.meta?.containerId ?? ""))}
        typeOf={(node) => String(node.meta?.typeLabel ?? "")}
        emptyTitle={filter || provider !== "all" ? "No matching containers." : "No containers yet. Scan a folder in Discover."}
      />
    </div>
  );
}

/** Packages & triage: every package across containers with search, a selection filter and Keep / Priority / Review / Exclude.
 * Effects: `GET /packages`; triage is `POST /triage`.
 */
function PackagesScreen({ onOpenContainer }: { onOpenContainer: (id: string) => void }) {
  const packages = useQuery({ queryKey: studioKeys.packages(), queryFn: ({ signal }) => studioApi.packages(undefined, signal) });
  if (packages.isPending) return <p className="studio-muted" role="status">Loading packages…</p>;
  if (packages.isError) return <div role="alert" className="studio-panel"><p className="studio-error">Couldn't list packages: {packages.error instanceof Error ? packages.error.message : "request failed"}</p><button type="button" className="pw-button" onClick={() => void packages.refetch()}>Retry</button></div>;
  return <div className="studio-scroll"><PackageTriageTable packages={packages.data} filterable showContainer onOpenContainer={onOpenContainer} /></div>;
}

/** Missing links: every unresolved finding, searchable, each with its container. Unresolved never means lost: every finding keeps
 * the scope that was inspected. Effects: `GET /findings`.
 */
function FindingsScreen({ onOpenContainer }: { onOpenContainer: (id: string) => void }) {
  const findings = useQuery({ queryKey: studioKeys.findings(), queryFn: ({ signal }) => studioApi.findings(signal) });
  const [text, setText] = useState("");
  const shown = useMemo(() => {
    const needle = text.trim().toLowerCase();
    return (findings.data ?? []).filter((finding) => !needle || `${finding.code} ${finding.container_id ?? ""} ${JSON.stringify(finding.payload)}`.toLowerCase().includes(needle));
  }, [findings.data, text]);
  if (findings.isPending) return <p className="studio-muted" role="status">Loading findings…</p>;
  if (findings.isError) return <div role="alert" className="studio-panel"><p className="studio-error">Couldn't list findings: {findings.error instanceof Error ? findings.error.message : "request failed"}</p><button type="button" className="pw-button" onClick={() => void findings.refetch()}>Retry</button></div>;
  return (
    <div className="studio-scroll">
      <p className="studio-note"><strong>Unresolved does not mean missing.</strong> Files may exist in other exports, archives or storage locations; every finding keeps the scope that was inspected.</p>
      <div className="studio-toolbar">
        <input type="search" value={text} onChange={(event) => setText(event.target.value)} placeholder="Find by issue, source or container…" aria-label="Search findings" />
        <span className="studio-muted">{shown.length.toLocaleString("en-US")} findings</span>
      </div>
      <StudioFindingList
        findings={shown.map((finding) => ({ key: finding.unit_id, code: finding.code, payload: finding.payload }))}
        emptyText="No unresolved findings in the working database."
        renderExtra={(index) => {
          const id = shown[index]?.container_id;
          return id ? <button type="button" className="studio-link" title={id} onClick={(event) => { event.preventDefault(); onOpenContainer(id); }}>{shortId(id)}</button> : <small className="studio-muted">No container</small>;
        }}
      />
    </div>
  );
}
