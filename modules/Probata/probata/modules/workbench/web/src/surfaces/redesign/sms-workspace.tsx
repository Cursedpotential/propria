import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  smsParticipants, type CursorPage, type SmsSource, type SmsThreadPage, type SmsThread,
  type SmsChoice, type SmsRunView, type PlatformError,
} from "@/lib/platform-workbench-api";

export type SmsWorkspaceData = {
  sources: CursorPage<SmsSource>;
  threads: Record<string, SmsThreadPage>;
  runs?: Record<string, SmsRunView[]>;
  error?: PlatformError;
};

type SmsReview = {
  sourceId: string;
  selectSource: (id: string) => void;
  submit: (choices: Map<string, SmsChoice>, copy: boolean) => Promise<void>;
};

function Exchange({ thread, label }: { thread: SmsThread; label: string }) {
  const messages = thread.preview;
  const [expanded, setExpanded] = useState(false);
  if (!messages?.length) return <p role="alert">Messages unavailable. Reopen this backup before deciding.</p>;
  return <>
    <ol className="mt-2 space-y-2">
      {(expanded ? messages : messages.slice(0, 4)).map((message, i) => {
        const sent = message.type === 2;
        return <li key={i} className={sent ? "ml-auto w-fit max-w-[92%] rounded-lg bg-pw-surface-selected px-3 py-2" : "w-fit max-w-[92%] rounded-lg bg-pw-surface-raised px-3 py-2"}>
          <div className="mb-1 text-xs text-pw-text-muted">
            {sent ? "You" : message.sender || label} · {message.date ? new Date(message.date * 1000).toLocaleString() : "Date unknown"}
          </div>
          <p className="whitespace-pre-wrap text-sm [overflow-wrap:anywhere]">{message.body || (message.record_type === 2 ? "MMS without text" : "SMS without text")}</p>
        </li>;
      })}
    </ol>
    {messages.length > 4 && <button type="button" aria-expanded={expanded} className="mt-2 text-sm underline"
      onClick={() => setExpanded(!expanded)}>{expanded ? "Show fewer" : `Show ${messages.length - 4} more messages`}</button>}
  </>;
}

export function SmsWorkspace({ data, live }: { data?: SmsWorkspaceData; live?: SmsReview }) {
  const sourceId = live?.sourceId ?? data?.sources.items[0]?.source_id ?? "";
  const threads = data?.threads[sourceId]?.items ?? [];
  const pending = threads.filter(t => t.decision === "review" || !live);
  const [choices, setChoices] = useState(new Map<string, SmsChoice>());
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const left = pending.length - choices.size;
  const keeps = threads.filter(t => t.decision === "keep" || choices.get(t.thread_key) === "keep").length;

  async function save() {
    if (!live || busy) return;
    setBusy(true);
    setNotice("");
    try {
      await live.submit(choices, left === 0);
      setChoices(new Map());
      if (left) setNotice("Choices saved.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Could not save decisions.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="mx-auto w-full min-w-0 max-w-3xl px-3 py-2" aria-label="Message review">
    <header className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 border-b bg-pw-canvas py-3">
      <div className="min-w-0 grow">
        <h1 className="text-base font-semibold">{left ? `${left} left to review` : "Ready to export"}</h1>
        <select aria-label="SMS backup" className="mt-1 max-w-full rounded bg-pw-surface-raised px-1 py-1 text-xs"
          value={sourceId} disabled={!live || busy || choices.size > 0} onChange={event => live?.selectSource(event.target.value)}>
          {data?.sources.items.map(s => <option key={s.source_id} value={s.source_id}>{s.file_name}</option>)}
        </select>
      </div>
      <Button disabled={!live || busy || !threads.length || (left > 0 && !choices.size)} onClick={save}>
        {busy ? "Saving…" : left && choices.size ? "Save progress" : keeps || left ? "Save and export" : "Save decisions"}
      </Button>
      {notice && <p role="status" className="w-full text-sm">{notice}</p>}
    </header>
    {pending.length === 0 && <p className="py-3">{keeps} conversations selected by your saved Keep list.</p>}
    <ul className="divide-y">
      {pending.map(thread => {
        const label = smsParticipants(thread).map(p => p.name).join(", ") || thread.thread_key;
        const choice = choices.get(thread.thread_key);
        return <li key={thread.thread_key} className="py-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-0 break-words">
              <h2 className="font-semibold">{label}</h2>
              {label !== thread.thread_key && <p className="break-all text-xs text-pw-text-muted">{thread.thread_key}</p>}
            </div>
            <div role="group" aria-label={`Decision for ${label}`} className="flex gap-2">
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
          <Exchange thread={thread} label={label} />
        </li>;
      })}
    </ul>
    {pending.length > 0 && <p className="py-3 text-sm">Choices apply across backups. Export includes {keeps} kept conversations in this backup.</p>}
  </section>;
}
