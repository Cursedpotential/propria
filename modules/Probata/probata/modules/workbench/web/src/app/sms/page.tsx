import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { WorkspaceFrame } from "@/app/unit-workspace/workspace-chrome";
import "@/app/unit-workspace/workspace.css";
import { processSmsBackup, smsReads, submitSmsReview, type SmsSource } from "@/lib/platform-workbench-api";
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
  showExport: (id: string) => void;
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
    if (!chosen || busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await processSmsBackup(chosen.source_id, lines.split(/[,\n]/).map(s => s.trim()).filter(Boolean));
      if (result.export) showExport(result.export.run_id);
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
  return <div className="mx-auto w-full max-w-3xl px-3 py-3 text-sm">
    <div className="flex flex-wrap items-center gap-4">
      <a className="underline" href="/workspace?view=units&src_data=browse">Browse files</a>
      <button type="button" className="underline" disabled={busy} aria-expanded={expanded}
        onClick={() => setExpanded(!expanded)}>{expanded ? "Close backup picker" : "Process a placed backup"}</button>
      <a className="underline" href="/sbv/">Messages</a>
    </div>
    {expanded && <div className="mt-3 grid gap-3 rounded-pw-control border border-pw-border-subtle p-3">
      <p>For a new XML, browse files and apply its Package to your SMS Cell first. Only your placed backups appear here. Backups awaiting decisions are below.</p>
      {placed.isPending ? <p role="status">Reading placed backups…</p> :
        placed.isError ? <p role="alert">{placed.error.message}</p> :
        !available.length ? <p>No other placed SMS backups found.</p> :
        <select aria-label="Placed SMS backup" className="w-full min-w-0 rounded bg-pw-surface-raised p-2"
          value={id} disabled={busy} onChange={e => { setId(e.target.value); setLines(""); setError(""); }}>
          <option value="">Choose your backup</option>
          {available.map(s => <option key={s.source_id} value={s.source_id}>{s.file_name} · {s.cell_label} · {s.size.toLocaleString()} bytes</option>)}
        </select>}
      {chosen && <>
        <p className="break-all text-xs text-pw-text-muted">{chosen.b2_address}</p>
        {past.isError && <p role="alert">{past.error.message}</p>}
        {last && <button className="text-left underline" disabled={busy}
          onClick={() => showExport(last.run_id)}>View last export · {last.status} · {new Date(last.created_at).toLocaleString()}</button>}
        <label>Your number on this device, if known
          <input className="mt-1 block w-full rounded bg-pw-surface-raised p-2" type="tel" disabled={busy}
            value={lines} onChange={e => setLines(e.target.value)} placeholder="Leave blank to reuse saved lines, or separate numbers with commas" />
        </label>
        <p>Processing checks saved Keep and Drop choices. If everything is decided, export starts automatically. Otherwise, review the remaining conversations.</p>
        <Button disabled={busy || past.isPending || past.isError || last?.status === "running"} onClick={process}>
          {busy ? "Reading backup…" : last ? "Process again" : "Process backup"}
        </Button>
      </>}
      {error && <p role="alert">{error} Check the review queue and last export before starting again.</p>}
    </div>}
  </div>;
}

function SmsReview() {
  const [processing, setProcessing] = useState(false);
  const [selected, setSelected] = useState("");
  const [runId, setRunId] = useState(() => new URLSearchParams(location.search).get("export") ?? "");
  function showExport(id: string) {
    const url = new URL(location.href);
    if (id) url.searchParams.set("export", id);
    else url.searchParams.delete("export");
    history.replaceState(history.state, "", url);
    setRunId(id);
  }
  const sources = useQuery({
    queryKey: ["platform-sms", "review"],
    queryFn: ({ signal }) => smsReads.review(signal),
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  const items = sources.data?.items ?? [];
  const sourceId = selected || items[0]?.source_id || "";
  const threads = useQuery({
    queryKey: ["platform-sms", "threads", sourceId],
    queryFn: ({ signal }) => smsReads.threads(sourceId, signal),
    enabled: Boolean(sourceId) && !runId,
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  const progress = useQuery({
    queryKey: ["platform-sms", "run", runId],
    queryFn: ({ signal }) => smsReads.run(runId, signal),
    enabled: Boolean(runId),
    refetchInterval: query => query.state.data?.workflow_status === "running" ? 3000 : false,
  });
  if (runId) {
    const result = progress.data;
    const state = result?.workflow_status;
    return <div className="p-5" role="status">
      {progress.error && <p role="alert">{progress.error.message}</p>}
      {result?.status === "completed" ? <>
        <h1 className="font-semibold">{result.rows_added === 0 ? "No new messages added" :
          result.rows_added == null ? "RAW copy recorded" : `${result.rows_added.toLocaleString()} new messages added to RAW`}</h1>
        <p>{result.source_file_name}</p>
        <p>{result.selected_threads.length} conversations selected
          {result.rows_already_present != null && ` · ${result.rows_already_present.toLocaleString()} messages already in RAW`}</p>
      </> :
        result?.status === "failed" ? result.error || "Export failed." : state === "running" ? "Exporting saved conversations…" : null}
      {result?.cache_flushed_at && <p>Temporary cache cleared.</p>}
      {result?.status === "completed" && state === "running" && <p>Finishing cleanup and eligible normalization…</p>}
      {state === "completed" && result?.status === "completed" && <p>Workflow finished. Only tracked direct conversations qualify for the timeline.</p>}
      {state === "failed" && <p role="alert">Workflow failed. Check Activity before starting another export.</p>}
      {result && (!state || state === "unverified") && <p>Could not verify the final workflow status.</p>}
      <div className="mt-4 flex flex-wrap gap-4 underline">
      {result?.tables?.length === 1 && <a href={`/sbv/?table=${encodeURIComponent(result.tables[0])}`}>View RAW</a>}
      <a href="/sbv/">Message timeline</a>
      <a href="/activity">Activity</a>
      <button onClick={() => void progress.refetch()}>Refresh status</button>
      <button onClick={async () => {
        await sources.refetch();
        setSelected("");
        showExport("");
      }}>Continue review</button>
      </div>
    </div>;
  }
  if (sources.isPending || threads.isLoading) return <p className="p-4" role="status">Opening messages…</p>;
  const picker = <ImportBackup queue={items} busy={processing} setBusy={setProcessing} showExport={showExport} openReview={async id => {
    const refreshed = await sources.refetch({ throwOnError: true });
    if (!refreshed.data?.items.some(s => s.source_id === id)) throw new Error("This backup has no open review.");
    setSelected(id);
  }} />;
  const error = sources.error ?? threads.error;
  if (error) return <><p role="alert" className="p-4">{error.message}</p><button className="p-4 underline" onClick={() => location.reload()}>Reload review</button></>;
  if (!sourceId || !threads.data) return <div>{picker}<p className="p-4">No backups waiting for review.</p></div>;
  const page = threads.data;
  return <SmsWorkspace key={sourceId} data={{ sources: { items }, threads: { [sourceId]: page } }}
    live={{
      importControls: picker,
      processing,
      sourceId, selectSource: setSelected,
      submit: async (choices, copy) => {
        const result = await submitSmsReview(sourceId, page.cell_id, page.version, choices, copy);
        if (result) showExport(result.run_id);
        else await threads.refetch({ throwOnError: true });
      },
    }} />;
}
