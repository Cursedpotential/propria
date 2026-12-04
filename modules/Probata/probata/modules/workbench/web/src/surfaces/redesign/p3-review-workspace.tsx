import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { typeLabel } from "@/lib/labels";
import {
  reviewDecisionRequest,
  type CursorPage,
  type PlatformError,
  type ReviewCandidate,
  type ReviewCandidateSummary,
  type ReviewDecisionReceipt,
  type ReviewDecisionRequest,
} from "@/lib/platform-workbench-api";
import { displayDate } from "./preview-format";
import { Details, Failure, PreviewPage, focus, pane, secondary } from "./preview-ui";

export type P3ReviewData = {
  queue: CursorPage<ReviewCandidateSummary>;
  candidates: Record<string, ReviewCandidate>;
  error?: PlatformError;
};

type SubmitDecision = (candidateId: string, request: ReviewDecisionRequest) => Promise<ReviewDecisionReceipt>;

export function P3ReviewWorkspace({ data, onDecision }: { data?: P3ReviewData; onDecision?: SubmitDecision }) {
  const [selectedId, setSelectedId] = useState("");
  const heading = useId();
  const candidate = data?.candidates[selectedId];

  return (
    <PreviewPage title="P3 candidate review" example={Boolean(data)}>
      {data?.error && <Failure title="Could not load the review queue" error={data.error} />}
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(15rem,1fr)_minmax(0,3fr)]">
        <section className={pane} aria-labelledby={heading}>
          <h2 id={heading} className="border-b px-4 py-3 font-semibold">
            Candidates
          </h2>
          <ul className="divide-y">
            {data?.queue.items.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  aria-current={item.id === selectedId ? "true" : undefined}
                  className={`w-full cursor-pointer px-4 py-3 text-left hover:bg-pw-surface-hover ${focus} ${item.id === selectedId ? "bg-pw-surface-selected" : ""}`}
                  onClick={() => setSelectedId(item.id)}
                >
                  <span className={`block ${secondary}`}>{typeLabel(item.type)}</span>
                  <span className="mt-1 block break-words font-medium">{item.statement}</span>
                </button>
              </li>
            ))}
          </ul>
          {!data?.queue.items.length && !data?.error && (
            <p className={`p-4 ${secondary}`}>
              {data ? "No candidates awaiting review." : "Review queue unavailable."}
            </p>
          )}
          {data?.queue.next_cursor && (
            <p className={`border-t p-4 ${secondary}`}>More candidates are available when connected.</p>
          )}
        </section>
        {candidate ? (
          <ReviewCandidatePanel key={candidate.id} candidate={candidate} onDecision={onDecision} />
        ) : (
          <p className={`${pane} p-4 ${secondary}`}>
            {selectedId
              ? "Source context is unavailable for this candidate."
              : "Choose a candidate to compare it with its source."}
          </p>
        )}
      </div>
    </PreviewPage>
  );
}

