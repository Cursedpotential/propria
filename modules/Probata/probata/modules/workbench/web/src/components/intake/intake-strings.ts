/** User-facing strings of the native intake selection parts, kept in one module for later i18n (interaction spec, section 8). English only; nothing is concatenated across grammar. */
export const S = {
  trayEmpty: "Nothing selected. Check folders, files or archives in the tree.",
  markContainer: "Mark cell",
  markPackage: "Mark package",
  clear: "Clear",
  open: "Open",
  retry: "Retry",
  retryWrite: "Retry write",
  manifestPending: "Writing manifest…",
  manifestCredentialMissing: "Mark saved. Manifest needs storage access.",
  processNever: "Not processed",
  process: "Process",
  processAgain: "Process again",
  processing: "Processing…",
  openInReader: "Open in reader",
  memberOk: "ok",
  memberChanged: "changed since mark",
  memberMissing: "original unavailable",
  searchLabel: "Search intake catalog",
  hitOutsideRoots: "Outside configured storage",
  catalogEntry:
    "Open the source folder to select files.",
} as const;

/** Text for a manifest status exactly as the spec words it. `reason` and `revision` come from the API. */
export function manifestText(
  status: "pending" | "written" | "credential_missing" | "failed",
  revision?: number | string,
  reason?: string
): string {
  switch (status) {
    case "pending":
      return S.manifestPending;
    case "written":
      return `Manifest rev ${revision ?? "?"}`;
    case "credential_missing":
      return S.manifestCredentialMissing;
    case "failed":
      return `Manifest write failed${reason ? `: ${reason}` : ""}`;
  }
}

/** "No route for <format>" for a member the orchestrator could not route; never a picker. */
export function noRouteText(detectedFormat: string): string {
  return `No route for ${detectedFormat || "unknown format"}`;
}
