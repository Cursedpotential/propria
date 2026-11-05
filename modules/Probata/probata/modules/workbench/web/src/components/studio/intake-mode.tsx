import "@/donors/dremio/dremio.css";
import "./studio.css";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Check, CloudUpload, ScanLine } from "lucide-react";
import ResourceTree from "@/donors/dremio/resource-tree";
import CatalogListingView from "@/donors/dremio/catalog-listing";
import BreadCrumbs from "@/donors/dremio/bread-crumbs";
import { PureEntityIcon } from "@/donors/dremio/entity-icon";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { SourcesFrame } from "@/components/sources/sources-shell";
import { STUDIO_KEY, studioApi, studioKeys, type StudioListing, type StudioScanResult } from "@/lib/studio-client";
import { StudioVaultFile } from "./package-view";
import { StudioContainerPanel } from "./container-panel";
import { StudioFindingList } from "./findings";
import { PackageTriageTable } from "./package-triage";
import { containerRow, filterVaultNodes, INTAKE_PARAMS, INTAKE_VIEWS, intakeView, PROVIDER_OPTIONS, providerName, scanSummary, scopeLabel, shortId, studioNodeId } from "./studio-adapter";
import { useStudioTree } from "./use-studio-tree";

/** Intake mode of the Sources module: Container Studio inside the Workbench (plan D9 to D11, phase C3), in the three-pane
 * SourcesFrame (CC, fa8f497b): the vault tree on the left, the open screen in the centre, the Selection / Accept tray on the right.
 * Inputs: URL state (`studio_view`, `studio_container`, `studio_root`, `studio_path`); `showToolbar` draws the screen tabs inside
 * the mode (default) until the Sources header shows `IntakeToolbar` instead. Effects: reads and writes Container Studio through
 * `/api/studio`; scans and triage change its working tables only, never a source; Accept is the owner's click.
 * Choose it to find, reassemble and triage containers and packages; the Catalog mode shows what has been accepted.
 */
export function IntakeMode({ showToolbar = true }: { showToolbar?: boolean }) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const view = intakeView(params);
  const containerId = params.get(INTAKE_PARAMS.container);
  const vaultFile = params.get(INTAKE_PARAMS.file);
  const vaultRoot = params.get(INTAKE_PARAMS.root) ?? "";
  const go = (changes: Record<string, string | null>) => void navigate.replace(intakeWorkspaceHref(params, changes));
  const openContainer = (id: string) => void navigate.push(intakeWorkspaceHref(params, { [INTAKE_PARAMS.container]: id, [INTAKE_PARAMS.view]: "containers", [INTAKE_PARAMS.file]: null }));
  const label = INTAKE_VIEWS.find((entry) => entry.id === view)?.label ?? "Discover";

  const centre = (
    <div className="studio-intake__centre">
      {showToolbar && <IntakeToolbar />}
      {view === "discover" && (vaultFile && vaultRoot
        ? <StudioVaultFile key={`${vaultRoot}:${vaultFile}`} root={vaultRoot} path={vaultFile} onClose={() => go({ [INTAKE_PARAMS.file]: null })} />
        : <DiscoverScreen onOpenContainer={openContainer} />)}
      {view === "containers" && (containerId
        ? <div className="studio-scroll"><button type="button" className="pw-back" onClick={() => go({ [INTAKE_PARAMS.container]: null })}><ArrowLeft size={15} /> All containers</button><StudioContainerPanel id={containerId} full /></div>
        : <ContainersScreen onOpenContainer={openContainer} />)}
      {view === "packages" && <PackagesScreen onOpenContainer={openContainer} />}
      {view === "findings" && <FindingsScreen onOpenContainer={openContainer} />}
    </div>
  );
  return (
    <div className="studio-intake dremio-ui" data-source-mode="intake">
      <SourcesFrame
        left={<VaultTreePane />}
        centre={centre}
        right={<SelectionTray containerId={containerId} onOpenContainer={openContainer} />}
        labels={{ left: "Vault", centre: label, right: "Selection" }}
      />
    </div>
  );
}

