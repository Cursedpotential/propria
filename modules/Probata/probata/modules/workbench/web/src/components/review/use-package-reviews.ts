// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
import { useQueries, useQuery } from "@tanstack/react-query";
import { useBrowserSearchParams } from "@/lib/router-compat";
import { packageProcessParam, readPackageProcess, runIsOpen, type PackageProcessMember } from "@/lib/intake-client";
import { readPendingReviews, type PendingReview } from "@/lib/review-client";
import { packageLabel, useStudioContainerView } from "@/app/unit-workspace/container-data";

export const PENDING_REVIEW_KEY = ["review", "pending"] as const;
export interface PackageRunReference {
  packageId: string;
  packageLabel: string;
  workflowId: string;
  runId?: string | null;
}
export interface PackageReviewFile extends PackageRunReference {
  fileKey: string;
  path: string;
  review?: PendingReview;
  member?: PackageProcessMember;
}

/** Identify a draft by its owning package and file, independently from the delivery workflow.
 * Input: package/file identity. Output: collision-safe key; effects: none.
 * Pick for staged review choices; retain workflow/revision within the draft to detect rebinding.
 */
export function packageDraftKey(file: Pick<PackageReviewFile, "packageId" | "fileKey">): string {
  return JSON.stringify([file.packageId, file.fileKey]);
}

/** Identify one file observation in one package process run without changing draft ownership.
 * Input: run/file coordinates. Output: selector identity; effects: none.
 * Pick for views that may contain two running executions of the same package/file.
 */
export function packageReviewFileKey(file: PackageReviewFile): string {
  return JSON.stringify([file.packageId, file.fileKey, file.workflowId]);
}

/** Bind waiting reviews and known process runs to actual selected-cell package membership.
 * Input: cell ID. Output: membership/pending queries, package-owned files and run results.
 * Effects: existing GET routes only, on focus and every15seconds while open; no run is started.
 * Pick for P1/P2/stage views; URL workflow pins preserve known runs after pending becomes empty.
 */
export function usePackageReviews(containerId: string, rememberedRuns: PackageRunReference[] = []) {
  const params = useBrowserSearchParams();
  const membership = useStudioContainerView(containerId);
  const packages = membership.data?.packages ?? [];
  const pending = useQuery({
    queryKey: PENDING_REVIEW_KEY,
    queryFn: ({ signal }) => readPendingReviews(undefined, signal),
    enabled: !!containerId && membership.isSuccess,
    retry: false,
    staleTime: 5_000,
    refetchOnWindowFocus: "always",
    refetchInterval: 15_000,
  });
  const byPackage = new Map(packages.map((pkg) => [pkg.unit_id, pkg]));
  const references = new Map<string, PackageRunReference>();
  for (const run of rememberedRuns)
    if (byPackage.has(run.packageId))
      references.set(JSON.stringify([run.packageId, run.workflowId]), {
        ...run,
        packageLabel: packageLabel(byPackage.get(run.packageId)!),
      });
  for (const pkg of packages) {
    const workflowId = params.get(packageProcessParam(pkg.unit_id));
    if (workflowId)
      references.set(JSON.stringify([pkg.unit_id, workflowId]), {
        packageId: pkg.unit_id,
        packageLabel: packageLabel(pkg),
        workflowId,
      });
  }
  const waiting =
    pending.data?.runs.filter(
      (run) => run.pending && run.pending.workflow_id === run.workflow_id && byPackage.has(run.pending.package_id)
    ) ?? [];
  for (const run of waiting) {
    const pkg = byPackage.get(run.pending!.package_id)!;
    references.set(JSON.stringify([pkg.unit_id, run.workflow_id]), {
      packageId: pkg.unit_id,
      packageLabel: packageLabel(pkg),
      workflowId: run.workflow_id,
      runId: run.run_id,
    });
  }
  const runs = [...references.values()];
  const progress = useQueries({
    queries: runs.map((run) => ({
      queryKey: ["intake-package-process", run.packageId, run.workflowId],
      queryFn: ({ signal }: { signal: AbortSignal }) => readPackageProcess(run.packageId, run.workflowId, signal),
      retry: false,
      staleTime: 5_000,
      refetchOnWindowFocus: "always" as const,
      refetchInterval: (query: { state: { data?: { state: string } } }) =>
        runIsOpen(query.state.data?.state) ? 15_000 : (false as const),
    })),
  });
  const files = new Map<string, PackageReviewFile>();
  runs.forEach((run, index) => {
    const data = progress[index].data;
    if (!data || data.package_id !== run.packageId) return;
    for (const member of data.members) {
      if (!member.file_key) continue; // Legacy members have no E1 review identity.
      const file = { ...run, fileKey: member.file_key, path: member.path, member };
      files.set(packageReviewFileKey(file), file);
    }
  });
  for (const run of waiting)
    for (const review of run.pending!.reviews) {
      const pkg = byPackage.get(run.pending!.package_id)!;
      const file: PackageReviewFile = {
        packageId: pkg.unit_id,
        packageLabel: packageLabel(pkg),
        workflowId: run.workflow_id,
        runId: run.run_id,
        fileKey: review.file_key,
        path: review.path,
        review,
      };
      const key = packageReviewFileKey(file);
      files.set(key, { ...files.get(key), ...file });
    }
  return {
    membership,
    pending,
    runs,
    progress,
    files: [...files.values()],
    unresolvedRuns:
      pending.data?.runs.filter(
        (run) => !!run.error || (!!run.pending && run.pending.workflow_id !== run.workflow_id)
      ) ?? [],
  };
}
