import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  smsParticipants, type CursorPage, type SmsSource, type SmsThreadPage, type SmsThread,
  type SmsChoice, type SmsRunView, type PlatformError,
  createSmsExport,
} from "@/lib/platform-workbench-api";

export type SmsWorkspaceData = {
  sources: CursorPage<SmsSource>;
  threads: Record<string, SmsThreadPage>;
  runs?: Record<string, SmsRunView[]>;
  error?: PlatformError;
};

type SmsReview = {
  importControls?: React.ReactNode;
  processing?: boolean;
  submit: (choices: Map<string, SmsChoice>, ready: string[]) => Promise<void>;
};

interface PrintMessage {
  id: string;
  date: number;
  type: number;
  record_type: number;
  body?: string;
  sender?: string;
}

function Exchange({ thread, label, onToggleMessage, selectedMessages }: {
  thread: SmsThread;
  label: string;
  onToggleMessage: (msgId: string) => void;
  selectedMessages: Set<string>;
}) {
  const messages = thread.preview;
  const [expanded, setExpanded] = useState(false);
  if (!messages?.length) return <p role="alert">Messages unavailable. Reopen this backup before deciding.</p>;
  return <>
    <ol aria-label={`Message preview for ${label}`} className="mt-1.5 grid gap-1">
      {(expanded ? messages : messages.slice(0, 4)).map((message, i) => {
        const sent = message.type === 2;
        const timestamp = message.date ? new Date(message.date * 1000) : null;
        const knownDate = timestamp && Number.isFinite(timestamp.getTime()) ? timestamp : null;
        // Use a synthetic ID based on thread_key + index for preview messages
        const msgId = `${thread.thread_key}:${i}`;
        const isSelected = selectedMessages.has(msgId);
        return <li key={i} className={`min-w-0 rounded-pw-control px-2 py-1 sm:grid sm:grid-cols-[minmax(8rem,12rem)_minmax(0,1fr)] sm:items-baseline sm:gap-2 ${sent ? "bg-pw-surface-selected" : "bg-pw-surface-raised"}`}>
          <label className="flex items-start gap-2 cursor-pointer w-full">
            <input type="checkbox" checked={isSelected} onChange={() => onToggleMessage(msgId)} />
            <div className="min-w-0 break-words text-xs leading-relaxed text-pw-text-muted flex-1">
              <span className="font-medium">{sent ? "You" : message.sender || label}</span>
              {knownDate ? <> · <time dateTime={knownDate.toISOString()}>{knownDate.toLocaleString()}</time></> : " · Date unknown"}
            </div>
          </label>
          <p className="whitespace-pre-wrap text-sm leading-relaxed [overflow-wrap:anywhere] sm:col-span-2 sm:col-start-2">{message.body || (message.record_type === 2 ? "MMS without text" : "SMS without text")}</p>
        </li>;
      })}
    </ol>
    {messages.length > 4 && <button type="button" aria-expanded={expanded} className="mt-1 text-xs underline"
      onClick={() => setExpanded(!expanded)}>{expanded ? "Show fewer" : `Show ${messages.length - 4} more messages`}</button>}
  </>;
}

