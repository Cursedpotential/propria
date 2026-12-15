import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { WorkspaceFrame } from "@/app/unit-workspace/workspace-chrome";
import "@/app/unit-workspace/workspace.css";
import { smsReads, submitSmsReview } from "@/lib/platform-workbench-api";
import { SmsWorkspace } from "@/surfaces/redesign/sms-workspace";

export default function SmsPage() {
  return <WorkspaceFrame current="sms" crumbs="SMS review"><SmsReview /></WorkspaceFrame>;
}

function SmsReview() {
  const [selected, setSelected] = useState("");
  const [runId, setRunId] = useState("");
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
    refetchInterval: query => query.state.data?.status === "running" ? 3000 : false,
  });
  const error = sources.error ?? threads.error ?? progress.error;
  if (error) return <p role="alert" className="p-4">{error.message}</p>;
  if (runId) {
    const result = progress.data;
    return <div className="p-5" role="status">
      {result?.status === "completed" ? <>
        <h1 className="font-semibold">{result.rows_added === 0 ? "No new messages added" :
          result.rows_added == null ? "Export complete" : `${result.rows_added.toLocaleString()} new messages added to RAW`}</h1>
        <p>{result.source_file_name}</p>
        <p>{result.selected_threads.length} conversations selected
          {result.rows_already_present != null && ` · ${result.rows_already_present.toLocaleString()} messages already in RAW`}</p>
      </> :
        result?.status === "failed" ? result.error || "Export failed." : "Exporting saved conversations…"}
      {result && result.status !== "running" && <button className="ml-3 underline" onClick={async () => {
        await sources.refetch();
        setSelected("");
        setRunId("");
      }}>Continue review</button>}
    </div>;
  }
  if (sources.isPending || threads.isLoading) return <p className="p-4" role="status">Opening messages…</p>;
  if (!sourceId || !threads.data) return <p className="p-4">No backups waiting for review.</p>;
  const page = threads.data;
  return <SmsWorkspace key={sourceId} data={{ sources: { items }, threads: { [sourceId]: page } }}
    live={{
      sourceId, selectSource: setSelected,
      submit: async (choices, copy) => {
        const result = await submitSmsReview(sourceId, page.cell_id, page.version, choices, copy);
        if (result) setRunId(result.run_id);
        else await threads.refetch({ throwOnError: true });
      },
    }} />;
}
