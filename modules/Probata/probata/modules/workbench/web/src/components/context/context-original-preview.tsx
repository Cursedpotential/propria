import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { SourceMessagePreview } from "@/components/sbv/source-message-preview";
import { Button } from "@/components/ui/button";
import { getProfferSourceVersion, listProfferSources } from "@/lib/api-client";
import { contextOriginalUrl, type ContextSelection, type ContextSourceVersion } from "@/lib/context-reader-client";

const excerptBytes = 100_000;

function field(value: unknown): string {
  return typeof value === "string" ? value : "";
}

export function sourceFilename(source: ContextSourceVersion) {
  return (
    field(source.metadata.filename) ||
    field(source.metadata.path).split("/").at(-1) ||
    source.source_ref.split("/").at(-1) ||
    "Original file"
  );
}

async function resolveMessagePreview(source: ContextSourceVersion, signal: AbortSignal) {
  const length = source.metadata.byte_length;
  const version = source.provider_version_id;
  if (
    typeof length !== "number" ||
    !Number.isSafeInteger(length) ||
    length <= 0 ||
    !version ||
    version.toLowerCase() === "null"
  ) {
    throw new Error("This backup has no exact storage version and size for message preview.");
  }
  const listing = await listProfferSources({ mode: "LIVE", pageSize: 1, signal });
  const root = listing.available_roots
    .filter((candidate) => source.source_ref.startsWith(candidate.root_ref))
    .sort((a, b) => b.root_ref.length - a.root_ref.length)[0];
  const encodedKey = root && source.source_ref.slice(root.root_ref.length);
  if (!root || !encodedKey) throw new Error("This backup is outside the available source roots.");
  const key = decodeURIComponent(encodedKey);
  const resolved = await getProfferSourceVersion(
    {
      source_ref: root.root_ref + key,
      key,
      etag: field(source.metadata.etag) || null,
      byte_length: length,
    },
    root.root_id,
    signal,
    version
  );
  if (!resolved.etag) throw new Error("The provider did not verify the selected backup.");
  return { ...resolved, root_id: root.root_id, key };
}

async function readExcerpt(
  selection: ContextSelection,
  source: ContextSourceVersion,
  edge: "head" | "tail",
  signal: AbortSignal
) {
  const response = await fetch(contextOriginalUrl(selection), {
    credentials: "same-origin",
    signal,
    headers: { Range: edge === "head" ? `bytes=0-${excerptBytes - 1}` : `bytes=-${excerptBytes}` },
  });
  const range = /^bytes (\d+)-(\d+)\/(\d+)$/.exec(response.headers.get("Content-Range") ?? "");
  const expectedSize = source.metadata.byte_length;
  const expectedETag = field(source.metadata.etag);
  const version = source.provider_version_id;
  const [start, end, total] = range ? range.slice(1).map(Number) : [];
  const count = end - start + 1;
  const expectedStart = edge === "head" ? 0 : Math.max(0, total - excerptBytes);
  if (
    response.status !== 206 ||
    !range ||
    !Number.isSafeInteger(total) ||
    start !== expectedStart ||
    end !== Math.min(total - 1, start + excerptBytes - 1) ||
    count <= 0 ||
    response.headers.get("Content-Length") !== String(count) ||
    (typeof expectedSize === "number" && total !== expectedSize) ||
    (version && version !== "null" && response.headers.get("x-amz-version-id") !== version) ||
    (expectedETag && response.headers.get("ETag")?.replace(/^"|"$/g, "") !== expectedETag.replace(/^"|"$/g, ""))
  ) {
    await response.body?.cancel();
    throw new Error(
      response.status === 416 && expectedSize === 0
        ? "The original file is empty."
        : "The selected original could not be verified for this preview."
    );
  }
  const bytes = await response.arrayBuffer();
  if (bytes.byteLength !== count) throw new Error("The original preview was incomplete.");
  return { text: new TextDecoder().decode(bytes), start, end, total };
}

