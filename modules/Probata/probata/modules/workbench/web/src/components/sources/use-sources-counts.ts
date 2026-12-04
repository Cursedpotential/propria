/** Counts for the compact Sources card. Byline: Claude Code · Opus 5.5 · 2026-11-04; Container Studio only, 2026-11-09. */
import { useQuery } from "@tanstack/react-query";
import { studioApi, studioKeys } from "@/lib/studio-client";

/** Count cells and their files from the Cell Studio listing.
 * Inputs: none. Output: both counts, each `undefined` while loading and `null` when the read failed or no cell reports a
 * file count, plus the read error. Effects: `GET /api/studio/api/containers` (shared cache with the Intake mode). Read-only.
 * The retired intake unit catalog (`/api/unit-catalog`) is no longer read (owner, 2026-11-09: containers and packages replace it).
 */
export function useSourcesCounts(): {
  containers: number | null | undefined;
  files: number | null | undefined;
  error: Error | null;
} {
  const containers = useQuery({
    queryKey: studioKeys.containers(),
    queryFn: ({ signal }) => studioApi.containers(signal),
    staleTime: 30_000,
    retry: false,
  });
  const fileCounts = containers.data
    ?.map((container) => container.member_count)
    .filter((value): value is number => typeof value === "number" && Number.isFinite(value));
  return {
    containers: containers.isError ? null : containers.data?.length,
    files: containers.isError
      ? null
      : fileCounts === undefined
        ? undefined
        : fileCounts.length
          ? fileCounts.reduce((sum, value) => sum + value, 0)
          : null,
    error: containers.error,
  };
}
