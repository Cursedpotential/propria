import { useEffect, useRef, useState } from "react";
import { ApiError } from "@/lib/api-client";
import {
  cellOperations,
  readCellPackagePlacement,
  readPlatformActivity,
  type CellPackageReceipt,
  type CellPackageRequest,
  type CellPackageStarted,
  type PackageDestination,
} from "@/lib/platform-workbench-api";
import type { PreparedApplySelection } from "@/lib/studio-membership-client";
import { proposalErrorText } from "@/lib/studio-proposals";

export type ReviewedPlacement = PreparedApplySelection & {
  requestKey: string;
  destination: PackageDestination;
};

type PlacementEntry = {
  selection: ReviewedPlacement;
  request?: CellPackageRequest;
  started?: CellPackageStarted;
  receipt?: CellPackageReceipt;
};

type PlacementReview = { target: string; revision: string; entries: PlacementEntry[]; refreshRevision?: boolean };

class PlacementFailed extends Error {}

async function waitForPlacement(
  cellId: string,
  operation: CellPackageStarted,
  request: CellPackageRequest,
  destination: PackageDestination,
  signal: AbortSignal
) {
  for (;;) {
    const activity = await readPlatformActivity(operation.operation_id, signal);
    if (activity.status === "running") {
      await new Promise((resolve) => window.setTimeout(resolve, 1500));
      signal.throwIfAborted();
      continue;
    }
    if (activity.status !== "completed") throw new PlacementFailed(activity.error || "Placement did not complete.");
    break;
  }
  const { cell, index, package: placed } = await readCellPackagePlacement(cellId, operation.package_id, signal);
  const members = index.packages.find((entry) => entry.package_id === operation.package_id)?.members ?? [];
  const receipt = placed.receipt;
  if (
    cell.cell_id !== cellId ||
    index.cell_id !== cellId ||
    !cell.packages.some((entry) => entry.package_id === operation.package_id) ||
    placed.cell_id !== cellId ||
    placed.package_id !== operation.package_id ||
    placed.placement_status !== "placed" ||
    placed.metadata_status !== "written" ||
    !receipt ||
    receipt.cell_id !== cellId ||
    receipt.package_id !== operation.package_id ||
    receipt.pack_path !== destination.metadata_path ||
    new Set(receipt.members.map(({ b2_key }) => b2_key)).size !== destination.members.length ||
    !destination.members.every(({ path }) => receipt.members.some(({ b2_key }) => b2_key === path)) ||
    !placed.metadata_paths.includes(receipt.pack_path + "manifest.json") ||
    !placed.metadata_paths.includes(receipt.pack_path + "package.yaml") ||
    members.length !== request.members.length ||
    !request.members.every((pin) =>
      members.some((member) => member.occurrence_id === pin.occurrence_id && member.version_id === pin.shown_version_id)
    )
  ) {
    throw new Error("The Cell has not confirmed this Package and its metadata. Check placement again.");
  }
  return { receipt, revision: index.index_revision };
}

/** Apply one verified Package at a time so the next one uses the destination's new revision. */
export function useApplyPlacement(onPlaced: (cellId: string) => void) {
  const [progress, setProgress] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [mustReview, setMustReview] = useState(false);
  const [complete, setComplete] = useState(false);
  const [receipts, setReceipts] = useState<CellPackageReceipt[]>([]);
  const [submitted, setSubmitted] = useState(false);
  const [operationId, setOperationId] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const attempt = useRef<PlacementReview | null>(null);
  useEffect(() => () => controller.current?.abort(), []);

  const start = async (target: string, revision: string, selections: ReviewedPlacement[]) => {
    if (controller.current || complete) return;
    const current: PlacementReview = attempt.current ?? {
      target,
      revision,
      entries: selections.map((selection) => ({ selection })),
    };
    attempt.current = current;
    const monitor = new AbortController();
    controller.current = monitor;
    setBusy(true);
    setError("");
    let active: PlacementEntry | undefined;
    try {
      if (current.refreshRevision) {
        current.revision = (await cellOperations.index(current.target, monitor.signal)).index_revision;
        current.refreshRevision = false;
      }
      for (const entry of current.entries) {
        if (entry.receipt) continue;
        active = entry;
        setProgress("Placing " + entry.selection.name + "…");
        entry.request ??= {
          name: entry.selection.name,
          package_format: entry.selection.package_format || undefined,
          request_key: entry.selection.requestKey,
          placement_digest: entry.selection.destination.placement_digest,
          expected_membership_revision: current.revision,
          members: entry.selection.members.map(({ occurrence_id, shown_version_id }) => ({
            occurrence_id,
            shown_version_id,
          })),
        };
        entry.started ??= await cellOperations.apply(current.target, entry.request);
        setSubmitted(true);
        setOperationId(entry.started.operation_id);
        const { receipt, revision: nextRevision } = await waitForPlacement(
          current.target,
          entry.started,
          entry.request,
          entry.selection.destination,
          monitor.signal
        );
        entry.receipt = receipt;
        current.revision = nextRevision;
        setReceipts((previous) => [...previous, receipt]);
        onPlaced(current.target);
      }
      setComplete(true);
    } catch (e) {
      if (!monitor.signal.aborted) {
        setError(proposalErrorText(e));
        if (active && e instanceof PlacementFailed) active.started = undefined;
        if (e instanceof ApiError && e.status === 409 && e.message === "Destination changed. Review placement again") {
          setMustReview(true);
        }
        if (e instanceof ApiError && e.status === 409 && e.message === "Reload and review membership changes") {
          if (!current.entries.some((entry) => entry.receipt)) {
            setMustReview(true);
          } else if (active) {
            active.request = undefined;
            current.refreshRevision = true;
          }
        }
      }
    } finally {
      controller.current = null;
      if (!monitor.signal.aborted) {
        setBusy(false);
        setProgress("");
      }
    }
  };

  const reset = () => {
    attempt.current = null;
    setError("");
    setComplete(false);
    setMustReview(false);
    setReceipts([]);
    setSubmitted(false);
    setOperationId(null);
  };

  return { start, reset, progress, error, busy, complete, mustReview, receipts, submitted, operationId };
}
