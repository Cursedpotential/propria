// > _Byline: Claude Code · Opus 5.5 · 2026-11-04_ — ported from the kit's PackageDetail, PackageFileTree and FilePreview
// (modules/Consignatio/ContainerStudio/web/src, 2ae900a1) into the Workbench Intake mode; the browser path only (no Tauri).
import { memo, useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle, Archive, ChevronDown, ChevronLeft, ChevronRight, CircleAlert, File, FileAudio, FileImage, FileQuestion, FileText,
  FileVideo, Folder, FolderOpen, Globe, LoaderCircle, Search, X,
} from "lucide-react";
import { studioApi, StudioApiError, studioKeys, studioPackageRawUrl, type StudioPackage, type StudioPackageFile, type StudioPreviewKind, type StudioTextPreview } from "@/lib/studio-client";

const CHILD_CAP = 500;

interface FileNode { name: string; path: string; children: Map<string, FileNode>; file: StudioPackageFile | null; files: number }

/** Build a folder/archive tree from package entries; an archive member is both a file and the parent of its entries. */
function buildFileTree(entries: readonly StudioPackageFile[]): FileNode {
  const root: FileNode = { name: "", path: "", children: new Map(), file: null, files: 0 };
  for (const entry of entries) {
    let node = root;
    const parts = entry.path.split("/");
    parts.forEach((part, index) => {
      let next = node.children.get(part);
      if (!next) { next = { name: part, path: parts.slice(0, index + 1).join("/"), children: new Map(), file: null, files: 0 }; node.children.set(part, next); }
      node = next;
    });
    node.file = entry;
  }
  const count = (node: FileNode): number => {
    let total = node.file && !(node.file.kind === "archive" && node.children.size) ? 1 : 0;
    for (const child of node.children.values()) total += count(child);
    node.files = total;
    return total;
  };
  count(root);
  return root;
}

function formatSize(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) return "—";
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let value = bytes / 1024, index = 0;
  while (value >= 1024 && index < units.length - 1) { value /= 1024; index++; }
  return `${value >= 100 ? value.toFixed(0) : value.toFixed(1)} ${units[index]}`;
}

const KIND_LABELS: Record<StudioPreviewKind, string> = { text: "Text", html: "HTML", image: "Image", pdf: "PDF", audio: "Audio", video: "Video", archive: "Archive", other: "File" };

/** A short human type for a file: its extension when it has one, else its preview kind. */
function typeLabel(file: StudioPackageFile): string {
  const name = file.path.split("/").at(-1) ?? "";
  const dot = name.lastIndexOf(".");
  const ext = dot > 0 ? name.slice(dot + 1) : "";
  if (ext && ext.length <= 5) return ext === "md" || ext === "markdown" ? "Markdown" : ext.toUpperCase();
  return KIND_LABELS[file.kind];
}

function KindIcon({ kind }: { kind: StudioPreviewKind }) {
  const Icon = { text: FileText, html: Globe, image: FileImage, pdf: FileText, audio: FileAudio, video: FileVideo, archive: Archive, other: File }[kind];
  return <Icon size={13} aria-hidden="true" />;
}

const sortKids = (node: FileNode) => [...node.children.values()].sort((a, b) => Number(!a.children.size) - Number(!b.children.size) || a.name.localeCompare(b.name));

