import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { studioApi, studioKeys } from "@/lib/studio-client";

/** One folder of an authorized root: its files and folders, each row selectable; the selected row shows its actions
 * (Create package, Add to package) and its preview beside the list. A folder's name opens it. No checkboxes (Matt
 * 2026-11-21 01:24: "Search doesn't necessarily need check boxes ... Create package button"). Inputs: root, path, the
 * selected path, `onSelect` (path, is a file), `onOpen` (a folder path), `actions` (the selected row's buttons), the one
 * name filter and hidden-files toggle owned by the caller. Effects: one bounded directory read; read-only.
 * Byline: checkbox selection replaced by row selection: Claude Code · Opus 5.5 · 2026-11-21 (task searchpkg).
 */
export function AssemblyBrowser({
  root,
  path,
  selected,
  onSelect,
  onOpen,
  actions,
  filter = "",
  hidden = false,
}: {
  root: string;
  path: string;
  selected: string | null;
  onSelect: (path: string, file: boolean) => void;
  onOpen: (path: string) => void;
  actions: (path: string) => ReactNode;
  filter?: string;
  hidden?: boolean;
}) {
  // No abort signal: the workspace remounts this panel about 0.75 s after load, and a cancelled first read could leave the
  // query pending with no fetch running (the stalled "Loading…" of the plan's screenshots). The read is small; let it finish.
  const listing = useQuery({
    queryKey: studioKeys.tree(root, path),
    queryFn: () => studioApi.tree(root, path),
    enabled: !!root,
  });
  const [limit, setLimit] = useState(100);
  const entries = (listing.data?.entries ?? []).filter(
    (e) => (hidden || !e.name.startsWith(".")) && e.name.toLowerCase().includes(filter.toLowerCase())
  );
  if (!root) return null;
  return (
    <section className="studio-browser" aria-label="Files">
      <header>
        <h3>{path.split("/").at(-1) || root}</h3>
        <p className="studio-mono">
          {root}/{path}
        </p>
      </header>
      <div className="studio-toolbar">
        {path && (
          <button
            className="pw-button"
            type="button"
            onClick={() => onOpen(path.includes("/") ? path.slice(0, path.lastIndexOf("/")) : "")}
          >
            Up
          </button>
        )}
        <button type="button" className="pw-button" onClick={() => void listing.refetch()}>
          Refresh
        </button>
      </div>
      {listing.isPending && <p role="status">Loading…</p>}
      {listing.error && (
        <p role="alert" className="studio-error">
          {listing.error.message}
        </p>
      )}
      {listing.data && !listing.error && listing.data.entries.length === 0 && <p role="status">Empty folder.</p>}
      {listing.data && !listing.error && listing.data.entries.length > 0 && entries.length === 0 && (
        <p role="status">No matches.</p>
      )}
      <table className="studio-browser__files src-table">
        <thead>
          <tr>
            <th scope="col">Name</th>
            <th scope="col">Kind</th>
            <th scope="col">Size</th>
          </tr>
        </thead>
        <tbody>
          {entries.slice(0, limit).map((e) => {
            const isSelected = selected === e.path,
              isFile = e.kind === "file";
            return (
              <tr key={e.path} aria-selected={isSelected} className="src-row" onClick={() => onSelect(e.path, isFile)}>
                <td className="studio-ellipsis" title={e.path}>
                  {isFile ? (
                    <span>{e.name}</span>
                  ) : (
                    <button
                      className="studio-link"
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation();
                        onOpen(e.path);
                      }}
                    >
                      {e.name}
                    </button>
                  )}
                  {isSelected && actions(e.path)}
                </td>
                <td>{isFile ? "File" : "Folder"}</td>
                <td>{e.size?.toLocaleString() ?? "—"}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {entries.length > limit && (
        <button type="button" className="pw-button" onClick={() => setLimit((n) => n + 100)}>
          More ({entries.length - limit})
        </button>
      )}
      {listing.data?.truncated && (
        <p role="status" className="studio-muted">
          Listing truncated.
        </p>
      )}
    </section>
  );
}
