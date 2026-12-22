import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { chatClaimApi, type SourceMessage } from "@/lib/chat-claim-review";

const eastern = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  month: "short",
  day: "numeric",
  year: "numeric",
  hour: "numeric",
  minute: "2-digit",
  timeZoneName: "short",
});

function when(date?: string | null) {
  return date ? eastern.format(new Date(date)) : "Unknown";
}

function MessageContext({ candidateId, source }: { candidateId: string; source: SourceMessage }) {
  const [open, setOpen] = useState(false);
  const result = useQuery({
    queryKey: ["assessment-context", candidateId, source.source_id, source.revision],
    queryFn: ({ signal }) => chatClaimApi.context(candidateId, source, signal),
    enabled: open,
    retry: false,
  });
  const rows = result.data?.items ?? [];
  const matched = result.data?.selected_id === source.source_id;
  return (
    <article className="min-w-0 space-y-1 border-t border-pw-border-subtle py-3">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <strong>{source.speaker || source.direction || "Speaker unknown"}</strong>
        <time dateTime={source.date}>{when(source.date)}</time>
      </div>
      <p className="whitespace-pre-wrap break-words">{source.body}</p>
      <details onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary>Open message in context</summary>
        {open && (
          <div className="space-y-2 py-2">
            <p>Same conversation · up to two messages on each side</p>
            {result.isPending ? (
              <p role="status">Opening messages…</p>
            ) : result.isError || !matched ? (
              <p role="alert">{result.error?.message ?? "Couldn’t verify this message in its conversation."}</p>
            ) : (
              <ol className="max-h-80 space-y-2 overflow-y-auto">
                {rows.map((row) => (
                  <li
                    key={row.id}
                    aria-current={row.id === source.source_id ? "true" : undefined}
                    className={row.id === source.source_id ? "border-l-2 border-current pl-2" : "pl-2"}
                  >
                    <strong>
                      {row.id === source.source_id && "Selected · "}
                      {row.sender || row.direction || "Unknown"}
                    </strong>
                    {" · "}
                    {when(row.date)}
                    <p className="whitespace-pre-wrap break-words">{row.body || "No message text"}</p>
                    {row.source_version && (
                      <details className="break-all select-text">
                        <summary>Source version</summary>
                        <p>{row.source_version}</p>
                      </details>
                    )}
                  </li>
                ))}
              </ol>
            )}
            <details>
              <summary>Source references</summary>
              <div className="break-all select-text">
                {source.source_id}
                <br />
                {source.raw_id}
                <br />
                {source.revision}
              </div>
            </details>
          </div>
        )}
      </details>
    </article>
  );
}

export function AssessmentCard({ id, original }: { id: string; original: string }) {
  const client = useQueryClient();
  const queryKey = ["claim-assessment", id];
  const current = useQuery({
    queryKey,
    queryFn: ({ signal }) => chatClaimApi.assessment(id, signal),
    retry: false,
  });
  const start = useMutation({
    mutationFn: () => chatClaimApi.assess(id),
    onSuccess: (data) => client.setQueryData(queryKey, data),
  });
  const card = current.data;
  const messages = card?.messages ?? [];
  const occurrence = card?.occurred;
  const bounds = [occurrence?.start, occurrence?.end].filter(Boolean).map(when).join(" – ");
  return (
    <section aria-label="Evidence Assessment Card" className="min-w-0 space-y-3 border-t border-pw-border-subtle pt-4">
      <h3>Evidence Assessment Card</h3>
      {current.isPending && <p role="status">Checking assessment…</p>}
      {current.isError ? (
        <div role="alert">
          {current.error.message}{" "}
          <button type="button" className="pw-button" onClick={() => void current.refetch()}>
            Refresh
          </button>
        </div>
      ) : (
        card && (
          <>
            {card.state === "running" && (
              <div className="flex items-center gap-2">
                <p role="status">
                  {card.stage}
                  {(card.attempt ?? 0) > 1 && ` · attempt ${card.attempt}`}
                </p>
                <button type="button" className="pw-button" disabled={current.isFetching}
                  onClick={() => void current.refetch()}>
                  Refresh status
                </button>
              </div>
            )}
            {card.state === "failed" && <p role="alert">{card.stage}. The claim is still saved.</p>}
            {(card.state === "available" || card.state === "failed") && (
              <button className="pw-button" type="button" disabled={start.isPending} onClick={() => start.mutate()}>
                {start.isPending ? "Starting…" : card.state === "failed" ? "Retry assessment" : "Build assessment"}
              </button>
            )}
            {start.error && <p role="alert">{start.error.message}</p>}
            {card.state === "ready" && (
              <>
                <p>
                  <strong>Draft · Unassessed</strong> · Claim revision {card.rev}
                </p>
                {card.proposition !== original && (
                  <blockquote className="whitespace-pre-wrap break-words">{card.proposition}</blockquote>
                )}
                <dl className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <dt>Stated</dt>
                    <dd>{when(card.said_at)}</dd>
                  </div>
                  <div>
                    <dt>Event</dt>
                    <dd>{occurrence?.stated_words || bounds || occurrence?.precision || "Unknown"}</dd>
                  </div>
                  <div>
                    <dt>First learned</dt>
                    <dd>{when(card.discovered_at)}</dd>
                  </div>
                  <div>
                    <dt>Knowledge as of</dt>
                    <dd>{when(card.knowledge_as_of)}</dd>
                  </div>
                </dl>
                <p>{card.reasoning}</p>
                {!!card.missing?.length && (
                  <details>
                    <summary>Open questions ({card.missing.length})</summary>
                    <ul>
                      {card.missing.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  </details>
                )}
                <h4>
                  Possible context · {messages.length} of {card.scanned} matches shown
                </h4>
                <p>{card.limits?.[0]}</p>
                {messages.map((message) => (
                  <MessageContext key={message.source_id} candidateId={id} source={message} />
                ))}
              </>
            )}
            <details className="break-all select-text">
              <summary>Workflow and coverage</summary>
              <p>{card.workflow_id}</p>
              {card.card_id && <p>{card.card_id}</p>}
              {card.recipe && (
                <p>
                  {card.recipe} · {card.model_calls} model calls
                </p>
              )}
              {card.limits?.slice(1).map((limit) => (
                <p key={limit}>{limit}</p>
              ))}
            </details>
          </>
        )
      )}
    </section>
  );
}
