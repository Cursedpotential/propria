import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AppLink } from "@/lib/router-compat";
import { typeLabel } from "@/lib/labels";
import { chatClaimApi, chatClaimReviewHref, type ConversationCoverageTurn } from "@/lib/chat-claim-review";

const pageSize = 10;
const isUser = (role: string) => ["user", "human"].includes(role.toLowerCase());

function CandidateLinks({ candidates }: Pick<ConversationCoverageTurn, "candidates">) {
  if (!candidates.length) return null;
  return (
    <ul className="space-y-1">
      {candidates.map((candidate) => (
        <li key={`${candidate.id}/${candidate.start}/${candidate.end}`}>
          <AppLink className="underline" href={chatClaimReviewHref(candidate.id)}>
            {typeLabel(candidate.reading)} · Pass {candidate.pass_number} · {typeLabel(candidate.status)} · [{candidate.start}, {candidate.end})
          </AppLink>
        </li>
      ))}
    </ul>
  );
}

function annotate(turn: ConversationCoverageTurn) {
  const text = Array.from(turn.text);
  const parts: Array<{ start: number; text: string; missed: boolean }> = [];
  const append = (start: number, end: number, candidate: boolean) => {
    if (start >= end) return;
    const part = text.slice(start, end).join("");
    parts.push({ start, text: part, missed: !candidate && /[\p{L}\p{N}]/u.test(part) });
  };
  let cursor = 0;
  for (const { start, end } of [...turn.candidates].sort((a, b) => a.start - b.start)) {
    if (start < 0 || end <= start || end > text.length || end <= cursor) continue;
    append(cursor, start, false);
    append(Math.max(cursor, start), end, true);
    cursor = end;
  }
  append(cursor, text.length, false);
  return { turn, parts, hasMissed: parts.some((part) => part.missed) };
}

export function ChatConversationCoverage({ id }: { id: string }) {
  const [open, setOpen] = useState(false);
  const [missedOnly, setMissedOnly] = useState(false);
  const [page, setPage] = useState(0);
  const coverage = useQuery({
    queryKey: ["chat-claim-conversation-coverage", id],
    queryFn: ({ signal }) => chatClaimApi.coverage(id, signal),
    enabled: open,
    retry: false,
  });
  const { users, context } = useMemo(() => {
    const users = [];
    const context = new Map<number, ConversationCoverageTurn[]>();
    let previousUser: number | undefined;
    let leading: ConversationCoverageTurn[] = [];
    for (const turn of coverage.data?.turns ?? []) {
      if (isUser(turn.role)) {
        users.push(annotate(turn));
        previousUser = turn.turn;
        context.set(turn.turn, leading);
        leading = [];
      } else if (previousUser === undefined) {
        leading.push(turn);
      } else {
        context.get(previousUser)?.push(turn);
      }
    }
    return { users, context };
  }, [coverage.data]);
  const visible = missedOnly ? users.filter((item) => item.hasMissed) : users;
  const pages = Math.max(1, Math.ceil(visible.length / pageSize));
  const current = Math.min(page, pages - 1);

  return (
    <details className="space-y-3" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer font-medium">Conversation coverage</summary>
      {coverage.isLoading && <p role="status">Loading conversation coverage…</p>}
      {coverage.error && (
        <div className="space-y-2">
          <p role="alert">{coverage.error.message}</p>
          <button type="button" className="pw-button" onClick={() => void coverage.refetch()}>Retry coverage</button>
        </div>
      )}
      {coverage.data && (
        <>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={missedOnly} onChange={(event) => {
              setMissedOnly(event.target.checked);
              setPage(0);
            }} />
            Only turns with user wording outside candidate spans
          </label>
          <p className="text-pw-text-muted">Highlighted text is outside candidate spans.</p>
          <p role="status">{visible.length} of {users.length} user turns</p>
          <ol className="space-y-3" start={current * pageSize + 1}>
            {visible.slice(current * pageSize, (current + 1) * pageSize).map(({ turn, parts }) => (
              <li key={turn.turn} className="space-y-2 rounded-pw-control border border-pw-border-subtle p-3">
                <h3 className="font-medium">User turn {turn.turn}</h3>
                <p className="whitespace-pre-wrap break-words">
                  {parts.map((part) => part.missed
                    ? <mark key={part.start} className="bg-pw-surface-hover text-pw-text-primary underline decoration-dotted">{part.text}</mark>
                    : <span key={part.start}>{part.text}</span>)}
                </p>
                <CandidateLinks candidates={turn.candidates} />
                {!!context.get(turn.turn)?.length && (
                  <details className="space-y-2 text-pw-text-muted">
                    <summary className="cursor-pointer">Nearby conversation context</summary>
                    {context.get(turn.turn)?.map((neighbor) => (
                      <div key={neighbor.turn}>
                        <h4>{typeLabel(neighbor.role)} turn {neighbor.turn}</h4>
                        <p className="whitespace-pre-wrap break-words">{neighbor.text}</p>
                        <CandidateLinks candidates={neighbor.candidates} />
                      </div>
                    ))}
                  </details>
                )}
              </li>
            ))}
          </ol>
          {pages > 1 && (
            <nav aria-label="Coverage pages" className="flex items-center gap-2">
              <button type="button" className="pw-button" disabled={current === 0} onClick={() => setPage(current - 1)}>
                Previous
              </button>
              <span role="status">Page {current + 1} of {pages}</span>
              <button type="button" className="pw-button" disabled={current + 1 === pages} onClick={() => setPage(current + 1)}>
                Next
              </button>
            </nav>
          )}
        </>
      )}
    </details>
  );
}
