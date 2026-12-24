import { useState } from "react";
import { useQueries, useQuery } from "@tanstack/react-query";
import { WorkspaceFrame, workspaceLink } from "@/app/unit-workspace/workspace-chrome";
import "@/app/unit-workspace/workspace.css";
import { processSmsBackup, smsReads, saveSmsChoices, finishSmsReview, smsAttachmentPath, type SmsSource } from "@/lib/platform-workbench-api";
import { Button } from "@/components/ui/button";
import { SmsWorkspace } from "@/surfaces/redesign/sms-workspace";

export default function SmsPage() {
  return <WorkspaceFrame current="sms" crumbs="SMS review"><SmsReview /></WorkspaceFrame>;
}

function ImportBackup({ queue, openReview, showExport, busy, setBusy }: {
  busy: boolean;
  setBusy: (busy: boolean) => void;
  queue: SmsSource[];
  openReview: (id: string) => Promise<void>;
  showExport: (id: string, source: SmsSource) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [id, setId] = useState("");
  const [lines, setLines] = useState("");
  const [error, setError] = useState("");
  const placed = useQuery({
    queryKey: ["platform-sms", "sources"],
    queryFn: ({ signal }) => smsReads.sources(signal),
    enabled: expanded, retry: false, refetchOnWindowFocus: false,
  });
  const available = (placed.data?.items ?? []).filter(item =>
    item.holder === "matt" && !queue.some(other => other.source_id === item.source_id)
  ).sort((a, b) => b.file_name.localeCompare(a.file_name));
  const chosen = available.find(item => item.source_id === id);
  const past = useQuery({
    queryKey: ["platform-sms", "exports", id],
    queryFn: ({ signal }) => smsReads.runs(id, signal),
    enabled: expanded && Boolean(chosen), retry: false,
  });
  const last = past.data?.items[0];
  async function process() {
    if (!chosen?.processing_ready || busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await processSmsBackup(chosen.source_id, lines.split(/[,\n]/).map(s => s.trim()).filter(Boolean));
      if (result.export) { showExport(result.export.run_id, chosen); setExpanded(false); }
      else {
        await openReview(chosen.source_id);
        setExpanded(false);
        setId("");
        setLines("");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not process this backup.");
    } finally {
      setBusy(false);
    }
  }
  return <section aria-label="Backup import" className="text-sm">
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-pw-border-subtle py-1">
      <Button type="button" size="sm" variant="outline" disabled={busy} aria-expanded={expanded}
        onClick={() => setExpanded(!expanded)}>{expanded ? "Close backups" : "Backups"}</Button>
      <a className="underline" href="/workspace?view=units&src_data=browse">Browse files</a>
      <a className="underline" href={workspaceLink("viewer")}>Messages</a>
    </div>
    {expanded && <div className="mt-2 grid gap-2 rounded-pw-control border border-pw-border-subtle p-2 sm:p-3">
      {placed.isPending ? <p role="status">Reading placed backups…</p> :
        placed.isError ? <p role="alert">{placed.error.message}</p> :
        !available.length ? <p>No other placed SMS backups found.</p> :
        <select aria-label="Placed SMS backup" className="w-full min-w-0 rounded bg-pw-surface-raised p-2"
          value={id} disabled={busy} onChange={e => { setId(e.target.value); setLines(""); setError(""); }}>
          <option value="">Choose a backup</option>
          {available.map(s => <option key={s.source_id} value={s.source_id}>{s.file_name} · {s.processing_ready ? "Ready" : "Move incomplete"}</option>)}
        </select>}
      {chosen && <>
        {!chosen.processing_ready && <div role="status" className="flex items-center gap-3">
          <span>Cell move incomplete</span>
          {chosen.cell_id && chosen.package_id && <a className="underline"
            href={"/workspace?" + new URLSearchParams({ view: "units", source_mode: "intake", src_data: "cells",
              studio_view: "containers", container: chosen.cell_id, studio_container: chosen.cell_id,
              studio_package: chosen.package_id })}>View Package</a>}
        </div>}
        {past.isError && <p role="alert">{past.error.message}</p>}
        {last && <button className="text-left underline" disabled={busy}
          onClick={() => showExport(last.run_id, chosen)}>View last export · {last.status} · {new Date(last.created_at).toLocaleString()}</button>}
        {chosen.processing_ready && <>
        <label className="min-w-0 text-xs">Your number on this device, if known
          <input className="mt-1 block w-full rounded bg-pw-surface-raised p-2" type="tel" disabled={busy}
            value={lines} onChange={e => setLines(e.target.value)} placeholder="Leave blank to reuse saved lines, or separate numbers with commas" />
        </label>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <Button size="sm" disabled={busy || past.isPending || past.isError || last?.status === "running"} onClick={process}>
            {busy ? "Reading backup…" : last ? "Process again" : "Process backup"}
          </Button>
          <p className="text-xs text-pw-text-muted">Saved choices are reused. Fully decided backups export automatically.</p>
        </div>
        </>}
      </>}
      {error && <p role="alert">{error} Check the review queue and last export before starting again.</p>}
    </div>}
  </section>;
}

type Job = { run: string; source: string; name: string };

function ExportAttachments({ runId }: { runId: string }) {
  const [expanded, setExpanded] = useState(false);
  const attachments = useQuery({
    queryKey: ["platform-sms", "run-attachments", runId],
    queryFn: ({ signal }) => smsReads.attachments(runId, signal),
    enabled: expanded, retry: false, refetchOnWindowFocus: false, refetchOnReconnect: false,
  });
  const items = attachments.data?.items ?? [];
  return <>
    <button type="button" className="underline" aria-expanded={expanded}
      aria-controls="sms-export-attachments" onClick={() => setExpanded(!expanded)}>
      {expanded ? "Hide attachments" : "Attachments"}
    </button>
    {expanded && <div id="sms-export-attachments"
      className="absolute inset-x-0 bottom-full max-h-[45vh] overflow-auto border-t border-pw-border-subtle bg-pw-canvas p-3">
      {attachments.isPending ? <p role="status">Opening attachments…</p> :
        attachments.isError ? <div>
          <p role="alert">{attachments.error.message}</p>
          <button type="button" className="underline" onClick={() => void attachments.refetch()}>Retry attachments</button>
        </div> :
        !items.length ? <p>No attachments in this export.</p> :
        <ul aria-label="Export attachments" className="grid gap-2">
          {items.map(item => <li key={item.index}>
            <a className="break-all underline" href={smsAttachmentPath(runId, item.index)}
              target="_blank" rel="noreferrer">{item.file_name || `Attachment ${item.index}`}</a>
            <span className="ml-2 text-pw-text-muted">{item.mime_type}</span>
          </li>)}
        </ul>}
    </div>}
  </>;
}

function SmsReview() {
  const [processing, setProcessing] = useState(false);
  const [jobs, setJobs] = useState<Job[]>(() => {
    const run = new URLSearchParams(location.search).get("export");
    return run ? [{ run, source: "", name: "SMS" }] : [];
  });
  const [focus, setFocus] = useState("");
  function showExport(run: string, source: SmsSource) {
    setJobs(prev => [{ run, source: source.source_id, name: source.file_name }, ...prev.filter(j => j.run !== run)]);
    setFocus(run);
  }
  const sources = useQuery({
    queryKey: ["platform-sms", "review"],
    queryFn: ({ signal }) => smsReads.review(signal),
    retry: false, refetchOnWindowFocus: false, refetchOnReconnect: false,
  });
  const progress = useQueries({ queries: jobs.map(job => ({
    queryKey: ["platform-sms", "run", job.run],
    queryFn: ({ signal }: { signal: AbortSignal }) => smsReads.run(job.run, signal),
    refetchInterval: (query: { state: { data?: { workflow_status?: string } } }) =>
      query.state.data?.workflow_status === "running" ? 3000 : false as const,
    retry: false,
  })) });
  const queue = sources.data?.items ?? [];
  const items = queue.filter(s => !jobs.some((job,i) =>
    job.source === s.source_id && progress[i]?.data?.workflow_status !== "failed"));
  const reviews = useQueries({ queries: items.map(s => ({
    queryKey: ["platform-sms", "threads", s.source_id],
    queryFn: ({ signal }: { signal: AbortSignal }) => smsReads.threads(s.source_id, signal),
    gcTime: 0, retry: false, refetchOnWindowFocus: false, refetchOnReconnect: false,
  })) });
  const pages = Object.fromEntries(items.flatMap((s,i) => {
    const page = reviews[i]?.data;
    return page ? [[s.source_id, page] as const] : [];
  }));
  const picker = <ImportBackup queue={queue} busy={processing} setBusy={setProcessing} showExport={showExport} openReview={async id => {
    const refreshed = await sources.refetch({ throwOnError: true });
    if (!refreshed.data?.items.some(s => s.source_id === id)) throw new Error("This backup has no open review.");
    setJobs(prev => prev.filter(job => job.source !== id));
  }} />;
  const current = Math.max(0, jobs.findIndex(job => job.run === focus));
  const job = jobs[current];
  const check = progress[current];
  const result = check?.data;
  const running = progress.filter(p => p.isPending || p.data?.workflow_status === "running").length;
  const receipt = result?.status === "completed" ?
    [result.rows_added == null ? "RAW recorded" : `${result.rows_added.toLocaleString()} new in RAW`,
      result.rows_already_present != null && `${result.rows_already_present.toLocaleString()} already saved`,
      result.cache_flushed_at && "cache cleared"].filter(Boolean).join(" · ") : "";
  const state = check?.error ? check.error.message :
    result?.status === "failed" || result?.workflow_status === "failed" ? result.error || "Workflow failed. Check Activity." :
    check?.isPending ? "Checking…" : result?.workflow_status === "running" ? (receipt ? "Finishing…" : "Checking and saving…") :
    result?.workflow_status === "completed" ? "Finished" : "Completion unverified";
  const loaded = items.filter(s => pages[s.source_id]);
  const loading = sources.isPending || reviews.some(r => r.isPending);
  return <div className="flex min-h-full flex-col">
    <div className="grow">
      {sources.error && <div role="alert" className="px-3 py-2">
        <p>{sources.error.message}</p>
        <Button size="sm" variant="outline" onClick={() => void sources.refetch()}>Retry review queue</Button>
      </div>}
      {reviews.map((q,i) => q.error && <div key={items[i].source_id} role="alert" className="px-3 py-2">
        <p>{items[i].file_name}: {q.error.message}</p>
        <Button size="sm" variant="outline" onClick={() => void q.refetch()}>Retry backup review</Button>
      </div>)}
      {sources.isPending ? <p role="status" className="px-3 py-2">Checking placed backups and the saved review queue...</p> :
        reviews.some(r => r.isPending) && <p role="status" className="px-3 py-2">Opening backup reviews... {loaded.length} of {items.length}</p>}
      {!loading && (loaded.length ? <SmsWorkspace data={{ sources: { items: loaded }, threads: pages }}
        live={{ importControls: picker, processing,
          submit: async (choices, ready) => {
            await saveSmsChoices(choices);
            for (const id of ready) {
              const page = pages[id];
              const result = await finishSmsReview(id, page.cell_id, page.version);
              showExport(result.run_id, loaded.find(s => s.source_id === id)!);
            }
            if (choices.size) await Promise.all(reviews.map((q,i) =>
              !ready.includes(items[i].source_id) && q.data && q.refetch({ throwOnError: true })));
          },
        }} /> : <section className="mx-auto w-full max-w-5xl px-3 py-2">{picker}{!sources.error && !items.length && <p className="py-3 text-sm text-pw-text-muted">No backups waiting for review.</p>}</section>)}
    </div>
    {job && <footer className="sticky bottom-0 z-20 flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 border-t border-pw-border-subtle bg-pw-canvas px-3 py-1.5 text-xs">
      {jobs.length > 1 ? <select className="max-w-[32%] bg-pw-surface-raised" aria-label="Export receipt" value={job.run}
        onChange={e => setFocus(e.target.value)}>{jobs.map((j,i) => <option key={j.run} value={j.run}>{j.name} · {progress[i]?.data?.workflow_status ?? "Checking"}</option>)}</select>
        : <span className="max-w-[42%] truncate" title={result?.source_file_name || job.name}>{result?.source_file_name || job.name}</span>}
      <span className="min-w-0 flex-1 break-words" role="status">{[running > 1 && `${running} active`,receipt,state].filter(Boolean).join(" · ")}</span>
      <nav aria-label="Export receipt actions" className="flex flex-wrap items-center gap-x-3">
        {result?.status === "completed" && <ExportAttachments key={job.run} runId={job.run} />}
        <a className="underline" href={workspaceLink("viewer") + "&table=sms_raw"}>RAW</a>
        <a className="underline" href="/activity">Activity</a>
        <button type="button" className="underline" aria-label="Refresh status" onClick={() => void check.refetch()}>Refresh</button>
      </nav>
    </footer>}
  </div>;
}
