// > _Byline: Claude Code · Opus 5.5 · 2026-11-04_ — ported from the kit's PackageDetail, PackageFileTree and FilePreview
// (modules/Consignatio/ContainerStudio/web/src, 2ae900a1) into the Workbench Intake mode; the browser path only (no Tauri).
// The same viewer serves a package and a whole cell (owner request 2026-11-04 20:04 EST), with views for tables,
// email, SQLite and documents from the kit's file handlers (handlers.py, 82a2634c).
// Exported package source with the whole-ZIP option, and `initialEntry`, for the Proposals review: Claude Code · Opus 5.5 · 2026-11-12.
// No "Open raw file" for a record inside a file (conversations.json#json:/[3]); raw serves whole files only: 2026-11-13.
import { memo, useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  Archive,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleAlert,
  Database,
  File,
  FileAudio,
  FileImage,
  FileQuestion,
  FileSpreadsheet,
  FileText,
  FileVideo,
  Folder,
  FolderOpen,
  Globe,
  LoaderCircle,
  Mail,
  Search,
  X,
} from "lucide-react";
import {
  STUDIO_API_BASE,
  studioApi,
  StudioApiError,
  studioKeys,
  studioPackageRawUrl,
  type StudioPackage,
  type StudioPackageArchivePage,
  type StudioPackageFile,
  type StudioPackageTree,
  type StudioPreviewKind,
  type StudioTextPreview,
} from "@/lib/studio-client";
import { typeLabel as studioTypeLabel } from "@/lib/labels";
import { PackageHtmlPreview } from "./package-html-preview";
import { SourceMessagePreview } from "@/components/sbv/source-message-preview";
import { locateSourcePreview } from "@/lib/source-message-preview-client";

const CHILD_CAP = 500;

/** Preview kinds, including the structured ones the kit's handlers add. */
type ViewerKind = StudioPreviewKind | "table" | "email" | "sqlite" | "document";
type ViewerFile = Omit<StudioPackageFile, "kind"> & { kind: ViewerKind };
interface ViewerTable {
  columns: Array<string | null>;
  rows: Array<Array<string | null>>;
  truncated: boolean;
  sheet?: string | null;
  sheets?: string[];
}
interface ViewerEmail {
  headers: Record<string, string>;
  text: string;
  html: string | null;
  attachments: Array<{ name: string | null; type: string; size: number }>;
}
interface ViewerSqlite {
  tables: Array<{ name: string; columns: string[]; count: number; rows: Array<Array<string | null>> }>;
  table_count: number;
}
type ViewerPreview = Omit<StudioTextPreview, "kind"> & {
  view?: "head" | "tail" | "page";
  byte_start?: number;
  byte_end?: number;
  partial?: boolean;
  decoding_errors?: boolean;
  boundary_note?: string;
  kind: ViewerKind;
  table?: ViewerTable;
  email?: ViewerEmail;
  sqlite?: ViewerSqlite;
};

/** Where the viewer reads a file list and file contents from: a package or a cell (same kit contract). */
export interface ViewerSource {
  key: readonly unknown[];
  tree: (signal?: AbortSignal) => Promise<StudioPackageTree>;
  preview: (path: string, entry: string, page: number, signal?: AbortSignal) => Promise<ViewerPreview>;
  raw: (path: string, entry: string, signal?: AbortSignal) => Promise<Blob>;
  rawUrl: (path: string, entry: string) => string;
  followPackageLinks?: boolean;
  archivePage?: (member: string, offset: number, signal?: AbortSignal) => Promise<StudioPackageArchivePage>;
  window?: (path: string, entry: string, view: "head" | "tail", signal?: AbortSignal) => Promise<ViewerPreview>;
}

/** A package's files through the shared Workbench client (studio-client.ts, 828daa35). With `archives`, a package that names
 * one record inside a ZIP also lists that whole ZIP, so a reviewer can see everything the archive holds. */
export function packageSource(id: string, options: { archives?: boolean } = {}): ViewerSource {
  return {
    key: options.archives ? [...studioKeys.packageTree(id), "archives"] : studioKeys.packageTree(id),
    tree: (signal) => studioApi.packageTree(id, signal, options),
    preview: (path, entry, page, signal) =>
      studioApi.packagePreview(id, path, entry, page, signal) as Promise<ViewerPreview>,
    raw: (path, entry, signal) => studioApi.packageRaw(id, path, entry, signal),
    rawUrl: (path, entry) => studioPackageRawUrl(id, path, entry),
    followPackageLinks: true,
    archivePage: (member, offset, signal) =>
      studioGet<StudioPackageArchivePage>(
        `/packages/${encodeURIComponent(id)}/tree/archive?${new URLSearchParams({ member, offset: String(offset) })}`,
        signal
      ),
  };
}

