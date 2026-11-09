/** Container Studio reads behind the Workspace overview: the container listing and one container's packages and files.
 * The Workspace selects a container with the `container` URL parameter (Container Studio's route id, `unit_id` on the wire).
 * Every read goes through `studioApi` (same origin, `/api/studio/api/*`), sharing its TanStack Query keys with the Sources
 * Intake mode, so live `cs_*` events refresh both. Reads only; nothing here writes.
 * Byline: Claude Code · Opus 5.5 · 2026-11-09.
 */
import { useQuery } from "@tanstack/react-query";
import { StudioApiError, studioApi, studioKeys, type StudioContainer, type StudioContainerView, type StudioPackage } from "@/lib/studio-client";

/** URL parameter naming the container the Workspace overview is bound to. */
export const CONTAINER_PARAM = "container";

/** Read the selected container id from the Workspace URL; empty when none is selected. */
export function selectedContainerId(params: URLSearchParams): string { return params.get(CONTAINER_PARAM)?.trim() || ""; }

/** List every container Container Studio holds.
 * Inputs: none. Output: the TanStack query over `GET /api/studio/api/containers`. Effects: one read, cached 30 s, no retry,
 * so a failing backend shows its error at once instead of a spinner.
 */
export function useStudioContainers() {
  return useQuery({ queryKey: studioKeys.containers(), queryFn: ({ signal }) => studioApi.containers(signal), staleTime: 30_000, retry: false });
}

/** Read one container with its packages and findings.
 * Inputs: the container's route id (empty disables the read). Output: the query over `GET /containers/{id}/view`.
 * Effects: one read, cached 30 s, no retry.
 */
export function useStudioContainerView(id: string) {
  return useQuery<StudioContainerView>({
    queryKey: studioKeys.containerView(id), queryFn: ({ signal }) => studioApi.containerView(id, signal),
    enabled: !!id, staleTime: 30_000, retry: false,
  });
}

/** The name a person reads for a container: its source label, then its export key, then its id. */
export function containerLabel(container: StudioContainer): string {
  return container.source_label?.trim() || container.export_key?.trim() || container.unit_id;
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

/** Total files across containers, from each container's member count; null when no container reports one. */
export function totalFiles(containers: readonly StudioContainer[]): number | null {
  const counts = containers.map(container => container.member_count).filter((value): value is number => typeof value === "number" && Number.isFinite(value));
  return counts.length ? counts.reduce((sum, value) => sum + value, 0) : null;
}
