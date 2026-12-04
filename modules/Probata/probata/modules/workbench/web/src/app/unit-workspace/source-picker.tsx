import { useInfiniteQuery } from "@tanstack/react-query";
import { listProfferProposalResources } from "@/lib/api-client";
import { AppLink } from "@/lib/router-compat";

/** Select a server-recorded source without inventing a unit or a successful processing result.
 * Inputs: none. Output: bounded existing source/attempt links with versions
 * and availability. Effects: authenticated paginated catalog GETs only. Original-file discovery
 * remains at Sources; existing processing dates are preserved and never presented as fresh runs.
 */
export function WorkspaceSourcePicker() {
  const query = useInfiniteQuery({
    queryKey: ["workspace-source-picker"],
    initialPageParam: "",
    queryFn: ({ pageParam, signal }) =>
      listProfferProposalResources("LIVE", { cursor: pageParam || undefined, limit: 25 }, signal),
    getNextPageParam: (page) => page.next_cursor || undefined,
    retry: false,
    maxPages: 4,
  });
  const items = query.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <div className="space-y-3 p-4" aria-label="Select source package">
      <p>
        Choose an existing processed source, or{" "}
        <AppLink className="underline" href="/sources">
          browse original files
        </AppLink>
        . Processing dates and missing chunks remain visible.
      </p>
      {query.isPending && <p role="status">Reading existing sources…</p>}
      {query.isError && (
        <div role="alert">
          <p>{query.error.message}</p>
          <button className="pw-button" onClick={() => void query.refetch()}>
            Retry source list
          </button>
        </div>
      )}
      <ul className="space-y-3">
        {items.map((item) => (
          <li key={item.preview_handle} className="rounded-pw-control border border-pw-border-subtle p-3">
            <AppLink
              className="block break-all underline"
              href={`/workspace?${new URLSearchParams({ package: item.preview_handle, source_version: item.source_version_ref ?? "" })}`}
            >
              {item.source_ref}
            </AppLink>
            <p className="break-all text-sm">Version: {item.source_version_ref ?? "Unresolved"}</p>
            <p className="text-sm">
              Processed: {item.created_at} · {item.lifecycle} ·{" "}
              {item.chunk_preview_available
                ? `${item.chunk_count ?? "Unknown"} recorded chunks`
                : "No available chunk preview"}
            </p>
          </li>
        ))}
      </ul>
      {query.isSuccess && !items.length && (
        <p>No processed sources were returned. Original files remain available in Sources.</p>
      )}
      {query.hasNextPage && (
        <button className="pw-button" disabled={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>
          {query.isFetchingNextPage ? "Reading…" : "More sources"}
        </button>
      )}
    </div>
  );
}
