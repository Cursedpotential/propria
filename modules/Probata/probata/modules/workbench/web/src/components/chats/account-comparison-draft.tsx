import { useQuery } from "@tanstack/react-query";
import { ApiError } from "@/lib/api-client";
import { chatClaimApi } from "@/lib/chat-claim-review";
import { typeLabel } from "@/lib/labels";
import { AppLink } from "@/lib/router-compat";

const sourcePanel = "min-w-0 space-y-2 rounded-pw-control border border-pw-border-subtle bg-pw-surface p-3";
const sourceText = "whitespace-pre-wrap break-words";

export function AccountComparisonDraft({
  id,
  accountHref,
  standalone = false,
}: { id: string; accountHref?: string; standalone?: boolean }) {
  const result = useQuery({
    queryKey: ["chat-claim-comparison-draft", id],
    queryFn: ({ signal }) => chatClaimApi.comparisonDraft(id, signal),
    retry: false,
  });
  if (result.error instanceof ApiError && result.error.isNotFound) return null;
  if (result.isError) {
    return (
      <div role="alert" className="space-y-2">
        <p>Couldn’t load the comparison draft.</p>
        <button type="button" className="pw-button" onClick={() => void result.refetch()}>
          Retry comparison
        </button>
      </div>
    );
  }
  const draft = result.data?.draft;
  if (!draft) return null;
  const { account, original } = draft;
  const originalHref = original?.href && /^\/(?![/\\])[^\\\r\n\t]*$/.test(original.href) ? original.href : null;
  const originalEmail = original?.kind === "record" &&
    /^https:\/\/mail\.google\.com\/mail\/u\/\?authuser=[^&#]+#all\/[a-f0-9]{16,32}$/.test(original.locator)
    ? original.locator
    : null;
  const layout = standalone ? "pw-record-card m-4" : "border-t border-pw-border-subtle pt-4";
  return (
    <section aria-label="Account comparison draft" className={`min-w-0 space-y-4 ${layout}`}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-semibold">Account comparison draft</h3>
        <p className="text-sm text-pw-text-muted">Revision {draft.revision}</p>
      </div>
      <dl className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[max-content_minmax(0,1fr)]">
        <dt className="text-pw-text-muted">Time reported in chat</dt>
        <dd>{draft.reported_time}</dd>
        <dt className="text-pw-text-muted">Event time</dt>
        <dd>{draft.event_time}</dd>
      </dl>
      <div className="grid gap-3 sm:grid-cols-[repeat(auto-fit,minmax(min(100%,20rem),1fr))]">
        <article className={sourcePanel}>
          <h4 className="font-semibold">AI-chat account</h4>
          <p className="text-sm text-pw-text-muted">
            {account.state === "verified" ? "Exact original reopened" : "Original unavailable · saved excerpt"}
          </p>
          {account.statement_time && (
            <p className="text-sm">Statement recorded <time dateTime={account.statement_time}>{account.statement_time}</time></p>
          )}
          <blockquote className={sourceText}>{account.exact_text}</blockquote>
          {account.window && account.window !== account.exact_text && (
            <details open>
              <summary>Surrounding passage</summary>
              <p className={sourceText}>{account.window}</p>
            </details>
          )}
          <details>
            <summary>Source version</summary>
            <p className="break-all select-text">{account.source_version}</p>
          </details>
          {accountHref && <AppLink className="pw-button" href={accountHref}>Open exact chat passage</AppLink>}
        </article>
        <article className={sourcePanel}>
          <h4 className="font-semibold">Independently dated original</h4>
          {original ? (
            <>
              <p>{original.title}</p>
              {original.relevance === "date_anchor" && <p className="text-sm text-pw-text-muted">Date anchor only</p>}
              <ol className="space-y-2">
                {original.context.map((row, index) => (
                  <li key={index} aria-current={row.selected || undefined} className={row.selected ? "border-l-2 border-current pl-2" : "pl-2"}>
                    <strong>{row.selected && "Selected · "}{row.label}</strong>
                    {row.date && <> · <time dateTime={row.date}>{row.date}</time></>}
                    <p className={sourceText}>{row.text}</p>
                  </li>
                ))}
              </ol>
              <details>
                <summary>Source reference</summary>
                <dl className="space-y-1 break-all select-text">
                  <dt>Version</dt><dd>{original.source_version}</dd>
                  <dt>Location</dt><dd>{original.locator}</dd>
                </dl>
              </details>
              {originalHref && <AppLink className="pw-button" href={originalHref}>Open exact original</AppLink>}
              {originalEmail && (
                <a className="pw-button" href={originalEmail} target="_blank" rel="noreferrer">
                  Open original in Gmail
                </a>
              )}
            </>
          ) : (
            <p>{draft.original_unavailable ?? "No independently dated original has been identified in the sources checked."}</p>
          )}
        </article>
      </div>
      {!!draft.findings.length && (
        <div className="space-y-2">
          <h4 className="font-semibold">What the sources establish</h4>
          <dl className="space-y-2">
            {draft.findings.map(({ question, result: finding, explanation }, index) => (
              <div key={index}>
                <dt className="font-medium">{question}</dt>
                <dd><span className="text-pw-text-muted">{typeLabel(finding)}</span> · {explanation}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
      {!!draft.unresolved.length && (
        <div className="space-y-2">
          <h4 className="font-semibold">Still unresolved</h4>
          <ul className="list-disc space-y-1 pl-5">
            {draft.unresolved.map((item, index) => <li key={index}>{item}</li>)}
          </ul>
        </div>
      )}
      {!!draft.coverage.length && (
        <details>
          <summary>Sources checked</summary>
          <ul className="list-disc space-y-1 pl-5">
            {draft.coverage.map((item, index) => <li key={index}>{item}</li>)}
          </ul>
        </details>
      )}
    </section>
  );
}
