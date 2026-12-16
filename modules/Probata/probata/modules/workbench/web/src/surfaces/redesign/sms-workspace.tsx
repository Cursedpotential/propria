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
  importControls?: React.ReactNode;
  processing?: boolean;
  submit: (choices: Map<string, SmsChoice>, ready: string[]) => Promise<void>;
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

  return <section className="mx-auto w-full min-w-0 max-w-3xl px-3 py-2" aria-label="Message review">
    {live?.importControls && (busy || choices.size > 0
      ? <p className="text-xs">Save your decisions before opening another backup.</p>
      : live.importControls)}
    <fieldset disabled={live?.processing} className="min-w-0">
    <header className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 border-b bg-pw-canvas py-3">
      <div className="min-w-0 grow">
        <h1 className="text-base font-semibold">{left ? `${left} left to review` : "Ready to export"}</h1>
        <p className="text-xs">{backups.length} backups · {ready.length} ready</p>
      </div>
      <Button disabled={!live || busy || (!ready.length && !choices.size)} onClick={save}>
        {busy ? "Saving…" : !ready.length ? "Save progress" : fresh ? "Save and export" : "Save and clear cache"}
      </Button>
      {notice && <p role="status" className="w-full text-sm">{notice}</p>}
    </header>
    <details className="py-2 text-sm">
      <summary className="cursor-pointer">Check new messages by backup · counts may overlap</summary>
      {summaries.map(({ source_id, file_name, page, selected, checked, fresh, present }) =>
        <details key={source_id} className="py-1">
          <summary>{file_name} · {checked ? `${fresh.toLocaleString()} new · ${present.toLocaleString()} already in RAW` : "Comparison unavailable"}</summary>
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
        return <li key={thread.thread_key} className="py-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-0 break-words">
              <h2 className="font-semibold">{label}</h2>
              <p className="text-xs text-pw-text-muted">{files.join(" · ")}</p>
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
    {pending.size > 0 && <p className="py-3 text-sm">Keep and Drop apply across backups. Saving starts only fully decided backups. The rest stay here.</p>}
    </fieldset>
  </section>;
}
