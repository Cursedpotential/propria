// Byline: Claude Code · Sonnet 5.5 · 2026-10-02
// Extract and Send to Surreal for checked conversations, on desktop and in /m. Built from shadcn Sheet, Checkbox, Button and
// Badge, and the existing WorkflowSteps list (components/entities/workflow-steps.tsx) for progress; nothing is drawn by hand.
//   ConversationSelectionBar  "N selected" with Extract and Send to Surreal, over a list that has checkboxes
//   ConversationActionSheet   the extractor picker (multi-select, default pre-checked) or the send confirmation, then progress
//   ConversationToolbar       the same actions for the one conversation being read
"use client";

import { useMemo, useState } from "react";

import { WorkflowSteps } from "@/components/entities/workflow-steps";
import { ExtractionsView } from "@/components/conversations/extractions-view";
import { errorText } from "@/components/mobile/mobile-format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useActionStatus,
  useExtractors,
  useExtractionPreflight,
  useStartExtraction,
  useStartSend,
} from "@/hooks/use-conversation-actions";
import { useOperationNotifications } from "@/hooks/use-operation-notifications";
import type { ExtractorInfo, ExtractionPreflight } from "@/lib/conversation-actions-client";
import { conversationActionProgress, failedConversationExtractors } from "@/lib/conversation-action-progress";
import { cn } from "@/lib/utils";

export type ActionKind = "extract" | "send";

/** Describe only workload counts that were actually queried for the selected target.
 * Inputs: exact preflight target and coverage. Output: truthful available/partial/unknown text.
 * Effects: none; use before confirming extraction so absent reads never imply zero work.
 */
function preflightWorkloadText(target: ExtractionPreflight["targets"][number]): string {
  if (target.workload_status !== "available" && target.workload_status !== "partial")
    return "Workload unknown: message and text sizes were not queried.";
  const counts = `${target.messages} messages · ${target.characters.toLocaleString()} characters · ${target.utf8_bytes.toLocaleString()} UTF-8 bytes. Largest observed message: ${target.max_message_characters.toLocaleString()} characters / ${target.max_message_utf8_bytes.toLocaleString()} bytes.`;
  return target.workload_status === "partial"
    ? `Partial workload: observed ${counts} Queried ${target.queried_generations} of ${target.resolved_generations} resolved generations; remaining workload is unknown.`
    : counts;
}

/** Show business extraction results and preserve failed-stage details beside a real retry action.
 * Inputs: accepted workflow, exact selected conversations/extractors and retry callback.
 * Output: stage-based outcome, errors and receipts. Effects: polling, explicit refresh/retry.
 * Pick after start acceptance; workflow completion is not extraction success.
 */
