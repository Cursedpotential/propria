// File membership and per-message references remain distinct, linked views.
// Byline: ChatGPT, 2026-10-18.
import { useInfiniteQuery } from "@tanstack/react-query";
import { FileText, Folder } from "lucide-react";
import { ErrorBox, Loading } from "@/components/mobile/mobile-ui";
import { Button } from "@/components/ui/button";
import { UnitAssetPreview } from "@/components/read/unit-asset-preview";
import { unitAssetsApi } from "@/lib/unit-assets-client";
import { useState } from "react";

/** Show actual original members, including unimported parts, without losing unit scope.
 * Inputs: unit ID and nested folder state. Output: original-file tree/list and
 * on-demand previews. Read-only object listing; does not parse or auto-import files.
 */
export function UnitOriginalFiles({
  sourceId,
  folder = "",
  onFolder,
  compact = false,
}: {
  sourceId: string;
  folder?: string;
  onFolder: (folder: string) => void;
  compact?: boolean;
}) {
  const query = useInfiniteQuery({
    queryKey: ["unit-original-files", sourceId, folder],
    queryFn: ({ pageParam, signal }) => unitAssetsApi.files(sourceId, folder, pageParam, signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    retry: false,
  });
  const [opened, setOpened] = useState<string | null>(null);
  const pages = query.data?.pages ?? [];
  const head = pages[0];
  const files = pages.flatMap((page) => page.items);
  const folders = pages.flatMap((page) => page.folders);
  return (
    <section aria-label="Original unit files" className="space-y-2 p-3" data-testid="unit-original-files">
      <h3 className="text-xs font-semibold">Original files &amp; folders</h3>
      <p className="text-[11px] text-pw-text-muted">
        Includes files not yet imported. This list is independent of message search.
      </p>
      {folder ? (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => onFolder(folder.replace(/\/$/, "").split("/").slice(0, -1).join("/"))}
        >
          Up one folder
        </Button>
      ) : null}
      {folder ? <p className="break-all text-[11px]">{folder}</p> : null}
      {query.isPending ? <Loading /> : null}
      {query.isError ? <ErrorBox error={query.error} onRetry={() => void query.refetch()} /> : null}
      <ul className="space-y-2">
        {folders.map((item) => (
          <li key={item.source_ref}>
            <button
              type="button"
              className="flex w-full items-center gap-2 rounded-pw-control p-2 text-left text-xs hover:bg-pw-surface-hover"
              onClick={() => onFolder(item.folder)}
            >
              <Folder className="size-4 shrink-0" />
              <span className="break-all">{item.name}</span>
            </button>
          </li>
        ))}
        {files.map((file) => (
          <li key={file.source_ref} className="rounded-pw-control border">
            <button
              type="button"
              className="flex w-full items-start gap-2 p-2 text-left text-xs hover:bg-pw-surface-hover"
              aria-expanded={opened === file.source_ref}
              onClick={() => setOpened((current) => (current === file.source_ref ? null : file.source_ref))}
            >
              <FileText className="size-4 shrink-0 text-pw-text-muted" />
              <span className="min-w-0">
                <span className="block break-all font-medium">{file.name}</span>
                <span className="mt-1 block text-[10px] text-pw-text-muted">
                  {file.import_state === "registered" ? "Imported source registered" : "Not imported"}
                  {file.byte_length !== null ? ` · ${file.byte_length.toLocaleString()} bytes` : ""}
                </span>
              </span>
            </button>
            {opened === file.source_ref ? (
              <div className="p-2 pt-0">
                <UnitAssetPreview
                  href={file.preview_href}
                  name={file.name}
                  sourceRef={file.source_ref}
                  metadata={file}
                />
              </div>
            ) : null}
          </li>
        ))}
      </ul>
      {head && !files.length && !folders.length ? (
        <p className="text-xs text-pw-text-muted">No objects were returned for this folder.</p>
      ) : null}
      {query.hasNextPage ? (
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="w-full"
          disabled={query.isFetchingNextPage}
          onClick={() => void query.fetchNextPage()}
        >
          {query.isFetchingNextPage ? "Loading files…" : "Load more original files"}
        </Button>
      ) : null}
      {head ? (
        <details className="text-[11px] text-pw-text-muted">
          <summary className="cursor-pointer">Membership and readback</summary>
          <p className="mt-2 break-all">{head.directory_ref || "Single original source"}</p>
          <p className="mt-1">
            {files.length} files and {folders.length} folders loaded
            {query.hasNextPage ? " · more pages available" : " in this folder"}.
          </p>
          <p className="mt-1">{head.coverage}</p>
          {head.ancestor_units.map((mark) => (
            <p key={mark.unit_root} className="mt-2 break-all">
              Atomic ancestor: {mark.label || mark.unit_type} · {mark.unit_root}
            </p>
          ))}
          {head.unit_marks_status !== "available" ? (
            <p className="mt-2">Saved atomic-unit ancestry could not be read.</p>
          ) : null}
          {!compact ? <p className="mt-2">Read at {head.read_at}</p> : null}
        </details>
      ) : null}
    </section>
  );
}