async function studioGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${STUDIO_API_BASE}${path}`, {
    headers: { Accept: "application/json" },
    credentials: "same-origin",
    signal,
  });
  const raw = await response.text();
  let body: unknown = null;
  try {
    body = raw ? JSON.parse(raw) : null;
  } catch {
    body = null;
  }
  if (!response.ok) {
    const detail = body && typeof body === "object" && "detail" in body ? (body as { detail: unknown }).detail : null;
    throw new StudioApiError(
      response.status,
      typeof detail === "string" && detail ? detail : `Cell Studio request failed (${response.status})`
    );
  }
  return body as T;
}

/** The same viewer, scoped to the saved enumeration that the approval controls edit. */
export function selectionSource(proposalId: string, selectionId: string): ViewerSource {
  const base = `/proposals/${encodeURIComponent(proposalId)}/selections/${encodeURIComponent(selectionId)}`;
  const rawUrl = (path: string, entry: string) =>
    `${STUDIO_API_BASE}${base}/raw?${new URLSearchParams({ path, entry })}`;
  return {
    key: ["studio", "selection-preview", proposalId, selectionId],
    tree: (signal) => studioGet<StudioPackageTree>(`${base}/tree`, signal),
    archivePage: (member, offset, signal) =>
      studioGet<StudioPackageArchivePage>(
        `${base}/tree/archive?${new URLSearchParams({ member, offset: String(offset) })}`,
        signal
      ),
    preview: (path, entry, page, signal) =>
      studioGet<ViewerPreview>(`${base}/preview?${new URLSearchParams({ path, entry, page: String(page) })}`, signal),
    raw: async (path, entry, signal) => {
      const response = await fetch(rawUrl(path, entry), { credentials: "same-origin", signal });
      if (!response.ok) throw new StudioApiError(response.status, "Could not read this selected file.");
      return response.blob();
    },
    rawUrl,
    followPackageLinks: true,
  };
}

/** Every file of a cell, including files no package claims (`/containers/{id}/tree|preview|raw`, 82a2634c). */
function containerSource(id: string): ViewerSource {
  const base = `/containers/${encodeURIComponent(id)}`;
  const rawUrl = (path: string, entry: string) =>
    `${STUDIO_API_BASE}${base}/raw?${new URLSearchParams({ path, entry })}`;
  return {
    key: ["studio", "container-files", id],
    tree: (signal) => studioGet<StudioPackageTree>(`${base}/tree`, signal),
    preview: (path, entry, page, signal) =>
      studioGet<ViewerPreview>(`${base}/preview?${new URLSearchParams({ path, entry, page: String(page) })}`, signal),
    raw: async (path, entry, signal) => {
      const response = await fetch(rawUrl(path, entry), { credentials: "same-origin", signal });
      if (!response.ok) {
        const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
        throw new StudioApiError(
          response.status,
          typeof body?.detail === "string" && body.detail
            ? body.detail
            : `Cell Studio request failed (${response.status})`
        );
      }
      return response.blob();
    },
    rawUrl,
  };
}

interface FileNode {
  name: string;
  path: string;
  children: Map<string, FileNode>;
  file: ViewerFile | null;
  files: number;
}

/** Build a folder/archive tree from entries; an archive member is both a file and the parent of its entries. */
function buildFileTree(entries: readonly ViewerFile[]): FileNode {
  const root: FileNode = { name: "", path: "", children: new Map(), file: null, files: 0 };
  for (const entry of entries) {
    let node = root;
    const parts = entry.path.split("/");
    parts.forEach((part, index) => {
      let next = node.children.get(part);
      if (!next) {
        next = { name: part, path: parts.slice(0, index + 1).join("/"), children: new Map(), file: null, files: 0 };
        node.children.set(part, next);
      }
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
  let value = bytes / 1024,
    index = 0;
  while (value >= 1024 && index < units.length - 1) {
    value /= 1024;
    index++;
  }
  return `${value >= 100 ? value.toFixed(0) : value.toFixed(1)} ${units[index]}`;
}

const KIND_LABELS: Record<ViewerKind, string> = {
  text: "Text",
  html: "HTML",
  image: "Image",
  pdf: "PDF",
  audio: "Audio",
  video: "Video",
  archive: "Archive",
  other: "File",
  table: "Table",
  email: "Email",
  sqlite: "SQLite",
  document: "Document",
};

/** A short human type for a file: its extension when it has one, else its preview kind. */
function typeLabel(file: ViewerFile): string {
  const name = file.path.split("/").at(-1) ?? "";
  const dot = name.lastIndexOf(".");
  const ext = dot > 0 ? name.slice(dot + 1) : "";
  if (ext && ext.length <= 5) return ext === "md" || ext === "markdown" ? "Markdown" : ext.toUpperCase();
  return KIND_LABELS[file.kind] ?? "File";
}

function KindIcon({ kind }: { kind: ViewerKind }) {
  const icons: Record<ViewerKind, typeof File> = {
    text: FileText,
    html: Globe,
    image: FileImage,
    pdf: FileText,
    audio: FileAudio,
    video: FileVideo,
    archive: Archive,
    other: File,
    table: FileSpreadsheet,
    email: Mail,
    sqlite: Database,
    document: FileText,
  };
  const Icon = icons[kind] ?? File;
  return <Icon size={13} aria-hidden="true" />;
}

const sortKids = (node: FileNode) =>
  [...node.children.values()].sort(
    (a, b) => Number(!a.children.size) - Number(!b.children.size) || a.name.localeCompare(b.name)
  );

export interface PreviewMembership {
  /** Only whole member files are selectable; ZIP entries inherit their archive's state. */
  memberIds: ReadonlyMap<string, string>;
  excluded: ReadonlySet<string>;
  onToggle?: (id: string) => void;
}
interface BranchProps {
  node: FileNode;
  depth: number;
  selected: string;
  onSelect: (file: ViewerFile) => void;
  forceOpen: boolean;
  initialOpen: boolean;
  membership?: PreviewMembership;
}

const Branch = memo(function Branch({
  node,
  depth,
  selected,
  onSelect,
  forceOpen,
  initialOpen,
  membership,
}: BranchProps) {
  const [open, setOpen] = useState(initialOpen);
  const [limit, setLimit] = useState(CHILD_CAP);
  const expandable = node.children.size > 0;
  const isOpen = expandable && open;
  const file = node.file;
  const omitted = !!file && !!membership?.excluded.has(file.member);
  const memberId = file && !file.entry ? membership?.memberIds.get(file.member) : undefined;
  const toggle = membership?.onToggle;
  const row = (control: React.ReactNode) =>
    memberId && toggle ? (
      <div className="flex min-w-0 items-center gap-1">
        <input
          type="checkbox"
          className="pp-check ml-1 shrink-0"
          checked={!omitted}
          aria-label={`Include ${node.path}`}
          onChange={() => toggle(memberId)}
        />
        <div className="min-w-0 flex-1">{control}</div>
      </div>
    ) : (
      control
    );
  const pad = { paddingLeft: depth * 14 + 6 };
  if (!expandable && file) {
    const active = selected === file.path;
    return row(
      <button
        type="button"
        className={`pv-row${active ? " selected" : ""}`}
        style={pad}
        onClick={() => onSelect(file)}
        aria-current={active ? "true" : undefined}
        title={file.path}
      >
        <span className="pv-gap" />
        <KindIcon kind={file.kind} />
        <span className="pv-name">{node.name}</span>
        <small>{omitted ? "Not included" : `${typeLabel(file)} · ${formatSize(file.size)}`}</small>
      </button>
    );
  }
  const kids = isOpen ? sortKids(node) : [];
  const active = !!file && selected === file.path;
  return (
    <>
      {row(
        <button
          type="button"
          className={`pv-row pv-folder${active ? " selected" : ""}`}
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
            {omitted ? (
              "Not included"
            ) : (
              <>
                {file ? `${typeLabel(file)} · ${formatSize(file.size)} · ` : "Folder · "}
                {node.files.toLocaleString("en-US")} {node.files === 1 ? "file" : "files"}
              </>
            )}
          </small>
        </button>
      )}
      {kids.slice(0, limit).map((kid) => (
        <Branch
          key={kid.path}
          node={kid}
          depth={depth + 1}
          selected={selected}
          onSelect={onSelect}
          forceOpen={forceOpen}
          initialOpen={forceOpen}
          membership={membership}
        />
      ))}
      {kids.length > limit && (
        <button
          type="button"
          className="pv-more"
          style={{ paddingLeft: (depth + 1) * 14 + 26 }}
          onClick={() => setLimit(limit + CHILD_CAP)}
        >
          Show {Math.min(CHILD_CAP, kids.length - limit).toLocaleString("en-US")} more (
          {(kids.length - limit).toLocaleString("en-US")} hidden)
        </button>
      )}
    </>
  );
});

/** Collapsible file tree: folders and archives expand, files select into the preview pane. */
function FileTree({
  entries,
  filter,
  selected,
  onSelect,
  membership,
}: {
  entries: readonly ViewerFile[];
  filter: string;
  selected: string;
  onSelect: (file: ViewerFile) => void;
  membership?: PreviewMembership;
}) {
  const query = filter.trim().toLowerCase();
  const shown = useMemo(
    () => (query ? entries.filter((entry) => entry.path.toLowerCase().includes(query)) : entries),
    [entries, query]
  );
  const tree = useMemo(() => buildFileTree(shown), [shown]);
  const kids = sortKids(tree);
  const [limit, setLimit] = useState(CHILD_CAP);
  if (!shown.length)
    return <p className="studio-muted pv-empty">{query ? "No files match this filter." : "No files are listed."}</p>;
  return (
    <div className="pv-tree" role="group" aria-label="Files">
      {kids.slice(0, limit).map((kid) => (
        <Branch
          key={(query ? "f:" : "") + kid.path}
          node={kid}
          depth={0}
          selected={selected}
          onSelect={onSelect}
          forceOpen={!!query}
          initialOpen={!!query || kids.length === 1}
          membership={membership}
        />
      ))}
      {kids.length > limit && (
        <button type="button" className="pv-more" onClick={() => setLimit(limit + CHILD_CAP)}>
          Show {Math.min(CHILD_CAP, kids.length - limit).toLocaleString("en-US")} more (
          {(kids.length - limit).toLocaleString("en-US")} hidden)
        </button>
      )}
    </div>
  );
}

/** State the API's refusal plainly: 413 says how large, 403 that the path is outside the authorized roots, 404 that it is gone. */
function PreviewError({ error }: { error: unknown }) {
  const status = error instanceof StudioApiError ? error.status : 0;
  const detail = error instanceof Error ? error.message : "The preview could not be loaded.";
  const title =
    status === 413
      ? "No preview for this file"
      : status === 403
        ? "Not allowed"
        : status === 404
          ? "File not found"
          : "Preview failed";
  return (
    <div className="pv-message pv-error" role="alert">
      <AlertCircle size={20} aria-hidden="true" />
      <div>
        <strong>{title}</strong>
        <p>{detail}</p>
      </div>
    </div>
  );
}

function Pending() {
  return (
    <div className="pv-message" role="status">
      <LoaderCircle size={18} className="pv-spin" aria-hidden="true" />
      <span>Loading preview…</span>
    </div>
  );
}

function prettyJson(name: string, preview: ViewerPreview): string | null {
  if (preview.pages !== 1 || !/\.json$/i.test(name)) return null;
  try {
    return JSON.stringify(JSON.parse(preview.text), null, 2);
  } catch {
    return null;
  }
}

/** Revoke an object URL when it changes or the preview closes. */
function useRevokeOnChange(url: string | null) {
  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url);
    },
    [url]
  );
}

/** Images and PDFs are fetched as a blob so an HTTP refusal (413, 403) shows its detail instead of a broken element. */
function BlobPreview({ source, file }: { source: ViewerSource; file: ViewerFile }) {
  const raw = useQuery({
    queryKey: [...source.key, "raw", file.member, file.entry],
    queryFn: ({ signal }) => source.raw(file.member, file.entry, signal),
    staleTime: 60_000,
    gcTime: 30_000,
    retry: false,
  });
  const url = useMemo(() => (raw.data ? URL.createObjectURL(raw.data) : null), [raw.data]);
  useRevokeOnChange(url);
  const name = file.path.split("/").at(-1) ?? file.path;
  if (raw.error) return <PreviewError error={raw.error} />;
  if (!url) return <Pending />;
  if (file.kind === "image")
    return (
      <div className="pv-image">
        <img src={url} alt={name} />
      </div>
    );
  return <iframe className="pv-frame" src={url} title={`PDF: ${name}`} />;
}

/** Audio and video stream straight from the API (range reads); on a load error the HTTP detail is fetched to show. */
function MediaPreview({ source, file }: { source: ViewerSource; file: ViewerFile }) {
  const [error, setError] = useState<unknown>(null);
  const src = source.rawUrl(file.member, file.entry);
  const onError = () => {
    const probe = new AbortController();
    void fetch(src, { headers: { Range: "bytes=0-0" }, credentials: "same-origin", signal: probe.signal })
      .then(async (response) => {
        if (response.ok) {
          probe.abort();
          setError(new Error("This browser cannot play this file format. The original is unchanged."));
          return;
        }
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        setError(new StudioApiError(response.status, body.detail || `Request failed (${response.status})`));
      })
      .catch((caught) => setError(caught));
  };
  if (error) return <PreviewError error={error} />;
  return file.kind === "audio" ? (
    <div className="pv-media">
      <audio controls preload="metadata" src={src} onError={onError} aria-label={`Audio: ${file.path}`} />
    </div>
  ) : (
    <div className="pv-media">
      <video controls preload="metadata" src={src} onError={onError} aria-label={`Video: ${file.path}`} />
    </div>
  );
}

function Grid({ columns, rows }: { columns: Array<string | null>; rows: Array<Array<string | null>> }) {
  return (
    <div className="pv-grid-wrap">
      <table className="pv-grid">
        <thead>
          <tr>
            {columns.map((column, index) => (
              <th key={index} scope="col">
                {column ?? ""}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, r) => (
            <tr key={r}>
              {row.map((cell, c) => (
                <td key={c}>{cell ?? ""}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TableView({ table }: { table: ViewerTable }) {
  return (
    <div className="pv-structured">
      {table.sheet && (
        <p className="studio-muted">
          Sheet {table.sheet}
          {table.sheets && table.sheets.length > 1 ? ` (first of ${table.sheets.length})` : ""}
        </p>
      )}
      <Grid columns={table.columns} rows={table.rows} />
      {table.truncated && <p className="studio-muted">First {table.rows.length.toLocaleString("en-US")} rows shown.</p>}
    </div>
  );
}

function EmailView({ mail }: { mail: ViewerEmail }) {
  return (
    <div className="pv-structured">
      <dl className="pv-mail-head">
        {Object.entries(mail.headers).map(([key, value]) => (
          <div key={key}>
            <dt>{key}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      {mail.attachments.length > 0 && (
        <p className="studio-muted">
          Attachments: {mail.attachments.map((a) => `${a.name ?? "(unnamed)"} · ${formatSize(a.size)}`).join(", ")}
        </p>
      )}
      {mail.html !== null ? (
        <iframe className="pv-frame pv-html" sandbox="" srcDoc={mail.html} title="Email body" />
      ) : (
        <pre className="pv-text">{mail.text}</pre>
      )}
    </div>
  );
}

function SqliteView({ db }: { db: ViewerSqlite }) {
  return (
    <div className="pv-structured">
      <p className="studio-muted">{db.table_count.toLocaleString("en-US")} tables · opened read-only</p>
      {db.tables.map((table) => (
        <details key={table.name} className="pv-sqlite-table">
          <summary>
            <strong>{table.name}</strong>{" "}
            <span className="studio-muted">{table.count.toLocaleString("en-US")} rows</span>
          </summary>
          <Grid columns={table.columns} rows={table.rows} />
        </details>
      ))}
    </div>
  );
}

const STRUCTURED: ReadonlySet<ViewerKind> = new Set(["text", "html", "table", "email", "sqlite", "document"]);
const NO_EXCLUSIONS: ReadonlySet<string> = new Set();

/** Preview pane for one file: header with type, size, B2 version and paging, then a body chosen by kind. */
function FilePreview({
  source,
  file,
  entries,
  incomplete,
  excluded,
  onOpen,
  anchor,
}: {
  source: ViewerSource;
  file: ViewerFile | null;
  entries: readonly ViewerFile[];
  incomplete: boolean;
  excluded: ReadonlySet<string>;
  onOpen: (file: ViewerFile, anchor: string) => void;
  anchor: string;
}) {
  const [page, setPage] = useState(1);
  const [showSmsPreview, setShowSmsPreview] = useState(false);
  const [windowView, setWindowView] = useState<"head" | "tail" | "page">("page");
  const windowCapable = !!source.window && !!file && (file.kind === "text" || file.kind === "html");
  // SMS Backup & Restore files (sms and calls) open through SBV, read straight from B2 one page at a time (Matt
  // 2026-11-23 08:22 "SBV ... the preview engine"; 2026-11-25 00:04 "yea use sbv"), not as raw XML text.
  const viaSbv = !!file && file.role === "sms_backup_xml" && !!file.source_ref && !file.entry;
  const viaPreview = !!file && !viaSbv && STRUCTURED.has(file.kind);
  const located = useQuery({
    queryKey: ["sbv-locate", file?.source_ref ?? ""],
    enabled: viaSbv && showSmsPreview,
    queryFn: ({ signal }) => locateSourcePreview(file!.source_ref!, signal),
    staleTime: 60_000,
    retry: false,
  });
  const preview = useQuery({
    queryKey: [...source.key, "preview", file?.member ?? "", file?.entry ?? "", page, windowView],
    enabled: viaPreview,
    queryFn: async ({ signal }) => {
      if (!windowCapable || windowView === "page") return source.preview(file!.member, file!.entry, page, signal);
      const result = await source.window!(file!.member, file!.entry, windowView, signal);
      if (result.view !== windowView || typeof result.byte_start !== "number" || typeof result.byte_end !== "number") {
        throw new StudioApiError(
          502,
          "The preview service did not return the requested Head/Tail byte window. Deploy the matching preview service, or choose Pages."
        );
      }
      return result;
    },
    staleTime: 60_000,
    retry: false,
  });
  const name = file ? (file.path.split("/").at(-1) ?? file.path) : "";
  const data =
    viaPreview &&
    preview.data &&
    (windowView !== "page" ? preview.data.view === windowView : preview.data.page === page)
      ? preview.data
      : undefined;
  const pretty = useMemo(() => (data ? prettyJson(name, data) : null), [data, name]);
  if (!file)
    return (
      <section className="pv-preview" aria-label="Preview">
        <div className="pv-message">
          <FileQuestion size={22} aria-hidden="true" />
          <span>Select a file to preview it.</span>
        </div>
      </section>
    );
  const pages = data?.pages ?? 0;
  const meta = [
    typeLabel(file),
    formatSize(file.size ?? data?.size),
    file.version ? `Version ${file.version.slice(0, 10)}` : null,
    pages > 1 ? `page ${page} of ${pages.toLocaleString("en-US")}` : null,
  ]
    .filter(Boolean)
    .join(" · ");
  let body;
  if (viaSbv) {
    if (!showSmsPreview) body = null;
    else if (located.error) body = <PreviewError error={located.error} />;
    else if (!located.data) body = <Pending />;
    else body = <SourceMessagePreview selection={located.data} />;
  } else if (viaPreview) {
    if (preview.error) body = <PreviewError error={preview.error} />;
    else if (!data) body = <Pending />;
    else if (data.table) body = <TableView table={data.table} />;
    else if (data.email) body = <EmailView mail={data.email} />;
    else if (data.sqlite) body = <SqliteView db={data.sqlite} />;
    else if (file.kind === "html")
      body = source.followPackageLinks ? (
        <PackageHtmlPreview
          html={data.text}
          file={file}
          title={`HTML: ${name}`}
          entries={entries}
          incomplete={incomplete}
          excluded={excluded}
          rawUrl={source.rawUrl}
          onOpen={onOpen}
          anchor={anchor}
        />
      ) : (
        <iframe className="pv-frame pv-html" sandbox="" srcDoc={data.text} title={`HTML: ${name}`} />
      );
    else body = <pre className="pv-text">{pretty ?? data.text}</pre>;
  } else if (file.kind === "image" || file.kind === "pdf") body = <BlobPreview source={source} file={file} />;
  else if (file.kind === "audio" || file.kind === "video") body = <MediaPreview source={source} file={file} />;
  else
    body = (
      <div className="pv-message">
        <FileQuestion size={22} aria-hidden="true" />
        <span>
          No preview for this type{file.kind === "archive" ? "; expand the archive in the tree to see its files" : ""}.
        </span>
      </div>
    );
  return (
    <section className="pv-preview" aria-label="Preview">
      <header className="pv-preview-head">
        <div className="pv-preview-title">
          <strong title={file.path}>{name}</strong>
          <small>{meta}</small>
        </div>
        {viaSbv && !showSmsPreview && (
          <button type="button" className="pw-button" onClick={() => setShowSmsPreview(true)}>
            Preview file
          </button>
        )}
        {!file.entry.includes("#json:/") && (
          <a
            className="pw-button"
            href={source.rawUrl(file.member, file.entry)}
            target="_blank"
            rel="noopener noreferrer"
          >
            Open raw file
          </a>
        )}
        {windowCapable && (
          <div className="pv-pager" aria-label="Preview window">
            <button
              type="button"
              className="pw-button"
              aria-pressed={windowView === "head"}
              onClick={() => setWindowView("head")}
            >
              Head
            </button>
            <button
              type="button"
              className="pw-button"
              aria-pressed={windowView === "tail"}
              disabled={!!file.entry}
              title={
                file.entry
                  ? "Tail requires sequential decompression for this archive entry"
                  : "Read the final 100,000 bytes"
              }
              onClick={() => setWindowView("tail")}
            >
              Tail
            </button>
            <button
              type="button"
              className="pw-button"
              aria-pressed={windowView === "page"}
              onClick={() => setWindowView("page")}
            >
              Pages
            </button>
          </div>
        )}
        {pages > 1 && windowView === "page" && (
          <div className="pv-pager">
            <button
              type="button"
              className="pw-button"
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
              aria-label="Previous page"
            >
              <ChevronLeft size={15} aria-hidden="true" /> Prev
            </button>
            <button
              type="button"
              className="pw-button"
              disabled={page >= pages}
              onClick={() => setPage(page + 1)}
              aria-label="Next page"
            >
              Next <ChevronRight size={15} aria-hidden="true" />
            </button>
          </div>
        )}
      </header>
      {excluded.has(file.member) && (
        <p className="pv-window-note" role="status">
          Not included in this proposal. You’re viewing the original.
        </p>
      )}
      {data?.byte_start !== undefined && (
        <p className="pv-window-note" role="status">
          {data.view === "tail" ? "Tail" : data.view === "head" ? "Head" : "Page"} · bytes{" "}
          {data.byte_start.toLocaleString()}–{data.byte_end?.toLocaleString()} (end exclusive) of{" "}
          {data.size.toLocaleString()}
          {data.partial ? " · partial excerpt" : " · complete file"}
          {data.decoding_errors ? " · split or invalid UTF-8 shown as replacement characters" : ""}. Byte windows may
          split XML elements or lines.
        </p>
      )}
      <div className="pv-body">{body}</div>
    </section>
  );
}

/** File viewer: the files of a package or cell as they sit, and a read-only preview of the selected one.
 * Inputs: a ViewerSource, a title and subtitle, the expected file count before the tree loads, and an optional close
 * callback. Effects: the source's tree, preview and raw reads only; nothing is copied or written. */
export function StudioFileViewer({
  source,
  title,
  subtitle,
  expected,
  onClose,
  initialPath,
  initialEntry,
  membership,
  compact = false,
}: {
  source: ViewerSource;
  title: string;
  subtitle?: string;
  expected?: number;
  onClose?: () => void;
  initialPath?: string;
  initialEntry?: string;
  membership?: PreviewMembership;
  compact?: boolean;
}) {
  const tree = useQuery({
    queryKey: [...source.key, "tree"],
    queryFn: ({ signal }) => source.tree(signal),
    staleTime: 60_000,
  });
  const [filter, setFilter] = useState("");
  const [selected, setSelected] = useState<{ file: ViewerFile; anchor: string } | null>(null);
  const open = (file: ViewerFile, anchor = "") => setSelected({ file, anchor });
  const [paged, setPaged] = useState<{ tree: StudioPackageTree; pages: Map<string, StudioPackageArchivePage> } | null>(
    null
  );
  const [loadingArchive, setLoadingArchive] = useState<string | null>(null);
  const [archiveError, setArchiveError] = useState<unknown>(null);
  const pages = paged?.tree === tree.data ? paged?.pages : undefined;
  const more = (tree.data?.archive_pages ?? []).flatMap(({ member, next_offset }) => {
    const offset = pages?.get(member)?.next_offset;
    return offset === null ? [] : [{ member, next_offset: offset ?? next_offset }];
  });
  const entries = useMemo(() => {
    const all = new Map((tree.data?.entries ?? []).map((file) => [file.path, file]));
    for (const page of pages?.values() ?? []) for (const file of page.entries) all.set(file.path, file);
    return [...all.values()] as ViewerFile[];
  }, [tree.data, pages]);
  const listingIncomplete =
    !tree.data ||
    tree.data.unreadable.length > 0 ||
    (tree.data.truncated &&
      (!source.archivePage || !tree.data.archive_pages?.length || tree.data.unpageable || more.length > 0));
  const loadArchive = async (member: string, offset: number) => {
    const firstPage = tree.data;
    if (!source.archivePage || !firstPage || loadingArchive) return;
    setLoadingArchive(member);
    setArchiveError(null);
    try {
      const page = await source.archivePage(member, offset);
      setPaged((prior) => {
        const next = new Map(prior?.tree === firstPage ? prior.pages : undefined);
        const earlier = next.get(member)?.entries ?? [];
        next.set(member, { ...page, entries: [...earlier, ...page.entries] });
        return { tree: firstPage, pages: next };
      });
    } catch (error) {
      setArchiveError(error);
    } finally {
      setLoadingArchive(null);
    }
  };
  const activeFile =
    selected?.file ??
    entries.find((entry) =>
      initialEntry ? entry.entry === initialEntry : entry.member === initialPath && !entry.entry
    ) ??
    null;
  const totals = useMemo(() => {
    const listed = new Set(entries.filter((entry) => entry.entry).map((entry) => entry.member));
    let files = 0,
      bytes = 0;
    for (const entry of entries) {
      if (!(entry.kind === "archive" && !entry.entry && listed.has(entry.member))) files++;
      if (!entry.entry && entry.size) bytes += entry.size;
    }
    return { files, bytes };
  }, [entries]);
  const singlePreview = compact && entries.length === 1 && !listingIncomplete && activeFile?.kind !== "archive";
  return (
    <section className="pv-page" aria-label={title}>
      <div className="pv-header">
        <div className="pv-header-main">
          <strong className="pv-title">{title}</strong>
          {subtitle && !compact && <span className="studio-muted pv-repr">{subtitle}</span>}
        </div>
        <div className="pv-header-side">
          <span className="pv-totals studio-mono">
            {tree.data
              ? `${totals.files.toLocaleString("en-US")} files · ${
                  tree.data.unreadable.length
                    ? `${tree.data.unreadable.length.toLocaleString("en-US")} unavailable`
                    : formatSize(totals.bytes)
                }`
              : expected !== undefined
                ? `${expected.toLocaleString("en-US")} files`
                : ""}
          </span>
          {onClose && (
            <button type="button" className="pw-button" aria-label="Close file viewer" onClick={onClose}>
              <X size={14} />
            </button>
          )}
        </div>
      </div>
      <div className={singlePreview ? "pv-panel pv-panel--single" : "pv-panel"}>
        {!singlePreview && (
          <aside className="pv-aside" aria-label="Files">
            <label className="pv-filter">
              <Search size={14} aria-hidden="true" />
              <input
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
                placeholder="Filter files"
                aria-label="Filter files"
              />
            </label>
            {tree.isPending ? (
              <p className="studio-muted" role="status">
                Listing files…
              </p>
            ) : tree.error ? (
              <PreviewError error={tree.error} />
            ) : (
              <>
                <FileTree
                  entries={entries}
                  filter={filter}
                  selected={activeFile?.path ?? ""}
                  onSelect={open}
                  membership={membership}
                />
                {source.archivePage &&
                  more.map(({ member, next_offset }) => (
                    <button
                      key={member}
                      type="button"
                      className="pv-more text-left break-all"
                      disabled={!!loadingArchive}
                      onClick={() => void loadArchive(member, next_offset)}
                    >
                      {loadingArchive === member ? `Loading ${member}…` : `Show more entries in ${member}`}
                    </button>
                  ))}
                {archiveError !== null && archiveError !== undefined && <PreviewError error={archiveError} />}
                {listingIncomplete && tree.data.truncated && (
                  <p className="studio-muted pv-note">Some files or archive entries aren’t listed yet.</p>
                )}
                {tree.data.unreadable.length > 0 && (
                  <div className="pv-unreadable" role="status">
                    {tree.data.unreadable.map((item) => (
                      <p key={item.member}>
                        <CircleAlert size={13} aria-hidden="true" />
                        <span>
                          <code>{item.member}</code> {item.detail}
                        </span>
                      </p>
                    ))}
                  </div>
                )}
              </>
            )}
          </aside>
        )}
        <FilePreview
          key={activeFile?.path ?? ""}
          source={source}
          file={activeFile}
          entries={entries}
          incomplete={listingIncomplete}
          excluded={membership?.excluded ?? NO_EXCLUSIONS}
          onOpen={open}
          anchor={selected?.anchor ?? ""}
        />
      </div>
      {compact && subtitle ? (
        <details className="pv-footer studio-muted">
          <summary>Details</summary>
          <p>{subtitle}</p>
        </details>
      ) : null}
    </section>
  );
}

/** The package view (kit "Package"): a package's files and a preview, under the package table. */
export function StudioPackageView({ pkg, onClose }: { pkg: StudioPackage; onClose: () => void }) {
  const source = useMemo(() => packageSource(pkg.unit_id), [pkg.unit_id]);
  const kind = pkg.kind ?? pkg.payload.kind;
  const format = pkg.payload.package_format;
  const packageType = format || (kind === "unresolved" ? undefined : kind);
  const subtitle = studioTypeLabel(packageType) || pkg.representation;
  return (
    <StudioFileViewer
      source={source}
      title={pkg.group_key}
      subtitle={subtitle}
      expected={pkg.member_count}
      onClose={onClose}
    />
  );
}

/** Every file of a cell, including files no package claims, with a preview (owner request 2026-11-04). */
export function StudioContainerFiles({ containerId, expected }: { containerId: string; expected?: number }) {
  const source = useMemo(() => containerSource(containerId), [containerId]);
  return (
    <StudioFileViewer
      source={source}
      title="Cell files"
      subtitle="Every file in this cell, packaged or not"
      expected={expected}
    />
  );
}

/** Read-only viewer for one authorized vault file before any scan or cell exists.
 * Inputs: root ID and relative file path from the vault tree. Reads the same file handlers as package views;
 * no catalog writes, source moves or discovery prerequisite. Archives expose their bounded member listing.
 */
export function StudioVaultFile({
  root,
  path,
  onClose,
  compact,
}: {
  root: string;
  path: string;
  onClose: () => void;
  compact?: boolean;
}) {
  const source = useMemo<ViewerSource>(() => {
    const rawUrl = (member: string, entry: string) =>
      `${STUDIO_API_BASE}/vault/raw?${new URLSearchParams({ root, path: member, entry })}`;
    return {
      key: ["studio", "vault-file", root, path],
      tree: (signal) => studioApi.vaultFileTree(root, path, signal),
      window: (member, entry, view, signal) =>
        studioGet<ViewerPreview>(`/vault/preview?${new URLSearchParams({ root, path: member, entry, view })}`, signal),
      preview: (member, entry, page, signal) =>
        studioApi.vaultPreview(root, member, entry, page, signal) as Promise<ViewerPreview>,
      raw: async (member, entry, signal) => {
        const response = await fetch(rawUrl(member, entry), { credentials: "same-origin", signal });
        if (!response.ok) {
          const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
          throw new StudioApiError(
            response.status,
            typeof body?.detail === "string" ? body.detail : `Vault file request failed (${response.status})`
          );
        }
        return response.blob();
      },
      rawUrl,
    };
  }, [root, path]);
  return (
    <StudioFileViewer
      source={source}
      title={path.split("/").at(-1) ?? path}
      subtitle={`${root}/${path}`}
      initialPath={path}
      onClose={onClose}
      compact={compact}
    />
  );
}
