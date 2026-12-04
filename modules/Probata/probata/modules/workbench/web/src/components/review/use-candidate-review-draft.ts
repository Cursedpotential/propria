// Byline: Codex · GPT-6 · 2026-11-22.
import { useState } from "react";
import type { CandidateDecisionBody, DecisionView, HeldBatchReference, Relevance } from "@/lib/review-client";
import { packageDraftKey, type PackageReviewFile } from "./use-package-reviews";
import { usePackageReviewDrafts } from "./use-package-review-drafts";

/* "park" is Not now: held for later, neither published nor dropped (Matt 2026-11-24 07:21). */
export type CandidateChoice = "keep" | "reject" | "park";
export interface CandidateBatchDraft {
  workflowId: string;
  batchKey: string;
  revision: number | null;
  choices: Record<string, CandidateChoice>;
  relevance: Record<string, Relevance>;
  /** Modify to keep: Matt's corrected field values per kept candidate; the Brain proposal itself is never changed. */
  corrections?: Record<string, Record<string, string>>;
  attempt?: CandidateDecisionBody;
  decisionId?: string;
  conflictingDecision?: DecisionView;
  confirmedRefusal?: boolean;
  priorAttempts?: Pick<CandidateBatchDraft, "attempt" | "decisionId" | "conflictingDecision" | "confirmedRefusal">[];
}
interface CandidateFileDraft {
  file: PackageReviewFile;
  revision: number;
  batches: Record<string, CandidateBatchDraft>;
}

/** Identify a delivery inside its package/file draft; effects: none. */
function batchIdentity(workflowId: string, batchKey: string, revision: number | null): string {
  return JSON.stringify([workflowId, batchKey, revision]);
}
/** Recognize an object map without accepting null or arrays; effects: none. */
function objectMap(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}
/** Validate stored choices without replacing unreadable records; effects: none. */
function choicesValid(value: unknown): value is Record<string, CandidateChoice> {
  return (
    objectMap(value) &&
    Object.values(value).every((choice) => choice === "keep" || choice === "reject" || choice === "park")
  );
}
/** Validate source-bound relevance values; effects: none. */
function relevanceValid(value: unknown): value is Record<string, Relevance> {
  return (
    objectMap(value) &&
    Object.values(value).every((choice) => ["relevant", "irrelevant", "unmarked"].includes(String(choice)))
  );
}
/** Validate stored corrections: candidate -> field -> text value; effects: none. */
function correctionsValid(value: unknown): value is Record<string, Record<string, string>> {
  return (
    objectMap(value) &&
    Object.values(value).every(
      (fields) => objectMap(fields) && Object.values(fields).every((v) => typeof v === "string")
    )
  );
}
/** Validate a recoverable request's target and exact persisted payload; effects: none. */
function attemptValid(value: unknown, batchKey: string): value is CandidateDecisionBody {
  if (!objectMap(value)) return false;
  return (
    typeof value.request_key === "string" &&
    !!value.request_key &&
    value.batch_key === batchKey &&
    Number.isInteger(value.revision) &&
    Number(value.revision) >= 0 &&
    Array.isArray(value.ticked) &&
    value.ticked.every((id) => typeof id === "string") &&
    Array.isArray(value.rejected) &&
    value.rejected.every((id) => typeof id === "string") &&
    (value.relevance === undefined || relevanceValid(value.relevance)) &&
    (value.corrections === undefined ||
      (Array.isArray(value.corrections) &&
        value.corrections.every(
          (item) =>
            objectMap(item) &&
            typeof item.candidate === "string" &&
            typeof item.field === "string" &&
            typeof item.value === "string"
        )))
  );
}
/** Validate one batch without adopting a decision from a different delivery; effects: none. */
function batchValid(value: CandidateBatchDraft): boolean {
  return (
    !!value &&
    typeof value.workflowId === "string" &&
    typeof value.batchKey === "string" &&
    (value.revision === null || (Number.isInteger(value.revision) && value.revision >= 0)) &&
    choicesValid(value.choices) &&
    relevanceValid(value.relevance) &&
    (value.corrections === undefined || correctionsValid(value.corrections)) &&
    (value.attempt === undefined || attemptValid(value.attempt, value.batchKey)) &&
    (value.attempt === undefined || value.attempt.revision === value.revision) &&
    (value.priorAttempts === undefined ||
      (Array.isArray(value.priorAttempts) &&
        value.priorAttempts.every(
          (prior) => !!prior && (prior.attempt === undefined || attemptValid(prior.attempt, value.batchKey))
        ))) &&
    (value.decisionId === undefined || typeof value.decisionId === "string")
  );
}
/** Create a package file with no selected candidates; effects: none. */
function emptyFile(file: PackageReviewFile): CandidateFileDraft {
  return { file, revision: 0, batches: {} };
}
/** Validate each nested workflow/batch coordinate; effects: none. */
function validFile(file: CandidateFileDraft): boolean {
  return (
    objectMap(file.batches) &&
    Object.entries(file.batches).every(
      ([key, value]) => batchValid(value) && key === batchIdentity(value.workflowId, value.batchKey, value.revision)
    )
  );
}