/** Browse attachments over the full unit generation set, not loaded chat pages.
 * Inputs: unit/member/thread and record selection callback. Output: actual
 * reference gallery with original media. Lazy reads only; selecting returns to PG.
 */
export function UnitAttachmentGallery({
  sourceId,
  threadId,
  memberId,
  generation,
  onRecord,
}: {
  sourceId: string;
  threadId: string | null;
  memberId: string | null;
  generation: string;
  onRecord: (recordId: string) => void;
}) {
  const query = useInfiniteQuery({
    queryKey: ["unit-attachment-gallery", sourceId, threadId, memberId, generation],
    queryFn: async ({ pageParam, signal }) => {
      const result = await unitAssetsApi.gallery(sourceId, threadId, memberId, pageParam, signal);
      if (result.generation_signature !== generation)
        throw new Error("Unit generations changed. Refresh the unit to continue.");
      return result;
    },
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    retry: false,
  });
  const items = query.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <section className="space-y-3 p-3" aria-label="Unit attachment gallery" data-testid="unit-attachment-gallery">
      <div>
        <h3 className="text-sm font-semibold">Referenced attachments</h3>
        <p className="mt-1 text-xs text-pw-text-muted">
          All retained references in the selected unit/member, independently of the message text filter. {items.length}{" "}
          loaded.
        </p>
      </div>
      {query.isPending ? <Loading /> : null}
      {query.isError ? <ErrorBox error={query.error} onRetry={() => void query.refetch()} /> : null}
      <div className="grid items-start gap-3 xl:grid-cols-2">
        {items.map((item) => (
          <div key={`${item.record_id}:${item.id}`} className="min-w-0 space-y-1">
            <UnitAssetPreview
              href={item.preview_href}
              name={item.filename || "Attachment"}
              metadata={item}
              sourceRef={item.source_ref}
            />
            <button
              type="button"
              className="rounded-pw-control px-2 py-1 text-xs underline"
              onClick={() => onRecord(item.record_id)}
            >
              Inspect source message
            </button>
          </div>
        ))}
      </div>
      {query.data && !items.length ? (
        <p className="text-xs text-pw-text-muted">
          No retained attachment descriptors were returned. Original files may still be present; browse the unit’s
          original folders.
        </p>
      ) : null}
      {query.hasNextPage ? (
        <Button
          type="button"
          variant="outline"
          className="w-full"
          disabled={query.isFetchingNextPage}
          onClick={() => void query.fetchNextPage()}
        >
          {query.isFetchingNextPage ? "Loading…" : "Load more attachment references"}
        </Button>
      ) : null}
      {query.data ? (
        <details className="text-xs text-pw-text-muted">
          <summary className="cursor-pointer">Gallery coverage</summary>
          <p className="mt-2">{query.data.pages[0].coverage}</p>
        </details>
      ) : null}
    </section>
  );
}
