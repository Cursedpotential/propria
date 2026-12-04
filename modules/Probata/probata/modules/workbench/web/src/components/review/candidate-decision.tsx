// Byline: Codex · GPT-6 · 2026-11-22 (package-owned P3 choices, relevance and recovery).
import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { timelineStateHref } from "@/lib/analysis-timeline";
import { newRequestKey } from "@/lib/intake-client";
import { retainedReaderHref } from "@/lib/intermediate-client";
import {
  ReviewError,
  decisionInResponse,
  readHeldBatch,
  readPendingReviews,
  readReviewDecision,
  retryStoredDecision,
  sendCandidateDecision,
  type CandidateDecisionBody,
  type DecisionView,
  type HeldBatch,
  type HeldBatchReference,
  type HeldCandidate,
} from "@/lib/review-client";
import { AppLink } from "@/lib/router-compat";
import { ReviewStatusChip } from "@/platform-ui/review-controls";
import { PENDING_REVIEW_KEY } from "./use-package-reviews";
import { typeLabel } from "@/lib/labels";
import { useCandidateReviewDraft, type CandidateBatchDraft, type CandidateChoice } from "./use-candidate-review-draft";

const PAGE_SIZE = 25;
const muted = "text-sm text-pw-text-muted";
const sourceLink = "text-sm text-pw-accent underline underline-offset-4";

/** Describe the actual candidate payload without treating the description as a source quotation; effects: none. */
function candidateTitle(candidate: HeldCandidate): string {
  const { subject, predicate, object, statement, name, label, text } = candidate.payload;
  const description = [statement, text, name, label].find((value) => typeof value === "string" && value.trim());
  return typeof description === "string"
    ? description
    : [subject, predicate, object].filter((value) => typeof value === "string").join(" · ") || candidate.kind;
}

/** Review one exact held batch with package-owned recovery and explicit keep/relevance choices.
 * Inputs: actual batch pins and cell. Output: candidates, frozen decisions and publication readback.
 * Effects: existing GETs and owner-triggered POSTs only; use in Processing, never as an automatic approver.
 */
export function CandidateDecision({ batchRef, container }: { batchRef: HeldBatchReference; container: string }) {
  return (
    <CandidateBatchReview
      key={JSON.stringify([batchRef.packageId, batchRef.workflowId, batchRef.fileKey, batchRef.batchKey])}
      batchRef={batchRef}
      container={container}
    />
  );
}

