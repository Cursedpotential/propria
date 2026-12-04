import { useMemo } from "react";
import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { AppLink, useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { ChunkResults } from "@/platform-ui/donors/ragflow/chunk-results";
import { readWorkspaceChunks } from "./chunk-data";
import { isHumanPreviewHandle } from "@/lib/human-context";

/** Read retained chunks for the URL's exact selected package through the existing authenticated reader.
 * Inputs: package handle and optional source version in the Workspace URL. Output: actual paged
 * chunks, complete source references, or explicit unavailable/error state. Effects: abortable GETs
 * and URL selection only; never starts processing, mutates originals or substitutes another source.
 */
export function WorkspaceChunkReader({ handle }: { handle: string }) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const client = useQueryClient();
  const queryKey = ["workspace-chunks", handle];
  const query = useInfiniteQuery({
    queryKey,
    initialPageParam: "",
    queryFn: ({ pageParam, signal }) => readWorkspaceChunks(handle, pageParam, signal),
    getNextPageParam: (page) => page.next_cursor || undefined,
    maxPages: 4,
    retry: false,
    refetchOnWindowFocus: false,
  });
  const pages = query.data?.pages;
  const snapshot = pages?.at(-1);
  const expectedVersion = params.get("source_version");
  const first = pages?.[0];
  const mismatch = Boolean(
    first &&
    ((expectedVersion && first.source_version_ref !== expectedVersion) ||
      pages?.some(
        (page) =>
          page.source_version_ref !== first.source_version_ref ||
          page.source_ref !== first.source_ref ||
          page.revision !== first.revision
      ))
  );
  const items = useMemo(
    () => [...new Map((pages ?? []).flatMap((page) => page.items).map((item) => [item.id, item])).values()],
    [pages]
  );
  const selected = params.get("chunk");
  const section = snapshot?.sections.find((entry) => entry.id === "chunks");
  const readParams = new URLSearchParams({
    [isHumanPreviewHandle(handle) ? "package" : "resource"]: handle,
    section: "chunks",
  });
  return (
    <div className="min-w-0 space-y-3 p-4" aria-label="Selected source chunks">
      <div className="flex flex-wrap gap-3">
        <AppLink className="underline" href="/workspace">
          Choose another source
        </AppLink>
        <AppLink className="underline" href={`/read?${readParams}`}>
          Open source package
        </AppLink>
        <button
          className="pw-button"
          disabled={query.isFetching}
          onClick={() => void client.resetQueries({ queryKey, exact: true })}
        >
          Reload chunks
        </button>
      </div>
      {query.isPending && <p role="status">Reading selected source chunks…</p>}
      {query.isError && (
        <div role="alert">
          <p>{query.error.message}</p>
          <p>The selected source is retained. No other source or historical output was substituted.</p>
        </div>
      )}
      {mismatch && (
        <p role="alert">
          The reader returned a different source version. Reopen the selected source before reading chunks.
        </p>
      )}
      {snapshot && !mismatch && (
        <>
          <dl className="space-y-1 break-all text-sm">
            <dt>Source</dt>
            <dd>{snapshot.source_ref || "Original locator unavailable"}</dd>
            <dt>Source version</dt>
            <dd>{snapshot.source_version_ref}</dd>
            <dt>Reader revision</dt>
            <dd>{snapshot.revision}</dd>
          </dl>
          <p className="text-sm">
            {items.length} loaded chunks{typeof section?.count === "number" ? ` of ${section.count} recorded` : ""}.
            Retained reader output; this view does not certify fresh processing.
          </p>
          {Boolean(query.data?.pageParams[0]) && (
            <p>Earlier pages were unloaded to keep this view bounded. Reload chunks to return to the first page.</p>
          )}
          {!section?.available && (
            <p role="status">{section?.reason ?? "No chunk output is available for this selected source."}</p>
          )}
          {section?.available && !items.length && (
            <p role="status">The reader returned no chunks for this source version.</p>
          )}
          {items.length > 0 && (
            <ChunkResults
              items={items}
              selectedId={selected}
              onSelect={(id) => {
                const next = new URLSearchParams(params);
                next.set("chunk", id);
                next.set("source_version", snapshot.source_version_ref);
                void navigate.replace(`/workspace?${next}`);
              }}
            />
          )}
          {query.hasNextPage && (
            <button
              className="pw-button"
              disabled={query.isFetchingNextPage}
              onClick={() => void query.fetchNextPage()}
            >
              {query.isFetchingNextPage ? "Reading next page…" : "Load next chunk page"}
            </button>
          )}
        </>
      )}
    </div>
  );
}
