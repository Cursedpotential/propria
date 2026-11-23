import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { timelineStateHref } from "@/lib/analysis-timeline";
import { newRequestKey } from "@/lib/intake-client";
import { retainedReaderHref } from "@/lib/intermediate-client";
import {
  ReviewError, decisionInResponse, readHeldBatch, readReviewDecision,
  retryStoredDecision, sendCandidateDecision, type CandidateDecisionBody,
  type DecisionView, type HeldBatchReference, type HeldCandidate,
} from "@/lib/review-client";
import { AppLink } from "@/lib/router-compat";
import { ReviewStatusChip } from "@/platform-ui/review-controls";
import { PENDING_REVIEW_KEY } from "./use-package-reviews";

type Choice = "keep" | "reject";
interface CandidateDraft {
  choices: Record<string, Choice>;
  attempt?: CandidateDecisionBody;
  decisionId?: string;
}

const PAGE_SIZE = 25;
const muted = "text-sm text-pw-text-muted";
const sourceLink = "text-sm text-pw-accent underline underline-offset-4";

function restoreDraft(key: string): CandidateDraft {
  try {
    const value = sessionStorage.getItem(key);
    const draft = value ? JSON.parse(value) as CandidateDraft | null : null;
    if (draft?.choices && Object.values(draft.choices).every(choice => choice === "keep" || choice === "reject")) return draft;
  } catch {
    // A blocked or stale tab store does not prevent live review.
  }
  return { choices: {} };
}

function candidateTitle(candidate: HeldCandidate): string {
  const { subject, predicate, object, statement, name, label, text } = candidate.payload;
  const description = [statement, text, name, label].find(value => typeof value === "string" && value.trim());
  return typeof description === "string" ? description
    : [subject, predicate, object].filter(value => typeof value === "string").join(" · ") || candidate.kind;
}