/** Reset local controllers when any exact delivery coordinate changes; effects follow CandidateDecision. */
function CandidateBatchReview({ batchRef, container }: { batchRef: HeldBatchReference; container: string }) {
  const { workflowId, packageId, fileKey, batchKey } = batchRef;
  const queryClient = useQueryClient();
  const batchQueryKey = ["review", "held-batch", packageId, workflowId, fileKey, batchKey];
  const sending = useRef(false);
  const preparing = useRef(false);
  const active = useRef(true);
  const [checking, setChecking] = useState(false);
  const [reviewError, setReviewError] = useState("");
  const [page, setPage] = useState(0);
  const [modifying, setModifying] = useState<string | null>(null);
  const [partial, setPartial] = useState<HeldBatch | null>(null);
  const held = useQuery({
    queryKey: batchQueryKey,
    queryFn: ({ signal }) => readHeldBatch(batchRef, signal, setPartial),
    retry: false,
    refetchOnWindowFocus: false,
  });
  /* Rows show as each page arrives; deciding waits for the whole batch (held.data). */
  const batch = held.data ?? partial ?? undefined;
  const revision = batch?.decision?.revision ?? batch?.run?.revision ?? null;
  const { draft, recoveryError, saveDraft, priorDrafts } = useCandidateReviewDraft(batchRef, revision);
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
    };
  }, []);

  const decisionId = batch?.decision?.decision_id ?? draft.decisionId;
  const readback = useQuery({
    queryKey: ["review", "decision", decisionId],
    queryFn: async ({ signal }) => {
      const row = await readReviewDecision(decisionId!, signal);
      if (
        row.decision_id !== decisionId ||
        row.workflow_id !== workflowId ||
        row.pause !== "candidates" ||
        row.target_key !== batchKey ||
        (batch?.decision
          ? row.revision !== batch.decision.revision
          : draft.attempt && row.revision !== draft.attempt.revision)
      )
        throw new Error("Decision readback does not match this package batch.");
      return row;
    },
    enabled: !!decisionId,
    retry: false,
    refetchInterval: ({ state }) => {
      const status = state.data?.analysis_publication?.state;
      return status === "scheduled" || status === "running" || status === "unavailable" ? 5_000 : false;
    },
  });
  const submission = useMutation({
    mutationFn: async ({
      attempt,
      id,
      draft: snapshot,
    }: {
      attempt?: CandidateDecisionBody;
      id?: string;
      draft: CandidateBatchDraft;
    }) => {
      if (sending.current) throw new Error("This batch is already being sent.");
      sending.current = true;
      const earlierAttempt = !!id || !!snapshot.attempt || !!snapshot.decisionId;
      try {
        if (!id && !attempt) throw new Error("Decision body unavailable.");
        if (
          !saveDraft({
            ...snapshot,
            attempt: attempt ?? snapshot.attempt,
            decisionId: id ?? snapshot.decisionId,
            confirmedRefusal: false,
          })
        ) {
          throw new Error("Package draft could not be saved. Submission was not sent.");
        }
        let decision: DecisionView | null;
        try {
          decision = id ? await retryStoredDecision(id) : await sendCandidateDecision(workflowId, attempt!);
        } catch (error) {
          const actual = error instanceof ReviewError ? decisionInResponse(error.body) : null;
          const conflict =
            error instanceof ReviewError &&
            error.status === 409 &&
            !!error.body &&
            typeof error.body === "object" &&
            "decision" in error.body;
          const confirmedRefusal =
            conflict ||
            (!earlierAttempt && error instanceof ReviewError && !actual && [403, 409, 422].includes(error.status));
          saveDraft({
            ...snapshot,
            attempt: attempt ?? snapshot.attempt,
            decisionId: id ?? snapshot.decisionId,
            confirmedRefusal,
            ...(conflict && actual ? { conflictingDecision: actual } : {}),
          });
          if (conflict || !actual) throw error;
          decision = actual;
        }
        if (
          !decision ||
          decision.workflow_id !== workflowId ||
          decision.pause !== "candidates" ||
          decision.target_key !== batchKey ||
          (id && decision.decision_id !== id) ||
          (snapshot.revision !== null && decision.revision !== snapshot.revision) ||
          (attempt && decision.revision !== attempt.revision)
        ) {
          throw new Error("The returned decision does not match this held batch.");
        }
        return decision;
      } finally {
        sending.current = false;
      }
    },
    onSuccess: (decision, variables) => {
      saveDraft({
        ...variables.draft,
        attempt: variables.attempt ?? variables.draft.attempt,
        decisionId: decision.decision_id,
        confirmedRefusal: false,
      });
      void queryClient.invalidateQueries({ queryKey: ["review", "decision", decision.decision_id] });
      void queryClient.invalidateQueries({ queryKey: batchQueryKey });
      void queryClient.invalidateQueries({ queryKey: PENDING_REVIEW_KEY });
      void queryClient.invalidateQueries({ queryKey: ["intake-package-process", packageId, workflowId] });
    },
  });
  const matchesRevision = (row: DecisionView | undefined) =>
    row?.workflow_id === workflowId &&
    row.pause === "candidates" &&
    row.target_key === batchKey &&
    (draft.revision === null || row.revision === draft.revision) &&
    (!decisionId || row.decision_id === decisionId);
  const decisionReadback = matchesRevision(readback.data) ? readback.data : undefined;
  const submittedDecision = matchesRevision(submission.data) ? submission.data : undefined;
  const decision =
    readback.dataUpdatedAt >= submission.submittedAt
      ? (decisionReadback ?? submittedDecision)
      : (submittedDecision ?? decisionReadback);
  const applied = batch?.decision || decision?.delivery_state === "applied";
  const editable =
    !applied &&
    !draft.attempt &&
    !recoveryError &&
    draft.revision === revision &&
    !checking &&
    !!held.data &&
    batch?.run?.pause === "P3" &&
    typeof batch.run.revision === "number" &&
    !held.isError;
  const candidates =
    batch?.documents.flatMap((document) => document.candidates.map((candidate) => ({ document, candidate }))) ?? [];
  const visible = candidates.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
  /* Default keep (Matt 2026-11-24 07:21): only junk is filtered out, so an item counts as kept until Matt drops or parks it. */
  const choiceOf = (id: string): CandidateChoice => draft.choices[id] ?? "keep";
  const ticked = candidates
    .filter(({ candidate }) => choiceOf(candidate.id) === "keep")
    .map(({ candidate }) => candidate.id);
  const rejected = candidates
    .filter(({ candidate }) => choiceOf(candidate.id) === "reject")
    .map(({ candidate }) => candidate.id);
  const entries = Object.entries(draft.choices);
  const parked = candidates.filter(({ candidate }) => choiceOf(candidate.id) === "park").length;
  const appliedPayload = decisionReadback?.delivery_state === "applied" ? decisionReadback.payload : undefined;
  const recordedIds = (field: "ticked" | "rejected") =>
    Array.isArray(appliedPayload?.[field])
      ? (appliedPayload[field] as unknown[]).filter((id): id is string => typeof id === "string")
      : [];
  const appliedTicked = new Set(batch?.decision?.ticked ?? recordedIds("ticked"));
  const appliedRejected = new Set(batch?.decision?.rejected ?? recordedIds("rejected"));
  const publication = decision?.analysis_publication;
  const publicationError =
    publication?.error ??
    (publication?.state === "not_scheduled" ? submittedDecision?.analysis_publication?.error : undefined);
  const published = publication?.state === "completed";
  const params = new URLSearchParams(container ? { container } : {});
  useEffect(() => {
    if (!published) return;
    void queryClient.invalidateQueries({ queryKey: ["analysis-timeline"] });
    void queryClient.invalidateQueries({ queryKey: ["analysis-timeline-module"] });
  }, [published, queryClient]);

  /** Persist a candidate choice on the displayed revision; effects: tab storage only. */
  function choose(id: string, choice: CandidateChoice) {
    if (!editable || preparing.current || sending.current) return;
    const choices = { ...draft.choices };
    if (choices[id] === choice) delete choices[id];
    else choices[id] = choice;
    saveDraft({ ...draft, choices });
  }

  /** Modify to keep: set or clear one corrected field on a kept candidate; effects: tab storage only. */
  function correct(id: string, field: string, value: string) {
    if (!editable || preparing.current || sending.current) return;
    const fields = { ...(draft.corrections?.[id] ?? {}) };
    if (value) fields[field] = value;
    else delete fields[field];
    const corrections = { ...(draft.corrections ?? {}) };
    if (Object.keys(fields).length) corrections[id] = fields;
    else delete corrections[id];
    const choices = { ...draft.choices };
    delete choices[id]; // a modified item is kept
    saveDraft({ ...draft, choices, corrections });
  }

  /** Drop every item of one conversation at once, for a conversation that is all junk; pressing again keeps them. */
  function dropConversation(documentId: string) {
    if (!editable || preparing.current || sending.current) return;
    const ids = candidates
      .filter(({ document }) => document.document_id === documentId)
      .map(({ candidate }) => candidate.id);
    const allDropped = ids.every((id) => draft.choices[id] === "reject");
    const choices = { ...draft.choices };
    for (const id of ids) {
      if (allDropped) delete choices[id];
      else choices[id] = "reject";
    }
    saveDraft({ ...draft, choices });
  }

  /** Refetch exact pending/batch coordinates before freezing a new owner decision; no automatic submission. */
  async function submit() {
    if (
      !editable ||
      !candidates.length ||
      typeof batch?.run?.revision !== "number" ||
      submission.isPending ||
      sending.current ||
      preparing.current
    )
      return;
    const revision = batch.run.revision;
    if (draft.revision !== revision) {
      setReviewError(
        "Review the current candidates and update your choices before sending this recovered or changed revision."
      );
      return;
    }
    setReviewError("");
    preparing.current = true;
    setChecking(true);
    try {
      const [fresh, pending] = await Promise.all([readHeldBatch(batchRef), readPendingReviews(workflowId)]);
      const run = pending.runs.find((item) => item.workflow_id === workflowId);
      if (run?.error) throw new Error(run.error);
      const waiting =
        run?.pending?.package_id === packageId && run.pending.workflow_id === workflowId
          ? run.pending.reviews.find(
              (item) => item.pause === "P3" && item.file_key === fileKey && item.batch_key === batchKey
            )
          : undefined;
      if (
        !waiting ||
        waiting.revision !== revision ||
        fresh.decision ||
        fresh.run?.pause !== "P3" ||
        fresh.run.revision !== revision
      )
        throw new Error("The P3 review changed. Reload the current held batch before sending.");
      const ids = new Set(fresh.documents.flatMap((document) => document.candidates.map((candidate) => candidate.id)));
      if (entries.some(([id]) => !ids.has(id)))
        throw new Error("A selected candidate is absent from the current batch. Review the current candidates.");
      const relevance = Object.fromEntries(
        ticked.filter((id) => draft.relevance[id] !== undefined).map((id) => [id, draft.relevance[id]])
      );
      const keptIds = new Set(ticked);
      const corrections = Object.entries(draft.corrections ?? {})
        .filter(([id]) => keptIds.has(id))
        .flatMap(([candidate, fields]) =>
          Object.entries(fields).map(([field, value]) => ({ candidate, field, value }))
        );
      const attempt: CandidateDecisionBody = {
        request_key: newRequestKey(),
        batch_key: batchKey,
        revision,
        ticked,
        rejected,
        relevance,
        corrections,
      };
      if (active.current) submission.mutate({ attempt, draft });
    } catch (error) {
      if (active.current) setReviewError(error instanceof Error ? error.message : String(error));
    } finally {
      preparing.current = false;
      if (active.current) setChecking(false);
    }
  }

  /** Open package results on their actual occurrence-date lane without substituting statement time. */
  function analysisHref(view: "claims" | "timeline", undated = false) {
    const next = new URLSearchParams(params);
    next.set("view", view);
    return timelineStateHref(next, { package: packageId, undated, axis: "occurred", from: "", to: "", review: [] });
  }

  return (
    <section
      className="min-w-0 space-y-3 rounded-pw-control border border-pw-border-subtle bg-pw-surface p-4"
      aria-label="P3 candidate review"
    >
      <header>
        <h2 className="text-lg font-semibold">Review extracted candidates</h2>
        {editable && (
          <p className={muted}>
            Check the source words, then select what to keep for Analysis. Unselected candidates stay held.
          </p>
        )}
      </header>
      {held.isPending && (
        <p role="status">
          Reading held candidates…{" "}
          {partial
            ? `${partial.candidates_read.toLocaleString()} so far; review can start, Approve waits for all.`
            : ""}
        </p>
      )}
      {held.isError && (
        <div role="alert" className="space-y-2">
          <p>{held.error.message}</p>
          <Button variant="outline" onClick={() => void held.refetch()}>
            Retry held batch read
          </Button>
        </div>
      )}
      {recoveryError && (
        <p role="alert">
          Package draft recovery unavailable: {recoveryError}. Existing records are retained; submission requires a
          successful save.
        </p>
      )}
      {reviewError && <p role="alert">{reviewError}</p>}
      {draft.conflictingDecision && (
        <p role="alert">
          Another stored decision owns this request key: {draft.conflictingDecision.decision_id} ·{" "}
          {draft.conflictingDecision.delivery_state}. It has not been adopted as this draft.
        </p>
      )}
      {!!priorDrafts.length && (
        <details>
          <summary>Previous revision drafts</summary>
          {priorDrafts.map((previous) => (
            <div key={String(previous.revision)} className="space-y-2">
              <p>
                Revision {previous.revision ?? "not captured"}
                {previous.attempt ? ` · request ${previous.attempt.request_key}` : ""}
                {previous.decisionId ? ` · decision ${previous.decisionId}` : ""}
              </p>
              <pre className="whitespace-pre-wrap break-words text-xs">{JSON.stringify(previous, null, 2)}</pre>
            </div>
          ))}
        </details>
      )}
      {!!draft.priorAttempts?.length && (
        <details>
          <summary>Previous refused attempts</summary>
          <pre className="whitespace-pre-wrap break-words text-xs">{JSON.stringify(draft.priorAttempts, null, 2)}</pre>
        </details>
      )}
      {batch && (
        <p role="status" className={muted}>
          {batch.candidates_read.toLocaleString()} held candidates read from {batch.documents.length} of{" "}
          {batch.document_count} Brain documents
          {batch.candidate_count !== null && batch.candidate_count !== batch.candidates_read
            ? ` · the run recorded ${batch.candidate_count.toLocaleString()}`
            : ""}
          .
        </p>
      )}
      {batch && !candidates.length && <p className={muted}>This batch has no readable candidates.</p>}
      {batch && visible.length > 0 && (
        <ul className="divide-y divide-pw-border-subtle rounded-pw-control border border-pw-border-subtle">
          {visible.map(({ document, candidate }, index) => {
            const title = candidateTitle(candidate);
            const choice = choiceOf(candidate.id);
            const firstOfConversation = index === 0 || visible[index - 1].document.document_id !== document.document_id;
            const verdict = appliedTicked.has(candidate.id)
              ? "Kept for Analysis"
              : appliedRejected.has(candidate.id)
                ? "Rejected"
                : batch?.decision || appliedPayload
                  ? "Held"
                  : "Decision readback pending";
            return (
              <li
                key={`${document.document_id}:${candidate.id}`}
                className={`space-y-2 p-3${choice === "reject" ? " opacity-50" : ""}`}
              >
                {firstOfConversation && !applied && (
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-pw-border-subtle pb-2">
                    <span className={muted}>
                      Conversation {batch!.documents.findIndex((item) => item.document_id === document.document_id) + 1}
                    </span>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={!editable || submission.isPending}
                      onClick={() => dropConversation(document.document_id)}
                    >
                      {candidates
                        .filter((item) => item.document.document_id === document.document_id)
                        .every((item) => choiceOf(item.candidate.id) === "reject")
                        ? "Keep this conversation"
                        : "Drop this whole conversation"}
                    </Button>
                  </div>
                )}
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h3 className="whitespace-pre-wrap break-words font-medium">{title}</h3>
                    <p className={muted}>{typeLabel(candidate.kind)}</p>
                  </div>
                  {applied && <ReviewStatusChip label={verdict} />}
                </div>
                {candidate.extraction_pack && (
                  <p className={muted}>
                    Brain pack {candidate.extraction_pack.id} · version {candidate.extraction_pack.version}
                  </p>
                )}
                {candidate.quote && (
                  <blockquote className="whitespace-pre-wrap break-words border-l-2 border-pw-border-subtle pl-3 text-sm">
                    {candidate.quote}
                  </blockquote>
                )}
                {candidate.source && candidate.source.turns.length > 0 ? (
                  <>
                    {candidate.source.generated && (
                      <p className={muted}>Generated source words · {candidate.source.roles.join(", ")}</p>
                    )}
                    <ul className="flex flex-wrap gap-x-4 gap-y-1">
                      {candidate.source.turns.map((turn) => (
                        <li key={`${turn.ordinal}:${turn.turn_cp_start}`}>
                          <AppLink
                            className={sourceLink}
                            href={retainedReaderHref(
                              params,
                              {
                                unit_id: batch.package_id,
                                occurrence_id: batch.occurrence_id,
                                version_id: batch.version_id,
                                generation_id: batch.generation_id,
                              },
                              turn.ordinal,
                              document.conversation_id
                            )}
                          >
                            Open exact source turn {turn.ordinal} · {turn.role}
                          </AppLink>
                          <span className={muted} title="Unicode character offsets, start inclusive and end exclusive">
                            {" "}
                            · offsets {turn.turn_cp_start}–{turn.turn_cp_end}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </>
                ) : (
                  <p className={muted}>No exact source span was resolved. Claims and events need one to publish.</p>
                )}
                {!applied && (
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      size="sm"
                      variant={choice === "reject" ? "destructive" : "outline"}
                      disabled={!editable || submission.isPending}
                      aria-pressed={choice === "reject"}
                      aria-label={`Drop: ${title}`}
                      onClick={() => choose(candidate.id, "reject")}
                    >
                      {choice === "reject" ? "Dropped · undo" : "Drop"}
                    </Button>
                    <Button
                      size="sm"
                      variant={choice === "park" ? "secondary" : "outline"}
                      disabled={!editable || submission.isPending}
                      aria-pressed={choice === "park"}
                      aria-label={`Not now: ${title}`}
                      onClick={() => choose(candidate.id, "park")}
                    >
                      {choice === "park" ? "Not now · undo" : "Not now"}
                    </Button>
                    <Button
                      size="sm"
                      variant={draft.corrections?.[candidate.id] ? "secondary" : "outline"}
                      disabled={!editable || submission.isPending}
                      aria-expanded={modifying === candidate.id}
                      aria-label={`Modify to keep: ${title}`}
                      onClick={() => setModifying(modifying === candidate.id ? null : candidate.id)}
                    >
                      {draft.corrections?.[candidate.id] ? "Modified · edit" : "Modify to keep"}
                    </Button>
                  </div>
                )}
                {!applied && modifying === candidate.id && (
                  <fieldset className="grid gap-2 sm:grid-cols-2" aria-label={`Corrections for ${title}`}>
                    {Object.entries(batch.correction_form ?? {}).map(([field, allowed]) => {
                      const value = draft.corrections?.[candidate.id]?.[field] ?? "";
                      return (
                        <label key={field} className="flex flex-col gap-1 text-sm">
                          <span className={muted}>{typeLabel(field)}</span>
                          {allowed ? (
                            <select
                              className="rounded-pw-control border border-pw-border-subtle bg-pw-surface p-1"
                              value={value}
                              disabled={!editable}
                              onChange={(event) => correct(candidate.id, field, event.target.value)}
                            >
                              <option value="">As proposed</option>
                              {allowed.map((option) => (
                                <option key={option} value={option}>
                                  {typeLabel(option)}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <input
                              className="rounded-pw-control border border-pw-border-subtle bg-pw-surface p-1"
                              type={field === "occurred_at" ? "date" : "text"}
                              value={value}
                              disabled={!editable}
                              placeholder="As proposed"
                              onChange={(event) => correct(candidate.id, field, event.target.value)}
                            />
                          )}
                        </label>
                      );
                    })}
                  </fieldset>
                )}
                {draft.corrections?.[candidate.id] && (
                  <p className={muted}>
                    Modified:{" "}
                    {Object.entries(draft.corrections[candidate.id])
                      .map(([field, value]) => `${typeLabel(field)} ${value}`)
                      .join(" · ")}
                  </p>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {candidates.length > PAGE_SIZE && (
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" disabled={page === 0} onClick={() => setPage(page - 1)}>
            Previous candidates
          </Button>
          <span className={muted}>
            {page * PAGE_SIZE + 1}–{page * PAGE_SIZE + visible.length} of {candidates.length}
          </span>
          <Button
            size="sm"
            variant="outline"
            disabled={(page + 1) * PAGE_SIZE >= candidates.length}
            onClick={() => setPage(page + 1)}
          >
            Next candidates
          </Button>
        </div>
      )}
      {editable && (
        <div className="flex flex-wrap items-center gap-3">
          <Button disabled={!candidates.length || submission.isPending || checking} onClick={submit}>
            Approve
          </Button>
          <span className={muted}>
            {ticked.length} kept · {rejected.length} dropped{parked ? ` · ${parked} not now` : ""}. Approve publishes
            the kept ones.
          </span>
        </div>
      )}
      {submission.isPending && <p role="status">Sending review decision…</p>}
      {checking && <p role="status">Checking the current batch revision…</p>}
      {submission.error && <p role="alert">{submission.error.message}</p>}
      {decision?.error && <p role="alert">{decision.error}</p>}
      {applied && (
        <p role="status">
          P3 decision applied ·{" "}
          {batch?.decision || appliedPayload
            ? `${appliedTicked.size} kept · ${appliedRejected.size} rejected`
            : "reading choices…"}
        </p>
      )}
      {publication && <p role="status">Analysis publication · {typeLabel(publication.state)}</p>}
      {published && publication.receipt && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          {typeof publication.receipt.claims === "number" && (
            <>
              <span className={muted}>{publication.receipt.claims} claims published by this decision</span>
              <AppLink href={analysisHref("claims")} className={sourceLink}>
                Package claims · dated occurrences
              </AppLink>
              <AppLink href={analysisHref("claims", true)} className={sourceLink}>
                Package claims · undated occurrences
              </AppLink>
            </>
          )}
          {typeof publication.receipt.events === "number" && (
            <>
              <span className={muted}>{publication.receipt.events} events published by this decision</span>
              <AppLink href={analysisHref("timeline")} className={sourceLink}>
                Package events · dated occurrences
              </AppLink>
              <AppLink href={analysisHref("timeline", true)} className={sourceLink}>
                Package events · undated occurrences
              </AppLink>
            </>
          )}
          {!!publication.receipt.skipped && (
            <span className={muted}>{publication.receipt.skipped} kept candidates skipped by publication</span>
          )}
        </div>
      )}
      {publicationError && <p role="alert">{publicationError}</p>}
      {readback.isError && (
        <div role="alert" className="space-y-2">
          <p>Decision readback unavailable. {readback.error.message}</p>
          <Button variant="outline" onClick={() => void readback.refetch()}>
            Check decision again
          </Button>
        </div>
      )}
      {publication?.retry && decisionId && (
        <Button
          variant="outline"
          disabled={submission.isPending}
          onClick={() => submission.mutate({ id: decisionId, draft })}
        >
          Retry Analysis publication
        </Button>
      )}
      {!applied && (decision?.delivery_state === "rejected" || draft.confirmedRefusal) && (
        <Button
          variant="outline"
          onClick={() => {
            if (
              saveDraft({
                ...draft,
                attempt: undefined,
                decisionId: undefined,
                conflictingDecision: undefined,
                confirmedRefusal: false,
                priorAttempts: [
                  ...(draft.priorAttempts ?? []),
                  {
                    attempt: draft.attempt,
                    decisionId: draft.decisionId,
                    conflictingDecision: draft.conflictingDecision,
                    confirmedRefusal: draft.confirmedRefusal,
                  },
                ],
              })
            ) {
              submission.reset();
              void held.refetch();
            }
          }}
        >
          Revise choices
        </Button>
      )}
      {!applied && !draft.confirmedRefusal && decision?.delivery_state !== "rejected" && draft.attempt && (
        <Button
          variant="outline"
          disabled={submission.isPending}
          onClick={() => submission.mutate({ id: decisionId, attempt: draft.attempt, draft })}
        >
          Retry P3 decision
        </Button>
      )}
    </section>
  );
}
