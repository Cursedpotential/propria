import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, File, Folder, FolderOpen, LoaderCircle } from "lucide-react";
import { api } from "../api";

function size(n: number | null) {
  if (n === null || n === undefined) return "";
  const u = ["B", "KB", "MB", "GB", "TB"];
  let i = 0,
    v = n;
  while (v >= 1024 && i < u.length - 1) {
    v /= 1024;
    i++;
  }
  return `${v.toFixed(v < 10 && i ? 1 : 0)} ${u[i]}`;
}

function Level({
  root,
  path,
  depth,
  selected,
  onSelect,
}: {
  root: string;
  path: string;
  depth: number;
  selected: string;
  onSelect: (p: string) => void;
}) {
  const { data, isPending, error } = useQuery({
    queryKey: ["tree", root, path],
    queryFn: () => api.tree(root, path),
    staleTime: 300_000,
  });
  if (isPending)
    return (
      <div className="tree-row muted" style={{ paddingLeft: depth * 16 + 20 }}>
        <LoaderCircle size={13} className="spin" /> Loading…
      </div>
    );
  if (error)
    return (
      <div className="tree-row error-text" style={{ paddingLeft: depth * 16 + 20 }}>
        {error instanceof Error ? error.message : "Could not list folder"}
      </div>
    );
  if (!data.entries.length)
    return (
      <div className="tree-row muted" style={{ paddingLeft: depth * 16 + 20 }}>
        Empty folder
      </div>
    );
  return (
    <>
      {data.entries.map((e) =>
        e.kind === "dir" ? (
          <DirRow
            key={e.path}
            root={root}
            name={e.name}
            path={e.path}
            depth={depth}
            selected={selected}
            onSelect={onSelect}
          />
        ) : (
          <div key={e.path} className="tree-row tree-file" style={{ paddingLeft: depth * 16 + 20 }}>
            <File size={13} />
            <span>{e.name}</span>
            <small>{size(e.size)}</small>
          </div>
        )
      )}
      {data.truncated && (
        <div className="tree-row muted" style={{ paddingLeft: depth * 16 + 20 }}>
          Showing {data.entries.length} of {data.count} entries
        </div>
      )}
    </>
  );
}

function DirRow({
  root,
  name,
  path,
  depth,
  selected,
  onSelect,
}: {
  root: string;
  name: string;
  path: string;
  depth: number;
  selected: string;
  onSelect: (p: string) => void;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <div className={"tree-row tree-dir" + (selected === path ? " selected" : "")} style={{ paddingLeft: depth * 16 }}>
        <button
          type="button"
          className="tree-toggle"
          aria-label={open ? "Collapse" : "Expand"}
          onClick={() => setOpen(!open)}
        >
          {open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
        </button>
        <button type="button" className="tree-pick" onClick={() => onSelect(path)} onDoubleClick={() => setOpen(!open)}>
          {open ? <FolderOpen size={13} /> : <Folder size={13} />}
          <span>{name}</span>
        </button>
      </div>
      {open && <Level root={root} path={path} depth={depth + 1} selected={selected} onSelect={onSelect} />}
    </>
  );
}

/** Browsable tree of one authorized root: expand folders a level at a time, click any folder to choose it. */
export function FolderTree({
  root,
  selected,
  onSelect,
}: {
  root: string;
  selected: string;
  onSelect: (p: string) => void;
}) {
  return (
    <div className="folder-tree">
      <div className={"tree-row tree-dir" + (selected === "" ? " selected" : "")}>
        <button type="button" className="tree-pick" onClick={() => onSelect("")}>
          <FolderOpen size={13} />
          <span>{root} (whole root)</span>
        </button>
      </div>
      <Level root={root} path="" depth={1} selected={selected} onSelect={onSelect} />
    </div>
  );
}