/** Recover the previous P3 format without deleting, rewriting or silently discarding it.
 * Input: exact package/workflow/file/batch pins. Output: recoverable draft or explicit error.
 * Effects: one tab-storage read; pick only when no new package-owned batch record exists.
 */
function readLegacy(ref: HeldBatchReference): { draft?: CandidateBatchDraft; error?: string } {
  try {
    const raw = sessionStorage.getItem(
      `probata:p3:${JSON.stringify([ref.packageId, ref.workflowId, ref.fileKey, ref.batchKey])}`
    );
    if (!raw) return {};
    const old: unknown = JSON.parse(raw);
    if (
      !objectMap(old) ||
      !choicesValid(old.choices) ||
      (old.attempt !== undefined && !attemptValid(old.attempt, ref.batchKey)) ||
      (old.decisionId !== undefined && typeof old.decisionId !== "string")
    )
      throw new Error("Previous P3 draft is invalid; its stored record was retained.");
    const attempt = old.attempt as CandidateDecisionBody | undefined;
    return {
      draft: {
        workflowId: ref.workflowId,
        batchKey: ref.batchKey,
        revision: attempt?.revision ?? null,
        choices: old.choices,
        relevance: attempt?.relevance ?? {},
        attempt,
        decisionId: old.decisionId as string | undefined,
      },
    };
  } catch (error) {
    return { error: error instanceof Error ? error.message : String(error) };
  }
}

/** Keep P3 batches under their owning package and file using the P1/P2 persistence boundary.
 * Input: exact held-batch coordinates. Output: selected draft, recovery error and synchronous save result.
 * Effects: tab-storage reads and explicit-event writes only; no API calls, migration effect or auto-submit.
 * Pick before P3 edits or Send/Retry; a false save result must block dispatch. Previous runs remain nested.
 */
export function useCandidateReviewDraft(ref: HeldBatchReference, revision: number | null) {
  const file: PackageReviewFile = {
    packageId: ref.packageId,
    packageLabel: ref.packageId,
    workflowId: ref.workflowId,
    fileKey: ref.fileKey,
    path: "",
  };
  const { drafts, errors, changeDraft } = usePackageReviewDrafts<CandidateFileDraft>({
    prefix: "propria:package-candidate-review:",
    contract: "propria.package-candidate-review-drafts/v1",
    empty: emptyFile,
    valid: validFile,
  });
  const [legacy] = useState(() => readLegacy(ref));
  const known = Object.values(drafts[packageDraftKey(file)]?.batches ?? {}).filter(
    (item) => item.workflowId === ref.workflowId && item.batchKey === ref.batchKey
  );
  if (legacy.draft && !known.some((item) => item.revision === legacy.draft!.revision)) known.push(legacy.draft);
  const recovered =
    revision === null ? [...known].reverse().find((item) => item.attempt || item.decisionId) : undefined;
  const selectedRevision = recovered ? recovered.revision : revision;
  const key = batchIdentity(ref.workflowId, ref.batchKey, selectedRevision);
  const stored = drafts[packageDraftKey(file)]?.batches[key];
  const draft: CandidateBatchDraft = stored ??
    (legacy.draft?.revision === selectedRevision ? legacy.draft : undefined) ?? {
      workflowId: ref.workflowId,
      batchKey: ref.batchKey,
      revision: selectedRevision,
      choices: {},
      relevance: {},
    };
  const recoveryError = errors[ref.packageId] || errors["*"] || (!stored && legacy.error) || "";

  /** Save one batch while retaining sibling files and all prior batches; effects: storage/state writes. */
  function saveDraft(next: CandidateBatchDraft): boolean {
    if (
      (!stored && legacy.error) ||
      !batchValid(next) ||
      next.workflowId !== ref.workflowId ||
      next.batchKey !== ref.batchKey
    )
      return false;
    return changeDraft(file, (current) => ({
      ...current,
      file,
      revision: next.revision ?? 0,
      batches: { ...current.batches, [batchIdentity(next.workflowId, next.batchKey, next.revision)]: next },
    }));
  }
  return { draft, recoveryError, saveDraft, priorDrafts: known.filter((item) => item.revision !== selectedRevision) };
}
