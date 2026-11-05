import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { studioApi, studioKeys } from "@/lib/studio-client";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import { sourceKey, type StudioAssembly } from "./use-studio-assembly";

/** Browse a folder without conflating a filename preview, checkbox selection or logical container.
 * Inputs: authorized root/path, persistent assembly and navigation callbacks. Effects: bounded directory GETs;
 * checkbox actions explicitly enumerate saved observations through the assembly controller.
 */
export function AssemblyBrowser({ root, path, assembly, onOpen }: {
  root: string; path: string; assembly: StudioAssembly; onOpen: (path: string, file: boolean) => void;
}) {
  const listing = useQuery({ queryKey: studioKeys.tree(root, path), queryFn: ({ signal }) => studioApi.tree(root, path, signal), enabled: !!root });
  const [filter, setFilter] = useState("");
  const [hidden, setHidden] = useState(false);
  const [limit, setLimit] = useState(100);
  const entries = (listing.data?.entries ?? []).filter(e => (hidden || !e.name.startsWith(".")) && e.name.toLowerCase().includes(filter.toLowerCase()));
  const visible = new Set(entries.slice(0, limit).map(e => sourceKey(root, e.path)));
  const selected = assembly.draft.sources.filter(s => s.decision === "include");
  const hiddenCount = selected.filter(s => !visible.has(s.key)).length;
  const node = (p: string, kind: string, name: string): DremioNode => ({ id: sourceKey(root, p), name, fullPath: [root, p], type: kind === "file" ? "FILE" : "FOLDER", meta: { root, path: p, kind } });
  if (!root) return <div className="studio-panel"><h3>Select sources</h3><p>Open a location in the Vault tree to select individual files and folders.</p></div>;
  return <section className="studio-browser" aria-label="Select source files">
    <header><h3>{path.split("/").at(-1) || root}</h3><p className="studio-mono">{root}/{path}</p></header>
    <div className="studio-toolbar">
      {path && <button className="pw-button" type="button" onClick={() => onOpen(path.includes("/") ? path.slice(0, path.lastIndexOf("/")) : "", false)}>Parent folder</button>}
      <input type="search" aria-label="Filter current folder" placeholder="Filter current folder" value={filter} onChange={e => { setFilter(e.target.value); setLimit(100); }} />
      <button type="button" className="pw-button" onClick={() => void listing.refetch()}>Refresh listing</button>
    </div>
    <div className="studio-browser__scope">
      <label>Folder checkbox scope<select disabled={assembly.busy || assembly.reviewLocked} value={assembly.scope} onChange={e => assembly.setScope(e.target.value as "direct" | "recursive")}><option value="direct">Direct files only</option><option value="recursive">Include subfolders</option></select></label>
      <label><input type="checkbox" checked={hidden} onChange={e => setHidden(e.target.checked)} />Show hidden names</label>
      <button type="button" className="pw-button" disabled={assembly.isBusy(node(path, "dir", path || root)) || assembly.reviewLocked} onClick={() => void assembly.toggle(node(path, "dir", path || root), hidden)}>{assembly.checkState(node(path, "dir", path || root)) === "true" ? "Uncheck current folder scope" : "Select current folder scope"}</button>
    </div>
    <p role="status" className="studio-note">{selected.length} checked · {hiddenCount} outside the visible list. Review the complete selection in the right pane.</p>
    {assembly.reviewLocked && <p className="studio-note">Selection staged. Choose Revise staged selection to change checkboxes.</p>}
    {listing.isPending && <p role="status">Listing folder…</p>}
    {listing.error && <p role="alert" className="studio-error">{listing.error.message}</p>}
    {listing.data && !listing.error && listing.data.entries.length === 0 && <p role="status">This folder has no listed files or folders.</p>}
    {listing.data && !listing.error && listing.data.entries.length > 0 && entries.length === 0 && <p role="status">No entries match the current name and hidden-file filters. Clear the filter or show hidden names to see more.</p>}
    <table className="studio-browser__files"><thead><tr><th scope="col">Select</th><th scope="col">Name</th><th scope="col">Kind</th><th scope="col">Bytes</th></tr></thead>
      <tbody>{entries.slice(0,limit).map(e => {
        const n = node(e.path, e.kind, e.name), checked = assembly.checkState(n);
        return <tr key={e.path} aria-busy={assembly.isBusy(n)}><td><input type="checkbox" aria-label={`Select ${e.name}`} disabled={assembly.isBusy(n) || assembly.reviewLocked} checked={checked === "true"} ref={el => { if(el) el.indeterminate = checked === "mixed"; }} onChange={() => void assembly.toggle(n,hidden)} /></td>
          <td><button className="studio-link" type="button" title={e.path} onClick={() => onOpen(e.path, e.kind === "file")}>{e.name}</button>{assembly.isBusy(n) && <small role="status">Reading selection…</small>}</td><td>{e.kind === "dir" ? "Folder" : "File"}</td><td>{e.size?.toLocaleString() ?? "—"}</td></tr>;
      })}</tbody>
    </table>
    {entries.length > limit && <button type="button" className="pw-button" onClick={() => setLimit(n => n + 100)}>Show 100 more ({entries.length - limit} remaining)</button>}
    {listing.data?.truncated && <p role="status" className="studio-note">The browser listing is truncated. Folder checkboxes enumerate their explicit scope before selecting; they do not assume these displayed rows are complete.</p>}
  </section>;
}

