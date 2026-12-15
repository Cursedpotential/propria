import { useId, useRef, useState, type KeyboardEvent } from "react";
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
  type SmsChoice,
  type SmsThread,
  type SmsThreadPage,
} from "@/lib/platform-workbench-api";
import { countLabel, displayDate } from "./preview-format";
import { Details, Failure, PreviewPage, focus, pane, row, secondary } from "./preview-ui";

export type SmsWorkspaceData = {
  sources: CursorPage<SmsSource>;
  threads: Record<string, SmsThreadPage>;
  runs: Record<string, SmsRunView[]>;
  error?: PlatformError;
};

type SmsLiveRead = {
  version?: string;
  submit: (choices: Map<string, SmsChoice>, copy: boolean) => Promise<void>;
  runs: SmsRun[];
  view?: SmsRunView;
  status?: string;
  selectSource: (id: string) => void;
  selectRun: (id: string) => void;
  loadMore?: () => void;
  loadingMore?: boolean;
};

function Exchange({ thread, label }: { thread: SmsThread; label: string }) {
  const messages = thread.preview;
  if (!messages?.length) return <p role="status">No messages available. Process this backup again before deciding.</p>;
  const lines = messages.map((message, i) => (
    <li key={i} className="py-2">
      <div className={secondary}>
        <strong>{message.type === 2 ? "You" : message.type === 1 ? message.sender || label : "Unknown direction"}</strong>
        {" · "}{message.date ? new Date(message.date * 1000).toLocaleString() : "Date unknown"}
      </div>
      <p className="whitespace-pre-wrap break-words text-sm">{message.body || (message.record_type === 2 ? "MMS without text" : "SMS without text")}</p>
    </li>
  ));
  return <div className="mt-2 rounded border px-3">
    <ol className="divide-y">{lines.slice(0, 4)}</ol>
    {lines.length > 4 && <details>
      <summary className="cursor-pointer py-2 text-sm underline">Show {lines.length - 4} more messages</summary>
      <ol className="max-h-96 divide-y overflow-auto">{lines.slice(4)}</ol>
    </details>}
  </div>;
}

