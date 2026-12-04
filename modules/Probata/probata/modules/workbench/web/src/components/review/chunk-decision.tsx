// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
import { useId, useRef, useState } from "react";
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ChunkTextBrowser } from "./chunk-text-browser";
import { ReviewSelection, ReviewStatusChip } from "@/platform-ui/review-controls";
import { AppLink, useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { retainedReaderHref } from "@/lib/intermediate-client";
import { newRequestKey, packageProcessParam } from "@/lib/intake-client";
import {
  ReviewError,
  decisionInResponse,
  readChunkPlan,
  readPendingReviews,
  readReviewDecision,
  retryStoredDecision,
  sendChunkDecision,
  type ChunkPlan,
  type DecisionView,
  type Relevance,
} from "@/lib/review-client";
import {
  PENDING_REVIEW_KEY,
  packageDraftKey,
  packageReviewFileKey,
  usePackageReviews,
  type PackageReviewFile,
} from "./use-package-reviews";
import { usePackageReviewDrafts } from "./use-package-review-drafts";
import {
  boundaryOptions,
  chunkDecisionBody,
  emptyChunkDraft,
  type BoundaryEdit,
  type ChunkDraft,
  type LabelEdit,
} from "./chunk-review-model";
import { ReviewRelevance } from "./review-relevance";
import { plainStage } from "./review-time";
import { useContainerPaths } from "./use-container-paths";

/** Read a recorded relevance override, falling back only to the file's actual flag/default.
 * Inputs: immutable plan, target and file. Output: existing relevance; effects: none.
 * Pick as the checkbox baseline; only an explicit change adds a choice to the outgoing decision.
 */
function recordedRelevance(
  plan: ChunkPlan | undefined,
  target: string,
  file: PackageReviewFile | undefined
): Relevance {
  const overrides = plan?.overrides.relevance;
  const mark = overrides && typeof overrides === "object" && !Array.isArray(overrides) ? overrides[target] : undefined;
  const value =
    mark && typeof mark === "object" && !Array.isArray(mark)
      ? mark.value
      : target === file?.fileKey
        ? file?.member?.relevance
        : undefined;
  return value === "relevant" || value === "irrelevant" || value === "unmarked" ? value : "unmarked";
}

/** Read one advertised immutable plan with package/file/source and revision validation.
 * Inputs: exact file, reference, revision and enable flag. Output: Query state; effects: GET only.
 * Pick for both compact/expanded plans; the shared immutable key avoids repeated full-plan reads.
 */
function useChunkPlan(file: PackageReviewFile | undefined, ref: string, revision: number, enabled: boolean) {
  return useQuery({
    queryKey: [
      "review",
      "chunk-plan",
      file?.packageId,
      file?.fileKey,
      file?.workflowId,
      ref,
      revision,
      file?.member?.generation_id ?? null,
    ],
    queryFn: ({ signal }) => readChunkPlan(file!, ref, revision > 0 ? revision : undefined, signal),
    enabled: enabled && !!file && !!ref,
    staleTime: Infinity,
    retry: false,
  });
}

/** Summarize actual plan counts and limits for one waiting package file.
 * Input: actual P2 observation. Output: read-only counts or actual read error; effects: plan GET.
 * Pick on compact Knowledge; no vectors, committed chunks or text are inferred.
 */
function PlanSummary({ file, label }: { file: PackageReviewFile; label: string }) {
  const read = useChunkPlan(file, file.review?.plan_ref ?? "", file.review?.revision ?? 0, true);
  const plan = read.data;
  return (
    <li className="space-y-1 text-sm">
      <strong className="break-words">{label}</strong>
      <p className="break-all text-xs text-pw-text-muted">Originally at {file.path}</p>
      {!file.review?.plan_ref ? (
        <p role="alert">Chunk plan reference unavailable.</p>
      ) : read.isPending ? (
        <p role="status">Reading plan…</p>
      ) : read.error ? (
        <p role="alert">{read.error.message}</p>
      ) : (
        plan && (
          <>
            <p>
              {plan.segments.length} segments · {plan.chunks.length} proposed chunks
            </p>
            <p>
              Largest {plan.chunks.reduce((size, chunk) => Math.max(size, chunk.chars), 0).toLocaleString()} /{" "}
              {plan.max_chunk_chars.toLocaleString()} characters
            </p>
            <p>
              {plan.turns.filter((turn) => turn.occurred_at === null).length} turns without a date · revision{" "}
              {plan.plan_revision}
            </p>
          </>
        )
      )}
    </li>
  );
}

/** Choose a boundary only from actual source turns and the plan's valid adjacent segment.
 * Inputs: immutable plan, exact target, local edit and callback. Output: controlled choices; effects: local callback.
 * Pick beside the selected chunk/segment; backend computes and verifies the new geometry.
 */
function BoundaryEditor({
  plan,
  kind,
  target,
  edit,
  disabled,
  onChange,
}: {
  plan: ChunkPlan;
  kind: BoundaryEdit["kind"];
  target: string;
  edit?: BoundaryEdit;
  disabled: boolean;
  onChange: (edit?: BoundaryEdit) => void;
}) {
  const id = useId();
  const options = boundaryOptions(plan, kind, target);
  const turns = edit?.action === "split_before" ? options.split : options.end;
  return (
    <div className="space-y-2">
      <label htmlFor={id} className="text-sm">
        {kind === "chunk_boundary" ? "Chunk boundary" : "Segment boundary"}
      </label>
      <select
        id={id}
        className="pw-button w-full"
        disabled={disabled}
        value={edit?.action ?? ""}
        onChange={(event) =>
          onChange(
            event.target.value
              ? { kind, target, action: event.target.value as BoundaryEdit["action"], turn: "" }
              : undefined
          )
        }
      >
        <option value="">No boundary change</option>
        {options.split.length > 0 && <option value="split_before">Split before a turn</option>}
        {options.end.length > 0 && <option value="end_after">End after a turn</option>}
        {options.merge && <option value="merge_next">Merge next</option>}
      </select>
      {edit && edit.action !== "merge_next" && (
        <>
          <label htmlFor={`${id}-turn`} className="sr-only">
            Boundary source turn
          </label>
          <select
            id={`${id}-turn`}
            className="pw-button w-full"
            value={edit.turn}
            disabled={disabled}
            onChange={(event) => onChange({ ...edit, turn: event.target.value })}
          >
            <option value="">Choose source turn</option>
            {turns.map((turn) => (
              <option key={turn.ordinal} value={`turn:${turn.ordinal}`}>
                Turn {turn.ordinal} · {turn.speaker ?? turn.raw_speaker ?? turn.role}
              </option>
            ))}
          </select>
        </>
      )}
    </div>
  );
}

/** Read exact stored P2 choices separately from immutable plan labels.
 * Inputs: source-bound file and known decision IDs. Output: attributed decision history; effects: GET only.
 * Pick after Send/reload; an accepted choice is not a claim of canonical-source mutation.
 */
function ChunkReadback({ file, ids }: { file: PackageReviewFile; ids: string[] }) {
  const unique = [...new Set(ids)];
  const reads = useQueries({
    queries: unique.map((id) => ({
      queryKey: ["review", "decision", id],
      queryFn: ({ signal }: { signal: AbortSignal }) => readReviewDecision(id, signal),
      retry: false,
      refetchOnWindowFocus: "always" as const,
    })),
  });
  return (
    <div className="space-y-3">
      {reads.map((read, index) => {
        if (read.isPending)
          return (
            <p key={unique[index]} role="status">
              Reading decision…
            </p>
          );
        if (read.error)
          return (
            <p key={unique[index]} role="alert">
              {read.error.message}
            </p>
          );
        const value = read.data!;
        if (value.pause !== "chunks") return null;
        if (
          value.workflow_id !== file.workflowId ||
          value.file_key !== file.fileKey ||
          value.payload.plan_revision !== value.revision
        )
          return (
            <p key={unique[index]} role="alert">
              Decision source or plan revision does not match.
            </p>
          );
        return (
          <section
            key={value.decision_id}
            className="space-y-2 border-t border-pw-border-subtle pt-3"
            aria-label="Stored chunk decision"
          >
            <div className="flex flex-wrap gap-2">
              <ReviewStatusChip label={value.delivery_state} />
              <span>Plan revision {value.revision}</span>
            </div>
            <p className="break-all text-xs">
              {value.decision_id} · {value.actor_subject} · {value.stored_at}
            </p>
            <pre className="whitespace-pre-wrap break-words text-xs">
              {JSON.stringify(
                {
                  approve: value.payload.approve,
                  corrections: value.payload.corrections,
                  relevance: value.payload.relevance,
                  outcome: value.outcome,
                },
                null,
                2
              )}
            </pre>
            {value.error && <p role="alert">{value.error}</p>}
          </section>
        );
      })}
    </div>
  );
}

/** Review actual chunk-plan geometry and source turns through the retained RAGFlow list.
 * Inputs: selected cell and compact/expanded mode. Output: package-owned P2 choices/readbacks.
 * Effects: reads and explicit owner Send/Retry only; no chunk-text reconstruction, parser choice or workflow start.
 * Pick for Proposed Knowledge; Completed remains the existing reader.
 */
export function ChunkDecision({ containerId, expanded = false }: { containerId: string; expanded?: boolean }) {
  const pathOf = useContainerPaths([containerId]);
  const store = usePackageReviewDrafts<ChunkDraft>({
    prefix: "propria:package-chunk-review:",
    contract: "propria.package-chunk-review-drafts/v1",
    empty: emptyChunkDraft,
    valid: (value) =>
      typeof value.planRef === "string" &&
      typeof value.approve === "boolean" &&
      [value.boundaries, value.labels, value.relevance].every(
        (item) => !!item && typeof item === "object" && !Array.isArray(item)
      ),
  });
  const review = usePackageReviews(
    containerId,
    Object.values(store.drafts).map((draft) => draft.file)
  );
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const client = useQueryClient();
  const id = useId();
  const [selectedFile, setSelectedFile] = useState("");
  const [chunkView, setChunkView] = useState({ planRef: "", selected: "", page: 0 });
  const [speakerScopes, setSpeakerScopes] = useState<Record<string, "item" | "identifier">>({});
  const [relevanceTarget, setRelevanceTarget] = useState("");
  const dispatching = useRef(new Set<string>());
  const packages = new Set(review.membership.data?.packages.map((pkg) => pkg.unit_id));
  const files = new Map(
    review.files
      .filter((file) => file.review?.pause === "P2" || !!file.member?.plan_ref)
      .map((file) => [packageReviewFileKey(file), file])
  );
  for (const draft of Object.values(store.drafts))
    if (packages.has(draft.file.packageId) && !files.has(packageReviewFileKey(draft.file)))
      files.set(packageReviewFileKey(draft.file), { ...draft.file, review: undefined });
  const file =
    files.get(selectedFile) ??
    [...files.values()].find(
      (item) =>
        params.get(`chunk_file_${item.packageId}`) === item.fileKey &&
        params.get(packageProcessParam(item.packageId)) === item.workflowId
    ) ??
    [...files.values()][0];
  const local = file ? (store.drafts[packageDraftKey(file)] ?? emptyChunkDraft(file)) : undefined;
  const knownId = local?.decision?.decision_id;
  const resumed = useQuery({
    queryKey: ["review", "decision", knownId],
    queryFn: ({ signal }) => readReviewDecision(knownId!, signal),
    enabled: expanded && !!knownId,
    retry: false,
    refetchOnWindowFocus: "always",
  });
  const recovered =
    resumed.data &&
    local &&
    resumed.data.pause === "chunks" &&
    resumed.data.workflow_id === local.file.workflowId &&
    resumed.data.file_key === local.file.fileKey &&
    resumed.data.revision === local.revision
      ? resumed.data
      : undefined;
  const saved = local && recovered?.delivery_state === "applied" ? { ...local, decision: recovered } : local;
  const current = file?.review;
  const advance =
    !!saved &&
    saved.decision?.delivery_state === "applied" &&
    current?.pause === "P2" &&
    (current.revision !== saved.revision ||
      current.plan_ref !== saved.planRef ||
      file!.workflowId !== saved.file.workflowId);
  const draft =
    saved && advance
      ? { ...emptyChunkDraft(file!), prior: [...(saved.prior ?? []), { ...saved, prior: undefined }] }
      : saved;
  const planRead = useChunkPlan(draft?.file, draft?.planRef ?? "", draft?.revision ?? 0, expanded);
  const plan = planRead.data;

  /** Update this preview's package draft while retaining the prior applied plan on a new revision.
   * Input: local transformation. Output: persistence result; effects: package tab storage only.
   * Pick for explicit controls; advancing a preview never transfers approval or resends a decision.
   */
  function edit(update: (value: ChunkDraft) => ChunkDraft) {
    if (!file || !draft) return false;
    return store.changeDraft(file, (previous) =>
      update(
        previous.file.workflowId === draft.file.workflowId &&
          previous.revision === draft.revision &&
          previous.planRef === draft.planRef
          ? { ...previous, decision: draft.decision ?? previous.decision }
          : draft
      )
    );
  }

  /** Pin the selected delivery run/file without replacing other files' durable tab references.
   * Inputs: draft and optional receipt. Output: navigation promise; effects: URL only.
   * Pick before dispatch and after a stored response; the package record retains the full frozen attempt.
   */
  async function pin(value: ChunkDraft, decision?: DecisionView) {
    const next = new URLSearchParams(window.location.search);
    if (
      !decision &&
      (next.get(packageProcessParam(value.file.packageId)) !== value.file.workflowId ||
        next.get(`chunk_file_${value.file.packageId}`) !== value.file.fileKey)
    )
      next.delete(`chunk_decision_${value.file.packageId}`);
    next.set(packageProcessParam(value.file.packageId), value.file.workflowId);
    next.set(`chunk_file_${value.file.packageId}`, value.file.fileKey);
    if (decision) next.set(`chunk_decision_${value.file.packageId}`, decision.decision_id);
    await navigate.replace(intakeWorkspaceHref(next, {}, "/workspace"));
  }

  /** Deliver a frozen P2 decision after independent membership/pending checks, or retry its stored ID.
   * Inputs: shown immutable plan and package draft. Output: receipt in draft state; effects: explicit POST/refresh.
   * Pick only on Send/Retry; later authorization failure never proves an earlier attempt was unstored.
   */
  async function deliver(value: { draft: ChunkDraft; plan?: ChunkPlan }): Promise<void> {
    const original = value.draft;
    const key = packageDraftKey(original.file);
    if (dispatching.current.has(key)) return;
    dispatching.current.add(key);
    let attempt = original.attempt;
    const earlier = !!attempt || !!original.decision;
    try {
      const stored = original.decision && ["stored", "send_failed"].includes(original.decision.delivery_state);
      if (!attempt && !stored) {
        if (!value.plan) throw new Error("Read the current chunk plan before a new submission.");
        const [membership, fresh] = await Promise.all([
          review.membership.refetch(),
          readPendingReviews(original.file.workflowId),
        ]);
        if (membership.error) throw membership.error;
        if (!membership.data?.packages.some((pkg) => pkg.unit_id === original.file.packageId))
          throw new Error("Package membership changed.");
        const run = fresh.runs.find((run) => run.workflow_id === original.file.workflowId);
        if (run?.error) throw new Error(run.error);
        const waiting =
          run?.pending?.package_id === original.file.packageId && run.pending.workflow_id === original.file.workflowId
            ? run.pending.reviews.find((item) => item.file_key === original.file.fileKey && item.pause === "P2")
            : undefined;
        if (!waiting || waiting.revision !== original.revision || waiting.plan_ref !== original.planRef)
          throw new Error("Chunk review changed. Review the current plan.");
        attempt = chunkDecisionBody(original, value.plan, newRequestKey());
      }
      if (!attempt && !stored) throw new Error("Decision body unavailable.");
      if (
        !store.changeDraft(original.file, () => ({ ...original, attempt, confirmedRefusal: false, error: undefined }))
      )
        throw new Error("Package draft could not be saved. Submission was not sent.");
      await pin(original, original.decision);
      const decision = stored
        ? await retryStoredDecision(original.decision!.decision_id)
        : await sendChunkDecision(original.file.workflowId, attempt!);
      if (
        decision.workflow_id !== original.file.workflowId ||
        decision.target_key !== original.file.fileKey ||
        decision.pause !== "chunks"
      )
        throw new Error("Decision does not match this package plan.");
      store.changeDraft(original.file, (previous) => ({
        ...previous,
        attempt,
        decision,
        error: decision.error ?? undefined,
      }));
      await pin(original, decision);
    } catch (error) {
      const actual = error instanceof ReviewError ? decisionInResponse(error.body) : null;
      const conflict =
        error instanceof ReviewError &&
        error.status === 409 &&
        !!error.body &&
        typeof error.body === "object" &&
        "decision" in error.body;
      const decision =
        !conflict &&
        actual?.workflow_id === original.file.workflowId &&
        actual.target_key === original.file.fileKey &&
        actual.pause === "chunks"
          ? actual
          : undefined;
      const refused =
        conflict || (!earlier && error instanceof ReviewError && !actual && [403, 409, 422].includes(error.status));
      store.changeDraft(original.file, (previous) => ({
        ...previous,
        attempt,
        confirmedRefusal: refused,
        ...(decision ? { decision } : {}),
        ...(conflict && actual ? { conflictingDecision: actual } : {}),
        error: error instanceof Error ? error.message : String(error),
      }));
      if (decision) await pin(original, decision);
    } finally {
      dispatching.current.delete(key);
      await Promise.all([
        client.invalidateQueries({ queryKey: PENDING_REVIEW_KEY }),
        client.invalidateQueries({
          queryKey: ["intake-package-process", original.file.packageId, original.file.workflowId],
        }),
        client.invalidateQueries({ queryKey: ["review", "decision"] }),
      ]);
    }
  }
  const send = useMutation({ mutationFn: deliver });
  const stale =
    !!draft &&
    (!current ||
      current.pause !== "P2" ||
      current.revision !== draft.revision ||
      current.plan_ref !== draft.planRef ||
      file?.workflowId !== draft.file.workflowId);
  const applied = draft?.decision?.delivery_state === "applied";
  const rejected = draft?.decision?.delivery_state === "rejected";
  const locked = send.isPending || !!draft?.attempt || !!draft?.decision || stale;
  const view =
    chunkView.planRef === plan?.plan_ref ? chunkView : { planRef: plan?.plan_ref ?? "", selected: "", page: 0 };
  const selected = plan?.chunks.find((chunk) => chunk.chunk_id === view.selected) ?? plan?.chunks[0];
  const relevanceTargets =
    plan && selected
      ? [
          plan.file_key,
          `chunk:${selected.chunk_id}`,
          `segment:${selected.segment_id}`,
          `conversation:${selected.conversation_id}`,
        ]
      : [];
  const activeRelevanceTarget = relevanceTargets.includes(relevanceTarget) ? relevanceTarget : (plan?.file_key ?? "");
  const correctionKey = (kind: string, scope: string, target: string) => JSON.stringify([kind, scope, target]);
  const problem = review.membership.error ?? review.pending.error;
  const incomplete = review.pending.data?.truncated || review.unresolvedRuns.length > 0;
  let validation = "";
  if (draft && plan && !draft.attempt && !draft.decision)
    try {
      chunkDecisionBody(draft, plan, "validate-only");
    } catch (error) {
      validation = error instanceof Error ? error.message : String(error);
    }

  /** Stage one existing target's label/date correction without changing the immutable plan.
   * Inputs: kind/scope/target and literal owner text. Output: local draft; effects: tab storage only.
   * Pick beside the source turn/conversation; blank withdraws the draft correction, null is an explicit date value.
   */
  function label(kind: LabelEdit["kind"], scope: LabelEdit["scope"], target: string, text: string) {
    edit((value) => {
      const labels = { ...value.labels };
      const key = correctionKey(kind, scope, target);
      if (text) labels[key] = { kind, scope, target, text };
      else delete labels[key];
      return { ...value, labels, error: undefined };
    });
  }

  return (
    <section
      className="min-w-0 space-y-4"
      aria-label="Package chunk review"
      data-chunk-review={expanded ? "expanded" : "compact"}
    >
      {problem && <p role="alert">{problem.message}</p>}
      {(review.membership.isPending || review.pending.isPending) && !problem && (
        <p role="status">Reading chunk reviews…</p>
      )}
      {incomplete && <p role="status">Waiting state incomplete.</p>}
      {review.unresolvedRuns.map((run) => (
        <p key={run.workflow_id} role="alert">
          {run.error || "Review workflow identity mismatch"}
        </p>
      ))}
      {Object.entries(store.errors)
        .filter(([pkg, message]) => !!message && (pkg === "*" || packages.has(pkg)))
        .map(([pkg, message]) => (
          <p key={pkg} role="alert">
            Package draft recovery unavailable: {message}
          </p>
        ))}
      {review.membership.isSuccess &&
        review.pending.isSuccess &&
        !review.files.some((file) => file.review?.pause === "P2") && (
          <p role="status">
            {incomplete ? "No matching P2 files in the returned reviews." : "No files waiting for chunk review."}
          </p>
        )}
      {!expanded ? (
        <ul className="space-y-3">
          {review.files
            .filter((file) => file.review?.pause === "P2")
            .map((file) => (
              <PlanSummary key={packageReviewFileKey(file)} file={file} label={pathOf(file.packageId, file.path)} />
            ))}
        </ul>
      ) : (
        <>
          {files.size > 0 && (
            <>
              <label htmlFor={id} className="text-sm">
                Package / file
              </label>
              <select
                id={id}
                className="pw-button w-full"
                value={file ? packageReviewFileKey(file) : ""}
                onChange={(event) => setSelectedFile(event.target.value)}
              >
                {[...files.values()].map((item) => (
                  <option key={packageReviewFileKey(item)} value={packageReviewFileKey(item)}>
                    {pathOf(item.packageId, item.path)}
                  </option>
                ))}
              </select>
            </>
          )}
          {draft && file && (
            <>
              <div className="flex flex-wrap gap-2">
                <strong className="break-words">{pathOf(file.packageId, file.path)}</strong>
                <ReviewStatusChip label={plainStage(file.member?.stage ?? "awaiting")} />
              </div>
              <p className="break-all text-xs text-pw-text-muted">Originally at {file.path}</p>
              {file.member?.stage_error && <p role="alert">{file.member.stage_error}</p>}
              {file.member?.error && file.member.error !== file.member.stage_error && (
                <p role="alert">{file.member.error}</p>
              )}
              {!draft.planRef && <p role="alert">Chunk plan reference unavailable.</p>}
              {planRead.isPending && draft.planRef && <p role="status">Reading immutable plan…</p>}
              {planRead.error && (
                <div role="alert">
                  <p>{planRead.error.message}</p>
                  <Button
                    type="button"
                    variant="outline"
                    disabled={planRead.isFetching}
                    onClick={() => void planRead.refetch()}
                  >
                    Retry plan read
                  </Button>
                </div>
              )}
              {stale && !applied && <p role="alert">Chunk review changed. The package draft is retained.</p>}
              {plan && (
                <>
                  <p className="text-sm">
                    Plan revision {plan.plan_revision} · {plan.segments.length} segments · {plan.chunks.length} chunks
                  </p>
                  <ChunkTextBrowser
                    file={{ fileKey: plan.file_key, workflowId: plan.workflow_id }}
                    plan={plan}
                    selectedId={selected?.chunk_id}
                    onSelect={(chunkId) => setChunkView({ planRef: plan.plan_ref, page: 0, selected: chunkId })}
                  />
                  {selected && !applied && (
                    <section
                      className="space-y-4 border-t border-pw-border-subtle pt-4"
                      aria-label="Selected chunk corrections"
                    >
                      <h3 className="font-semibold">Chunk {selected.index + 1}</h3>
                      {(
                        [
                          { kind: "chunk_boundary", target: `chunk:${selected.chunk_id}` },
                          { kind: "segment_boundary", target: `segment:${selected.segment_id}` },
                        ] as const
                      ).map((target) => (
                        <BoundaryEditor
                          key={`${target.kind}:${target.target}`}
                          plan={plan}
                          {...target}
                          edit={draft.boundaries[target.target]}
                          disabled={locked}
                          onChange={(change) =>
                            edit((value) => {
                              const boundaries = { ...value.boundaries };
                              if (change) boundaries[target.target] = change;
                              else delete boundaries[target.target];
                              return {
                                ...value,
                                boundaries,
                                approve: change ? false : value.approve,
                                error: undefined,
                              };
                            })
                          }
                        />
                      ))}
                      <label className="block space-y-1 text-sm">
                        Date for all turns in this chunk
                        <Input
                          disabled={locked}
                          placeholder="ISO time with offset, or null"
                          value={
                            draft.labels[correctionKey("occurred_at", "item", `chunk:${selected.chunk_id}`)]?.text ?? ""
                          }
                          onChange={(event) =>
                            label("occurred_at", "item", `chunk:${selected.chunk_id}`, event.target.value)
                          }
                        />
                      </label>
                      <label className="block space-y-1 text-sm">
                        Fill missing dates in this file
                        <Input
                          disabled={locked}
                          placeholder="ISO time with offset, or null"
                          value={draft.labels[correctionKey("occurred_at", "file", plan.file_key)]?.text ?? ""}
                          onChange={(event) => label("occurred_at", "file", plan.file_key, event.target.value)}
                        />
                      </label>
                      <label className="block space-y-1 text-sm">
                        Conversation label
                        <select
                          className="pw-button w-full"
                          disabled={locked}
                          value={
                            draft.labels[
                              correctionKey("route_label", "item", `conversation:${selected.conversation_id}`)
                            ]?.text ?? ""
                          }
                          onChange={(event) =>
                            label("route_label", "item", `conversation:${selected.conversation_id}`, event.target.value)
                          }
                        >
                          <option value="">
                            No correction (
                            {plan.segments.find((segment) => segment.segment_id === selected.segment_id)?.route_label ??
                              "unmarked"}
                            )
                          </option>
                          <option value="keep">Keep</option>
                          <option value="leave_behind">Leave behind</option>
                        </select>
                      </label>
                      <label htmlFor={`${id}-relevance`} className="block text-sm">
                        Relevance target
                      </label>
                      <select
                        id={`${id}-relevance`}
                        className="pw-button w-full"
                        disabled={locked}
                        value={activeRelevanceTarget}
                        onChange={(event) => setRelevanceTarget(event.target.value)}
                      >
                        <option value={plan.file_key}>File</option>
                        <option value={`chunk:${selected.chunk_id}`}>Selected chunk</option>
                        <option value={`segment:${selected.segment_id}`}>Selected segment</option>
                        <option value={`conversation:${selected.conversation_id}`}>Selected conversation</option>
                      </select>
                      <ReviewRelevance
                        value={
                          draft.relevance[activeRelevanceTarget] ?? recordedRelevance(plan, activeRelevanceTarget, file)
                        }
                        disabled={locked}
                        onChange={(relevance) =>
                          edit((value) => ({
                            ...value,
                            relevance: { ...value.relevance, [activeRelevanceTarget]: relevance },
                          }))
                        }
                      />
                      <details>
                        <summary>Source turns ({selected.turn_ordinals.length})</summary>
                        <div className="space-y-4 pt-3">
                          {selected.turn_ordinals.map((ordinal) => {
                            const turn = plan.turns.find(
                              (turn) => turn.ordinal === ordinal && turn.conversation_id === selected.conversation_id
                            );
                            if (!turn)
                              return (
                                <p key={ordinal} role="alert">
                                  Source turn {ordinal} unavailable.
                                </p>
                              );
                            const canIdentifier =
                              !!turn.raw_speaker &&
                              !plan.turns.some(
                                (other) => other.raw_speaker === turn.raw_speaker && other.role === "assistant"
                              );
                            const scopeKey = `${plan.plan_ref}:${ordinal}`;
                            const scope =
                              speakerScopes[scopeKey] === "identifier" && canIdentifier ? "identifier" : "item";
                            const target = scope === "identifier" ? turn.raw_speaker : `turn:${ordinal}`;
                            return (
                              <section key={ordinal} className="space-y-2 border-t border-pw-border-subtle pt-2">
                                <strong>
                                  Turn {turn.position} · {turn.role}
                                </strong>
                                <p className="text-sm">
                                  {turn.speaker ?? turn.raw_speaker} · {turn.occurred_at ?? "No date"}
                                </p>
                                <AppLink
                                  href={retainedReaderHref(
                                    params,
                                    {
                                      unit_id: plan.package_id,
                                      occurrence_id: plan.occurrence_id,
                                      version_id: plan.version_id,
                                      generation_id: plan.generation_id,
                                    },
                                    ordinal,
                                    turn.conversation_id
                                  )}
                                >
                                  Open source turn
                                </AppLink>
                                {turn.role !== "assistant" && (
                                  <>
                                    <label className="block text-sm">
                                      Speaker scope
                                      <select
                                        className="pw-button w-full"
                                        disabled={locked}
                                        value={scope}
                                        onChange={(event) => {
                                          const next = event.target.value as "item" | "identifier";
                                          const text =
                                            draft.labels[correctionKey("speaker", scope, target)]?.text ?? "";
                                          label("speaker", scope, target, "");
                                          if (text)
                                            label(
                                              "speaker",
                                              next,
                                              next === "identifier" ? turn.raw_speaker : `turn:${ordinal}`,
                                              text
                                            );
                                          setSpeakerScopes((previous) => ({ ...previous, [scopeKey]: next }));
                                        }}
                                      >
                                        <option value="item">This turn</option>
                                        {canIdentifier && (
                                          <option value="identifier">All turns with {turn.raw_speaker}</option>
                                        )}
                                      </select>
                                    </label>
                                    <label className="block text-sm">
                                      Speaker correction
                                      <Input
                                        disabled={locked}
                                        placeholder="Full name"
                                        value={draft.labels[correctionKey("speaker", scope, target)]?.text ?? ""}
                                        onChange={(event) => label("speaker", scope, target, event.target.value)}
                                      />
                                    </label>
                                  </>
                                )}
                                <label className="block text-sm">
                                  Date correction
                                  <Input
                                    disabled={locked}
                                    placeholder="ISO time with offset, or null"
                                    value={
                                      draft.labels[correctionKey("occurred_at", "item", `turn:${ordinal}`)]?.text ?? ""
                                    }
                                    onChange={(event) =>
                                      label("occurred_at", "item", `turn:${ordinal}`, event.target.value)
                                    }
                                  />
                                </label>
                              </section>
                            );
                          })}
                        </div>
                      </details>
                    </section>
                  )}
                  {!!(plan.corrections.applied.length || plan.corrections.refused.length) && (
                    <details open={plan.this_round.refused > 0}>
                      <summary>
                        Plan correction history · {plan.this_round.applied} applied / {plan.this_round.refused} refused
                        this round
                      </summary>
                      <pre className="whitespace-pre-wrap break-words text-xs">
                        {JSON.stringify(plan.corrections, null, 2)}
                      </pre>
                    </details>
                  )}
                  {!!(
                    Object.keys(draft.boundaries).length ||
                    Object.keys(draft.labels).length ||
                    Object.keys(draft.relevance).length
                  ) && (
                    <details>
                      <summary>Draft choices</summary>
                      <pre className="whitespace-pre-wrap break-words text-xs">
                        {JSON.stringify(
                          { boundaries: draft.boundaries, labels: draft.labels, relevance: draft.relevance },
                          null,
                          2
                        )}
                      </pre>
                    </details>
                  )}
                  {!applied && (
                    <ReviewSelection
                      label="Approve current plan"
                      checked={draft.approve}
                      disabledReason={
                        locked
                          ? "Review locked"
                          : Object.keys(draft.boundaries).length
                            ? "Boundary changes selected"
                            : undefined
                      }
                      onCheckedChange={(approve) => edit((value) => ({ ...value, approve }))}
                    />
                  )}
                </>
              )}
              {draft.error && <p role="alert">{draft.error}</p>}
              {applied ? (
                <p role="status">Saved. Processing carries on from here.</p>
              ) : (
                (plan || draft.attempt || draft.decision) && (
                  <div className="flex flex-wrap items-center gap-3">
                    {!rejected && !draft.confirmedRefusal && (
                      <Button
                        type="button"
                        disabled={
                          send.isPending || (!draft.attempt && !draft.decision && (!plan || stale || !!validation))
                        }
                        onClick={() => send.mutate({ draft, plan })}
                      >
                        {send.isPending
                          ? "Sending…"
                          : draft.decision
                            ? "Retry delivery"
                            : draft.attempt
                              ? "Retry submission"
                              : "Send"}
                      </Button>
                    )}
                    {draft.confirmedRefusal && (
                      <Button
                        type="button"
                        variant="outline"
                        disabled={send.isPending || stale}
                        onClick={() =>
                          edit((value) => ({
                            ...value,
                            attempt: undefined,
                            decision: undefined,
                            conflictingDecision: undefined,
                            confirmedRefusal: false,
                            error: undefined,
                            prior: [...(value.prior ?? []), { ...value, prior: undefined }],
                          }))
                        }
                      >
                        Edit draft
                      </Button>
                    )}
                    {!draft.attempt && validation && <span className="text-sm text-pw-text-muted">{validation}</span>}
                  </div>
                )
              )}
              {(rejected || (stale && (draft.confirmedRefusal || (!draft.attempt && !draft.decision)))) &&
                current?.pause === "P2" && (
                  <Button
                    type="button"
                    variant="outline"
                    disabled={send.isPending}
                    onClick={() =>
                      store.changeDraft(file, (previous) => ({
                        ...emptyChunkDraft(file),
                        prior: [...(previous.prior ?? []), { ...previous, prior: undefined }],
                      }))
                    }
                  >
                    Review current plan
                  </Button>
                )}
              {!!draft.prior?.length && (
                <details>
                  <summary>Previous package drafts ({draft.prior.length})</summary>
                  <pre className="whitespace-pre-wrap break-words text-xs">
                    {JSON.stringify(
                      draft.prior.map((value) => ({
                        workflow_id: value.file.workflowId,
                        plan_ref: value.planRef,
                        revision: value.revision,
                        approve: value.approve,
                        boundaries: value.boundaries,
                        labels: value.labels,
                        relevance: value.relevance,
                        decision_id: value.decision?.decision_id,
                      })),
                      null,
                      2
                    )}
                  </pre>
                </details>
              )}
              <ChunkReadback
                file={draft.file}
                ids={[
                  ...(draft.file.workflowId === file.workflowId ? (file.member?.decisions ?? []) : []),
                  ...(draft.decision ? [draft.decision.decision_id] : []),
                  ...(draft.conflictingDecision ? [draft.conflictingDecision.decision_id] : []),
                ]}
              />
            </>
          )}
        </>
      )}
    </section>
  );
}
