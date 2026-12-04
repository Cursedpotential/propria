// Byline: Micah · 2026-11-21. Read the run in the URL, never initiate or substitute a run here.
import { useState } from "react";
import { QueryClientProvider, useQuery } from "@tanstack/react-query";
import { ContextOriginalPreview } from "@/components/context/context-original-preview";
import { CandidateDecision } from "@/components/review/candidate-decision";
import { Button } from "@/components/ui/button";
import {
  contextOriginalUrl,
  contextSelectionFromParams,
  readContextRecords,
  readContextSource,
  type ContextSelection,
} from "@/lib/context-reader-client";
import {
  IntakeError,
  memberReaderParams,
  packageProcessParam,
  readPackageProcess,
  recordCountText,
  runIsOpen,
  type PackageProcessMember,
} from "@/lib/intake-client";
import { queryClient } from "@/lib/query-client";
import { readPendingReviews } from "@/lib/review-client";
import { AppLink, useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";

const frame = "min-h-dvh bg-pw-canvas px-4 py-5 text-pw-text-primary sm:px-6 lg:px-8";
const panel = "min-w-0 space-y-3 rounded-pw-control border border-pw-border-subtle bg-pw-surface p-4";
const muted = "text-sm text-pw-text-muted";
const memberIdentity = (m: PackageProcessMember) => m.file_key || JSON.stringify([m.path, m.b2_version]);

export default function ProcessingPage() {
  return (
    <QueryClientProvider client={queryClient}>
      <ProcessingScreen />
    </QueryClientProvider>
  );
}

function ProcessingScreen() {
  const params = useBrowserSearchParams();
  const container = params.get("container") ?? "";
  const packageId = params.get("package") ?? "";
  const workflow = params.get("workflow") ?? "";
  const fileKey = params.get("file") ?? "";
  const batchKey = params.get("batch") ?? "";
  const sourcesHref = `/workspace?${new URLSearchParams({ view: "units", ...(container ? { studio_container: container } : {}) })}`;
  return (
    <main className={frame}>
      <header className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-pw-border-subtle pb-4">
        <h1 className="text-2xl font-semibold">Processing</h1>
        <Button asChild variant="outline">
          <AppLink href={sourcesHref}>Back to Sources</AppLink>
        </Button>
      </header>
      {packageId && /^package-process-[a-f0-9]{64}$/.test(workflow) ? (
        <RunInspector
          key={JSON.stringify([packageId, workflow, container, fileKey, batchKey])}
          packageId={packageId}
          workflow={workflow}
          container={container}
          fileKey={fileKey}
          batchKey={batchKey}
        />
      ) : (
        <p className={muted}>Open a package’s Processing link from Sources to inspect its run.</p>
      )}
    </main>
  );
}

function RunInspector({
  packageId,
  workflow,
  container,
  fileKey,
  batchKey,
}: {
  packageId: string;
  workflow: string;
  container: string;
  fileKey: string;
  batchKey: string;
}) {
  const navigate = useAppNavigate();
  const run = useQuery({
    queryKey: ["intake-package-process", packageId, workflow],
    queryFn: ({ signal }) => readPackageProcess(packageId, workflow, signal),
    retry: false,
    refetchInterval: ({ state }) =>
      state.error
        ? state.error instanceof IntakeError && state.error.status === 404
          ? 15_000
          : false
        : runIsOpen(state.data?.state)
          ? 5_000
          : false,
  });
  const status = !run.isError && run.data?.package_id === packageId ? run.data : undefined;
  const awaiting = run.error instanceof IntakeError && run.error.status === 404;
  const review = useQuery({
    queryKey: ["review", "pending", workflow],
    queryFn: ({ signal }) => readPendingReviews(workflow, signal),
    enabled: !!status && runIsOpen(status.state),
    retry: false,
    refetchInterval: 10_000,
  });
  const began = status?.members ?? [];
  const selected = fileKey
    ? began.find((member) => memberIdentity(member) === fileKey)
    : (began.find((member) => !!member.pause) ?? began[0]);
  const reviewRun = review.data?.runs.find((item) => item.workflow_id === workflow);
  const pending =
    status &&
    runIsOpen(status.state) &&
    !review.isError &&
    !reviewRun?.error &&
    reviewRun?.pending?.package_id === packageId &&
    reviewRun.pending.workflow_id === workflow
      ? reviewRun.pending.reviews.find(
          (item) =>
            selected &&
            item.file_key === selected.file_key &&
            item.pause === selected.pause &&
            item.revision === selected.revision
        )
      : undefined;
  const reader = selected && memberReaderParams(packageId, selected, workflow);
  const reviewSelection = reader && contextSelectionFromParams(new URLSearchParams(reader));
  const p3File = selected?.file_key || fileKey;
  const p3Batch = batchKey || selected?.batch_key || (pending?.pause === "P3" ? pending.batch_key : undefined);
  const p3Review = p3File && p3Batch ? { fileKey: p3File, batchKey: p3Batch, packageId, workflowId: workflow } : null;
  function selectFile(file: string) {
    const next = new URLSearchParams({ package: packageId, workflow, file });
    if (container) next.set("container", container);
    const batch = began.find((member) => memberIdentity(member) === file)?.batch_key;
    if (batch) next.set("batch", batch);
    void navigate.replace(`/processing?${next}`);
  }
  const reviewHref =
    pending?.pause === "P1" && container
      ? `/workspace?${new URLSearchParams({
          container,
          view: "metadata",
          [packageProcessParam(packageId)]: workflow,
          [`review_file_${packageId}`]: pending.file_key,
        })}`
      : null;
  return (
    <div className="space-y-5">
      <section className={panel} aria-label="Package run">
        <h2 className="break-all font-semibold">Package {packageId}</h2>
        <p className={`${muted} break-all`}>Workflow {workflow}</p>
        {run.isPending && <p role="status">Reading the run…</p>}
        {awaiting && (
          <p role="status">
            No execution is available for this workflow. If the package is still queued, Sources controls when it
            starts. This tab checks again every 15 seconds.
          </p>
        )}
        {run.isError && !awaiting && <p role="alert">Could not read this run: {run.error.message}</p>}
        {run.isError && (
          <Button type="button" variant="outline" onClick={() => void run.refetch()}>
            Check again
          </Button>
        )}
        {run.data && !run.isError && !status && (
          <p role="alert">The server returned progress for a different package. Nothing from that run is shown.</p>
        )}
        {status && (
          <p role="status">
            {status.state.replaceAll("_", " ")} · {status.members.length} reported{" "}
            {status.members.length === 1 ? "member" : "members"}
          </p>
        )}
        {status?.error && <p role="alert">{status.error}</p>}
        {status?.pollers === 0 && runIsOpen(status.state) && (
          <p role="alert">No worker is polling this run’s task queue.</p>
        )}
        {status && status.brain_stages_enabled === false && <p className={muted}>Brain stages are off for this run.</p>}
      </section>
      {(selected || began.length > 0) && (
        <>
          <section className={panel} aria-label="File progress and review">
            <div className="grid grid-cols-1 items-end gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
              <label className="block min-w-0 max-w-2xl text-sm font-medium">
                File
                <select
                  className="mt-1 block min-h-11 w-full min-w-0 rounded-pw-control border border-pw-border-control bg-pw-surface px-2 text-base focus-visible:outline-2 focus-visible:outline-pw-accent sm:text-sm"
                  value={selected ? memberIdentity(selected) : ""}
                  onChange={(event) => selectFile(event.target.value)}
                >
                  {!selected && (
                    <option value="" disabled>
                      Select a reported file
                    </option>
                  )}
                  {began.map((member) => (
                    <option key={memberIdentity(member)} value={memberIdentity(member)}>
                      {member.path}
                      {member.pause ? ` · ${member.pause}` : ""}
                    </option>
                  ))}
                </select>
              </label>
              {reviewHref && (
                <Button asChild className="min-h-11 justify-self-start">
                  <AppLink href={reviewHref}>Open P1 metadata review</AppLink>
                </Button>
              )}
            </div>
            {selected && (
              <>
                <dl className="grid grid-cols-2 gap-3 text-sm md:grid-cols-4">
                  <RunValue label="Stage" value={selected.stage || selected.step} />
                  <RunValue label="Format" value={selected.detected_format} />
                  <RunValue label="Route" value={selected.route} />
                  <RunValue label="Record count" value={recordCountText(selected).text} />
                </dl>
                {selected.verify_result && (
                  <p className={muted}>
                    Verification: {selected.verify_result}
                    {selected.verify_message ? ` · ${selected.verify_message}` : ""}
                  </p>
                )}
                {(selected.error || selected.stage_error || selected.context_products_error) && (
                  <p role="alert">
                    {[
                      ...new Set(
                        [selected.error, selected.stage_error, selected.context_products_error].filter(Boolean)
                      ),
                    ].join(" · ")}
                  </p>
                )}
                {status && runIsOpen(status.state) && (review.isError || reviewRun?.error) && (
                  <p role="alert">Could not read pending review: {review.error?.message || reviewRun?.error}</p>
                )}
                {pending && (
                  <p className={muted}>
                    Waiting at {pending.pause} · Revision {pending.revision}
                    {pending.proposal ? ` · ${pending.proposal.fields.length} proposed fields` : ""}
                  </p>
                )}
                {!pending && selected.pause && (
                  <p className={muted}>{selected.pause} reported in progress. Waiting for matching review details.</p>
                )}
                {reader && (
                  <AppLink
                    className="text-sm text-pw-accent underline underline-offset-4"
                    href={`/workspace?${new URLSearchParams(reader)}`}
                  >
                    Open full source reader
                  </AppLink>
                )}
              </>
            )}
          </section>
        </>
      )}
      {p3Review && (
        <CandidateDecision key={JSON.stringify([p3File, p3Batch])} batchRef={p3Review} container={container} />
      )}
      {selected && (
        <>
          {selected.occurrence_id && selected.version_id ? (
            <RunComparison
              key={JSON.stringify([
                selected.occurrence_id,
                selected.version_id,
                selected.generation_id,
                reviewSelection && reviewSelection.p2_workflow_id,
              ])}
              selection={
                reviewSelection || {
                  unit_id: packageId,
                  occurrence_id: selected.occurrence_id,
                  version_id: selected.version_id,
                }
              }
            />
          ) : (
            <p className={muted}>
              Comparison is unavailable until this run reports an exact source version for the file.
            </p>
          )}
        </>
      )}
    </div>
  );
}

function RunValue({ label, value }: { label: string; value?: string }) {
  return (
    <div className="min-w-0">
      <dt className={muted}>{label}</dt>
      <dd className="break-words">{value || "Not reported"}</dd>
    </div>
  );
}

function RunComparison({ selection }: { selection: ContextSelection }) {
  const [after, setAfter] = useState(-1);
  const sourceSelection = {
    unit_id: selection.unit_id,
    occurrence_id: selection.occurrence_id,
    version_id: selection.version_id,
  };
  const original = useQuery({
    queryKey: ["context-reader", sourceSelection, "source"],
    queryFn: ({ signal }) => readContextSource(sourceSelection, signal),
    retry: false,
  });
  const records = useQuery({
    queryKey: ["context-reader", selection, "processing-records", after],
    queryFn: ({ signal }) => readContextRecords(selection, after, 25, signal),
    enabled: !!selection.generation_id,
    retry: false,
  });
  const source = original.data;
  const page = records.data;
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2" aria-label="Original and extraction comparison">
      <div className="min-w-0 space-y-2">
        {original.isPending && <p role="status">Reading the exact original…</p>}
        {original.isError && (
          <div role="alert">
            <p>Original unavailable: {original.error.message}</p>
            <Button type="button" variant="outline" onClick={() => void original.refetch()}>
              Retry original
            </Button>
          </div>
        )}
        {!!source?.warnings?.length && <p role="alert">Original withheld: {source.warnings.join(" ")}</p>}
        {source && !source.warnings?.length && !original.isError && (
          <>
            <ContextOriginalPreview selection={sourceSelection} source={source.source} />
            <a
              href={contextOriginalUrl(sourceSelection)}
              className="text-sm text-pw-accent underline underline-offset-4"
            >
              Open exact original file
            </a>
          </>
        )}
      </div>
      <section className={panel} aria-label="Retained extraction">
        <h2 className="font-semibold">Retained extraction</h2>
        {!selection.generation_id && (
          <p className={muted}>This run hasn’t reported a parser generation for this file.</p>
        )}
        {selection.generation_id && records.isPending && <p role="status">Reading retained parser records…</p>}
        {records.isError && (
          <div role="alert">
            <p>Retained extraction unavailable: {records.error.message}</p>
            <Button type="button" variant="outline" onClick={() => void records.refetch()}>
              Retry extraction read
            </Button>
          </div>
        )}
        {!!page?.warnings?.length && <p role="alert">Records withheld: {page.warnings.join(" ")}</p>}
        {page && !page.warnings?.length && !records.isError && (
          <>
            <dl className="grid grid-cols-2 gap-3">
              <RunValue label="Parser used" value={page.generation.parser_id} />
              <RunValue label="Parser version" value={page.generation.parser_version} />
            </dl>
            {!page.items.length && <p className={muted}>This page contains no retained records.</p>}
            <ul className="max-h-[55dvh] space-y-2 overflow-auto">
              {page.items.map((item, index) => (
                <li key={`${item.ordinal}:${index}`} className="border-b border-pw-border-subtle pb-2 text-sm">
                  <details>
                    <summary className="cursor-pointer break-all">
                      {item.ordinal} · {item.kind} · {item.native_id}
                    </summary>
                    {item.warning && <p role="alert">{item.warning}</p>}
                    {item.content && <p className="whitespace-pre-wrap break-words">{item.content}</p>}
                    <pre className="max-h-72 overflow-auto whitespace-pre-wrap break-words text-xs">
                      {JSON.stringify(item.native, null, 2)}
                    </pre>
                  </details>
                </li>
              ))}
            </ul>
            <div className="flex gap-2">
              {after !== -1 && (
                <Button type="button" variant="outline" onClick={() => setAfter(-1)}>
                  First page
                </Button>
              )}
              {page.next_after_ordinal !== null && (
                <Button type="button" variant="outline" onClick={() => setAfter(page.next_after_ordinal!)}>
                  Next page
                </Button>
              )}
            </div>
          </>
        )}
      </section>
    </div>
  );
}
