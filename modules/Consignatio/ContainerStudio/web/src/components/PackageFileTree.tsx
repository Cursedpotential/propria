import { memo, useMemo, useState } from "react";
import {
  Archive,
  ChevronDown,
  ChevronRight,
  File,
  FileAudio,
  FileImage,
  FileText,
  FileVideo,
  Folder,
  FolderOpen,
  Globe,
} from "lucide-react";
import type { PackageFile, PreviewKind } from "../types";

const CHILD_CAP = 500;

export interface FileNode {
  name: string;
  path: string;
  children: Map<string, FileNode>;
  file: PackageFile | null;
  files: number;
}

/** Build a folder/archive tree from package entries; an archive member is both a file and the parent of its entries. */
export function buildFileTree(entries: PackageFile[]): FileNode {
  const root: FileNode = { name: "", path: "", children: new Map(), file: null, files: 0 };
  for (const e of entries) {
    let node = root;
    const parts = e.path.split("/");
    parts.forEach((part, i) => {
      let next = node.children.get(part);
      if (!next) {
        next = { name: part, path: parts.slice(0, i + 1).join("/"), children: new Map(), file: null, files: 0 };
        node.children.set(part, next);
      }
      node = next;
    });
    node.file = e;
  }
  const count = (n: FileNode): number => {
    let c = n.file && !(n.file.kind === "archive" && n.children.size) ? 1 : 0;
    for (const k of n.children.values()) c += count(k);
    n.files = c;
    return c;
  };
  count(root);
  return root;
}

export function formatSize(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) return "—";
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let v = bytes / 1024,
    i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i++;
  }
  return `${v >= 100 ? v.toFixed(0) : v.toFixed(1)} ${units[i]}`;
}

const kindLabels: Record<PreviewKind, string> = {
  text: "Text",
  html: "HTML",
  image: "Image",
  pdf: "PDF",
  audio: "Audio",
  video: "Video",
  archive: "Archive",
  other: "File",
};
/** A short human type for a file: its extension when it has one, else its preview kind. */
export function typeLabel(file: PackageFile): string {
  const name = file.path.split("/").at(-1) ?? "";
  const dot = name.lastIndexOf(".");
  const ext = dot > 0 ? name.slice(dot + 1) : "";
  if (ext && ext.length <= 5) return ext === "md" || ext === "markdown" ? "Markdown" : ext.toUpperCase();
  return kindLabels[file.kind];
}

function KindIcon({ kind }: { kind: PreviewKind }) {
  const Icon = {
    text: FileText,
    html: Globe,
    image: FileImage,
    pdf: FileText,
    audio: FileAudio,
    video: FileVideo,
    archive: Archive,
    other: File,
  }[kind];
  return <Icon size={13} aria-hidden="true" />;
}

const sortKids = (n: FileNode) =>
  [...n.children.values()].sort(
    (a, b) => Number(!a.children.size) - Number(!b.children.size) || a.name.localeCompare(b.name)
  );

interface BranchProps {
  node: FileNode;
  depth: number;
  selected: string;
  onSelect: (f: PackageFile) => void;
  /** Open new sub-folders on mount (while filtering). */ forceOpen: boolean;
  initialOpen: boolean;
}

const Branch = memo(function Branch({ node, depth, selected, onSelect, forceOpen, initialOpen }: BranchProps) {
  const [open, setOpen] = useState(initialOpen);
  const [limit, setLimit] = useState(CHILD_CAP);
  const expandable = node.children.size > 0;
  const isOpen = expandable && open;
  const file = node.file;
  const pad = { paddingLeft: depth * 14 + 6 };
  if (!expandable && file) {
    const active = selected === file.path;
    return (
      <button
        type="button"
        className={"pv-row" + (active ? " selected" : "")}
        style={pad}
        onClick={() => onSelect(file)}
        aria-current={active ? "true" : undefined}
        title={file.path}
      >
        <span className="pv-gap" />
        <KindIcon kind={file.kind} />
        <span className="pv-name">{node.name}</span>
        <small>
          {typeLabel(file)} · {formatSize(file.size)}
        </small>
      </button>
    );
  }
  const kids = isOpen ? sortKids(node) : [];
  const active = !!file && selected === file.path;
  return (
    <>
      <button
        type="button"
        className={"pv-row pv-folder" + (active ? " selected" : "")}
        style={pad}
        aria-expanded={isOpen}
        title={node.path}
        onClick={() => {
          setOpen(!isOpen);
          if (file) onSelect(file);
        }}
      >
        {isOpen ? <ChevronDown size={13} aria-hidden="true" /> : <ChevronRight size={13} aria-hidden="true" />}
        {file ? (
          <Archive size={13} aria-hidden="true" />
        ) : isOpen ? (
          <FolderOpen size={13} aria-hidden="true" />
        ) : (
          <Folder size={13} aria-hidden="true" />
        )}
        <span className="pv-name">{node.name}</span>
        <small>
          {file ? `${typeLabel(file)} · ${formatSize(file.size)} · ` : "Folder · "}
          {node.files.toLocaleString()} {node.files === 1 ? "file" : "files"}
        </small>
      </button>
      {kids.slice(0, limit).map((k) => (
        <Branch
          key={k.path}
          node={k}
          depth={depth + 1}
          selected={selected}
          onSelect={onSelect}
          forceOpen={forceOpen}
          initialOpen={forceOpen}
        />
      ))}
      {kids.length > limit && (
        <button
          type="button"
          className="pv-more"
          style={{ paddingLeft: (depth + 1) * 14 + 26 }}
          onClick={() => setLimit(limit + CHILD_CAP)}
        >
          Show {Math.min(CHILD_CAP, kids.length - limit).toLocaleString()} more (
          {(kids.length - limit).toLocaleString()} hidden)
        </button>
      )}
    </>
  );
});

/** Collapsible file tree for a package: folders and archives expand, files select into the preview pane. */
export function PackageFileTree({
  entries,
  filter,
  selected,
  onSelect,
}: {
  entries: PackageFile[];
  filter: string;
  selected: string;
  onSelect: (f: PackageFile) => void;
}) {
  const q = filter.trim().toLowerCase();
  const shown = useMemo(() => (q ? entries.filter((e) => e.path.toLowerCase().includes(q)) : entries), [entries, q]);
  const tree = useMemo(() => buildFileTree(shown), [shown]);
  const kids = sortKids(tree);
  const [limit, setLimit] = useState(CHILD_CAP);
  if (!shown.length)
    return <p className="muted pv-empty">{q ? "No files match this filter." : "This package lists no files."}</p>;
  return (
    <div className="pv-tree" role="group" aria-label="Package files">
      {kids.slice(0, limit).map((k) => (
        <Branch
          key={(q ? "f:" : "") + k.path}
          node={k}
          depth={0}
          selected={selected}
          onSelect={onSelect}
          forceOpen={!!q}
          initialOpen={!!q || kids.length === 1}
        />
      ))}
      {kids.length > limit && (
        <button type="button" className="pv-more" onClick={() => setLimit(limit + CHILD_CAP)}>
          Show {Math.min(CHILD_CAP, kids.length - limit).toLocaleString()} more (
          {(kids.length - limit).toLocaleString()} hidden)
        </button>
      )}
    </div>
  );
}
