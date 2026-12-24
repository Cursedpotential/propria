// Byline: Codex · GPT-5.6-Sol · 2026-08-30
import { useEffect, useState } from "react";
import { ArrowRight, CircleDot, FileSearch, Inbox, Loader2, ReceiptText, ScanSearch, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { AppLink } from "@/lib/router-compat";
import { getHealth, listFiles, listFlags, listRuns } from "@/lib/api-client";
import { useFixedCase } from "@/lib/fixed-case-context";
import type { RunSummary } from "@/lib/shared/types";
import { EndpointRegistryCard } from "@/components/endpoint-registry/EndpointRegistryCard";

interface DeskSnapshot {
  staged: number;
  openFlags: number;
  runs: RunSummary[];
  healthy: boolean;
}

const workflowSteps = [
  { label: "Stage source", detail: "Upload or select retained source bytes for context intake.", status: "available" },
  {
    label: "Review records and chunks",
    detail:
      "Open Review from Intake to inspect parser identity, hashes, lineage, normalized records, and exact sealed chunks.",
    status: "available",
  },
  {
    label: "Mark for later review",
    detail: "Add reversible, attempt-bound reasons to records or chunks without changing or publishing the source.",
    status: "available",
  },
  {
    label: "Override and rerun",
    detail:
      "Parser, profile, template/options override, rerun, and side-by-side attempt diff still require authoritative engine commands.",
    status: "contract gap",
  },
  {
    label: "Approve exact attempt",
    detail: "Approval is bounded to the displayed records, locators, chunks, and completed context receipts.",
    status: "partial",
  },
  {
    label: "Follow projection receipt",
    detail: "Destination IDs, write receipts, index status, and flag carriage remain a backend projection gap.",
    status: "contract gap",
  },
] as const;

function statusTone(status: RunSummary["status"]) {
  if (status === "completed") return "border-pw-positive/40 bg-pw-surface-tile text-pw-positive";
  if (status === "failed") return "border-pw-danger/40 bg-pw-surface-tile text-pw-danger";
  if (status === "paused") return "border-pw-attention/40 bg-pw-attention/10 text-pw-attention";
  return "border-pw-accent/40 bg-pw-surface-tile text-pw-accent";
}

export function EvidenceOperationsDesk() {
  const { matter, primaryCourtCase, loading: caseLoading, error: caseError } = useFixedCase();
  const [snapshot, setSnapshot] = useState<DeskSnapshot | null>(null);
  const [snapshotError, setSnapshotError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getHealth(), listFiles(), listFlags({ status: "open" }), listRuns({ limit: 6 })])
      .then(([health, files, flags, runs]) => {
        if (cancelled) return;
        setSnapshot({ staged: files.length, openFlags: flags.length, runs, healthy: health.status === "ok" });
        setSnapshotError(null);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setSnapshotError(error instanceof Error ? error.message : "Live operational counts are unavailable");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="mx-auto flex w-full max-w-[1480px] flex-col gap-6 px-5 py-6 lg:px-8 lg:py-8">
      <section className="grid gap-6 border-b border-pw-border-subtle pb-7 xl:grid-cols-[minmax(0,1fr)_390px]">
        <div className="max-w-4xl">
          <p className="platform-kicker">Primary surface · Context operations</p>
          <h1 className="mt-3 max-w-3xl text-4xl font-semibold tracking-[-0.035em] text-pw-text-primary md:text-5xl">
            Context Intake Desk
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-7 text-pw-text-muted">
            Bring source material into the governed pipeline, inspect what the extractor actually produced, and control
            the exact Context attempt before anything is published.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Button asChild size="lg" className="rounded-pw-control">
              <AppLink href="/intake">
                Open intake <ArrowRight className="h-4 w-4" />
              </AppLink>
            </Button>
            <Button asChild size="lg" variant="outline" className="rounded-pw-control bg-pw-surface">
              <AppLink href="/review">Open Review workspace</AppLink>
            </Button>
          </div>
        </div>

        <aside
          className="border border-pw-border-subtle bg-pw-surface p-5 shadow-[0_12px_28px_rgb(29_34_40_/_0.06)]"
          aria-label="Current case scope"
        >
          <div className="flex items-center justify-between gap-4 border-b border-pw-border-subtle pb-3">
            <p className="platform-rule-title">Current case scope</p>
            <ShieldCheck className="h-4 w-4 text-pw-positive" />
          </div>
          {caseLoading ? (
            <p className="mt-5 flex items-center gap-2 text-sm text-pw-text-muted">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading canonical case
            </p>
          ) : matter ? (
            <div className="mt-5">
              <h2 className="text-xl font-semibold tracking-tight">{matter.title}</h2>
              <p className="mt-2 text-sm leading-6 text-pw-text-muted">
                {primaryCourtCase?.caption || primaryCourtCase?.court_name || "Primary proceeding unavailable"}
              </p>
              <div className="mt-5 flex flex-wrap gap-2">
                <Badge variant="outline">{matter.status}</Badge>
                <Badge variant="outline">
                  {matter.partition_keys.length} knowledge partition{matter.partition_keys.length === 1 ? "" : "s"}
                </Badge>
              </div>
            </div>
          ) : (
            <p className="mt-5 text-sm leading-6 text-pw-danger">
              {caseError || "Canonical case scope is unavailable."}
            </p>
          )}
        </aside>
      </section>

      <section className="grid gap-5 xl:grid-cols-[minmax(0,1.55fr)_minmax(360px,0.85fr)]">
        <article className="border border-pw-border-subtle bg-pw-surface">
          <header className="flex items-center justify-between gap-4 border-b border-pw-border-subtle px-5 py-4">
            <div>
              <p className="platform-rule-title">Governed intake and context path</p>
              <h2 className="mt-1 text-lg font-semibold">Available controls and contract gaps in one visible chain</h2>
            </div>
            <ScanSearch className="h-5 w-5 text-pw-accent" />
          </header>
          <ol className="grid md:grid-cols-2">
            {workflowSteps.map((step, index) => (
              <li
                key={step.label}
                className="relative border-b border-pw-border-subtle p-5 odd:md:border-r last:border-b-0 md:[&:nth-last-child(-n+2)]:border-b-0"
              >
                <div className="flex gap-4">
                  <span className="grid h-8 w-8 shrink-0 place-items-center border border-pw-accent/40 bg-pw-surface-tile font-mono text-xs font-semibold text-pw-accent">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="font-semibold">{step.label}</h3>
                      <Badge variant="outline">{step.status}</Badge>
                    </div>
                    <p className="mt-1 text-sm leading-6 text-pw-text-muted">{step.detail}</p>
                  </div>
                </div>
              </li>
            ))}
          </ol>
        </article>

        <article className="border border-pw-border-subtle bg-pw-surface-raised text-pw-text-primary">
          <header className="border-b border-pw-border-subtle px-5 py-4">
            <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-pw-text-muted">
              Live operational snapshot
            </p>
            <h2 className="mt-1 text-lg font-semibold">What needs attention now</h2>
          </header>
          {snapshot ? (
            <div className="grid grid-cols-3 divide-x divide-pw-border-subtle border-b border-pw-border-subtle">
              <div className="p-4">
                <strong className="block font-mono text-2xl">{snapshot.staged}</strong>
                <span className="text-xs text-pw-text-muted">staged sources</span>
              </div>
              <div className="p-4">
                <strong className="block font-mono text-2xl">{snapshot.openFlags}</strong>
                <span className="text-xs text-pw-text-muted">open flags</span>
              </div>
              <div className="p-4">
                <strong className="block font-mono text-2xl">{snapshot.runs.length}</strong>
                <span className="text-xs text-pw-text-muted">recent runs</span>
              </div>
            </div>
          ) : (
            <div className="border-b border-pw-border-subtle p-5 text-sm text-pw-text-secondary">
              {snapshotError || (
                <span className="flex items-center gap-2">
                  <Loader2 className="h-4 w-4 animate-spin" /> Loading live counts
                </span>
              )}
            </div>
          )}
          <div className="p-5">
            <div className="flex items-center justify-between gap-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-pw-text-secondary">
                Recent durable runs
              </p>
              <span className="flex items-center gap-1 text-[11px] text-pw-positive">
                <CircleDot className="h-3 w-3" /> {snapshot?.healthy ? "API healthy" : "API status pending"}
              </span>
            </div>
            <div className="mt-4 space-y-2">
              {snapshot?.runs.length ? (
                snapshot.runs.slice(0, 4).map((run) => (
                  <div
                    key={run.run_id}
                    className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-3 border border-pw-border-subtle bg-pw-surface px-3 py-2.5"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium">{run.source_name || run.workflow}</p>
                      <p className="truncate font-mono text-[10px] text-pw-text-muted">{run.run_id}</p>
                    </div>
                    <span
                      className={`border px-2 py-1 text-[10px] font-semibold uppercase tracking-wide ${statusTone(run.status)}`}
                    >
                      {run.status}
                    </span>
                  </div>
                ))
              ) : (
                <p className="py-6 text-sm text-pw-text-muted">
                  {snapshot ? "No durable runs are available." : "Run history is loading."}
                </p>
              )}
            </div>
          </div>
        </article>
      </section>

      <section
        className="grid gap-4 border-t border-pw-border-subtle pt-5 md:grid-cols-3"
        aria-label="Primary desk capabilities"
      >
        <div className="flex gap-3">
          <Inbox className="mt-0.5 h-4 w-4 text-pw-accent" />
          <div>
            <h2 className="text-sm font-semibold">Intake</h2>
            <p className="mt-1 text-xs leading-5 text-pw-text-muted">Stage sources and choose processing settings.</p>
          </div>
        </div>
        <div className="flex gap-3">
          <FileSearch className="mt-0.5 h-4 w-4 text-pw-accent" />
          <div>
            <h2 className="text-sm font-semibold">Review</h2>
            <p className="mt-1 text-xs leading-5 text-pw-text-muted">
              Inspect sources, records, chunks, files, lineage, warnings, and attempts before deciding.
            </p>
          </div>
        </div>
        <div className="flex gap-3">
          <ReceiptText className="mt-0.5 h-4 w-4 text-pw-accent" />
          <div>
            <h2 className="text-sm font-semibold">Receipt</h2>
            <p className="mt-1 text-xs leading-5 text-pw-text-muted">
              Follow durable state instead of inferring completion from the screen.
            </p>
          </div>
        </div>
      </section>

      <section className="mt-6" aria-label="Endpoint registry">        <EndpointRegistryCard />      </section>
    </div>
  );
}