function ActionProgress({
  workflowId,
  runId,
  threadIds,
  title,
  requested,
  retrying,
  onRetry,
  notify = true,
}: {
  workflowId: string;
  runId?: string;
  threadIds: readonly string[];
  title: string;
  requested: readonly string[];
  retrying: boolean;
  onRetry?: (extractors?: readonly string[]) => Promise<void>;
  notify?: boolean;
}) {
  const status = useActionStatus(workflowId, threadIds);
  const extractors = useExtractors();
  const result = useMemo(
    () =>
      status.data ? conversationActionProgress(status.data, extractors.data?.extractors ?? [], requested) : undefined,
    [status.data, extractors.data, requested]
  );
  const progress = result?.progress;
  useOperationNotifications(
    notify ? workflowId : undefined,
    status.data?.run_id ?? runId,
    progress?.outcome,
    title,
    status.data?.steps
      .filter((step) => step.status === "failed")
      .map((step) => step.detail)
      .filter(Boolean)
      .join("; ")
  );
  const failedExtractors = status.data ? failedConversationExtractors(status.data, threadIds, requested) : [];
  const prerequisiteFailed = status.data?.steps.some((step) =>
    /canonical writes unavailable/i.test(`${step.detail ?? ""} ${step.last_failure ?? ""}`)
  );
  const readError = status.isError ? (
    <div className="space-y-2">
      <p className="rounded-pw-control border border-pw-danger/40 bg-pw-danger/10 p-3 text-sm" role="alert">
        {errorText(status.error)}
      </p>
      <Button variant="outline" disabled={status.isFetching} onClick={() => void status.refetch()}>
        Retry status read
      </Button>
    </div>
  ) : null;
  if (!progress) return readError ?? <Skeleton className="h-24 w-full" />;
  return (
    <div className="space-y-2">
      <dl className="break-all text-xs">
        <dt>Workflow ID</dt>
        <dd>{workflowId}</dd>
        <dt>Run ID</dt>
        <dd>{status.data?.run_id ?? runId ?? "Not returned by this status endpoint"}</dd>
      </dl>
      {readError}
      {result?.summary && (
        <p
          role={progress.outcome === "failed" ? "alert" : "status"}
          className={cn(
            "rounded-pw-control border p-3 text-sm",
            progress.outcome === "failed" && "border-pw-danger/40 text-pw-danger"
          )}
        >
          {result.summary}
        </p>
      )}
      <WorkflowSteps progress={progress} title={title} />
      {prerequisiteFailed ? (
        <p className="text-sm">
          This attempt failed a permanent admission prerequisite. Resolve the recorded operation mode before a new
          attempt.
        </p>
      ) : null}
      {onRetry &&
        !prerequisiteFailed &&
        status.data?.kind === "extraction" &&
        ["failed", "partial"].includes(progress.outcome) && (
          <div className="flex flex-wrap gap-2">
            {failedExtractors.map((id) => (
              <Button
                key={id}
                variant="outline"
                disabled={retrying}
                onClick={() => void onRetry([id]).catch(() => undefined)}
              >
                Retry failed {extractors.data?.extractors.find((entry) => entry.id === id)?.label ?? id}
              </Button>
            ))}
            <Button variant="outline" disabled={retrying} onClick={() => void onRetry().catch(() => undefined)}>
              {retrying ? "Retrying…" : "Run selected extractors again"}
            </Button>
          </div>
        )}
      <details className="text-xs">
        <summary className="cursor-pointer">Complete attempt status and errors</summary>
        <pre className="whitespace-pre-wrap break-all">{JSON.stringify(status.data, null, 2)}</pre>
      </details>
      {status.data?.receipts.length ? (
        <ul className="space-y-1 text-xs text-pw-text-muted" aria-label="Receipts">
          {status.data.receipts.map((receipt) => (
            <li key={receipt.thread_id}>
              Receipt · {receipt.verified.messages} of {receipt.plan.messages} messages and {receipt.verified.entities}{" "}
              entities, {receipt.verified.events} events read back from surreal-case
              {receipt.verified.match ? "" : " (counts differ)"}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

function ExtractorChoice({
  extractor,
  checked,
  onChange,
}: {
  extractor: ExtractorInfo;
  checked: boolean;
  onChange: (next: boolean) => void;
}) {
  return (
    <label
      className={cn(
        "flex min-h-14 cursor-pointer items-start gap-3 rounded-pw-control border p-3",
        checked && "border-pw-accent bg-pw-accent-fill/5"
      )}
    >
      <Checkbox
        checked={checked}
        onCheckedChange={(value) => onChange(value === true)}
        className="mt-0.5 size-5"
        aria-label={extractor.label}
        data-testid={`extractor-${extractor.id}`}
      />
      <span className="min-w-0 flex-1">
        <span className="flex flex-wrap items-center gap-1.5">
          <span className="text-sm font-semibold">{extractor.label}</span>
          {extractor.default ? <Badge variant="secondary">default</Badge> : null}
          {extractor.compare_only ? <Badge variant="outline">compare only</Badge> : null}
        </span>
        <span className="mt-0.5 block text-xs text-pw-text-muted">{extractor.description}</span>
      </span>
    </label>
  );
}

interface ActionSheetProps {
  kind: ActionKind;
  threadIds: readonly string[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Called after a workflow was started, so a list can clear its checkboxes. */
  onStarted?: () => void;
  side?: "bottom" | "right";
}

interface StartedAction {
  workflowId: string;
  runId?: string;
  threadIds: string[];
  extractors: string[];
  previous?: StartedAction[];
}

/** The extractor picker, or the send confirmation, for these conversations; then the run's progress in place. Callers mount it only while open, so every open starts from the defaults. */
export function ConversationActionSheet({
  kind,
  threadIds,
  open,
  onOpenChange,
  onStarted,
  side = "bottom",
}: ActionSheetProps) {
  const extractors = useExtractors();
  const [chosen, setChosen] = useState<ReadonlySet<string> | null>(null);
  const [includeExtractions, setIncludeExtractions] = useState(true);
  const [started, setStarted] = useState<StartedAction | null>(null);
  const [retryTarget, setRetryTarget] = useState<StartedAction | null>(null);
  const [admissionError, setAdmissionError] = useState<string | null>(null);
  const startExtraction = useStartExtraction();
  const startSend = useStartSend();

  const defaults = useMemo(
    () =>
      new Set(
        (extractors.data?.extractors ?? []).filter((extractor) => extractor.default).map((extractor) => extractor.id)
      ),
    [extractors.data]
  );
  const checked = chosen ?? defaults;
  const selectedThreadIds = retryTarget?.threadIds ?? threadIds;
  const preflight = useExtractionPreflight(selectedThreadIds, [...checked], kind === "extract" && !started);
  const pending = startExtraction.isPending || startSend.isPending;
  const error = startExtraction.error ?? startSend.error;

  function toggle(id: string, next: boolean) {
    const copy = new Set(checked);
    if (next) copy.add(id);
    else copy.delete(id);
    setChosen(copy);
  }

  /** Start or explicitly retry the saved selection through the existing mutations.
   * Input: optional prior selection. Output: accepted workflow tracking state.
   * Effects: clicked start POST only; preserves failed progress until retry is accepted.
   */
  async function run(previous?: NonNullable<typeof started>, onlyExtractors?: readonly string[]) {
    const ids = previous?.threadIds ?? retryTarget?.threadIds ?? [...threadIds];
    const selectedExtractors = onlyExtractors ? [...onlyExtractors] : (previous?.extractors ?? [...checked]);
    if (previous && kind === "extract") {
      setRetryTarget(previous);
      setChosen(new Set(selectedExtractors));
      setStarted(null);
      return;
    }
    if (kind === "extract") {
      setAdmissionError(null);
      try {
        if (!preflight.data?.eligible || !preflight.data.token || preflight.isFetching)
          throw new Error("Refresh and inspect the exact target preflight before confirming extraction.");
      } catch (error) {
        setAdmissionError(errorText(error));
        throw error;
      }
    }
    const result =
      kind === "extract"
        ? await startExtraction.mutateAsync({
            threadIds: ids,
            extractors: selectedExtractors,
            preflightToken: preflight.data!.token,
          })
        : await startSend.mutateAsync({ threadIds: ids, includeExtractions });
    const priorAttempt = previous ?? retryTarget;
    setStarted({
      workflowId: result.workflow_id,
      runId: result.run_id,
      threadIds: ids,
      extractors: selectedExtractors,
      previous: priorAttempt
        ? [...(priorAttempt.previous ?? []), { ...priorAttempt, previous: undefined }].slice(-8)
        : [],
    });
    setRetryTarget(null);
    onStarted?.();
  }

  const count = selectedThreadIds.length;
  const noun = `${count} conversation${count === 1 ? "" : "s"}`;
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent
        side={side}
        className={cn("overflow-y-auto", side === "bottom" ? "max-h-[88dvh]" : "w-full sm:max-w-lg")}
      >
        <SheetHeader>
          <SheetTitle>{kind === "extract" ? "Extract entities and events" : "Send to Surreal"}</SheetTitle>
          <SheetDescription>
            {kind === "extract"
              ? `Choose which extractors read ${noun}. Each result is tagged with the extractor that made it, so you can compare them.`
              : `Send ${noun} to surreal-case, in their own tables. Sending again never makes a second copy.`}
          </SheetDescription>
        </SheetHeader>
        <div className="space-y-3 px-4 pb-2">
          {admissionError ? (
            <p role="alert" className="text-sm text-pw-danger">
              {admissionError}
            </p>
          ) : null}
          {retryTarget && !started ? (
            <details
              open
              className="rounded-pw-control border p-3"
              aria-label="Previous extraction attempt retained during retry"
            >
              <summary className="cursor-pointer text-sm font-semibold">
                Previous attempt remains available while checking this retry
              </summary>
              <ActionProgress
                workflowId={retryTarget.workflowId}
                runId={retryTarget.runId}
                threadIds={retryTarget.threadIds}
                requested={retryTarget.extractors}
                retrying={pending}
                notify={false}
                title="Previous extraction attempt"
              />
            </details>
          ) : null}
          {kind === "extract" && !started ? (
            <section className="space-y-2 rounded-pw-control border p-3 text-xs" aria-label="Extraction preflight">
              <h3 className="font-semibold">Exact selection and workload</h3>
              {preflight.isPending ? (
                <p role="status">Checking durable source admission and full-text sizes…</p>
              ) : preflight.isError ? (
                <p role="alert">Preflight unavailable: {errorText(preflight.error)}</p>
              ) : preflight.data ? (
                <>
                  {preflight.data.targets.map((target) => (
                    <details key={`${target.ref.export_key}:${target.ref.conv}`} open>
                      <summary className="break-all">
                        {target.ref.export_key} · {target.ref.conv}
                      </summary>
                      <p>{preflightWorkloadText(target)}</p>
                      <p>Acquisition relationships: {target.acquisition_relationships.join(", ") || "Unknown"}</p>
                      <ul className="break-all">
                        {target.runs.map((run) => (
                          <li key={run.normalized_generation_id}>
                            Operation {run.preview_handle} · source version {run.source_version_id} · generation{" "}
                            {run.normalized_generation_id} · durable mode {run.matter_mode || "unknown"}
                          </li>
                        ))}
                      </ul>
                    </details>
                  ))}
                  <p>
                    {preflight.data.cost_estimate}. {preflight.data.runtime_estimate}.
                  </p>
                  <ul>
                    {preflight.data.bounds.map((bound) => (
                      <li key={bound}>{bound}</li>
                    ))}
                  </ul>
                  {preflight.data.blockers.map((blocker) => (
                    <p key={blocker} role="alert" className="text-pw-danger">
                      {blocker}
                    </p>
                  ))}
                  <p>
                    Comparison-only candidates and Review proposals retain their existing rules. Extraction does not
                    promote evidence.
                  </p>
                </>
              ) : null}
            </section>
          ) : null}
          {started ? (
            <div className="space-y-3">
              <ActionProgress
                workflowId={started.workflowId}
                runId={started.runId}
                threadIds={started.threadIds}
                requested={started.extractors}
                retrying={pending}
                onRetry={(only) => run(started, only)}
                title={kind === "extract" ? "Extraction" : "Send to Surreal"}
              />
              {started.previous?.length ? (
                <details>
                  <summary className="cursor-pointer text-sm">
                    Previous attempts · {started.previous.length} retained here
                  </summary>
                  <div className="mt-2 space-y-3">
                    {started.previous.map((attempt) => (
                      <ActionProgress
                        key={attempt.workflowId}
                        workflowId={attempt.workflowId}
                        runId={attempt.runId}
                        threadIds={attempt.threadIds}
                        requested={attempt.extractors}
                        retrying={false}
                        notify={false}
                        title="Previous extraction attempt"
                      />
                    ))}
                  </div>
                </details>
              ) : null}
            </div>
          ) : kind === "extract" ? (
            extractors.isPending ? (
              <Skeleton className="h-32 w-full" />
            ) : extractors.isError ? (
              <p className="rounded-pw-control border border-pw-danger/40 bg-pw-danger/10 p-3 text-sm" role="alert">
                {errorText(extractors.error)}
              </p>
            ) : (
              <div className="space-y-2" role="group" aria-label="Extractors">
                {extractors.data.extractors.map((extractor) => (
                  <div key={extractor.id} className="space-y-1">
                    <ExtractorChoice
                      extractor={extractor}
                      checked={checked.has(extractor.id)}
                      onChange={(next) => toggle(extractor.id, next)}
                    />
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={pending || !count}
                      onClick={() => setChosen(new Set([extractor.id]))}
                    >
                      Choose {extractor.label} only
                    </Button>
                  </div>
                ))}
              </div>
            )
          ) : (
            <label className="flex min-h-12 cursor-pointer items-center gap-3 rounded-pw-control border p-3 text-sm">
              <Checkbox
                checked={includeExtractions}
                onCheckedChange={(value) => setIncludeExtractions(value === true)}
                className="size-5"
                aria-label="Include the extractions"
              />
              Include the entities and events already extracted (every extractor, each tagged)
            </label>
          )}
          {error ? (
            <p className="rounded-pw-control border border-pw-danger/40 bg-pw-danger/10 p-3 text-sm" role="alert">
              {errorText(error)}
            </p>
          ) : null}
        </div>
        <SheetFooter>
          {started ? (
            <Button type="button" variant="outline" className="h-12" onClick={() => onOpenChange(false)}>
              Close
            </Button>
          ) : (
            <Button
              type="button"
              className="h-12"
              disabled={
                pending ||
                count === 0 ||
                (kind === "extract" &&
                  (checked.size === 0 || !extractors.data || !preflight.data?.eligible || preflight.isFetching))
              }
              onClick={() => void run().catch(() => undefined)}
            >
              {pending
                ? "Starting"
                : kind === "extract"
                  ? `Extract with ${checked.size} extractor${checked.size === 1 ? "" : "s"}`
                  : `Send ${noun}`}
            </Button>
          )}
        </SheetFooter>
      </SheetContent>
    </Sheet>
  );
}

interface SelectionBarProps {
  threadIds: readonly string[];
  onClear: () => void;
  /** mobile sits above the tab bar; desktop sits at the foot of its panel. */
  placement?: "mobile" | "desktop";
}

/** "N selected" with the two actions, shown only while something is checked. */
export function ConversationSelectionBar({ threadIds, onClear, placement = "desktop" }: SelectionBarProps) {
  const [sheet, setSheet] = useState<ActionKind | null>(null);
  if (threadIds.length === 0 && sheet === null) return null;
  return (
    <>
      {threadIds.length > 0 ? (
        <div
          role="region"
          aria-label="Selected conversations"
          className={cn(
            "z-40 flex items-center gap-2 border-t border-pw-border-subtle bg-pw-surface px-3 py-2 shadow-lg",
            placement === "mobile"
              ? "fixed inset-x-0 bottom-[calc(4rem+env(safe-area-inset-bottom))]"
              : "sticky bottom-0"
          )}
        >
          <span className="min-w-0 flex-1 truncate text-sm font-semibold">{threadIds.length} selected</span>
          <Button type="button" variant="outline" className="h-11" onClick={onClear}>
            Clear
          </Button>
          <Button type="button" variant="outline" className="h-11" onClick={() => setSheet("extract")}>
            Extract
          </Button>
          <Button type="button" className="h-11" onClick={() => setSheet("send")}>
            Send to Surreal
          </Button>
        </div>
      ) : null}
      {sheet ? (
        <ConversationActionSheet
          kind={sheet}
          threadIds={threadIds}
          open
          onOpenChange={(open) => {
            if (!open) setSheet(null);
          }}
          onStarted={onClear}
          side={placement === "mobile" ? "bottom" : "right"}
        />
      ) : null}
    </>
  );
}

/** Extractions, Extract and Send to Surreal for the one conversation being read. Read-only view; the actions start workflows. */
export function ConversationToolbar({
  threadId,
  placement = "mobile",
}: {
  threadId: string;
  placement?: "mobile" | "desktop";
}) {
  const [sheet, setSheet] = useState<ActionKind | "view" | null>(null);
  const side = placement === "mobile" ? "bottom" : "right";
  return (
    <div className="flex flex-wrap gap-2 px-3 pt-3" role="toolbar" aria-label="Conversation actions">
      <Button type="button" variant="outline" className="h-11 flex-1" onClick={() => setSheet("view")}>
        Extractions
      </Button>
      <Button type="button" variant="outline" className="h-11 flex-1" onClick={() => setSheet("extract")}>
        Extract
      </Button>
      <Button type="button" variant="outline" className="h-11 flex-1" onClick={() => setSheet("send")}>
        Send to Surreal
      </Button>
      {sheet === "view" ? (
        <Sheet
          open
          onOpenChange={(open) => {
            if (!open) setSheet(null);
          }}
        >
          <SheetContent
            side={side}
            className={cn("overflow-y-auto", side === "bottom" ? "max-h-[90dvh]" : "w-full sm:max-w-xl")}
          >
            <SheetHeader>
              <SheetTitle>Extractions</SheetTitle>
              <SheetDescription>What each extractor found in this conversation. Read-only.</SheetDescription>
            </SheetHeader>
            <ExtractionsView threadId={threadId} onExtract={() => setSheet("extract")} />
          </SheetContent>
        </Sheet>
      ) : sheet ? (
        <ConversationActionSheet
          kind={sheet}
          threadIds={[threadId]}
          open
          onOpenChange={(open) => {
            if (!open) setSheet(null);
          }}
          side={side}
        />
      ) : null}
    </div>
  );
}
