// On-screen original media uses the SBV media presentation and the existing source stream.
// Byline: ChatGPT, 2026-10-18.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { attachmentKind } from "@/components/sbv/attachment-preview";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { originalMediaUrl, unitAssetsApi, type UnitAsset } from "@/lib/unit-assets-client";

/** Fetch metadata only when a card approaches the viewport; do not head every file.
 * Input: element visibility. Output: ref and readiness. Effects: local observer only.
 */
function useVisible() {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const target = ref.current;
    if (!target || visible) return;
    if (typeof IntersectionObserver === "undefined") {
      queueMicrotask(() => setVisible(true));
      return;
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { rootMargin: "200px" }
    );
    observer.observe(target);
    return () => observer.disconnect();
  }, [visible]);
  return { ref, visible };
}

/** Render original bytes without placing audio/video controls inside a button.
 * Inputs: inspected source URL and MIME type. Output: native media or an open link.
 * Effects: lazy source reads. Use for originals; derived SBV media keeps its own route.
 */
export function OriginalAssetMedia({
  url,
  name,
  type,
  onOpen,
}: {
  url: string;
  name: string;
  type: string;
  onOpen?: () => void;
}) {
  const [broken, setBroken] = useState(false);
  const kind = attachmentKind(type);
  if (broken)
    return (
      <div className="space-y-2 text-xs">
        <p role="status">This browser could not display the original.</p>
        <a className="underline" href={url} target="_blank" rel="noopener noreferrer">
          Open original file
        </a>
      </div>
    );
  if (kind === "image") {
    const image = (
      <img
        src={url}
        alt={name}
        loading="lazy"
        className="mx-auto max-h-[72dvh] max-w-full object-contain"
        onError={() => setBroken(true)}
      />
    );
    return onOpen ? (
      <button
        type="button"
        className="block max-h-80 w-full overflow-hidden"
        onClick={onOpen}
        aria-label={`Expand ${name}`}
      >
        {image}
      </button>
    ) : (
      image
    );
  }
  if (kind === "audio")
    return (
      <audio src={url} controls preload="none" className="w-full" aria-label={name} onError={() => setBroken(true)} />
    );
  if (kind === "video")
    return (
      <video
        src={url}
        controls
        playsInline
        preload="metadata"
        className="max-h-80 w-full"
        aria-label={name}
        onError={() => setBroken(true)}
      />
    );
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="block rounded-pw-control border px-3 py-2 text-xs underline"
    >
      Open {name}
    </a>
  );
}

/** Read a real original-file descriptor and retain missing or unresolved references.
 * Inputs: scoped preview endpoint, filename and native metadata. Output: media card
 * with complete expandable details. GET/HEAD only; no processing or embedding gate.
 */
export function UnitAssetPreview({
  href,
  name,
  metadata,
  sourceRef,
}: {
  href: string;
  name: string;
  metadata?: unknown;
  sourceRef?: string | null;
}) {
  const { ref, visible } = useVisible();
  const [expanded, setExpanded] = useState(false);
  const preview = useQuery({
    queryKey: ["unit-original-preview", href],
    queryFn: ({ signal }) => unitAssetsApi.preview(href, signal),
    enabled: visible,
    retry: false,
  });
  const descriptor = preview.data?.descriptor;
  const url = preview.data?.status === "available" ? originalMediaUrl(descriptor?.preview_url) : null;
  const title = descriptor?.name || name;
  return (
    <div
      ref={ref}
      className="min-w-0 space-y-2 rounded-pw-control border bg-pw-surface-tile/20 p-2"
      data-testid="unit-original-asset"
    >
      <div className="flex items-center justify-between gap-2">
        <p className="min-w-0 break-all text-xs font-medium">{title}</p>
        {url ? (
          <Button variant="ghost" size="sm" onClick={() => setExpanded(true)}>
            Expand
          </Button>
        ) : null}
      </div>
      {!visible || preview.isPending ? (
        <p className="text-[11px] text-pw-text-muted">Loading original-file preview…</p>
      ) : null}
      {preview.isError ? (
        <div className="text-xs" role="alert">
          <p>{preview.error.message}</p>
          <Button variant="ghost" size="sm" onClick={() => void preview.refetch()}>
            Retry file read
          </Button>
        </div>
      ) : null}
      {preview.data && preview.data.status !== "available" ? (
        <p className="text-xs" role="status">
          <strong>
            {preview.data.status === "missing"
              ? "Referenced file missing"
              : preview.data.status === "changed"
                ? "Original changed"
                : "Preview unresolved"}
          </strong>
          {preview.data.detail ? ` · ${preview.data.detail}` : ""}
          {preview.data.status === "changed" || preview.data.status === "unavailable" ? (
            <Button variant="ghost" size="sm" onClick={() => void preview.refetch()}>
              Retry original read
            </Button>
          ) : null}
        </p>
      ) : null}
      {url && descriptor ? (
        <OriginalAssetMedia
          key={url}
          url={url}
          name={title}
          type={descriptor.content_type}
          onOpen={() => setExpanded(true)}
        />
      ) : null}
      <details className="text-[11px] text-pw-text-muted">
        <summary className="cursor-pointer">Source and all metadata</summary>
        <p className="mt-2 break-all">{sourceRef || descriptor?.source_ref || "No original locator retained"}</p>
        {preview.data?.version_basis ? <p className="mt-2">{preview.data.version_basis}</p> : null}
        <pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap break-all">
          {JSON.stringify({ native: metadata ?? null, readback: preview.data ?? null }, null, 2)}
        </pre>
      </details>
      <Dialog open={expanded} onOpenChange={setExpanded}>
        <DialogContent className="max-h-[92dvh] overflow-auto sm:max-w-[85vw]">
          <DialogHeader>
            <DialogTitle>{title}</DialogTitle>
            <DialogDescription>Original file · source and message selection remain unchanged.</DialogDescription>
          </DialogHeader>
          {url && descriptor ? (
            <>
              <OriginalAssetMedia key={url} url={url} name={title} type={descriptor.content_type} />
              <a href={url} target="_blank" rel="noopener noreferrer" className="text-xs underline">
                Open original in a separate tab
              </a>
            </>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}

/** Render actual retained attachments inline in the existing SBV message bubble.
 * Inputs: record-linked occurrences and historical count. Output: media and any
 * unmatched count. Lazy reads only; missing descriptors are never invented.
 */
export function UnitMessageAssets({
  items = [],
  count,
  status,
}: {
  items?: UnitAsset[];
  count: number;
  status?: string;
}) {
  if (!items.length && !count && status !== "unavailable") return null;
  return (
    <div className="mt-2 space-y-2" aria-label="Message attachments">
      {items.map((item) => (
        <UnitAssetPreview
          key={item.id}
          href={item.preview_href}
          name={item.filename || "Attachment"}
          metadata={item}
          sourceRef={item.source_ref}
        />
      ))}
      {count > items.length ? (
        <p className="text-[11px]">
          {count - items.length} additional attachment reference(s) have no readable descriptor.
        </p>
      ) : null}
      {status === "no_lineage_readback" ? (
        <p className="text-[11px]">No raw-lineage readback was returned for this message.</p>
      ) : null}
      {status === "unavailable" ? (
        <p className="text-[11px]">Attachment lineage could not be read. The message remains available.</p>
      ) : null}
    </div>
  );
}