function ReviewCandidatePanel({ candidate, onDecision }: { candidate: ReviewCandidate; onDecision?: SubmitDecision }) {
  const [draft, setDraft] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [receipt, setReceipt] = useState<ReviewDecisionReceipt>();
  const [error, setError] = useState<string>();
  const id = useId();
  const source = candidate.source;
  const edited =
    draft?.trim() && draft !== candidate.statement
      ? reviewDecisionRequest("edit", { ...candidate.payload, statement: draft })
      : undefined;
  const canDecide = Boolean(onDecision && !submitting && !receipt);

  async function submit(request: ReviewDecisionRequest) {
    if (!onDecision || !canDecide) return;
    setSubmitting(true);
    setError(undefined);
    try {
      const saved = await onDecision(candidate.id, request);
      if (saved.subject !== candidate.id || saved.action !== request.action) {
        throw new Error("The returned decision does not match this candidate and action.");
      }
      setReceipt(saved);
      setDraft(null);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "The decision could not be confirmed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="grid min-w-0 items-start gap-4 xl:grid-cols-2">
      <section className={`${pane} p-4`} aria-labelledby={id + "-candidate"}>
        <p className={secondary}>{typeLabel(candidate.type)}</p>
        <h2 id={id + "-candidate"} className="mt-1 font-semibold">
          Candidate statement
        </h2>
        <p className="my-3 whitespace-pre-wrap break-words">{candidate.statement}</p>
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            disabled={!canDecide}
            onClick={() => void submit({ action: "accept" })}
            aria-describedby={!onDecision ? id + "-offline" : undefined}
          >
            Accept
          </Button>
          <Button
            type="button"
            variant="outline"
            disabled={!canDecide}
            onClick={() => void submit({ action: "reject" })}
            aria-describedby={!onDecision ? id + "-offline" : undefined}
          >
            Reject
          </Button>
          <Button
            type="button"
            variant="outline"
            aria-expanded={draft !== null}
            aria-controls={id + "-edit"}
            disabled={submitting || Boolean(receipt)}
            onClick={() => setDraft((current) => (current === null ? candidate.statement : null))}
          >
            Edit
          </Button>
        </div>
        {!onDecision && (
          <p id={id + "-offline"} className={`mt-2 ${secondary}`}>
            Decision submission is disconnected.
          </p>
        )}
        {submitting && (
          <p role="status" className={`mt-2 ${secondary}`}>
            Submitting decision…
          </p>
        )}
        {error && (
          <div className="mt-3">
            <Failure title="Could not save the decision" error={{ error: "review_decision_failed", detail: error }} />
          </div>
        )}
        {receipt && (
          <div className="mt-3">
            <p role="status" className={secondary}>
              Saved decision · {typeLabel(receipt.action)} · {displayDate(receipt.decided_at)}
            </p>
            <Details label="Decision receipt" value={receipt} />
          </div>
        )}
        <div id={id + "-edit"} hidden={draft === null} className="mt-4 border-t pt-4">
          <label htmlFor={id + "-draft"} className="block text-sm font-medium">
            Draft statement
          </label>
          <Textarea
            id={id + "-draft"}
            value={draft ?? ""}
            onChange={(event) => setDraft(event.target.value)}
            className="my-2 min-h-28"
          />
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="outline" onClick={() => setDraft(null)}>
              Discard draft
            </Button>
            <Button
              type="button"
              disabled={!canDecide || !edited}
              onClick={() => {
                if (edited) void submit(edited);
              }}
              aria-describedby={!onDecision ? id + "-offline" : undefined}
            >
              Submit edit
            </Button>
          </div>
          {edited && <Details label="Draft details" value={edited} />}
        </div>
        <Details
          value={{
            id: candidate.id,
            status: candidate.status,
            extraction_run_id: candidate.extraction_run_id,
            payload: candidate.payload,
          }}
        />
      </section>
      <section className={`${pane} p-4`} aria-labelledby={id + "-source"}>
        <h2 id={id + "-source"} className="font-semibold">
          Exact source text
        </h2>
        <blockquote className="mt-3 whitespace-pre-wrap break-words border-l-2 border-pw-accent bg-pw-surface-raised px-3 py-2">
          {source.exact_text}
        </blockquote>
        <p className={`mt-2 break-all ${secondary}`}>
          Run {source.run_id} · Rows {source.row_indexes.join(", ")}
        </p>
        <h3 className="mt-5 border-b pb-2 font-semibold">Surrounding conversation</h3>
        <ol className="divide-y">
          {source.conversation.map((line) => (
            <li
              key={line.row_index}
              className={`py-3 ${source.row_indexes.includes(line.row_index) ? "border-l-2 border-pw-accent pl-3" : ""}`}
            >
              <p className={secondary}>
                {line.speaker ?? "Unknown speaker"} · Row {line.row_index}
                {line.date && ` · ${displayDate(line.date)}`}
              </p>
              <p className="mt-1 whitespace-pre-wrap break-words">{line.text}</p>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
