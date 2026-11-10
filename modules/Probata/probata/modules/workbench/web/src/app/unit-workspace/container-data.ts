/** Container Studio reads behind the Workspace overview: the containers a person created and one container's packages and files.
 * A container exists only when a person creates one; detector output is a candidate and is never listed here.
 * The Workspace selects a container with the `container` URL parameter (Container Studio's route id, `unit_id` on the wire).
 * Every read goes through `studioApi` (same origin, `/api/studio/api/*`), sharing its TanStack Query keys with the Sources
 * Intake mode, so live `cs_*` events refresh both. Reads only; nothing here writes.
 * Byline: Claude Code · Opus 5.5 · 2026-11-09; created containers only (chunk C1), Claude Code · Sonnet · 2026-11-09.
 */
import { useQuery } from "@tanstack/react-query";
import { StudioApiError, studioApi, studioKeys, type StudioContainerView, type StudioPackage } from "@/lib/studio-client";
import { containerLabel } from "@/components/studio/studio-adapter";

export { containerLabel };

/** URL parameter naming the container the Workspace overview is bound to. */
export const CONTAINER_PARAM = "container";

/** Read the selected container id from the Workspace URL; empty when none is selected. */
export function selectedContainerId(params: URLSearchParams): string { return params.get(CONTAINER_PARAM)?.trim() || ""; }

/** List the containers a person created, with their package and file counts.
 * Inputs: none. Output: the TanStack query over `GET /api/studio/api/listing/containers` (empty until one is created).
 * Effects: one read, cached 30 s, no retry, so a failing backend shows its error at once instead of a spinner.
 */
export function useCreatedContainers() {
  return useQuery({ queryKey: studioKeys.listing(), queryFn: ({ signal }) => studioApi.containerListing(signal), staleTime: 30_000, retry: false });
}

/** Read one created container with its packages and findings.
 * Inputs: the container's route id (empty disables the read). Output: the query over `GET /containers/{id}/view`.
 * Effects: one read, cached 30 s, no retry. A detector row answers 404: it is a candidate, not a container.
 */
export function useStudioContainerView(id: string) {
  return useQuery<StudioContainerView>({
    queryKey: studioKeys.containerView(id), queryFn: ({ signal }) => studioApi.containerView(id, signal),
    enabled: !!id, staleTime: 30_000, retry: false,
  });
}

/** The name a person reads for a package: its group key, then its kind, then its id. */
export function packageLabel(pkg: StudioPackage): string {
  return pkg.group_key?.trim() || pkg.kind?.trim() || pkg.unit_id;
}

/** Explain a failed Container Studio read in one sentence that names the service, the status and the server's own detail. */
export function studioErrorText(error: unknown): string {
  if (error instanceof StudioApiError) return `Container Studio returned ${error.status}: ${error.message}`;
  return error instanceof Error ? `Container Studio could not be reached: ${error.message}` : "Container Studio could not be reached.";
}

/** Total files across created containers, from each container's listing counts; null when there are none. */
export function totalFiles(containers: ReadonlyArray<{ counts: { files: number } }>): number | null {
  return containers.length ? containers.reduce((sum, container) => sum + container.counts.files, 0) : null;
}
