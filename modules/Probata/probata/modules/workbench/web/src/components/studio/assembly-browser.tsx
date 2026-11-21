import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { studioApi, studioKeys } from "@/lib/studio-client";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import { sourceKey, type StudioAssembly } from "./use-studio-assembly";

/** Browse a folder without conflating a filename preview, checkbox selection or logical container.
 * Inputs: authorized root/path, persistent assembly and navigation callbacks. Effects: bounded directory GETs;
 * checkbox actions explicitly enumerate saved observations through the assembly controller.
 */
export function AssemblyBrowser({ root, path, assembly, onOpen, filter = "", hidden = false }: {
  root: string; path: string; assembly: StudioAssembly; onOpen: (path: string, file: boolean) => void;
  /** The one name filter and hidden-files toggle, owned by the caller (Sources plan: one of each). */
  filter?: string; hidden?: boolean;
}) {
  // No abort signal: the workspace remounts this panel about 0.75 s after load, and a cancelled first read could leave the
  // query pending with no fetch running (the stalled "Loading…" of the plan's screenshots). The read is small; let it finish.
  const listing = useQuery({ queryKey: studioKeys.tree(root, path), queryFn: () => studioApi.tree(root, path), enabled: !!root });
  const [limit, setLimit] = useState(100);
  const entries = (listing.data?.entries ?? []).filter(e => (hidden || !e.name.startsWith(".")) && e.name.toLowerCase().includes(filter.toLowerCase()));
  const visible = new Set(entries.slice(0, limit).map(e => sourceKey(root, e.path)));
  const selected = assembly.draft.sources.filter(s => s.decision === "include");
  const hiddenCount = selected.filter(s => !visible.has(s.key)).length;
  const node = (p: string, kind: string, name: string): DremioNode => ({ id: sourceKey(root, p), name, fullPath: [root, p], type: kind === "file" ? "FILE" : "FOLDER", meta: { root, path: p, kind } });
  if (!root) return null;
  return <section className="studio-browser" aria-label="Select source files">
    <header><h3>{path.split("/").at(-1) || root}</h3><p className="studio-mono">{root}/{path}</p></header>
    <div className="studio-toolbar">
      {path && <button className="pw-button" type="button" onClick={() => onOpen(path.includes("/") ? path.slice(0, path.lastIndexOf("/")) : "", false)}>Up</button>}
      <button type="button" className="pw-button" onClick={() => void listing.refetch()}>Refresh</button>
    </div>
    <div className="studio-browser__scope">
      <label>Folder selection<select disabled={assembly.busy || assembly.reviewLocked} value={assembly.scope} onChange={e => assembly.setScope(e.target.value as "direct" | "recursive")}><option value="direct">This folder</option><option value="recursive">With subfolders</option></select></label>
      <button type="button" className="pw-button" disabled={assembly.isBusy(node(path, "dir", path || root)) || assembly.reviewLocked} onClick={() => void assembly.toggle(node(path, "dir", path || root), hidden)}>{assembly.hasFolderSelection(node(path, "dir", path || root)) ? "Clear folder" : "Select folder"}</button>
    </div>
    <p role="status" className="studio-muted">{selected.length} selected{hiddenCount ? ` · ${hiddenCount} not shown` : ""}</p>
    {listing.isPending && <p role="status">Loading…</p>}
    {listing.error && <p role="alert" className="studio-error">{listing.error.message}</p>}
    {listing.data && !listing.error && listing.data.entries.length === 0 && <p role="status">Empty folder.</p>}
    {listing.data && !listing.error && listing.data.entries.length > 0 && entries.length === 0 && <p role="status">No matches.</p>}
    <table className="studio-browser__files"><thead><tr><th scope="col">Select</th><th scope="col">Name</th><th scope="col">Kind</th><th scope="col">Size</th></tr></thead>
      <tbody>{entries.slice(0,limit).map(e => {
        const n = node(e.path, e.kind, e.name), checked = assembly.checkState(n);
        return <tr key={e.path} aria-busy={assembly.isBusy(n)}><td><input type="checkbox" aria-label={`Select ${e.name}`} disabled={assembly.isBusy(n) || assembly.reviewLocked} checked={checked === "true"} ref={el => { if(el) el.indeterminate = checked === "mixed"; }} onChange={() => void assembly.toggle(n,hidden)} /></td>
          <td><button className="studio-link" type="button" title={e.path} onClick={() => onOpen(e.path, e.kind === "file")}>{e.name}</button>{assembly.isBusy(n) && <small role="status">Loading…</small>}</td><td>{e.kind === "dir" ? "Folder" : "File"}</td><td>{e.size?.toLocaleString() ?? "—"}</td></tr>;
      })}</tbody>
    </table>
    {entries.length > limit && <button type="button" className="pw-button" onClick={() => setLimit(n => n + 100)}>More ({entries.length - limit})</button>}
    {listing.data?.truncated && <p role="status" className="studio-muted">Listing truncated.</p>}
  </section>;
}

