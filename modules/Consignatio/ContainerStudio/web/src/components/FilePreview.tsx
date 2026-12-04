import { useMemo, useState, useSyncExternalStore } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle, ChevronLeft, ChevronRight, FileQuestion, LoaderCircle } from "lucide-react";
import { api, ApiError, packageRawUrl } from "../api";
import { apiFetch, inDesktop } from "../transport";
import type { PackageFile, TextPreview } from "../types";
import { formatSize, typeLabel } from "./PackageFileTree";

/** State the API's refusal plainly: 413 says how large, 403 that the path is outside the authorized roots, 404 that it is gone. */
function PreviewError({ error }: { error: unknown }) {
  const status = error instanceof ApiError ? error.status : 0;
  const detail = error instanceof Error ? error.message : "The preview could not be loaded.";
  const title =
    status === 413
      ? "Too large to preview"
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
      <LoaderCircle size={18} className="spin" aria-hidden="true" />
      <span>Loading preview…</span>
    </div>
  );
}

function prettyJson(name: string, preview: TextPreview): string | null {
  if (preview.pages !== 1 || !/\.json$/i.test(name)) return null;
  try {
    return JSON.stringify(JSON.parse(preview.text), null, 2);
  } catch {
    return null;
  }
}

/** Object URL for a blob, created on subscribe and revoked on unsubscribe, so React StrictMode's remount gets a fresh URL. */
function useObjectUrl(blob: Blob | undefined): string | null {
  const store = useMemo(() => {
    const held: { url: string | null } = { url: null };
    return {
      subscribe: (onChange: () => void) => {
        if (blob && held.url === null) {
          held.url = URL.createObjectURL(blob);
          onChange();
        }
        return () => {
          if (held.url !== null) {
            URL.revokeObjectURL(held.url);
            held.url = null;
          }
        };
      },
      getSnapshot: () => held.url,
    };
  }, [blob]);
  return useSyncExternalStore(store.subscribe, store.getSnapshot, () => null);
}

/** Fetch raw bytes into an object URL (revoked on change); used where an element cannot report an HTTP error itself. */
function useBlobUrl(packageId: string, file: PackageFile, enabled: boolean) {
  const q = useQuery({
    queryKey: ["package-raw", packageId, file.member, file.entry],
    queryFn: () => api.packageRaw(packageId, file.member, file.entry),
    enabled,
    staleTime: 60_000,
    gcTime: 30_000,
    retry: false,
  });
  const url = useObjectUrl(q.data);
  return { url, error: q.error, pending: enabled && (q.isPending || (!!q.data && !url)) };
}

/** Audio and video stream straight from the API in the browser (range reads); on a load error the HTTP detail is fetched to show. */
function MediaPreview({ packageId, file }: { packageId: string; file: PackageFile }) {
  const desktop = inDesktop();
  const blob = useBlobUrl(packageId, file, desktop);
  const [error, setError] = useState<unknown>(null);
  const direct = packageRawUrl(packageId, file.member, file.entry);
  const onError = () => {
    const probe = new AbortController();
    void apiFetch(direct, { headers: { Range: "bytes=0-0" }, signal: probe.signal })
      .then(async (res) => {
        if (res.ok) {
          probe.abort();
          setError(new Error("This browser cannot play this file format. The original is unchanged."));
          return;
        }
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        setError(new ApiError(res.status, body.detail || `Request failed (${res.status})`));
      })
      .catch((e) => setError(e));
  };
  if (error || blob.error) return <PreviewError error={error || blob.error} />;
  if (desktop && !blob.url) return <Pending />;
  const src = desktop ? blob.url! : direct;
  return file.kind === "audio" ? (
    <div className="pv-media">
      <audio controls preload="metadata" src={src} onError={onError} aria-label={"Audio: " + file.path} />
    </div>
  ) : (
    <div className="pv-media">
      <video controls preload="metadata" src={src} onError={onError} aria-label={"Video: " + file.path} />
    </div>
  );
}

function BlobPreview({ packageId, file }: { packageId: string; file: PackageFile }) {
  const { url, error, pending } = useBlobUrl(packageId, file, true);
  const name = file.path.split("/").at(-1) ?? file.path;
  if (error) return <PreviewError error={error} />;
  if (pending || !url) return <Pending />;
  if (file.kind === "image")
    return (
      <div className="pv-image">
        <img src={url} alt={name} />
      </div>
    );
  return <iframe className="pv-frame" src={url} title={"PDF: " + name} />;
}

/** Preview pane for one package file: header with type, size, B2 version and paging, then a body chosen by kind. */
export function FilePreview({ packageId, file }: { packageId: string; file: PackageFile | null }) {
  const [page, setPage] = useState(1);
  const paged = !!file && (file.kind === "text" || file.kind === "html");
  const text = useQuery({
    queryKey: ["package-preview", packageId, file?.member, file?.entry, page],
    enabled: paged,
    queryFn: () => api.packagePreview(packageId, file!.member, file!.entry, page),
    staleTime: 60_000,
    retry: false,
    placeholderData: (prev) => prev,
  });
  const name = file ? (file.path.split("/").at(-1) ?? file.path) : "";
  const data = paged && text.data && text.data.page === page ? text.data : undefined;
  const pretty = useMemo(() => (data ? prettyJson(name, data) : null), [data, name]);
  if (!file)
    return (
      <section className="pv-preview" aria-label="Preview">
        <div className="pv-message pv-placeholder">
          <FileQuestion size={22} aria-hidden="true" />
          <span>Select a file to preview it.</span>
        </div>
      </section>
    );
  const pages = data?.pages ?? 0;
  const meta = [
    typeLabel(file),
    formatSize(file.size ?? data?.size),
    file.version ? `B2 version ${file.version.slice(0, 10)}` : null,
    pages > 1 ? `page ${page} of ${pages.toLocaleString()}` : null,
  ]
    .filter(Boolean)
    .join(" · ");
  let body;
  if (paged) {
    if (text.error) body = <PreviewError error={text.error} />;
    else if (!data) body = <Pending />;
    else if (file.kind === "html")
      body = <iframe className="pv-frame pv-html" sandbox="" srcDoc={data.text} title={"HTML: " + name} />;
    else body = <pre className="pv-text">{pretty ?? data.text}</pre>;
  } else if (file.kind === "image" || file.kind === "pdf") body = <BlobPreview packageId={packageId} file={file} />;
  else if (file.kind === "audio" || file.kind === "video") body = <MediaPreview packageId={packageId} file={file} />;
  else
    body = (
      <div className="pv-message pv-placeholder">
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
        {pages > 1 && (
          <div className="pv-pager">
            <button
              type="button"
              className="secondary-action"
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
              aria-label="Previous page"
            >
              <ChevronLeft size={15} aria-hidden="true" /> Prev
            </button>
            <button
              type="button"
              className="secondary-action"
              disabled={page >= pages}
              onClick={() => setPage(page + 1)}
              aria-label="Next page"
            >
              Next <ChevronRight size={15} aria-hidden="true" />
            </button>
          </div>
        )}
      </header>
      <div className="pv-body">{body}</div>
    </section>
  );
}