interface BranchProps { node: FileNode; depth: number; selected: string; onSelect: (file: StudioPackageFile) => void; forceOpen: boolean; initialOpen: boolean }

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
      <button type="button" className={`pv-row${active ? " selected" : ""}`} style={pad} onClick={() => onSelect(file)} aria-current={active ? "true" : undefined} title={file.path}>
        <span className="pv-gap" /><KindIcon kind={file.kind} /><span className="pv-name">{node.name}</span><small>{typeLabel(file)} · {formatSize(file.size)}</small>
      </button>
    );
  }
  const kids = isOpen ? sortKids(node) : [];
  const active = !!file && selected === file.path;
  return (
    <>
      <button type="button" className={`pv-row pv-folder${active ? " selected" : ""}`} style={pad} aria-expanded={isOpen} title={node.path}
        onClick={() => { setOpen(!isOpen); if (file) onSelect(file); }}>
        {isOpen ? <ChevronDown size={13} aria-hidden="true" /> : <ChevronRight size={13} aria-hidden="true" />}
        {file ? <Archive size={13} aria-hidden="true" /> : isOpen ? <FolderOpen size={13} aria-hidden="true" /> : <Folder size={13} aria-hidden="true" />}
        <span className="pv-name">{node.name}</span>
        <small>{file ? `${typeLabel(file)} · ${formatSize(file.size)} · ` : "Folder · "}{node.files.toLocaleString("en-US")} {node.files === 1 ? "file" : "files"}</small>
      </button>
      {kids.slice(0, limit).map((kid) => <Branch key={kid.path} node={kid} depth={depth + 1} selected={selected} onSelect={onSelect} forceOpen={forceOpen} initialOpen={forceOpen} />)}
      {kids.length > limit && (
        <button type="button" className="pv-more" style={{ paddingLeft: (depth + 1) * 14 + 26 }} onClick={() => setLimit(limit + CHILD_CAP)}>
          Show {Math.min(CHILD_CAP, kids.length - limit).toLocaleString("en-US")} more ({(kids.length - limit).toLocaleString("en-US")} hidden)
        </button>
      )}
    </>
  );
});

/** Collapsible file tree for a package: folders and archives expand, files select into the preview pane. */
function PackageFileTree({ entries, filter, selected, onSelect }: { entries: readonly StudioPackageFile[]; filter: string; selected: string; onSelect: (file: StudioPackageFile) => void }) {
  const query = filter.trim().toLowerCase();
  const shown = useMemo(() => (query ? entries.filter((entry) => entry.path.toLowerCase().includes(query)) : entries), [entries, query]);
  const tree = useMemo(() => buildFileTree(shown), [shown]);
  const kids = sortKids(tree);
  const [limit, setLimit] = useState(CHILD_CAP);
  if (!shown.length) return <p className="studio-muted pv-empty">{query ? "No files match this filter." : "This package lists no files."}</p>;
  return (
    <div className="pv-tree" role="group" aria-label="Package files">
      {kids.slice(0, limit).map((kid) => <Branch key={(query ? "f:" : "") + kid.path} node={kid} depth={0} selected={selected} onSelect={onSelect} forceOpen={!!query} initialOpen={!!query || kids.length === 1} />)}
      {kids.length > limit && (
        <button type="button" className="pv-more" onClick={() => setLimit(limit + CHILD_CAP)}>
          Show {Math.min(CHILD_CAP, kids.length - limit).toLocaleString("en-US")} more ({(kids.length - limit).toLocaleString("en-US")} hidden)
        </button>
      )}
    </div>
  );
}

/** State the API's refusal plainly: 413 says how large, 403 that the path is outside the authorized roots, 404 that it is gone. */
function PreviewError({ error }: { error: unknown }) {
  const status = error instanceof StudioApiError ? error.status : 0;
  const detail = error instanceof Error ? error.message : "The preview could not be loaded.";
  const title = status === 413 ? "Too large to preview" : status === 403 ? "Not allowed" : status === 404 ? "File not found" : "Preview failed";
  return <div className="pv-message pv-error" role="alert"><AlertCircle size={20} aria-hidden="true" /><div><strong>{title}</strong><p>{detail}</p></div></div>;
}

function Pending() { return <div className="pv-message" role="status"><LoaderCircle size={18} className="pv-spin" aria-hidden="true" /><span>Loading preview…</span></div>; }

function prettyJson(name: string, preview: StudioTextPreview): string | null {
  if (preview.pages !== 1 || !/\.json$/i.test(name)) return null;
  try { return JSON.stringify(JSON.parse(preview.text), null, 2); } catch { return null; }
}

