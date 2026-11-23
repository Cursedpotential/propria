/** Name package files by where they sit inside their container, not by where the scan first found them.
 * Matt, 2026-11-23 16:13 EST: "this is stil wrong it copied the parent folders". In B2 the file is at the container's top
 * level (`export_2025-12-20_hash.zip`); the review rows showed the scan path (`chatgpt/_TO_SORT/...`). The container path
 * is the membership API's `container_relative_path`, joined on package id plus the member's source path.
 * Inputs: container ids. Output: a lookup returning the in-container path, or the file name when membership has no row.
 * Effects: GET membership pages only, cached a minute. Claude Code · Opus 5.5 · 2026-11-23.
 */
import { useQueries } from "@tanstack/react-query";
import { membershipApi, type MembershipEntry } from "@/lib/studio-membership-client";
import { fileName } from "./review-time";

async function allEntries(containerId: string, signal: AbortSignal): Promise<MembershipEntry[]> {
  const entries: MembershipEntry[] = [];
  let after: string | undefined;
  for (let page = 0; page < 20; page++) {
    const result = await membershipApi.membership(containerId, { after, limit: 500 }, signal);
    entries.push(...result.entries);
    if (!result.next_cursor) break;
    after = result.next_cursor;
  }
  return entries;
}

/** Whether a membership entry is this member: same package, and the scan path matches the entry's source locator. */
function sameMember(entry: MembershipEntry, packageId: string, path: string): boolean {
  if (entry.package_id !== packageId) return false;
  const locator = decodeURIComponent(entry.source.source_locator ?? "");
  return locator === path || locator.endsWith("/" + path) || path.endsWith("/" + locator);
}

export function useContainerPaths(containerIds: string[]) {
  const ids = [...new Set(containerIds.filter(Boolean))];
  const reads = useQueries({ queries: ids.map(id => ({
    queryKey: ["studio", "membership-paths", id],
    queryFn: ({ signal }: { signal: AbortSignal }) => allEntries(id, signal),
    staleTime: 60_000, retry: false,
  })) });
  const entries = reads.flatMap(read => read.data ?? []);
  /** The member's path inside its container; the file name until membership answers. */
  return (packageId: string, path: string): string => {
    const entry = entries.find(item => sameMember(item, packageId, path));
    return entry?.container_relative_path || fileName(path);
  };
}
