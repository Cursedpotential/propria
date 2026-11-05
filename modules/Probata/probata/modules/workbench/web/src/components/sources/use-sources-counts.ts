/** Counts for the compact Sources card. Byline: Claude Code · Opus 5.5 · 2026-11-04 */
import { useQuery } from "@tanstack/react-query";
import { listCatalogUnits, PLATFORM_CATALOG_KEY } from "@/lib/platform-catalog-client";
import { studioApi, studioKeys } from "@/lib/studio-client";

/** Query key for the catalog's accepted-unit total (under the catalog root, so live catalog events refresh it). */
export const catalogTotalKey = () => [...PLATFORM_CATALOG_KEY, "total"] as const;

/** Count proposed containers and accepted units for the compact card.
 * Inputs: none. Output: both counts, each `undefined` while loading and `null` when its read failed. Effects: `GET /api/studio/api/containers`
 * (shared cache with the Intake mode) and one `GET /api/unit-catalog?limit=1` for the total. Read-only.
 */
export function useSourcesCounts(): { proposed: number | null | undefined; accepted: number | null | undefined } {
  const containers = useQuery({ queryKey: studioKeys.containers(), queryFn: ({ signal }) => studioApi.containers(signal), staleTime: 30_000 });
  const accepted = useQuery({ queryKey: catalogTotalKey(), queryFn: ({ signal }) => listCatalogUnits({ limit: 1 }, signal).then((page) => page.total), staleTime: 30_000 });
  return {
    proposed: containers.isError ? null : containers.data?.length,
    accepted: accepted.isError ? null : accepted.data,
  };
}