export function ContextOriginalPreview({
  selection,
  source,
  parserId,
}: {
  selection: ContextSelection;
  source: ContextSourceVersion;
  parserId?: string;
}) {
  const filename = sourceFilename(source);
  const mime = field(source.metadata.media_type || source.metadata.mime_type).toLowerCase();
  const extension = filename.match(/\.([a-z0-9]+)$/i)?.[1]?.toLowerCase();
  const xmlMessages = /sbv/i.test(parserId || "") || (extension === "xml" && source.source_kind === "human_messaging");
  const textSource =
    mime.startsWith("text/") ||
    /(?:json|xml)/.test(mime) ||
    /^(txt|csv|tsv|md|json|jsonl|xml|log)$/.test(extension ?? "");
  const [view, setView] = useState<"messages" | "head" | "tail">("messages");
  const excerptEdge = view === "tail" ? "tail" : "head";
  const showMessages = xmlMessages && view === "messages";
  const mediaKind = mime.split("/")[0];
  const url = contextOriginalUrl(selection);
  const pinned = useQuery({
    queryKey: ["context-reader", selection, "sbv-source"],
    queryFn: ({ signal }) => resolveMessagePreview(source, signal),
    enabled: showMessages,
    retry: false,
    gcTime: 0,
  });
  const excerpt = useQuery({
    queryKey: ["context-reader", selection, "original-excerpt", excerptEdge],
    queryFn: ({ signal }) => readExcerpt(selection, source, excerptEdge, signal),
    enabled: !showMessages && (textSource || xmlMessages),
    retry: false,
    gcTime: 0,
  });
  const archiveMember = field(source.metadata.archive_member) || field(source.metadata.archive_entry);
  return (
    <section
      className="grid min-w-0 content-start gap-3 rounded-pw-control border bg-pw-surface p-4"
      aria-label="Original file preview"
    >
      <header className="space-y-1">
        <h3 className="text-sm font-semibold">Original file</h3>
        <p className="break-words font-medium">{filename}</p>
        <p className="text-xs text-pw-text-muted">
          {xmlMessages
            ? "SMS Backup & Restore XML"
            : extension
              ? extension.toUpperCase()
              : mime || "Format unavailable"}
          {archiveMember && ` · Archive member ${archiveMember}`}
        </p>
      </header>
      {(xmlMessages || textSource) && (
        <div className="flex flex-wrap gap-2" role="group" aria-label="Original file preview mode">
          {xmlMessages && (
            <Button
              size="sm"
              variant={showMessages ? "default" : "outline"}
              aria-pressed={showMessages}
              onClick={() => setView("messages")}
            >
              Messages
            </Button>
          )}
          <Button
            size="sm"
            variant={!showMessages && excerptEdge === "head" ? "default" : "outline"}
            aria-pressed={!showMessages && excerptEdge === "head"}
            onClick={() => setView("head")}
          >
            Head
          </Button>
          <Button
            size="sm"
            variant={view === "tail" ? "default" : "outline"}
            aria-pressed={view === "tail"}
            onClick={() => setView("tail")}
          >
            Tail
          </Button>
        </div>
      )}
      {showMessages ? (
        <>
          {pinned.isPending && <p role="status">Verifying the backup version…</p>}
          {pinned.isError && (
            <div role="alert" className="space-y-2">
              <p>{pinned.error.message}</p>
              <Button size="sm" variant="outline" onClick={() => void pinned.refetch()}>
                Retry original preview
              </Button>
            </div>
          )}
          {pinned.data && <SourceMessagePreview selection={pinned.data} />}
        </>
      ) : textSource || xmlMessages ? (
        <>
          {excerpt.isPending && <p role="status">Reading original file excerpt…</p>}
          {excerpt.isError && (
            <div role="alert" className="space-y-2">
              <p>{excerpt.error.message}</p>
              <Button size="sm" variant="outline" onClick={() => void excerpt.refetch()}>
                Retry excerpt
              </Button>
            </div>
          )}
          {excerpt.data && (
            <>
              <p className="text-xs text-pw-text-muted">
                Bytes {excerpt.data.start + 1}–{excerpt.data.end + 1} of {excerpt.data.total.toLocaleString()}
              </p>
              <pre className="max-h-[55dvh] overflow-auto whitespace-pre-wrap break-words rounded-pw-control bg-pw-surface-tile p-3 text-xs">
                {excerpt.data.text}
              </pre>
            </>
          )}
        </>
      ) : mime === "application/pdf" || extension === "pdf" ? (
        <iframe className="h-[60dvh] w-full rounded-pw-control border" title={filename} src={url} />
      ) : mediaKind === "image" ? (
        <img src={url} alt={filename} className="max-h-[55dvh] object-contain" />
      ) : mediaKind === "audio" ? (
        <audio src={url} controls preload="none" />
      ) : mediaKind === "video" ? (
        <video src={url} controls preload="none" className="max-h-[55dvh]" />
      ) : (
        <p className="text-sm text-pw-text-muted">Use Open original file to read this format.</p>
      )}
    </section>
  );
}
