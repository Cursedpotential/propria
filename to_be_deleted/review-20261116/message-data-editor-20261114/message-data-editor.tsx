import { useState, type FormEvent } from "react";
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCheck, History, PencilLine, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { readMessageHistory, readMessageReview, saveMessageReview, type ContextRecord, type ContextSelection, type MessageOverrides, type MessageReviewEdit } from "@/lib/context-reader-client";

const validationLabels = { unreviewed: "Unreviewed", confirmed: "Confirmed", needs_review: "Needs review" } as const;
const control = "w-full rounded-pw-control border border-pw-border-subtle bg-pw-canvas px-3 py-2 text-sm text-pw-text-primary focus-visible:outline focus-visible:outline-pw-accent";

/** Edit one source-anchored message mapping beside the SBV conversation.
 * Inputs: exact generation/record. Output: original/working values and review history.
 * Effects: explicit API saves only; TanStack invalidation refreshes saved bubbles and tables.
 */
export function MessageDataEditor({ selection, record }: { selection: ContextSelection; record: ContextRecord }) {
  const cache = useQueryClient();
  const scope = ["context-reader", selection.unit_id, selection.occurrence_id, selection.version_id];
  const key = [...scope, selection.generation_id, "message-review", record.ordinal];
  const review = useQuery({ queryKey: key, queryFn: ({ signal }) => readMessageReview(selection, record.ordinal, signal), retry: false });
  const [draft, setDraft] = useState<MessageReviewEdit | null>(null);
  const [recipientsText, setRecipientsText] = useState("");
  const [showHistory, setShowHistory] = useState(false);
  const history = useInfiniteQuery({
    queryKey: [...key, "history"], initialPageParam: undefined as number | undefined,
    queryFn: ({ pageParam, signal }) => readMessageHistory(selection, record.ordinal, pageParam, signal),
    getNextPageParam: page => page.next_before_revision ?? undefined, enabled: showHistory, retry: false,
  });
  const save = useMutation({
    mutationFn: (edit: MessageReviewEdit) => saveMessageReview(selection, record.ordinal, edit),
    onSuccess: async data => {
      cache.setQueryData(key, data);
      setDraft(null);
      await cache.invalidateQueries({ queryKey: scope });
    },
  });
  const data = review.data?.review;
  const identityProblem = record.warning || review.data?.warnings?.join(" ")
    || (review.data && (review.data.ordinal !== record.ordinal || review.data.native_id !== record.native_id) ? "The returned message identity does not match this selection." : "");
  function edit() {
    if (!data) return;
    save.reset();
    setRecipientsText(data.effective.recipients.join("\n"));
    setDraft({ expected_revision: data.revision, overrides: { ...data.overrides }, validation: data.validation, reason: "" });
  }
  function change<K extends keyof MessageOverrides>(field: K, value: MessageOverrides[K]) {
    if (draft) setDraft({ ...draft, overrides: { ...draft.overrides, [field]: value } });
  }
  function submit(event: FormEvent) {
    event.preventDefault();
    if (draft && !identityProblem) save.mutate(draft);
  }

  return <section className="min-w-0 rounded-pw-control border border-pw-border-subtle bg-pw-surface" aria-label="Message data editor">
    <header className="flex items-center justify-between gap-3 border-b border-pw-border-subtle px-4 py-3">
      <h4 className="flex items-center gap-2 text-sm font-semibold"><PencilLine size={15} className="text-pw-accent" />Message data</h4>
      {data && <span className="text-xs text-pw-text-muted">{validationLabels[data.validation]} · v{data.revision}</span>}
    </header>
    <div className="space-y-4 p-4">
      {review.isPending && <p role="status" className="text-sm">Reading saved message data…</p>}
      {review.isError && <div role="alert" className="text-sm"><p>{review.error.message}</p><Button size="sm" variant="outline" onClick={() => void review.refetch()}>Retry message data</Button></div>}
      {identityProblem && <p role="alert" className="text-sm text-pw-danger">{identityProblem}</p>}
      {data && <>
        {draft ? <form onSubmit={submit} className="space-y-4" aria-label="Edit message data">
          <fieldset disabled={save.isPending} className="space-y-4 disabled:opacity-70">
            <label className="grid gap-1.5 text-xs font-medium">Sender
              <input aria-label="Sender" className={control} maxLength={512} value={draft.overrides.sender ?? data.original.sender}
                onChange={event => change("sender", event.target.value)} placeholder="Name or source identifier" />
            </label>
            <SourceValue label="sender" value={data.original.sender} changed={draft.overrides.sender !== null} onRestore={() => change("sender", null)} />
            <label className="grid gap-1.5 text-xs font-medium">Recipients · one per line
              <textarea aria-label="Recipients" className={`${control} min-h-20`} value={recipientsText}
                onChange={event => { setRecipientsText(event.target.value); change("recipients", event.target.value.split("\n").map(v => v.trim()).filter(Boolean)); }} />
            </label>
            <SourceValue label="recipients" value={data.original.recipients.join("; ")} changed={draft.overrides.recipients !== null}
              onRestore={() => { change("recipients", null); setRecipientsText(data.original.recipients.join("\n")); }} />
            <label className="grid gap-1.5 text-xs font-medium">Direction · relative to this export
              <select aria-label="Direction" className={control} value={draft.overrides.direction ?? data.original.direction}
                onChange={event => change("direction", event.target.value as MessageOverrides["direction"])}>
                <option value="unknown">Unknown</option><option value="incoming">Incoming</option><option value="outgoing">Outgoing</option>
              </select>
            </label>
            <SourceValue label="direction" value={data.original.direction} changed={draft.overrides.direction !== null} onRestore={() => change("direction", null)} />
            <label className="grid gap-1.5 text-xs font-medium">Validation
              <select aria-label="Validation" className={control} value={draft.validation} onChange={event => setDraft({ ...draft, validation: event.target.value as MessageReviewEdit["validation"] })}>
                {Object.entries(validationLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
            <label className="grid gap-1.5 text-xs font-medium">Review note / reason
              <textarea aria-label="Review note / reason" className={`${control} min-h-20`} required maxLength={2000} value={draft.reason}
                onChange={event => setDraft({ ...draft, reason: event.target.value })} placeholder="What you checked or corrected" />
            </label>
            <p className="text-xs text-pw-text-muted">Saved values apply to this source message. The original record stays available beside the conversation.</p>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" size="sm" disabled={!!identityProblem || !draft.reason.trim()}><CheckCheck size={14} />{save.isPending ? "Saving…" : "Save message data"}</Button>
              <Button type="button" size="sm" variant="outline" onClick={() => { setDraft(null); save.reset(); }}>Cancel</Button>
              <Button type="button" size="sm" variant="ghost" onClick={() => {
                setDraft({ ...draft, overrides: { sender: null, recipients: null, direction: null }, validation: "unreviewed" });
                setRecipientsText(data.original.recipients.join("\n"));
              }}><RotateCcw size={13} />Use source values</Button>
            </div>
          </fieldset>
        </form> : <>
          <dl className="grid grid-cols-[5rem_minmax(0,1fr)] gap-x-3 gap-y-2 text-sm">
            <dt className="text-pw-text-muted">Sender</dt><dd className="break-words">{data.effective.sender || "Not recorded"}</dd>
            <dt className="text-pw-text-muted">Recipients</dt><dd className="break-words">{data.effective.recipients.join("; ") || "Not recorded"}</dd>
            <dt className="text-pw-text-muted">Direction</dt><dd className="capitalize">{data.effective.direction}</dd>
          </dl>
          {data.reason && <p className="whitespace-pre-wrap text-sm">{data.reason}</p>}
          {data.edited_at && <p className="break-words text-xs text-pw-text-muted">Saved {data.edited_at} · {data.edited_by}</p>}
          <Button size="sm" variant="outline" disabled={!!identityProblem} onClick={edit}><PencilLine size={14} />Edit message data</Button>
        </>}
        {data.issues.length > 0 && <ul className="space-y-1 border-l-2 border-pw-attention pl-3 text-xs text-pw-text-muted" aria-label="Message validation issues">{data.issues.map(issue => <li key={issue}>{issue}</li>)}</ul>}
        {save.isSuccess && <p role="status" className="text-sm text-pw-accent">Message data saved.</p>}
        {save.isError && <div role="alert" className="space-y-2 text-sm text-pw-danger"><p>{save.error.message}</p>
          <Button size="sm" variant="outline" onClick={() => { setDraft(null); save.reset(); void review.refetch(); }}>Reload saved message data</Button>
        </div>}
        <details className="border-t border-pw-border-subtle pt-3" onToggle={event => setShowHistory(event.currentTarget.open)}>
          <summary className="cursor-pointer text-xs font-medium"><History size={13} className="mr-1 inline" />Review history</summary>
          <div className="mt-3 space-y-3">
            {history.isPending && <p role="status" className="text-xs">Reading history…</p>}
            {history.isError && <p role="alert" className="text-xs">{history.error.message}</p>}
            {history.data?.pages.flatMap(page => page.items).map(item => <article key={item.revision} className="space-y-1 rounded-pw-control border border-pw-border-subtle p-3 text-xs">
              <p className="font-medium">v{item.revision} · {validationLabels[item.validation]}</p>
              <p className="break-words text-pw-text-muted">{item.edited_at} · {item.edited_by}</p>
              <p className="whitespace-pre-wrap">{item.reason}</p>
              <details><summary className="cursor-pointer text-pw-text-muted">Values and source anchor</summary><pre className="mt-2 max-h-60 overflow-auto whitespace-pre-wrap break-all">{JSON.stringify(item, null, 2)}</pre></details>
            </article>)}
            {history.data?.pages[0].items.length === 0 && <p className="text-xs text-pw-text-muted">No saved reviews yet.</p>}
            {history.hasNextPage && <Button size="sm" variant="outline" disabled={history.isFetchingNextPage} onClick={() => void history.fetchNextPage()}>Older reviews</Button>}
          </div>
        </details>
      </>}
    </div>
  </section>;
}

/** Compare a working field with its original without changing that original. */
function SourceValue({ label, value, changed, onRestore }: { label: string; value: string; changed: boolean; onRestore: () => void }) {
  return <div className="flex flex-wrap items-start justify-between gap-2 text-xs text-pw-text-muted">
    <span className="min-w-0 break-words">Source: {value || "Not recorded"}</span>
    {changed && <button type="button" className="shrink-0 text-pw-accent hover:underline" aria-label={`Use source ${label}`} onClick={onRestore}>Use source value</button>}
  </div>;
}