/** Images and PDFs are fetched as a blob so an HTTP refusal (413, 403) shows its detail instead of a broken element. */
function BlobPreview({ packageId, file }: { packageId: string; file: StudioPackageFile }) {
  const raw = useQuery({ queryKey: [...studioKeys.packageTree(packageId), "raw", file.member, file.entry], queryFn: ({ signal }) => studioApi.packageRaw(packageId, file.member, file.entry, signal), staleTime: 60_000, gcTime: 30_000, retry: false });
  const url = useMemo(() => (raw.data ? URL.createObjectURL(raw.data) : null), [raw.data]);
  useEffectCleanupUrl(url);
  const name = file.path.split("/").at(-1) ?? file.path;
  if (raw.error) return <PreviewError error={raw.error} />;
  if (!url) return <Pending />;
  if (file.kind === "image") return <div className="pv-image"><img src={url} alt={name} /></div>;
  return <iframe className="pv-frame" src={url} title={`PDF: ${name}`} />;
}

/** Revoke an object URL when it changes or the preview closes. */
function useEffectCleanupUrl(url: string | null) { useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]); }

/** Audio and video stream straight from the API (range reads); on a load error the HTTP detail is fetched to show. */
function MediaPreview({ packageId, file }: { packageId: string; file: StudioPackageFile }) {
  const [error, setError] = useState<unknown>(null);
  const src = studioPackageRawUrl(packageId, file.member, file.entry);
  const onError = () => {
    const probe = new AbortController();
    void fetch(src, { headers: { Range: "bytes=0-0" }, credentials: "same-origin", signal: probe.signal }).then(async (response) => {
      if (response.ok) { probe.abort(); setError(new Error("This browser cannot play this file format. The original is unchanged.")); return; }
      const body = (await response.json().catch(() => ({}))) as { detail?: string };
      setError(new StudioApiError(response.status, body.detail || `Request failed (${response.status})`));
    }).catch((caught) => setError(caught));
  };
  if (error) return <PreviewError error={error} />;
  return file.kind === "audio"
    ? <div className="pv-media"><audio controls preload="metadata" src={src} onError={onError} aria-label={`Audio: ${file.path}`} /></div>
    : <div className="pv-media"><video controls preload="metadata" src={src} onError={onError} aria-label={`Video: ${file.path}`} /></div>;
}

/** Preview pane for one package file: header with type, size, B2 version and paging, then a body chosen by kind. */
function FilePreview({ packageId, file }: { packageId: string; file: StudioPackageFile | null }) {
  const [page, setPage] = useState(1);
  const paged = !!file && (file.kind === "text" || file.kind === "html");
  const text = useQuery({
    queryKey: studioKeys.packagePreview(packageId, file?.member ?? "", file?.entry ?? "", page),
    enabled: paged,
    queryFn: ({ signal }) => studioApi.packagePreview(packageId, file!.member, file!.entry, page, signal),
    staleTime: 60_000, retry: false, placeholderData: (previous) => previous,
  });
  const name = file ? file.path.split("/").at(-1) ?? file.path : "";
  const data = paged && text.data && text.data.page === page ? text.data : undefined;
  const pretty = useMemo(() => (data ? prettyJson(name, data) : null), [data, name]);
  if (!file) return <section className="pv-preview" aria-label="Preview"><div className="pv-message"><FileQuestion size={22} aria-hidden="true" /><span>Select a file to preview it.</span></div></section>;
  const pages = data?.pages ?? 0;
  const meta = [typeLabel(file), formatSize(file.size ?? data?.size), file.version ? `B2 version ${file.version.slice(0, 10)}` : null,
    pages > 1 ? `page ${page} of ${pages.toLocaleString("en-US")}` : null].filter(Boolean).join(" · ");
  let body;
  if (paged) {
    if (text.error) body = <PreviewError error={text.error} />;
    else if (!data) body = <Pending />;
    else if (file.kind === "html") body = <iframe className="pv-frame pv-html" sandbox="" srcDoc={data.text} title={`HTML: ${name}`} />;
    else body = <pre className="pv-text">{pretty ?? data.text}</pre>;
  } else if (file.kind === "image" || file.kind === "pdf") body = <BlobPreview packageId={packageId} file={file} />;
  else if (file.kind === "audio" || file.kind === "video") body = <MediaPreview packageId={packageId} file={file} />;
  else body = <div className="pv-message"><FileQuestion size={22} aria-hidden="true" /><span>No preview for this type{file.kind === "archive" ? "; expand the archive in the tree to see its files" : ""}.</span></div>;
  return (
    <section className="pv-preview" aria-label="Preview">
      <header className="pv-preview-head">
        <div className="pv-preview-title"><strong title={file.path}>{name}</strong><small>{meta}</small></div>
        {pages > 1 && (
          <div className="pv-pager">
            <button type="button" className="pw-button" disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label="Previous page"><ChevronLeft size={15} aria-hidden="true" /> Prev</button>
            <button type="button" className="pw-button" disabled={page >= pages} onClick={() => setPage(page + 1)} aria-label="Next page">Next <ChevronRight size={15} aria-hidden="true" /></button>
          </div>
        )}
      </header>
      <div className="pv-body">{body}</div>
    </section>
  );
}