/** The Intake screen tabs, for the Sources header's toolbar slot (or inside the mode while the header does not show it).
 * Effects: URL state only; changing tabs closes an open container.
 */
export function IntakeToolbar() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const view = intakeView(params);
  return (
    <nav className="studio-tabs" aria-label="Intake screens">
      {INTAKE_VIEWS.map((entry) => (
        <button key={entry.id} type="button" aria-current={view === entry.id ? "page" : undefined}
          onClick={() => void navigate.replace(intakeWorkspaceHref(params, { [INTAKE_PARAMS.view]: entry.id === "discover" ? null : entry.id, [INTAKE_PARAMS.container]: null }))}>{entry.label}</button>
      ))}
    </nav>
  );
}

/** The vault tree (left pane): authorized scan roots and their folders; clicking a folder picks it for a scan and opens Discover.
 * Effects: `GET /scan-roots` and `GET /tree` per opened folder; URL state for the picked folder.
 */
function VaultTreePane() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const roots = useQuery({ queryKey: studioKeys.roots(), queryFn: ({ signal }) => studioApi.roots(signal) });
  const tree = useStudioTree(roots.data);
  const [name, setName] = useState("");
  const [showHidden, setShowHidden] = useState(false);
  const [types, setTypes] = useState({ folders: true, archives: true, files: true });
  const visibleTree = useMemo(() => filterVaultNodes(tree.tree, name, showHidden, types), [tree.tree, name, showHidden, types]);
  const rootId = params.get(INTAKE_PARAMS.root) ?? "";
  const subpath = params.get(INTAKE_PARAMS.path) ?? "";
  const picked = !!rootId && params.has(INTAKE_PARAMS.path);
  const pick = (node: DremioNode) => void navigate.replace(intakeWorkspaceHref(params, {
    [INTAKE_PARAMS.root]: String(node.meta?.root ?? ""), [INTAKE_PARAMS.path]: String(node.meta?.path ?? ""),
    [INTAKE_PARAMS.view]: null, [INTAKE_PARAMS.container]: null, [INTAKE_PARAMS.file]: null,
  }));
  const rootsError = roots.isError ? `Couldn't list the scan roots: ${roots.error instanceof Error ? roots.error.message : "request failed"}` : undefined;
  return (
    <div className="studio-vault-tree">
      <div className="studio-vault-filters">
        <h3>Vault</h3>
        <input type="search" aria-label="Filter listed Vault names" placeholder="Filter listed names…" value={name} onChange={(event) => setName(event.target.value)} />
        <fieldset className="studio-vault-types">
          <legend>Show entries</legend>
          {(["folders", "archives", "files"] as const).map((type) => (
            <label key={type}><input type="checkbox" checked={types[type]} onChange={(event) => setTypes((current) => ({ ...current, [type]: event.target.checked }))} /> {type[0].toUpperCase() + type.slice(1)}</label>
          ))}
        </fieldset>
        <label><input type="checkbox" checked={showHidden} onChange={(event) => setShowHidden(event.target.checked)} /> Show dot and underscore entries</label>
      </div>
      <ResourceTree
        heading="Vault"
        resourceTree={visibleTree}
        isLoading={roots.isLoading}
        loadError={rootsError}
        onRetry={() => void roots.refetch()}
        emptyText={tree.tree.length ? "No listed entries match these filters." : "No authorized scan roots. Set CS_SCAN_ROOTS_JSON on the Platform API to register folders."}
        isNodeExpanded={tree.isExpanded}
        isNodeExpandable={(node) => node.meta?.kind !== "file"}
        formatIdFromNode={(node) => node.id}
        selectedNodeId={picked ? studioNodeId(rootId, params.get(INTAKE_PARAMS.file) ?? subpath) : undefined}
        handleSelectedNodeChange={(node, wasExpanded) => {
          if (node.meta?.kind === "file") {
            const path = String(node.meta.path ?? "");
            void navigate.replace(intakeWorkspaceHref(params, {
              [INTAKE_PARAMS.root]: String(node.meta.root ?? ""),
              [INTAKE_PARAMS.path]: path.includes("/") ? path.slice(0, path.lastIndexOf("/")) : "",
              [INTAKE_PARAMS.file]: path, [INTAKE_PARAMS.view]: null, [INTAKE_PARAMS.container]: null,
            }));
            return;
          }
          if (node.meta?.exists === false) return;
          pick(node);
          tree.toggle(node, wasExpanded);
        }}
        loadingItems={tree.loading}
        onRetryLoad={tree.retry}
        shouldAllowAdd={false}
        renderExtra={(node) => (tree.truncated[node.id] ? <small className="studio-count">{tree.truncated[node.id]}</small> : node.meta?.exists === false ? <small className="studio-count">unavailable</small> : null)}
      />
    </div>
  );
}