/** Review one exact held batch using the package run's P3 decision endpoint. */
export function CandidateDecision({ batchRef, container }: { batchRef: HeldBatchReference; container: string }) {
  const { workflowId, packageId, fileKey, batchKey } = batchRef;
  const storageKey = `probata:p3:${JSON.stringify([packageId, workflowId, fileKey, batchKey])}`;
  const queryClient = useQueryClient();
  const batchQueryKey = ["review", "held-batch", packageId, workflowId, fileKey, batchKey];
  const [draft, setDraft] = useState(() => restoreDraft(storageKey));
  const [storageError, setStorageError] = useState(false);
  const [page, setPage] = useState(0);
  const held = useQuery({
    queryKey: batchQueryKey, queryFn: ({ signal }) => readHeldBatch(batchRef, signal), retry: false,
  });
  const batch = held.data;

  function saveDraft(next: CandidateDraft) {
    setDraft(next);
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(next));
      setStorageError(false);
    } catch {
      setStorageError(true);
    }
  }

  const decisionId = batch?.decision?.decision_id ?? draft.decisionId;
  const readback = useQuery({
    queryKey: ["review", "decision", decisionId],
    queryFn: ({ signal }) => readReviewDecision(decisionId!, signal),
    enabled: !!decisionId, retry: false,
    refetchInterval: ({ state }) => {
      const status = state.data?.analysis_publication?.state;
      return status === "scheduled" || status === "running" || status === "unavailable" ? 5_000 : false;
    },
  });
  const submission = useMutation({
    mutationFn: async ({ attempt, id }: { attempt?: CandidateDecisionBody; id?: string }) => {
      let decision: DecisionView | null;
      try {
        decision = id ? await retryStoredDecision(id) : await sendCandidateDecision(workflowId, attempt!);
      } catch (error) {
        decision = error instanceof ReviewError ? decisionInResponse(error.body) : null;
        if (!decision) throw error;
      }
      if (!decision || decision.workflow_id !== workflowId || decision.pause !== "candidates" || decision.target_key !== batchKey
        || (id && decision.decision_id !== id) || (attempt && decision.revision !== attempt.revision)) {
        throw new Error("The returned decision does not match this held batch.");
      }
      return decision;
    },
    onSuccess: (decision, variables) => {
      saveDraft({ choices: draft.choices, attempt: variables.attempt ?? draft.attempt, decisionId: decision.decision_id });
      void queryClient.invalidateQueries({ queryKey: ["review", "decision", decision.decision_id] });
      void queryClient.invalidateQueries({ queryKey: batchQueryKey });
      void queryClient.invalidateQueries({ queryKey: PENDING_REVIEW_KEY });
      void queryClient.invalidateQueries({ queryKey: ["intake-package-process", packageId, workflowId] });
    },
  });
  const decision = readback.dataUpdatedAt >= submission.submittedAt ? readback.data ?? submission.data : submission.data ?? readback.data;
  const applied = batch?.decision || decision?.delivery_state === "applied";
  const editable = !applied && !draft.attempt && batch?.run?.pause === "P3" && typeof batch.run.revision === "number" && !held.isError;
  const candidates = batch?.documents.flatMap(document => document.candidates.map(candidate => ({ document, candidate }))) ?? [];
  const visible = candidates.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
  const entries = Object.entries(draft.choices);
  const ticked = entries.filter(([, choice]) => choice === "keep").map(([id]) => id);
  const rejected = entries.filter(([, choice]) => choice === "reject").map(([id]) => id);
  const appliedTicked = new Set(batch?.decision?.ticked ?? draft.attempt?.ticked ?? ticked);
  const appliedRejected = new Set(batch?.decision?.rejected ?? draft.attempt?.rejected ?? rejected);
  const publication = decision?.analysis_publication;
  const publicationError = publication?.error ?? (publication?.state === "not_scheduled" ? submission.data?.analysis_publication?.error : undefined);
  const published = publication?.state === "completed";
  const params = new URLSearchParams(container ? { container } : {});
  useEffect(() => {
    if (!published) return;
    void queryClient.invalidateQueries({ queryKey: ["analysis-timeline"] });
    void queryClient.invalidateQueries({ queryKey: ["analysis-timeline-module"] });
  }, [published, queryClient]);

  function choose(id: string, choice: Choice) {
    const choices = { ...draft.choices };
    if (choices[id] === choice) delete choices[id];
    else choices[id] = choice;
    saveDraft({ choices });
  }

  function submit() {
    if (!editable || !entries.length || typeof batch?.run?.revision !== "number") return;
    const attempt = { request_key: newRequestKey(), batch_key: batchKey, revision: batch.run.revision, ticked, rejected };
    saveDraft({ choices: draft.choices, attempt });
    submission.mutate({ attempt });
  }

  function analysisHref(view: "claims" | "timeline") {
    const next = new URLSearchParams(params);
    next.set("view", view);
    return timelineStateHref(next, { package: packageId });
  }

  return <section className="min-w-0 space-y-3 rounded-pw-control border border-pw-border-subtle bg-pw-surface p-4" aria-label="P3 candidate review">
    <header>
      <h2 className="text-lg font-semibold">Review extracted candidates</h2>
      {editable && <p className={muted}>Check the source words, then select what to keep for Analysis. Unselected candidates stay held.</p>}
    </header>
    {held.isPending && <p role="status">Reading held candidates…</p>}
    {held.isError && <div role="alert" className="space-y-2"><p>{held.error.message}</p><Button variant="outline" onClick={() => void held.refetch()}>Retry held batch read</Button></div>}
    {storageError && <p role="status" className={muted}>This tab could not save the review draft for reopening.</p>}
    {batch?.truncated && <p role="status" className={muted}>The server returned the first {batch.candidates_read.toLocaleString()} candidates. Candidates outside this list stay held.</p>}
    {batch && !candidates.length && <p className={muted}>This batch has no readable candidates.</p>}
    {batch && visible.length > 0 && <ul className="divide-y divide-pw-border-subtle rounded-pw-control border border-pw-border-subtle">
      {visible.map(({ document, candidate }) => {
        const title = candidateTitle(candidate);
        const choice = draft.choices[candidate.id];
        const verdict = appliedTicked.has(candidate.id) ? "Kept for Analysis" : appliedRejected.has(candidate.id) ? "Rejected" : "Held";
        return <li key={`${document.document_id}:${candidate.id}`} className="space-y-2 p-3">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0"><h3 className="whitespace-pre-wrap break-words font-medium">{title}</h3><p className={muted}>{candidate.kind}</p></div>
            {applied && <ReviewStatusChip label={verdict} />}
          </div>
          {candidate.quote && <blockquote className="whitespace-pre-wrap break-words border-l-2 border-pw-border-subtle pl-3 text-sm">{candidate.quote}</blockquote>}
          {candidate.source ? <>
            {candidate.source.generated && <p className={muted}>Generated source words · {candidate.source.roles.join(", ")}</p>}
            <ul className="flex flex-wrap gap-x-4 gap-y-1">
              {candidate.source.turns.map(turn => <li key={`${turn.ordinal}:${turn.turn_cp_start}`}>
                <AppLink className={sourceLink} href={retainedReaderHref(params, {
                  unit_id: batch.package_id, occurrence_id: batch.occurrence_id, version_id: batch.version_id, generation_id: batch.generation_id,
                }, turn.ordinal, document.conversation_id)}>Open exact source turn {turn.ordinal} · {turn.role}</AppLink>
              </li>)}
            </ul>
          </> : <p className={muted}>No exact source span was resolved. Claims and events need one to publish.</p>}
          {!applied && <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 text-sm">
              <Checkbox checked={choice === "keep"} disabled={!editable || submission.isPending}
                aria-label={`Keep for Analysis: ${title}`} onCheckedChange={() => choose(candidate.id, "keep")} />
              Keep for Analysis
            </label>
            <label className="flex items-center gap-2 text-sm">
              <Checkbox checked={choice === "reject"} disabled={!editable || submission.isPending}
                aria-label={`Reject: ${title}`} onCheckedChange={() => choose(candidate.id, "reject")} />
              Reject
            </label>
          </div>}
        </li>;
      })}
    </ul>}
    {candidates.length > PAGE_SIZE && <div className="flex flex-wrap items-center gap-2">
      <Button size="sm" variant="outline" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous candidates</Button>
      <span className={muted}>{page * PAGE_SIZE + 1}–{page * PAGE_SIZE + visible.length} of {candidates.length}</span>
      <Button size="sm" variant="outline" disabled={(page + 1) * PAGE_SIZE >= candidates.length} onClick={() => setPage(page + 1)}>Next candidates</Button>
    </div>}
    {editable && <div className="flex flex-wrap items-center gap-3">
      <Button disabled={!entries.length || submission.isPending} onClick={submit}>Apply P3 choices</Button>
      <span className={muted}>{ticked.length} to keep · {rejected.length} to reject</span>
    </div>}
    {submission.isPending && <p role="status">Sending review decision…</p>}
    {submission.error && <p role="alert">{submission.error.message}</p>}
    {decision?.error && <p role="alert">{decision.error}</p>}
    {applied && <p role="status">P3 decision applied · {appliedTicked.size} kept · {appliedRejected.size} rejected</p>}
    {publication && <p role="status">Analysis publication · {publication.state.replaceAll("_", " ")}</p>}
    {published && publication.receipt && <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
      {typeof publication.receipt.claims === "number" && <AppLink href={analysisHref("claims")} className={sourceLink}>
        Open Claims · {publication.receipt.claims} published
      </AppLink>}
      {typeof publication.receipt.events === "number" && <AppLink href={analysisHref("timeline")} className={sourceLink}>
        Open Timeline · {publication.receipt.events} events published
      </AppLink>}
      {!!publication.receipt.skipped && <span className={muted}>{publication.receipt.skipped} kept candidates skipped by publication</span>}
    </div>}
    {publicationError && <p role="alert">{publicationError}</p>}
    {readback.isError && <div role="alert" className="space-y-2"><p>Decision readback unavailable. {readback.error.message}</p>
      <Button variant="outline" onClick={() => void readback.refetch()}>Check decision again</Button></div>}
    {publication?.retry && decisionId && <Button variant="outline" disabled={submission.isPending}
      onClick={() => submission.mutate({ id: decisionId })}>Retry Analysis publication</Button>}
    {!applied && decision?.delivery_state === "rejected" && <Button variant="outline"
      onClick={() => { saveDraft({ choices: draft.choices }); submission.reset(); void held.refetch(); }}>Revise choices</Button>}
    {!applied && decision?.delivery_state !== "rejected" && draft.attempt && <Button variant="outline" disabled={submission.isPending}
      onClick={() => submission.mutate({ id: decisionId, attempt: draft.attempt })}>Retry P3 decision</Button>}
  </section>;
}
