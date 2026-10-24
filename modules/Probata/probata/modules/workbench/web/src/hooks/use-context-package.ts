import { useInfiniteQuery, useQueryClient } from "@tanstack/react-query";
import { getContextPackage } from "@/lib/context-package-client";

/** Load one source-bound package section with at most four retained pages.
 * Inputs: native handle and section. Output: abortable page query and reset.
 * Effects: bounded GET only; pick for package inspection without review writers.
 */
export function useContextPackage(handle: string, section: string) {
  const client = useQueryClient();
  const queryKey = ["context-package", handle, section];
  const query = useInfiniteQuery({ queryKey, initialPageParam: "", queryFn: ({ pageParam, signal }) => getContextPackage(handle, section, pageParam, signal), getNextPageParam: (page) => page.next_cursor || undefined, maxPages: 4, gcTime: 60000, enabled: Boolean(handle), retry: false, refetchOnWindowFocus: false });
  return { ...query, restart: () => client.resetQueries({ queryKey, exact: true }) };
}