/** Selection / Accept tray (right pane): the open container's kept packages, Stage and Accept, and the outbox.
 * Accept moves the whole container to its Case Vault home and publishes it to the Intake catalog (9ed1456f), so it takes a
 * second, confirming click; nothing is accepted automatically. Effects: `GET /containers/{id}/view` (cached), `GET /platform/outbox`,
 * `POST /platform/stage/{id}`, `POST /platform/accept/{id}`; errors show the kit's own detail.
 */
function SelectionTray({ containerId, onOpenContainer }: { containerId: string | null; onOpenContainer: (id: string) => void }) {
  const client = useQueryClient();
  const view = useQuery({ queryKey: studioKeys.containerView(containerId ?? ""), queryFn: ({ signal }) => studioApi.containerView(containerId ?? "", signal), enabled: !!containerId });
  const outbox = useQuery({ queryKey: studioKeys.outbox(), queryFn: ({ signal }) => studioApi.outbox(signal) });
  const selectedOutbox = outbox.data?.find((item) => item.container_id === containerId);
  const selectedOutboxId = selectedOutbox?.outbox_id ?? "";
  const execution = useQuery({
    queryKey: [...studioKeys.outbox(), selectedOutboxId],
    queryFn: ({ signal }) => studioApi.acceptStatus(selectedOutboxId, signal),
    enabled: !!selectedOutboxId,
    refetchInterval: (query) => query.state.data?.state === "submitted" ? 3000 : false,
  });
  const outcome = execution.data;
  const [confirming, setConfirming] = useState(false);
  const [note, setNote] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const done = async (text: string) => { setNote({ tone: "ok", text }); setConfirming(false); await client.invalidateQueries({ queryKey: STUDIO_KEY }); };
  const failed = (error: unknown) => { setNote({ tone: "error", text: error instanceof Error ? error.message : "Request failed" }); setConfirming(false); };
  const stage = useMutation({ mutationFn: () => studioApi.stage(containerId ?? ""), onSuccess: (r) => done(`Staged as ${r.outbox_id.slice(0, 8)} (${r.state}${r.idempotent ? ", already staged" : ""}).`), onError: failed });
  const accept = useMutation({ mutationFn: () => studioApi.accept(containerId ?? ""), onSuccess: (r) => done(r.state === "submitted" ? "Accept started." : `Accept ${r.state}${r.idempotent ? " (already accepted)" : ""}.`), onError: failed });
  const kept = (view.data?.packages ?? []).filter((pkg) => pkg.selection === "keep" || pkg.selection === "priority");
  const busy = stage.isPending || accept.isPending;
  return (
    <div className="studio-tray">
      <h4 className="studio-subtitle">Selection</h4>
      {!containerId ? <p className="studio-muted">Open a container to stage or accept it.</p> : view.isPending ? <p className="studio-muted" role="status">Loading…</p> : view.isError ? <p className="studio-error">{view.error instanceof Error ? view.error.message : "Couldn't read the container"}</p> : (
        <>
          <p><strong>{view.data.container.export_key || view.data.container.unit_id}</strong><br /><span className="studio-muted">{kept.length} of {view.data.packages.length} packages kept · {view.data.container.member_count.toLocaleString("en-US")} files</span></p>
          {kept.length > 0 && <ul className="studio-tray__list">{kept.map((pkg) => <li key={pkg.unit_id}>{pkg.group_key}</li>)}</ul>}
          <div className="studio-tray__actions">
            <button type="button" className="pw-button" disabled={busy} onClick={() => { setNote(null); stage.mutate(); }}><CloudUpload size={14} /> Stage</button>
            {!confirming
              ? <button type="button" className="pw-button pw-primary" disabled={busy || kept.length === 0} title={kept.length === 0 ? "Keep at least one package first" : undefined} onClick={() => { setNote(null); setConfirming(true); }}>Accept…</button>
              : <>
                  <button type="button" className="pw-button pw-primary" disabled={busy} onClick={() => accept.mutate()}>{accept.isPending ? "Accepting…" : "Confirm accept"}</button>
                  <button type="button" className="pw-button" disabled={busy} onClick={() => setConfirming(false)}>Cancel</button>
                </>}
          </div>
          {confirming && <p className="studio-note">Accept moves the whole container to its Case Vault home (copy, verify, then remove the original) and publishes it to the Intake catalog.</p>}
        </>
      )}
      {note && <p role={note.tone === "error" ? "alert" : "status"} className={note.tone === "error" ? "studio-error" : "studio-note"}>{note.text}</p>}
      {outcome?.state === "submitted" && <p role="status" className="studio-note">Accept is running in Temporal.</p>}
      {outcome?.state === "failed" && <p role="alert" className="studio-error">{outcome.detail || "Accept failed. Retry to resume the workflow."}</p>}
      {execution.isError && <p role="alert" className="studio-error">{execution.error.message}</p>}
      {outcome?.state === "accepted" && outcome.receipt && <div className="studio-note studio-transfer" role="status">
        <span>Marked {outcome.receipt.si_marked} · Verified {outcome.receipt.member_count} in Case Vault · Intake catalog revision {outcome.receipt.catalog_revision}</span>
        <small className="studio-mono">{outcome.receipt.destination}</small>
      </div>}
      <h4 className="studio-subtitle">Outbox</h4>
      {outbox.isPending ? <p className="studio-muted" role="status">Loading…</p> : outbox.isError ? <p className="studio-error">{outbox.error instanceof Error ? outbox.error.message : "Couldn't list the outbox"}</p>
        : outbox.data.length === 0 ? <p className="studio-muted">Nothing staged yet.</p>
        : <ul className="studio-tray__list">{outbox.data.slice(0, 50).map((item) => (
            <li key={item.outbox_id}><button type="button" className="studio-link" onClick={() => onOpenContainer(item.container_id)}>{shortId(item.container_id)}</button> <span className={`studio-tag studio-tag--${item.state}`}>{item.outbox_id === outcome?.outbox_id ? outcome.state : item.state}</span></li>
          ))}</ul>}
    </div>
  );
}