/** Package view: the package's files as they sit in its container, with a read-only preview of the selected file (kit "Package").
 * Inputs: the package and a close callback. Effects: `GET /packages/{id}/tree`, `/preview` and `/raw` under /api/studio; nothing
 * is copied or written. */
export function StudioPackageView({ pkg, onClose }: { pkg: StudioPackage; onClose: () => void }) {
  const tree = useQuery({ queryKey: studioKeys.packageTree(pkg.unit_id), queryFn: ({ signal }) => studioApi.packageTree(pkg.unit_id, signal), staleTime: 60_000 });
  const [filter, setFilter] = useState("");
  const [selected, setSelected] = useState<StudioPackageFile | null>(null);
  const totals = useMemo(() => {
    const entries = tree.data?.entries ?? [];
    const listed = new Set(entries.filter((entry) => entry.entry).map((entry) => entry.member));
    let files = 0, bytes = 0;
    for (const entry of entries) {
      if (!(entry.kind === "archive" && !entry.entry && listed.has(entry.member))) files++;
      if (!entry.entry && entry.size) bytes += entry.size;
    }
    return { files, bytes };
  }, [tree.data]);
  return (
    <section className="pv-page" aria-label={`Package ${pkg.group_key}`}>
      <div className="pv-header">
        <div className="pv-header-main">
          <strong className="pv-title">{pkg.kind.replace(/_/g, " ")} · {pkg.group_key}</strong>
          <span className="studio-muted pv-repr">{pkg.representation}</span>
        </div>
        <div className="pv-header-side">
          <span className="pv-totals studio-mono">{tree.data ? `${totals.files.toLocaleString("en-US")} files · ${formatSize(totals.bytes)}` : `${pkg.member_count.toLocaleString("en-US")} files`}</span>
          <button type="button" className="pw-button" aria-label="Close package view" onClick={onClose}><X size={14} /></button>
        </div>
      </div>
      <div className="pv-panel">
        <aside className="pv-aside" aria-label="Files in this package">
          <label className="pv-filter"><Search size={14} aria-hidden="true" />
            <input value={filter} onChange={(event) => setFilter(event.target.value)} placeholder="Filter files in this package" aria-label="Filter files in this package" />
          </label>
          {tree.isPending ? <p className="studio-muted" role="status">Listing files…</p> : tree.error ? <PreviewError error={tree.error} /> : (
            <>
              <PackageFileTree entries={tree.data.entries} filter={filter} selected={selected?.path ?? ""} onSelect={setSelected} />
              {tree.data.truncated && <p className="studio-muted pv-note">Archive listing truncated; not every entry is shown.</p>}
              {tree.data.unreadable.length > 0 && (
                <div className="pv-unreadable" role="status">
                  {tree.data.unreadable.map((item) => <p key={item.member}><CircleAlert size={13} aria-hidden="true" /><span><code>{item.member}</code> {item.detail}</span></p>)}
                </div>
              )}
            </>
          )}
        </aside>
        <FilePreview key={selected?.path ?? ""} packageId={pkg.unit_id} file={selected} />
      </div>
      <p className="pv-footer studio-muted">Original stays in B2 · read-only preview</p>
    </section>
  );
}
