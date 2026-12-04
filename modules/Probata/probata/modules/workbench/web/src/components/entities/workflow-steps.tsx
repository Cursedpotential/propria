// Byline: Claude Code · Opus 5.5 · 2026-09-25 (step list for the extraction and commit workflows)
"use client";

import { Check, CircleDashed, Flag, LoaderCircle, MinusCircle, X } from "lucide-react";

import type { ValidationReport, WorkflowProgress } from "@/lib/entity-extraction-client";
import { cn } from "@/lib/utils";

const STEP_LABEL: Record<string, string> = {
  rules: "Participants (rules)",
  model: "Names, places and events (model)",
  reconcile: "Group aliases",
  validate: "Validate",
  entities: "Write entities",
  aliases: "Write aliases",
  mentions: "Link mentions",
  events: "Write events",
  timeline_members: "Add to timeline",
  finalize: "Record receipt",
  projection: "Timesketch projection",
  workflow: "Workflow",
};

function StatusIcon({ status }: { status: string }) {
  switch (status) {
    case "completed":
      return <Check className="size-3.5 text-pw-positive" aria-label="done" />;
    case "failed":
      return <X className="size-3.5 text-pw-danger" aria-label="failed" />;
    case "running":
      return <LoaderCircle className="size-3.5 animate-spin text-pw-accent" aria-label="running" />;
    case "retrying":
      return <LoaderCircle className="size-3.5 animate-spin text-pw-accent" aria-label="retrying" />;
    case "partial":
      return <Flag className="size-3.5 text-pw-attention" aria-label="partial" />;
    case "pending":
      return <CircleDashed className="size-3.5 text-pw-text-muted" aria-label="pending" />;
    case "skipped":
      return <MinusCircle className="size-3.5 text-pw-text-muted" aria-label="skipped" />;
    default:
      return <CircleDashed className="size-3.5 text-pw-text-muted" aria-label="waiting" />;
  }
}

/** Render distinct business outcome and per-step execution states without deriving success from a green step.
 * Inputs: actual/validated workflow progress and display title. Output: outcome and detailed step list.
 * Effects: none. Pick for extraction/commit action progress; callers must preserve business failure semantics.
 */
export function WorkflowSteps({ progress, title }: { progress: WorkflowProgress | undefined; title: string }) {
  if (!progress) return null;
  return (
    <section
      aria-label={title}
      className="border bg-pw-surface p-2 text-xs"
      data-testid={`workflow-steps-${title.toLowerCase().replaceAll(" ", "-")}`}
    >
      <p className="mb-1 font-semibold">
        {title}{" "}
        <span
          aria-label={`${title} outcome`}
          data-outcome={progress.outcome}
          className={cn(
            "font-normal",
            progress.outcome === "failed"
              ? "font-semibold text-pw-danger"
              : progress.outcome === "partial"
                ? "font-semibold text-pw-attention"
                : "text-pw-text-muted"
          )}
        >
          · {progress.outcome.replaceAll("_", " ")}
        </span>
      </p>
      <ol className="space-y-1">
        {progress.steps.map((step) => (
          <li key={step.step} className="flex items-start gap-2">
            <span className="mt-0.5 shrink-0">
              <StatusIcon status={step.status} />
            </span>
            <span className="min-w-0">
              <span className={cn(step.status === "failed" && "text-pw-danger")}>
                {STEP_LABEL[step.step] ?? step.step}
              </span>
              {step.detail && <span className="text-pw-text-muted"> — {step.detail}</span>}
              {(step.workflow_id ||
                step.run_id ||
                step.activity_id ||
                step.activity_type ||
                typeof step.attempt === "number") && (
                <dl className="mt-0.5 break-all text-[11px] text-pw-text-muted">
                  {step.workflow_id && (
                    <div>
                      <dt className="inline">Workflow: </dt>
                      <dd className="inline">{step.workflow_id}</dd>
                    </div>
                  )}
                  {step.run_id && (
                    <div>
                      <dt className="inline">Run: </dt>
                      <dd className="inline">{step.run_id}</dd>
                    </div>
                  )}
                  {step.activity_id && (
                    <div>
                      <dt className="inline">Activity: </dt>
                      <dd className="inline">{step.activity_id}</dd>
                    </div>
                  )}
                  {step.activity_type && (
                    <div>
                      <dt className="inline">Activity type: </dt>
                      <dd className="inline">{step.activity_type}</dd>
                    </div>
                  )}
                  {typeof step.attempt === "number" && (
                    <div>
                      <dt className="inline">Attempt: </dt>
                      <dd className="inline">{step.attempt}</dd>
                    </div>
                  )}
                </dl>
              )}
              {step.last_failure && (
                <span className="mt-0.5 block text-[11px] text-pw-danger">Last failure: {step.last_failure}</span>
              )}
              {Object.keys(step.counts ?? {}).length > 0 && (
                <span className="mt-0.5 block text-[11px] text-pw-text-muted">
                  {Object.entries(step.counts ?? {})
                    .map(([key, value]) => `${key.replaceAll("_", " ")}: ${value}`)
                    .join(" · ")}
                </span>
              )}
              {step.flags.map((flag, index) => (
                <span
                  key={`${flag.code}-${index}`}
                  className="mt-0.5 flex items-start gap-1 text-[11px] text-pw-attention"
                >
                  <Flag className="mt-0.5 size-3 shrink-0" aria-hidden="true" />
                  {flag.detail}
                </span>
              ))}
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}

const RULE_LABEL: Record<string, string> = {
  live_mode: "Live run",
  has_proposals: "Something to commit",
  current_generation: "Proposals match the run's current data",
  names_and_types: "Every entity has a name and type",
  aliases_unique: "Every alias belongs to one entity",
  match_targets_live: "Merge targets still exist",
  no_duplicate_committed: "No duplicate of a committed entity",
  mentions_resolve: "Every mention points at a message of this run",
  events_have_time: "Every event has a time",
  events_have_sources: "Every event has a source message",
  events_source_clock: "Every event carries its sources' availability",
  event_entities_resolve: "Every entity an event names exists",
  events_unique: "No duplicate events",
  bounded: "Within size bounds",
};

export function ValidationChecklist({ report }: { report: ValidationReport | undefined }) {
  if (!report) return null;
  return (
    <section
      aria-label="Validation"
      className="border bg-pw-surface p-2 text-xs"
      data-testid="entity-validation-checklist"
    >
      <p className="mb-1 font-semibold">
        Validation{" "}
        <span className={cn("font-normal", report.ok ? "text-pw-positive" : "text-pw-danger")}>
          · {report.ok ? "all checks pass" : "fix the failing checks"}
        </span>
      </p>
      <ul className="space-y-1">
        {report.checks.map((check) => (
          <li key={check.rule} className="flex items-start gap-2">
            <span className="mt-0.5 shrink-0">
              {check.status === "pass" ? (
                <Check className="size-3.5 text-pw-positive" aria-label="pass" />
              ) : (
                <X className="size-3.5 text-pw-danger" aria-label="fail" />
              )}
            </span>
            <span>
              {RULE_LABEL[check.rule] ?? check.rule}
              {check.status === "fail" && <span className="block text-pw-text-muted">{check.reason}</span>}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