export function SmsWorkspace({ data, live }: { data?: SmsWorkspaceData; live?: SmsLiveRead }) {
  const sourceSelect = useId();
  const backToBackups = useRef<HTMLButtonElement>(null);
  const runButton = useRef<HTMLButtonElement>(null);
  const [sourceId, setSourceId] = useState("");
  const [runId, setRunId] = useState("");
  const [picked, setPicked] = useState<Set<string>>(() => new Set());
  const source = data?.sources.items.find((item) => item.source_id === sourceId);
  const threadPage = data?.threads[sourceId];
  const threads = threadPage?.items ?? [];
  const [choices, setChoices] = useState(new Map<string, SmsChoice>());
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const review = Boolean(live && threads.some(t => t.decision));
  const pending = threads.filter(t => t.decision === "review");
  const left = pending.filter(t => !choices.has(t.thread_key)).length;
  const kept = threads.filter(t => (t.decision === "review" ? choices.get(t.thread_key) : t.decision) === "keep").length;

  async function submit() {
    if (!live || busy) return;
    setBusy(true);
    setNotice("");
    try {
      await live.submit(new Map(pending.flatMap(t => {
        const choice = choices.get(t.thread_key);
        return choice ? [[t.thread_key, choice] as const] : [];
      })), left === 0);
      setChoices(new Map());
      setNotice(left ? "Decisions saved. Review the remaining threads before copying." : "Copy started. Check the run below.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not submit the review.");
    } finally {
      setBusy(false);
    }
  }
  const previewRuns = data?.runs[sourceId] ?? [];
  const runs = live?.runs ?? previewRuns.map(({ run }) => run);
  const selectedRun = live?.view ?? previewRuns.find(({ run }) => run.run_id === runId);
  const readingPreview = Boolean(selectedRun && !live);

  function chooseSource(value: string) {
    setChoices(new Map());
    setNotice("");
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
    <PreviewPage
      title={readingPreview ? "SMS reader" : "SMS backup import"}
      example={Boolean(data)}
      connected={Boolean(live)}
    >
      {readingPreview && (
        <div className="flex flex-wrap items-center gap-3">
          <Button
            ref={backToBackups}
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setRunId("");
              requestAnimationFrame(() => runButton.current?.focus());
            }}
          >
            Back to backups
          </Button>
          <p className={`min-w-0 break-words ${secondary}`}>{source?.file_name}</p>
        </div>
      )}
      {live?.status && (
        <p role="status" className={secondary}>
          {live.status}
        </p>
      )}
      {data?.error && (
        <Failure title={live ? "Could not load SMS data" : "Could not load SMS backups"} error={data.error} />
      )}
      <div
        className={`items-start gap-4 lg:grid-cols-[minmax(15rem,1fr)_minmax(0,3fr)] ${readingPreview ? "hidden" : "grid"}`}
      >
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
            disabled={busy || !data?.sources.items.length}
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
                      onClick={(event) => {
                        setRunId(run.run_id);
                        live?.selectRun(run.run_id);
                        if (!live) {
                          runButton.current = event.currentTarget;
                          requestAnimationFrame(() => backToBackups.current?.focus());
                        }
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
                {review ? `This backup · ${left} undecided · ${kept} Keep · ${threads.length - kept - left} Drop${threadPage?.keep_total != null ? " · Saved Keep list across backups: " + threadPage.keep_total : ""}` : `${picked.size} selected`}
              </p>
            </div>
            {review && (
              <>
                <Button type="button" disabled={busy || live?.view?.run.status === "running" || (left > 0 && !choices.size)}
                  onClick={submit}>
                  {busy ? "Saving…" : left ? "Save decisions" : kept ? "Export Keep to RAW & flush" : "Confirm no keeps & flush"}
                </Button>
                <p className={`w-full ${secondary}`} role="status">
                  {notice || (left
                    ? "Choose Keep or Drop for each new thread. SQLite stays until review is complete."
                    : "Decisions apply across your backups. Only kept threads and their attachments are copied before SQLite is cleared.")}
                </p>
              </>
            )}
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
            {(review ? [...pending, ...threads.filter(t => t.decision !== "review")] : threads).map((thread) => {
              const people = smsParticipants(thread);
              const label = people.map(({ name }) => name).join(", ") || "Unknown participants";
              return (
                <li
                  key={thread.thread_key}
                  className={`${row} ${picked.has(thread.thread_key) ? "bg-pw-surface-selected" : ""}`}
                >
                  {review ? thread.decision === "review" ? (
                    <select aria-label={`Decision for ${label}`} disabled={busy}
                      className={`rounded border bg-pw-surface-raised p-1 ${focus}`}
                      value={choices.get(thread.thread_key) ?? ""}
                      onChange={event => {
                        const next = new Map(choices);
                        if (event.target.value) next.set(thread.thread_key, event.target.value as SmsChoice);
                        else next.delete(thread.thread_key);
                        setChoices(next);
                        setNotice("");
                      }}>
                      <option value="">Review</option>
                      <option value="keep">Keep</option>
                      <option value="always_remove">Drop</option>
                    </select>
                  ) : <span className={secondary}>{thread.decision === "keep" ? "Keep" : "Drop"}</span> : <Checkbox
                    className="mt-1"
                    aria-label={`Select thread: ${label}`}
                    checked={picked.has(thread.thread_key)}
                    onCheckedChange={(checked) => chooseThread(thread.thread_key, checked === true)}
                  />}
                  <div className="min-w-0 grow">
                    <p className="break-words font-medium">{label}</p>
                    {review && <p className={`break-all ${secondary}`}>{thread.thread_key}</p>}
                    <div className={`mt-1 flex flex-wrap gap-x-5 gap-y-1 ${secondary}`}>
                      <span>
                        {thread.sms.toLocaleString()} SMS / {thread.mms.toLocaleString()} MMS
                      </span>
                      <span>
                        {displayDate(smsDate(thread.first_date))} – {displayDate(smsDate(thread.last_date))}
                      </span>
                    </div>
                    {thread.decision === "review" && <Exchange thread={thread} label={label} />}
                    <Details value={{ ...thread, preview: undefined }} />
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
  const { run } = view;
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
      <SmsRunReader view={view} live={live} />
      <SmsHolderField run={run} connected={Boolean(live)} />
    </section>
  );
}

function SmsRunReader({ view, live }: { view: SmsRunView; live?: SmsLiveRead }) {
  const { run, messages, attachments } = view;
  const list = useRef<HTMLOListElement>(null);
  const [selectedIndex, setSelectedIndex] = useState<number>();
  const [mode, setMode] = useState<"message" | "native">("message");
  const selected = messages.items.find((message) => message.idx === selectedIndex) ?? messages.items[0];
  const display = selected ? smsMessageDisplay(selected) : undefined;
  const related = selected ? attachments.items.filter((item) => item.message_index === selected.idx) : [];
  const otherAttachments = attachments.items.filter((item) => !selected || item.message_index !== selected.idx);

  function moveSelection(event: KeyboardEvent<HTMLButtonElement>, position: number) {
    const last = messages.items.length - 1;
    const targets: Record<string, number> = {
      ArrowUp: Math.max(position - 1, 0),
      ArrowDown: Math.min(position + 1, last),
      Home: 0,
      End: last,
    };
    const target = targets[event.key];
    if (target === undefined) return;
    event.preventDefault();
    setSelectedIndex(messages.items[target].idx);
    list.current?.querySelectorAll("button")[target]?.focus();
  }

  return (
    <div className="grid min-w-0 items-start overflow-hidden rounded-pw-control border md:grid-cols-[minmax(11rem,1fr)_minmax(0,2fr)] xl:grid-cols-[minmax(12rem,1fr)_minmax(0,2fr)_minmax(12rem,1fr)]">
      <section aria-label="Messages in source order" className="min-w-0 border-b md:border-b-0 md:border-r">
        <h3 className="border-b px-3 py-2 text-sm font-semibold">Messages in source order</h3>
        {!messages.items.length && !live?.status && <p className={`p-3 ${secondary}`}>No messages available.</p>}
        <ol ref={list} className="max-h-52 divide-y overflow-y-auto md:max-h-[28rem]">
          {messages.items.map((message, position) => {
            const item = smsMessageDisplay(message);
            const active = message.idx === selected?.idx;
            return (
              <li key={message.idx}>
                <button
                  type="button"
                  aria-current={active ? "true" : undefined}
                  tabIndex={active ? 0 : -1}
                  onClick={() => setSelectedIndex(message.idx)}
                  onKeyDown={(event) => moveSelection(event, position)}
                  className={`grid w-full min-w-0 gap-1 border-l-2 px-3 py-2 text-left text-sm outline-offset-[-2px] hover:bg-pw-surface-raised ${focus} ${active ? "border-pw-accent bg-pw-surface-selected" : "border-transparent"}`}
                >
                  <span className="truncate font-medium">{item.sender ?? "Unknown sender"}</span>
                  <span className="truncate text-pw-text-secondary">{item.text ?? "No text in this row."}</span>
                  <span className="text-xs text-pw-text-secondary">{displayDate(item.date)}</span>
                </button>
              </li>
            );
          })}
        </ol>
        {messages.next_cursor !== null && messages.next_cursor !== undefined && (
          <div className="border-t p-3">
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={live?.loadMore}
              disabled={!live?.loadMore || live.loadingMore}
            >
              Load more messages
            </Button>
          </div>
        )}
      </section>

      <section aria-label="Selected message" className="min-w-0 md:min-h-52">
        {selected && display ? (
          <>
            <div role="group" aria-label="Message view" className="flex flex-wrap gap-2 border-b p-2">
              <Button
                type="button"
                size="sm"
                variant={mode === "message" ? "secondary" : "ghost"}
                aria-pressed={mode === "message"}
                onClick={() => setMode("message")}
              >
                Message
              </Button>
              <Button
                type="button"
                size="sm"
                variant={mode === "native" ? "secondary" : "ghost"}
                aria-pressed={mode === "native"}
                onClick={() => setMode("native")}
              >
                Source (Native)
              </Button>
            </div>
            <div className="min-w-0 p-4">
              {mode === "message" ? (
                <>
                  <h3 className="break-words font-semibold">{display.sender ?? "Unknown sender"}</h3>
                  <p className={secondary}>{displayDate(display.date)}</p>
                  <p className="mt-3 whitespace-pre-wrap break-words rounded-pw-control bg-pw-surface-raised p-3">
                    {display.text ?? "No text in this row."}
                  </p>
                </>
              ) : (
                <>
                  <h3 className="font-semibold">Native source row {selected.idx}</h3>
                  <p className={`break-words ${secondary}`}>{run.source_file_name}</p>
                  <Details label="Original locator" value={{ run_id: run.run_id, b2_address: run.source_b2_address }} />
                  <pre
                    tabIndex={0}
                    className={`mt-3 max-h-80 overflow-auto whitespace-pre-wrap break-all text-xs ${focus}`}
                  >
                    {JSON.stringify(selected, null, 2)}
                  </pre>
                </>
              )}
            </div>
          </>
        ) : (
          <p className={`p-4 ${secondary}`}>No message selected.</p>
        )}
      </section>

      <section
        aria-label="Attachments"
        className="min-w-0 border-t p-3 md:col-span-2 xl:col-span-1 xl:border-l xl:border-t-0"
      >
        <h3 className="font-semibold">Attachments</h3>
        {selected && <p className={secondary}>Source row {selected.idx}</p>}
        {related.length > 0 ? (
          <ul className="mt-3 grid gap-3">
            {related.map((item) => (
              <AttachmentLink key={item.index} runId={run.run_id} item={item} connected={Boolean(live)} />
            ))}
          </ul>
        ) : (
          !live?.status && (
            <p className={`mt-2 ${secondary}`}>
              {attachments.next_cursor
                ? "No attachment for this row in the loaded results."
                : selected
                  ? "No attachments for this message."
                  : "No message selected."}
            </p>
          )
        )}
        {otherAttachments.length > 0 && (
          <Details label="Other run attachments">
            <ul className="mt-2 grid gap-3">
              {otherAttachments.map((item) => (
                <AttachmentLink key={item.index} runId={run.run_id} item={item} connected={Boolean(live)} />
              ))}
            </ul>
          </Details>
        )}
        {attachments.next_cursor && (
          <p className={`mt-2 ${secondary}`}>Additional attachments are unavailable in this view.</p>
        )}
      </section>
    </div>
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
