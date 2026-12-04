import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import {
  smsAttachmentPath,
  smsDate,
  smsHolderRequest,
  smsMessageDisplay,
  smsParticipants,
  smsRunCounts,
  type CursorPage,
  type PlatformError,
  type SmsAttachment,
  type SmsRun,
  type SmsRunView,
  type SmsSource,
  type SmsThread,
} from "@/lib/platform-workbench-api";
import { countLabel, displayDate } from "./preview-format";
import { Details, Failure, PreviewPage, focus, pane, row, secondary } from "./preview-ui";

export type SmsWorkspaceData = {
  sources: CursorPage<SmsSource>;
  threads: Record<string, CursorPage<SmsThread>>;
  runs: Record<string, SmsRunView[]>;
  error?: PlatformError;
};

type SmsLiveRead = {
  runs: SmsRun[];
  view?: SmsRunView;
  status?: string;
  selectSource: (id: string) => void;
  selectRun: (id: string) => void;
  loadMore?: () => void;
  loadingMore?: boolean;
};

export function SmsWorkspace({ data, live }: { data?: SmsWorkspaceData; live?: SmsLiveRead }) {
  const sourceSelect = useId();
  const [sourceId, setSourceId] = useState("");
  const [runId, setRunId] = useState("");
  const [picked, setPicked] = useState<Set<string>>(() => new Set());
  const source = data?.sources.items.find((item) => item.source_id === sourceId);
  const threadPage = data?.threads[sourceId];
  const threads = threadPage?.items ?? [];
  const previewRuns = data?.runs[sourceId] ?? [];
  const runs = live?.runs ?? previewRuns.map(({ run }) => run);
  const selectedRun = live?.view ?? previewRuns.find(({ run }) => run.run_id === runId);

  function chooseSource(value: string) {
    setSourceId(value);
    setPicked(new Set());
    setRunId("");
    live?.selectSource(value);
  }

  function chooseThread(key: string, checked: boolean) {
    setPicked((previous) => {
      const next = new Set(previous);
      if (checked) next.add(key);
      else next.delete(key);
      return next;
    });
  }

  return (
    <PreviewPage title="SMS backup import" example={Boolean(data)} connected={Boolean(live)}>
      {live?.status && (
        <p role="status" className={secondary}>
          {live.status}
        </p>
      )}
      {data?.error && (
        <Failure title={live ? "Could not load SMS data" : "Could not load SMS backups"} error={data.error} />
      )}
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(15rem,1fr)_minmax(0,3fr)]">
        <section className={`${pane} p-4`} aria-labelledby={sourceSelect + "-heading"}>
          <h2 id={sourceSelect + "-heading"} className="font-semibold">
            Backups
          </h2>
          <label className={`mt-3 block ${secondary}`} htmlFor={sourceSelect}>
            SMS backup
          </label>
          <select
            id={sourceSelect}
            value={sourceId}
            onChange={(event) => chooseSource(event.target.value)}
            disabled={!data?.sources.items.length}
            className={`mt-1 w-full rounded-pw-control border border-pw-border-control bg-pw-surface-raised p-2 text-sm ${focus}`}
          >
            <option value="">{data ? "Choose a backup" : "Backups unavailable"}</option>
            {data?.sources.items.map((item) => (
              <option key={item.source_id} value={item.source_id}>
                {item.file_name}
              </option>
            ))}
          </select>
          {data && !data.error && !live?.status && !data.sources.items.length && (
            <p className={`mt-3 ${secondary}`}>No backups found.</p>
          )}
          {data?.sources.next_cursor && (
            <p className={`mt-3 ${secondary}`}>More backups are available when connected.</p>
          )}
          {source && (
            <>
              {typeof source.message_count === "number" && (
                <p className="mt-3 text-sm">{countLabel(source.message_count, "message")}</p>
              )}
              {source.backup_date && <p className={secondary}>Backup date {displayDate(source.backup_date)}</p>}
              <Details value={source} />
            </>
          )}
          {runs.length > 0 && (
            <section className="mt-5 border-t pt-4" aria-label="Runs for this backup">
              <h3 className="text-sm font-semibold">Runs</h3>
              <ul className="mt-1">
                {runs.map((run) => (
                  <li key={run.run_id}>
                    <Button
                      type="button"
                      variant="link"
                      className="max-w-full whitespace-normal break-all px-0 text-left"
                      aria-current={run.run_id === runId ? "true" : undefined}
                      onClick={() => {
                        setRunId(run.run_id);
                        live?.selectRun(run.run_id);
                      }}
                    >
                      {run.run_id}
                    </Button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </section>
        <section className={pane} aria-labelledby={sourceSelect + "-threads"}>
          <header className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
            <div>
              <h2 id={sourceSelect + "-threads"} className="font-semibold">
                Threads
              </h2>
              <p role="status" className={secondary}>
                {picked.size} selected
              </p>
            </div>
            <Button type="button" disabled aria-describedby={sourceSelect + "-action"}>
              Send to Surreal
            </Button>
            <p id={sourceSelect + "-action"} className={`w-full ${secondary}`}>
              {live ? "SMS import writes are unavailable in this view." : "Sending is unavailable in this preview."}
            </p>
          </header>
          {!source && (
            <p className={`p-4 ${secondary}`}>
              {data ? "Choose a backup to see its threads." : "Connect the Platform API to see threads."}
            </p>
          )}
          {source && !live?.status && threads.length === 0 && (
            <p className={`p-4 ${secondary}`}>
              {threadPage ? "No threads found." : "Threads are unavailable for this backup."}
            </p>
          )}
          <ul className="divide-y">
            {threads.map((thread) => {
              const people = smsParticipants(thread);
              const label = people.map(({ name }) => name).join(", ") || "Unknown participants";
              return (
                <li
                  key={thread.thread_key}
                  className={`${row} ${picked.has(thread.thread_key) ? "bg-pw-surface-selected" : ""}`}
                >
                  <Checkbox
                    className="mt-1"
                    aria-label={`Select thread: ${label}`}
                    checked={picked.has(thread.thread_key)}
                    onCheckedChange={(checked) => chooseThread(thread.thread_key, checked === true)}
                  />
                  <div className="min-w-0 grow">
                    <p className="break-words font-medium">{label}</p>
                    <div className={`mt-1 flex flex-wrap gap-x-5 gap-y-1 ${secondary}`}>
                      <span>
                        {thread.sms.toLocaleString()} SMS / {thread.mms.toLocaleString()} MMS
                      </span>
                      <span>
                        {displayDate(smsDate(thread.first_date))} – {displayDate(smsDate(thread.last_date))}
                      </span>
                    </div>
                    <Details value={thread} />
                  </div>
                </li>
              );
            })}
          </ul>
          {threadPage?.next_cursor && (
            <p className={`border-t p-4 ${secondary}`}>More threads are available when connected.</p>
          )}
          {source && picked.size > 0 && (
            <div className="border-t px-4 pb-3">
              <Details label="Selection details" value={{ source_id: sourceId, thread_keys: Array.from(picked) }} />
            </div>
          )}
        </section>
      </div>
      {selectedRun && <SmsRunPanel key={selectedRun.run.run_id} view={selectedRun} live={live} />}
    </PreviewPage>
  );
}

function AttachmentLink({ runId, item, connected }: { runId: string; item: SmsAttachment; connected: boolean }) {
  const path = smsAttachmentPath(runId, item.index);
  return (
    <li>
      {connected ? (
        <a href={path} target="_blank" rel="noreferrer" className={`break-words text-pw-accent underline ${focus}`}>
          {item.file_name}
        </a>
      ) : (
        <span role="link" className="break-words underline decoration-dotted underline-offset-4" aria-disabled="true">
          {item.file_name}
        </span>
      )}
      <span className={`ml-2 ${secondary}`}>
        Row {item.message_index ?? "unknown"}
        {!connected && " · Link disconnected"}
      </span>
      <Details value={{ ...item, content_path: path }} />
    </li>
  );
}

function SmsRunPanel({ view, live }: { view: SmsRunView; live?: SmsLiveRead }) {
  const { run, messages, attachments } = view;
  const counts = smsRunCounts(run);
  const unknownCount = run.status === "running" ? "Pending" : "Unknown";
  return (
    <section className={`${pane} grid gap-4 p-4`} aria-label="SMS run">
      <header>
        <h2 className="text-lg font-semibold">{live ? "Run" : "Run preview"}</h2>
        <p className="break-all font-mono text-sm">{run.run_id}</p>
        <p className={`mt-2 ${secondary}`}>
          {countLabel(counts.messages, "message", unknownCount)} ·{" "}
          {countLabel(counts.attachments, "attachment", unknownCount)}
        </p>
        {live && (
          <a
            href={`/activity?operation=${encodeURIComponent(run.run_id)}`}
            className={`mt-2 inline-block text-sm text-pw-accent underline ${focus}`}
          >
            Open activity
          </a>
        )}
        <Details value={run} />
      </header>
      {run.status === "failed" && (
        <Failure
          title="Send to Surreal failed"
          error={{ error: run.status, detail: run.error || "The run ended before the copy completed." }}
        />
      )}
      <SmsHolderField run={run} connected={Boolean(live)} />
      <div className="grid min-w-0 items-start gap-5 lg:grid-cols-[2fr_1fr]">
        <section aria-label="Messages in source order">
          <h3 className="border-b pb-2 font-semibold">Messages in source order</h3>
          {!messages.items.length && !live?.status && <p className={`pt-2 ${secondary}`}>No messages available.</p>}
          <ol className="divide-y">
            {messages.items.map((message) => {
              const display = smsMessageDisplay(message);
              return (
                <li key={message.idx} className="py-3">
                  <p className={secondary}>
                    Row {message.idx} · {display.sender ?? "Unknown sender"} · {displayDate(display.date)}
                  </p>
                  <p className="mt-1 whitespace-pre-wrap break-words">{display.text ?? "No text in this row."}</p>
                  <Details value={message} />
                </li>
              );
            })}
          </ol>
          {messages.next_cursor !== null && messages.next_cursor !== undefined && (
            <Button
              type="button"
              variant="outline"
              onClick={live?.loadMore}
              disabled={!live?.loadMore || live.loadingMore}
            >
              Load more messages
            </Button>
          )}
        </section>
        <section aria-label="Attachments">
          <h3 className="border-b pb-2 font-semibold">Attachments</h3>
          <ul className="grid gap-3 pt-3">
            {attachments.items.map((attachment) => (
              <AttachmentLink key={attachment.index} runId={run.run_id} item={attachment} connected={Boolean(live)} />
            ))}
          </ul>
          {!attachments.items.length && !live?.status && <p className={secondary}>No attachments available.</p>}
          {attachments.next_cursor && (
            <Button type="button" variant="outline" disabled>
              Load more attachments
            </Button>
          )}
        </section>
      </div>
    </section>
  );
}

function SmsHolderField({ run, connected }: { run: SmsRun; connected: boolean }) {
  const fieldId = useId();
  const [holder, setHolder] = useState(run.backup_holder ?? "");
  const request = holder.trim() ? smsHolderRequest(run.run_id, holder) : undefined;
  return (
    <section className="border-y py-3" aria-labelledby={fieldId + "-label"}>
      <label id={fieldId + "-label"} htmlFor={fieldId} className="font-semibold">
        Who held the device?
      </label>
      <p id={fieldId + "-hint"} className={`mt-1 ${secondary}`}>
        Enter the person’s name as you know it.
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <Input
          id={fieldId}
          className="w-full sm:max-w-xs"
          aria-describedby={fieldId + "-hint"}
          value={holder}
          onChange={(event) => setHolder(event.target.value)}
        />
        <Button type="button" disabled aria-describedby={fieldId + "-offline"}>
          Save holder
        </Button>
      </div>
      <p id={fieldId + "-offline"} className={`mt-2 ${secondary}`}>
        {connected ? "Holder saving is unavailable." : "Saving is disconnected in this preview."}
      </p>
      {request && <Details label="Request details" value={request} />}
    </section>
  );
}