/** Discovery: pick a folder in the vault tree (left pane), choose how it is listed, and scan it; results appear in place below the form.
 * Effects: `GET /scan-roots`, `/superindex`; `POST /reassemble` (Superindex listing, with reassembly across
 * the bucket) or `POST /scans` (vault mount). Both are read-only on the sources and write Container Studio's working tables.
 */
function DiscoverScreen({ onOpenContainer }: { onOpenContainer: (id: string) => void }) {
  const params = useBrowserSearchParams();
  const client = useQueryClient();
  const roots = useQuery({ queryKey: studioKeys.roots(), queryFn: ({ signal }) => studioApi.roots(signal) });
  const superindex = useQuery({ queryKey: studioKeys.superindex(), queryFn: ({ signal }) => studioApi.superindex(signal), retry: false });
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

  const scanError = scan.error instanceof Error ? scan.error.message : scan.isError ? "Scan failed" : "";

  return (
    <div className="studio-discover">
      <div className="studio-scroll">
        <form className="studio-scan-form" onSubmit={(event) => { event.preventDefault(); if (picked) scan.mutate(); }}>
          <div className="studio-scan-form__intro">
            <ScanLine size={20} aria-hidden />
            <div><h3>Current folder</h3><p className="studio-mono">{picked ? scopeLabel(pickedRoot?.name ?? rootId, subpath) : "Click a folder in the tree"}</p></div>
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