export function SmsWorkspace({ data, live }: { data?: SmsWorkspaceData; live?: SmsReview }) {
  const backups = (data?.sources.items ?? []).map(s => ({ ...s, page: data!.threads[s.source_id] }));
  const pending = new Map<string, { thread: SmsThread; files: string[] }>();
  for (const { file_name, page } of backups) {
    for (const thread of page.items) {
      if (live && thread.decision !== "review") continue;
      const previous = pending.get(thread.thread_key);
      if (!previous) pending.set(thread.thread_key, { thread, files: [file_name] });
      else {
        previous.files.push(file_name);
        if (!previous.thread.preview?.length && thread.preview?.length) previous.thread = thread;
      }
    }
  }
  const [choices, setChoices] = useState(new Map<string, SmsChoice>());
  const [printSelection, setPrintSelection] = useState(new Set<string>()); // thread keys for full-thread export
  const [selectedMessages, setSelectedMessages] = useState(new Set<string>()); // message IDs for per-message export
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const left = [...pending.keys()].filter(key => !choices.has(key)).length;
  const summaries = backups.map(({ source_id, file_name, page }) => {
    const selected = page.items.filter(t => t.decision === "keep" || choices.get(t.thread_key) === "keep");
    const checked = selected.every(t => t.new_messages != null && t.already_present != null);
    const ready = checked && page.items.length > 0 && page.items.every(t =>
      t.decision === "keep" || t.decision === "always_remove" || choices.has(t.thread_key));
    return { source_id, file_name, page, selected, checked, ready,
      fresh: selected.reduce((n,t) => n + (t.new_messages ?? 0), 0),
      present: selected.reduce((n,t) => n + (t.already_present ?? 0), 0) };
  });
  const ready = summaries.filter(s => s.ready);
  const fresh = ready.some(s => s.fresh > 0);
  async function save() {
    if (!live || busy) return;
    setBusy(true);
    setNotice("");
    try {
      await live.submit(choices, ready.map(s => s.source_id));
      setChoices(new Map());
      if (left) setNotice("Choices saved. Undecided conversations stay here.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not save decisions.");
    } finally {
      setBusy(false);
    }
  }
  async function exportPrint() {
    // If per-message selection exists, use those IDs; otherwise fall back to thread keys
    if (selectedMessages.size > 0) {
      setBusy(true);
      try {
        const messageIds = [...selectedMessages];
        const table = "sms_raw";
        const { export_id } = await createSmsExport(table, messageIds, "Selected messages", "");
        window.open(`/workspace/sms/print/${export_id}`, "_blank");
      } catch (error) {
        setNotice(error instanceof Error ? error.message : "Export failed");
      } finally {
        setBusy(false);
      }
    } else if (printSelection.size > 0) {
      setBusy(true);
      try {
        const threadKeys = [...printSelection];
        const table = "sms_raw";
        const { export_id } = await createSmsExport(table, [], "Selected conversations", "", threadKeys);
        window.open(`/workspace/sms/print/${export_id}`, "_blank");
      } catch (error) {
        setNotice(error instanceof Error ? error.message : "Export failed");
      } finally {
        setBusy(false);
      }
    }
  }
  function togglePrintThread(threadKey: string) {
    setPrintSelection(prev => {
      const next = new Set(prev);
      if (next.has(threadKey)) next.delete(threadKey);
      else next.add(threadKey);
      return next;
    });
  }
  function togglePrintMessage(msgId: string) {
    setSelectedMessages(prev => {
      const next = new Set(prev);
      if (next.has(msgId)) next.delete(msgId);
      else next.add(msgId);
      return next;
    });
  }

  return <section className="mx-auto w-full min-w-0 max-w-5xl px-3 py-2" aria-label="Message review">
    {live?.importControls && (busy || choices.size > 0
      ? <p className="border-b border-pw-border-subtle py-1.5 text-xs text-pw-text-muted">Save your decisions before opening another backup.</p>
      : live.importControls)}
    <fieldset disabled={live?.processing} className="min-w-0">
    <header className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b border-pw-border-subtle bg-pw-canvas py-1.5">
      <div className="flex min-w-0 grow flex-wrap items-baseline gap-x-3 gap-y-0.5">
        <h1 className="text-sm font-semibold">{left ? `${left} left to review` : ready.length ? "Ready to export" : "Review decisions"}</h1>
        <p className="text-xs text-pw-text-muted">{backups.length} backups · {ready.length} ready</p>
      </div>
      <div className="flex gap-1">
        <Button size="sm" disabled={!live || busy || (!ready.length && !choices.size)} onClick={save}>
          {busy ? "Saving…" : !ready.length ? "Save progress" : fresh ? "Save and export" : "Save and clear cache"}
        </Button>
        <Button size="sm" variant="outline" disabled={(printSelection.size === 0 && selectedMessages.size === 0) || busy} onClick={exportPrint}>
          Print {printSelection.size + selectedMessages.size}
        </Button>
      </div>
      {notice && <p role="status" className="w-full text-sm">{notice}</p>}
    </header>
    <details className="border-b border-pw-border-subtle py-1.5 text-xs">
      <summary className="cursor-pointer">New messages by backup · counts may overlap</summary>
      {summaries.map(({ source_id, file_name, page, selected, checked, fresh, present }) =>
        <details key={source_id} className="py-1">
          <summary className="cursor-pointer break-words">{file_name} · {checked ? `${fresh.toLocaleString()} new · ${present.toLocaleString()} already in RAW` : "Comparison unavailable"}</summary>
          {selected.map(t => <p key={t.thread_key}>{t.names?.join(", ")} {t.thread_key} · {t.new_messages} new</p>)}
        </details>)}
    </details>
    {summaries.map(({source_id, file_name, page, checked}) =>
      <div key={source_id} className="text-sm">
        {!checked && <p role="alert">{file_name} comparison unavailable. Cache retained.</p>}
        {Number(page.claimed_count) > Number(page.encountered_count) &&
          <p role="alert">{file_name} incomplete. Read {page.encountered_count} of {page.claimed_count} declared records.</p>}
      </div>)}
    <ul className="divide-y">
      {[...pending.values()].map(({thread, files}) => {
        const label = smsParticipants(thread).map(p => p.name).join(", ") || thread.thread_key;
        const choice = choices.get(thread.thread_key);
        const isPrintSelected = printSelection.has(thread.thread_key);
        return <li key={thread.thread_key} className="py-2">
          <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1">
            <div className="min-w-0 flex-1 break-words">
              <h2 className="text-sm font-semibold">{label}</h2>
              {label !== thread.thread_key && <p className="break-all text-xs text-pw-text-muted">{thread.thread_key}</p>}
              <details className="mt-0.5 text-xs text-pw-text-muted">
                <summary className="cursor-pointer">Source {files.length === 1 ? "backup" : `backups (${files.length})`}</summary>
                <ul className="break-all pl-4">
                  {files.map((file, index) => <li className="list-disc" key={`${file}:${index}`}>{file}</li>)}
                </ul>
              </details>
            </div>
            <div role="group" aria-label={`Decision for ${label}`} className="flex shrink-0 gap-1">
              <label className="flex items-center gap-1 text-xs">
                <input type="checkbox" checked={isPrintSelected} onChange={() => togglePrintThread(thread.thread_key)} />
                Print thread
              </label>
              {(["keep", "always_remove"] as const).map(value =>
                <Button key={value} size="sm" variant={choice === value ? "default" : "outline"}
                  disabled={!live || busy || !thread.preview?.length} aria-pressed={choice === value}
                  onClick={() => {
                    const next = new Map(choices);
                    if (choice === value) next.delete(thread.thread_key);
                    else next.set(thread.thread_key, value);
                    setChoices(next);
                    setNotice("");
                  }}>{value === "keep" ? "Keep" : "Drop"}</Button>)}
            </div>
          </div>
          <Exchange thread={thread} label={label} onToggleMessage={togglePrintMessage} selectedMessages={selectedMessages} />
        </li>;
      })}
    </ul>
    {pending.size > 0 && <p className="py-1.5 text-xs text-pw-text-muted">Keep and Drop apply across backups. Saving exports fully decided backups and keeps the rest in review.</p>}
    </fieldset>
  </section>;
}