import { useState } from "react";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { ApiError } from "@/lib/api-client";
import { submitSmsReview, smsReads, type PlatformError } from "@/lib/platform-workbench-api";
import { SmsWorkspace } from "@/surfaces/redesign/sms-workspace";

function readError(error: Error | null): PlatformError | undefined {
  if (!error) return undefined;
  const body = error instanceof ApiError ? (error.body as Partial<PlatformError> | undefined) : undefined;
  return {
    error: typeof body?.error === "string" ? body.error : "sms_read_failed",
    detail: typeof body?.detail === "string" ? body.detail : error.message,
  };
}

import { WorkspaceFrame } from "@/app/unit-workspace/workspace-chrome";
import "@/app/unit-workspace/workspace.css";

export default function SmsPage() {
  return <WorkspaceFrame current="sms" crumbs="SMS review" waiting={false}><SmsReview /></WorkspaceFrame>;
}

function SmsReview() {
  const [sourceId, setSourceId] = useState("");
  const [runId, setRunId] = useState("");
  const sources = useQuery({
    queryKey: ["platform-sms", "sources"],
    queryFn: ({ signal }) => smsReads.sources(signal),
  });
  const threads = useQuery({
    queryKey: ["platform-sms", "threads", sourceId],
    queryFn: ({ signal }) => smsReads.threads(sourceId, signal),
    enabled: Boolean(sourceId),
    staleTime: 0,
    gcTime: 0,
    retry: false,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
  const runs = useQuery({
    queryKey: ["platform-sms", "runs", sourceId],
    queryFn: ({ signal }) => smsReads.runs(sourceId, signal),
    enabled: Boolean(sourceId),
  });
  const run = useQuery({
    queryKey: ["platform-sms", "run", runId],
    queryFn: ({ signal }) => smsReads.run(runId, signal),
    enabled: Boolean(runId),
    refetchInterval: (query) => (query.state.data?.status === "running" ? 3000 : false),
  });
  const readable = run.data?.status === "completed";
  const messages = useInfiniteQuery({
    queryKey: ["platform-sms", "messages", runId],
    queryFn: ({ pageParam, signal }) => smsReads.messages(runId, pageParam, signal),
    initialPageParam: 0 as string | number,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
    enabled: readable,
  });
  const attachments = useQuery({
    queryKey: ["platform-sms", "attachments", runId],
    queryFn: ({ signal }) => smsReads.attachments(runId, signal),
    enabled: readable,
  });
  const error = readError(
    sources.error ?? threads.error ?? runs.error ?? run.error ?? messages.error ?? attachments.error
  );
  const status = sources.isLoading
    ? "Loading SMS backups…"
    : threads.isLoading
      ? "Reading threads from the selected backup…"
      : runs.isLoading
        ? "Loading runs for this backup…"
        : run.isLoading
          ? "Loading the selected run…"
          : run.data?.status === "running"
            ? "The selected run is copying messages…"
            : messages.isLoading || attachments.isLoading
              ? "Loading messages and attachments…"
              : undefined;
  return (
    <>
      <div className="px-4 pt-4">
        <a href="/sbv/" className="text-sm underline">
          Open SBV Messages
        </a>
      </div>
      <SmsWorkspace
        data={{
          sources: sources.data ?? { items: [] },
          threads: threads.data ? { [sourceId]: threads.data } : {},
          runs: {},
          error,
        }}
        live={{
          version: threads.data?.version,
          submit: async (choices, copy) => {
            if (!threads.data) throw new Error("Reload the thread list.");
            const started = await submitSmsReview(sourceId, threads.data.cell_id, threads.data.version, choices, copy);
            if (started) {
              setRunId(started.run_id);
              void runs.refetch();
            }
            await threads.refetch();
          },
          runs: runs.data?.items ?? [],
          view: run.data
            ? {
                run: run.data,
                messages: {
                  items: messages.data?.pages.flatMap((page) => page.items) ?? [],
                  next_cursor: messages.data?.pages.at(-1)?.next_cursor,
                },
                attachments: attachments.data ?? { items: [] },
              }
            : undefined,
          status,
          selectSource: (id) => {
            setSourceId(id);
            setRunId("");
          },
          selectRun: setRunId,
          loadMore: messages.hasNextPage
            ? () => {
                void messages.fetchNextPage();
              }
            : undefined,
          loadingMore: messages.isFetchingNextPage,
        }}
      />
    </>
  );
}
