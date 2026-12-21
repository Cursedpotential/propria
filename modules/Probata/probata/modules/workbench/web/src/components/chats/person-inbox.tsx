import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetch } from "@/lib/api-client";
import { chatClaimReviewHref } from "@/lib/chat-claim-review";
import { PersonGroups } from "./person-groups";

type Entry = {
  candidate_id: string; start: number; end: number; before: string; text: string; after: string;
  state: string; choices: number;
};
type Inbox = { entries: Entry[]; scanned: number; eligible: number; error?: string; enabled: boolean };

export function PersonInbox() {
  const [open, setOpen] = useState(false);
  const query = useQuery({
    queryKey: ["chat-person-inbox"], enabled: open,
    queryFn: ({ signal }) => apiFetch<Inbox>("/v1/review/person-inbox", { signal }),
  });
  const data = query.data;
  return <details className="my-3 rounded border p-3" onToggle={e => setOpen(e.currentTarget.open)}>
    <summary>Person review</summary>
    {open && <>
      <PersonGroups />
      <h3>Mention review</h3>
      <button type="button" className="pw-button" disabled={query.isFetching}
        onClick={() => void query.refetch()}>Refresh</button>
      {query.isFetching && <p role="status">Checking mentions…</p>}
      {(query.error || data?.error) && <p role="alert">The scan could not be confirmed. Refresh to check again.</p>}
      {data && !data.enabled && <p>No extraction runs selected for background matching.</p>}
      {data?.enabled && <p>{data.scanned} of {data.eligible} eligible drafts scanned · {data.entries.length} mentions to review</p>}
      <ol className="max-h-80 space-y-2 overflow-y-auto">
        {data?.entries.map(e => <li className="border-t py-2" key={e.candidate_id + "-" + e.start + "-" + e.end}>
          <strong>{e.state}</strong> · {e.choices} options · draft {e.candidate_id.slice(0, 8)}
          <blockquote>{e.before}<mark>{e.text}</mark>{e.after}</blockquote>
          <a className="pw-button" href={chatClaimReviewHref(e.candidate_id) + "&person_review=1"}>Review with source</a>
        </li>)}
      </ol>
    </>}
  </details>;
}
