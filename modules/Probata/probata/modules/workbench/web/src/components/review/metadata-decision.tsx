// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
import { useId, useRef, useState } from "react";
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ReviewSelection, ReviewStatusChip } from "@/platform-ui/review-controls";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { newRequestKey, packageProcessParam } from "@/lib/intake-client";
import {
  METADATA_FIELDS, ReviewError, decisionInResponse, readPendingReviews, readReviewDecision,
  retryStoredDecision, sendMetadataDecision, type DecisionView, type JsonValue, type MetadataCorrection,
  type MetadataDecisionBody, type MetadataField, type ProposedField, type Relevance,
} from "@/lib/review-client";
import { PENDING_REVIEW_KEY, packageDraftKey, packageReviewFileKey, usePackageReviews, type PackageReviewFile } from "./use-package-reviews";
import { ReviewRelevance } from "./review-relevance";

interface CorrectionDraft { text: string; rawId: string }
interface MetadataDraft {
  file: PackageReviewFile; revision: number; approved: MetadataField[];
  corrections: Record<string, CorrectionDraft>; relevance: Relevance;
  relevanceChosen?: boolean;
  attempt?: MetadataDecisionBody; decision?: DecisionView; error?: string;
  ignoredDecisionId?: string;
  confirmedRefusal?: boolean; conflictingDecision?: DecisionView;
  prior?: MetadataDraft[];
}
interface DraftState { drafts: Record<string, MetadataDraft>; errors: Record<string, string> }
const PACKAGE_DRAFT_PREFIX = "propria:package-review:";

/** Read the browser's existing draft record for one package without replacing unreadable data.
 * Input: package ID. Output: per-file drafts; effects: sessionStorage read only.
 * Pick for tab-local recovery; workflow/revision are coordinates within each package-owned draft.
 */
function readPackageDrafts(packageId: string): Record<string, MetadataDraft> {
  const raw = sessionStorage.getItem(PACKAGE_DRAFT_PREFIX + packageId);
  if (!raw) return {};
  const stored: unknown = JSON.parse(raw);
  if (!stored || typeof stored !== "object" || !("contract" in stored) || stored.contract !== "propria.package-review-drafts/v1" || !("package_id" in stored) || stored.package_id !== packageId || !("files" in stored) || !stored.files || typeof stored.files !== "object" || Array.isArray(stored.files)) throw new Error("Package draft storage is invalid.");
  const files = stored.files as Record<string, MetadataDraft>;
  for (const [key, draft] of Object.entries(files)) {
    if (!draft?.file || draft.file.packageId !== packageId || draft.file.fileKey !== key || !Number.isInteger(draft.revision) || !Array.isArray(draft.approved) || !draft.corrections || typeof draft.corrections !== "object" || Array.isArray(draft.corrections) || typeof draft.file.workflowId !== "string" || !["relevant", "irrelevant", "unmarked"].includes(draft.relevance)) throw new Error("Package draft identity is invalid.");
  }
  return files;
}

/** Recover only this application's package-owned drafts from the current browser tab.
 * Inputs: none. Output: drafts and per-package read failures; effects: sessionStorage reads only.
 * Pick as a lazy state initializer; unreadable storage stays intact and unrelated packages remain readable.
 */
function initialDrafts(): DraftState {
  const state: DraftState = { drafts: {}, errors: {} };
  try {
    for (let i = 0; i < sessionStorage.length; i++) {
      const key = sessionStorage.key(i);
      if (!key?.startsWith(PACKAGE_DRAFT_PREFIX)) continue;
      const packageId = key.slice(PACKAGE_DRAFT_PREFIX.length);
      try { for (const draft of Object.values(readPackageDrafts(packageId))) state.drafts[packageDraftKey(draft.file)] = draft; }
      catch (error) { state.errors[packageId] = error instanceof Error ? error.message : String(error); }
    }
  } catch (error) { state.errors["*"] = error instanceof Error ? error.message : String(error); }
  return state;
}

/** Save one file draft atomically within its package, retaining all other file recovery references.
 * Input: exact draft, including any frozen attempt. Output: none; effects: sessionStorage write or explicit error.
 * Pick before every POST so reload cannot silently mint a second idempotency key.
 */
function persistDraft(draft: MetadataDraft): void {
  const files = readPackageDrafts(draft.file.packageId);
  sessionStorage.setItem(PACKAGE_DRAFT_PREFIX + draft.file.packageId, JSON.stringify({ contract: "propria.package-review-drafts/v1", package_id: draft.file.packageId, files: { ...files, [draft.file.fileKey]: draft } }));
}
const fieldNames: Record<MetadataField, string> = {
  file_created_at: "File created", device_timezone: "Device time zone", tz_source: "Time zone source", discovered_at: "Discovered",
  source_type: "Source type", source_party: "Source party", device_holder: "Device holder", device_id: "Device ID", platform: "Platform",
  export_tool: "Export tool", acquired_at: "Acquired", acquisition_method: "Acquisition method", identifier_person: "Identifier → person",
  document_author: "Document author", document_date: "Document date", document_court: "Document court", document_type: "Document type",
};

/** Label a supported metadata field while retaining unknown future field names.
 * Input: wire name. Output: readable name; effects: none. Pick for proposal/readback rows.
 */
function fieldLabel(field: string): string { return fieldNames[field as MetadataField] ?? field; }

/** Render JSON without collapsing null, empty text, false, zero or object structure.
 * Input: source JSON. Output: readable literal; effects: none. Pick for proposal and applied values.
 */
function valueText(value: JsonValue | undefined): string { return value === undefined ? "Not recorded" : value === null ? "Missing" : typeof value === "string" ? (value || '""') : JSON.stringify(value, null, 2); }

/** Measure the wait at the last successful pending read without inventing a backend time.
 * Inputs: waiting timestamp and query read time. Output: elapsed label; effects: none.
 * Pick on compact reviews; retain the original timestamp in the time element.
 */
function waitingText(since: string, readAt: number): string {
  const minutes = Math.floor((readAt - Date.parse(since)) / 60_000);
  if (!Number.isFinite(minutes) || minutes < 0) return `since ${since}`;
  return minutes < 1 ? "less than a minute" : minutes < 60 ? `${minutes} min` : minutes < 1440 ? `${Math.floor(minutes / 60)} h ${minutes % 60} min` : `${Math.floor(minutes / 1440)} d ${Math.floor(minutes % 1440 / 60)} h`;
}

/** Identify one correction, preserving every proposed raw identifier target.
 * Inputs: field and optional target. Output: stable local key; effects: none. Pick within a package-owned draft.
 */
function correctionKey(field: string, target?: string): string { return JSON.stringify([field, target ?? null]); }

/** Start a package-owned draft from one actual proposal with no implicit approval.
 * Input: selected file. Output: local draft; effects: none. Pick only for proposal staging.
 */
function emptyDraft(file: PackageReviewFile): MetadataDraft {
  return { file, revision: file.review?.revision ?? file.member?.revision ?? 0, approved: [], corrections: {}, relevance: file.member?.relevance ?? "unmarked" };
}

/** Parse a correction using the proposed JSON type, keeping unproposed text as text.
 * Inputs: proposal field and edited text. Output: exact JSON value or validation error; effects: none.
 * Pick when building a decision; null is explicit, names/dates remain full literal strings.
 */
function correctedValue(field: ProposedField, text: string): JsonValue {
  if (text.trim() === "null") return null;
  if (field.field !== "identifier_person" && field.value !== null && typeof field.value !== "string") {
    try {
      const parsed: JsonValue = JSON.parse(text);
      if (typeof field.value === "number" && (typeof parsed !== "number" || !Number.isFinite(parsed))) throw new Error();
      if (typeof field.value === "boolean" && typeof parsed !== "boolean") throw new Error();
      return parsed;
    } catch { throw new Error(`${fieldLabel(field.field)}: enter a valid ${typeof field.value === "object" ? "JSON value" : typeof field.value}.`); }
  }
  if (text.startsWith('"')) {
    try { const parsed: unknown = JSON.parse(text); if (typeof parsed === "string") return parsed; } catch { /* Literal unquoted names remain text. */ }
  }
  return text;
}

/** Build one P1 body from explicit choices, refusing unsupported fields and lost target identity.
 * Inputs: package-owned draft and request key. Output: model-compatible body; effects: none.
 * Pick immediately before initial Send; retries reuse the frozen result rather than rebuild it.
 */
function decisionBody(draft: MetadataDraft, requestKey: string): MetadataDecisionBody {
  const proposal = draft.file.review?.proposal;
  if (!proposal || proposal.file_key !== draft.file.fileKey || proposal.revision !== draft.revision) throw new Error("Metadata proposal identity or revision changed.");
  const corrections: MetadataCorrection[] = [];
  for (const [key, edit] of Object.entries(draft.corrections)) {
    const [name, target] = JSON.parse(key) as [string, string | null];
    const field = proposal.fields.find(item => item.field === name);
    if (!field || !METADATA_FIELDS.includes(name as MetadataField)) throw new Error(`Unsupported metadata field: ${name}`);
    if (draft.approved.includes(name as MetadataField)) throw new Error(`${fieldLabel(name)} is both approved and corrected.`);
    if (name === "identifier_person" && (!target || !field.targets?.includes(target))) throw new Error("Choose a proposed raw identifier.");
    const value = correctedValue(field, edit.text);
    if (name === "source_type" && !["messaging", "ai_chat", "document", "media", "other"].includes(String(value))) throw new Error("Choose a source type.");
    if (name === "source_party" && !["first", "second", "third", "unresolved"].includes(String(value))) throw new Error("Choose a source party.");
    if (name === "source_party" && value === "unresolved" && !edit.rawId.trim()) throw new Error("An unresolved source party requires its raw identifier.");
    corrections.push({ field: name as MetadataField, value, ...(target ? { target } : {}), ...(name === "source_party" && value === "unresolved" ? { raw_id: edit.rawId } : {}) });
  }
  if (!draft.approved.length && !corrections.length && (!draft.relevanceChosen || draft.relevance === "unmarked")) throw new Error("Choose a field, correction or relevance.");
  return { request_key: requestKey, file_key: draft.file.fileKey, revision: draft.revision, approved_fields: draft.approved, corrections, relevance: draft.relevance };
}

/** Edit one proposal field's correction beside its recorded value, without writing it.
 * Inputs: field, target, draft change callback and lock state. Output: controlled editor; effects: local callback.
 * Pick inside P1; source type/party stay distinct and structured source values stay JSON.
 */
function CorrectionInput({ field, target, edit, disabled, onChange }: {
  field: ProposedField; target?: string; edit?: CorrectionDraft; disabled: boolean; onChange: (edit?: CorrectionDraft) => void;
}) {
  const id = useId();
  const value = edit?.text ?? "";
  const choices = field.field === "source_type" ? ["messaging", "ai_chat", "document", "media", "other"] : field.field === "source_party" ? ["first", "second", "third", "unresolved"] : null;
  return <div className="min-w-0 space-y-2">
    {target && <p className="break-all text-sm">{target}</p>}
    <label className="sr-only" htmlFor={id}>{fieldLabel(field.field)} correction{target ? ` for ${target}` : ""}</label>
    {choices ? <select id={id} className="pw-button w-full" value={value} disabled={disabled}
      onChange={event => onChange(event.target.value ? { text: event.target.value, rawId: edit?.rawId ?? "" } : undefined)}>
      <option value="">No correction</option>{choices.map(choice => <option key={choice} value={choice}>{choice}</option>)}
    </select> : <Input id={id} value={value} disabled={disabled} placeholder="Correction" onChange={event => onChange({ text: event.target.value, rawId: edit?.rawId ?? "" })} />}
    {field.field === "source_party" && value === "unresolved" && <><label className="sr-only" htmlFor={`${id}-raw`}>Unresolved raw identifier</label>
      <Input id={`${id}-raw`} placeholder="Raw identifier" value={edit?.rawId ?? ""} disabled={disabled} onChange={event => onChange({ text: value, rawId: event.target.value })} /></>}
    {edit && <Button type="button" variant="ghost" size="sm" disabled={disabled} onClick={() => onChange(undefined)}>Clear correction</Button>}
  </div>;
}

/** Read back actual applied metadata choices for the selected package/file/run.
 * Inputs: file pins and known decision IDs. Output: attributed choices or real read errors; effects: GET only.
 * Pick after delivery/reload; accepted names do not masquerade as a merged value snapshot.
 */
function MetadataReadback({ file, ids }: { file: PackageReviewFile; ids: string[] }) {
  const unique = [...new Set(ids)];
  const reads = useQueries({ queries: unique.map(id => ({ queryKey: ["review", "decision", id], queryFn: ({ signal }: { signal: AbortSignal }) => readReviewDecision(id, signal), retry: false, refetchOnWindowFocus: "always" as const })) });
  return <div className="space-y-3">{reads.map((read, index) => {
    if (read.isPending) return <p key={unique[index]} role="status">Reading decision {unique[index]}…</p>;
    if (read.isError) return <p key={unique[index]} role="alert">{read.error.message}</p>;
    const decision = read.data;
    if (decision.pause !== "metadata") return null;
    if (decision.workflow_id !== file.workflowId || decision.file_key !== file.fileKey) return <p key={unique[index]} role="alert">Decision source does not match this package file.</p>;
    const payload = decision.payload;
    const approved = Array.isArray(payload.approved_fields) ? payload.approved_fields.filter((field): field is string => typeof field === "string") : [];
    const corrections = Array.isArray(payload.corrections) ? payload.corrections : [];
    return <section key={decision.decision_id} className="space-y-2 border-t border-pw-border-subtle pt-3" aria-label="Stored metadata decision">
      <div className="flex flex-wrap items-center gap-2"><ReviewStatusChip label={decision.delivery_state} tone={decision.delivery_state === "applied" ? "neutral" : "attention"} /><code className="break-all text-xs">{decision.decision_id}</code></div>
      <p className="text-sm text-pw-text-muted">{decision.actor_subject} · {decision.stored_at ?? "Time not recorded"}</p>
      {approved.length > 0 && <p className="text-sm">Approved as proposed: {approved.map(fieldLabel).join(", ")}</p>}
      {corrections.map((item, index) => item && typeof item === "object" && !Array.isArray(item) ? <div key={index} className="break-words text-sm">
        <strong>{fieldLabel(String(item.field))}</strong>{item.target && <> · {valueText(item.target)}</>}: <span className="whitespace-pre-wrap">{valueText(item.value)}</span>{item.raw_id && <> · {valueText(item.raw_id)}</>}
      </div> : null)}
      <p className="text-sm">Relevance: {String(payload.relevance ?? "Not recorded")}</p>
      {decision.error && <p role="alert">{decision.error}</p>}
    </section>;
  })}</div>;
}

/** Stage and send package-owned P1 choices inside the existing Metadata card.
 * Inputs: selected container and compact/expanded mode. Output: real pending files, editors and readbacks.
 * Effects: reads on focus/poll; only explicit Send/Retry writes. Pick for E1, never legacy overlays.
 */
export function MetadataDecision({ containerId, expanded = false }: { containerId: string; expanded?: boolean }) {
  const [draftState, setDraftState] = useState<DraftState>(initialDrafts);
  const drafts = draftState.drafts;
  const draftRef = useRef(draftState);
  const review = usePackageReviews(containerId, Object.values(drafts).map(draft => draft.file));
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const client = useQueryClient();
  const selectorId = useId();
  const [selected, setSelected] = useState("");
  const locked = useRef(new Set<string>());
  const packageIds = new Set(review.membership.data?.packages.map(pkg => pkg.unit_id));
  const targets = new Map(review.files.filter(file => file.review?.pause === "P1" || !!file.member?.stage).map(file => [packageReviewFileKey(file), file]));
  for (const draft of Object.values(drafts)) if (packageIds.has(draft.file.packageId) && !targets.has(packageReviewFileKey(draft.file))) targets.set(packageReviewFileKey(draft.file), { ...draft.file, review: undefined });
  const files = [...targets.values()];
  const file = targets.get(selected) ?? files.find(target => params.get(`review_file_${target.packageId}`) === target.fileKey && params.get(packageProcessParam(target.packageId)) === target.workflowId) ?? files[0];
  const receiptId = file && params.get(`review_file_${file.packageId}`) === file.fileKey && params.get(packageProcessParam(file.packageId)) === file.workflowId ? params.get(`review_decision_${file.packageId}`) : null;
  const resumed = useQuery({ queryKey: ["review", "decision", receiptId], queryFn: ({ signal }) => readReviewDecision(receiptId!, signal), enabled: !!receiptId && expanded, retry: false, refetchOnWindowFocus: "always" });
  const localDraft = file ? drafts[packageDraftKey(file)] ?? emptyDraft(file) : undefined;
  const restored = resumed.data?.workflow_id === file?.workflowId && resumed.data?.file_key === file?.fileKey && resumed.data?.pause === "metadata" ? resumed.data : undefined;
  const usableRestored = restored && restored.workflow_id === localDraft?.file.workflowId && !localDraft?.confirmedRefusal && restored.decision_id !== localDraft?.conflictingDecision?.decision_id && restored.revision === localDraft?.revision && restored.decision_id !== localDraft?.ignoredDecisionId && (restored.delivery_state === "applied" || !localDraft?.decision);
  const draft = localDraft && usableRestored ? { ...localDraft, decision: restored } : localDraft;
  const p1 = review.files.filter(file => file.review?.pause === "P1");

  /** Update one package/file draft without resetting other packages or revisions on polling.
   * Inputs: file and transformation. Output: whether durable tab recovery succeeded; effects: state/storage.
   * Pick for explicit edits and attempt capture; previous drafts stay attached on reconciliation.
   */
  function changeDraft(target: PackageReviewFile, update: (value: MetadataDraft) => MetadataDraft) {
    const key = packageDraftKey(target);
    const previous = draftRef.current;
    const nextDraft = update(previous.drafts[key] ?? emptyDraft(target));
    let error = "";
    try { persistDraft(nextDraft); } catch (failure) { error = failure instanceof Error ? failure.message : String(failure); }
    const next = { drafts: { ...previous.drafts, [key]: nextDraft }, errors: { ...previous.errors, [target.packageId]: error } };
    draftRef.current = next;
    setDraftState(next);
    return !error;
  }

  /** Pin a known delivery address/decision to its package using existing shareable URL state.
   * Inputs: file and optional stored decision. Output: navigation promise; effects: URL only.
   * Pick before Send and after storage so reload can read the same run/receipt without a list route.
   */
  async function pin(target: PackageReviewFile, decision?: DecisionView) {
    const next = new URLSearchParams(window.location.search);
    if (!decision && (next.get(packageProcessParam(target.packageId)) !== target.workflowId || next.get(`review_file_${target.packageId}`) !== target.fileKey)) next.delete(`review_decision_${target.packageId}`);
    next.set(packageProcessParam(target.packageId), target.workflowId);
    next.set(`review_file_${target.packageId}`, target.fileKey);
    if (decision) next.set(`review_decision_${target.packageId}`, decision.decision_id);
    await navigate.replace(intakeWorkspaceHref(next, {}, "/workspace"));
  }

  /** Deliver one frozen draft or retry its stored decision while preserving ambiguous attempts.
   * Input: package-owned draft. Output: actual receipt; effects: explicit review POST and query refresh.
   * Pick from Send/Retry only; initial Send independently refetches membership and exact P1 revision.
   */
  async function deliver(value: MetadataDraft): Promise<void> {
    const key = packageDraftKey(value.file);
    if (locked.current.has(key)) return;
    locked.current.add(key);
    let attempt = value.attempt;
    const earlierAttempt = !!value.attempt || !!value.decision;
    try {
      const retryStored = value.decision && ["stored", "send_failed"].includes(value.decision.delivery_state);
      if (!attempt && !retryStored) {
        const [membership, fresh] = await Promise.all([review.membership.refetch(), readPendingReviews(value.file.workflowId)]);
        if (membership.error) throw membership.error;
        if (!membership.data?.packages.some(pkg => pkg.unit_id === value.file.packageId)) throw new Error("Package membership changed. Review the current package.");
        const freshRun = fresh.runs.find(run => run.workflow_id === value.file.workflowId);
        if (freshRun?.error) throw new Error(freshRun.error);
        const waiting = freshRun?.pending?.package_id === value.file.packageId && freshRun.pending.workflow_id === value.file.workflowId
          ? freshRun.pending.reviews.find(item => item.file_key === value.file.fileKey && item.pause === "P1") : undefined;
        if (!waiting || waiting.revision !== value.revision || waiting.proposal?.revision !== value.revision) throw new Error("Metadata review changed. Review the current proposal.");
        attempt = decisionBody(value, newRequestKey());
      }
      if (!attempt && !retryStored) throw new Error("Decision body unavailable.");
      if (!changeDraft(value.file, current => ({ ...current, attempt, ...(value.decision ? { decision: value.decision } : {}), confirmedRefusal: false, error: undefined }))) throw new Error("Package draft could not be saved. Submission was not sent.");
      await pin(value.file, value.decision);
      const decision = retryStored
        ? await retryStoredDecision(value.decision!.decision_id) : await sendMetadataDecision(value.file.workflowId, attempt!);
      if (decision.workflow_id !== value.file.workflowId || decision.target_key !== value.file.fileKey) throw new Error("Decision does not match this package file.");
      changeDraft(value.file, current => ({ ...current, attempt, decision, error: decision.error ?? undefined }));
      await pin(value.file, decision);
    } catch (error) {
      const actual = error instanceof ReviewError ? decisionInResponse(error.body) : null;
      const keyConflict = error instanceof ReviewError && error.status === 409 && !!error.body && typeof error.body === "object" && "decision" in error.body;
      const decision = !keyConflict && actual?.workflow_id === value.file.workflowId && actual.target_key === value.file.fileKey ? actual : undefined;
      // A refusal of a retry cannot prove that its earlier attempt was never stored.
      const confirmedRefusal = keyConflict || (!earlierAttempt && error instanceof ReviewError && !actual && [403, 409, 422].includes(error.status));
      changeDraft(value.file, current => ({ ...current, attempt, confirmedRefusal, ...(keyConflict && actual ? { conflictingDecision: actual } : {}), ...(decision ? { decision } : {}), error: error instanceof Error ? error.message : String(error) }));
      if (decision) await pin(value.file, decision);
    } finally {
      locked.current.delete(key);
      await Promise.all([
        client.invalidateQueries({ queryKey: PENDING_REVIEW_KEY }),
        client.invalidateQueries({ queryKey: ["intake-package-process", value.file.packageId, value.file.workflowId] }),
        client.invalidateQueries({ queryKey: ["review", "decision"] }),
      ]);
    }
  }
  const send = useMutation({ mutationFn: deliver });
  const problem = review.membership.error ?? review.pending.error;
  const incomplete = review.pending.data?.truncated || review.unresolvedRuns.length > 0;
  const current = file?.review;
  const stale = !!draft && (!current || current.pause !== "P1" || current.revision !== draft.revision || draft.file.workflowId !== file.workflowId);
  const applied = draft?.decision?.delivery_state === "applied" && draft.decision.revision === draft.revision;
  const finalRejection = draft?.decision?.delivery_state === "rejected";
  const restoring = !!receiptId && (resumed.isPending || resumed.isError);
  const editingLocked = send.isPending || !!draft?.attempt || !!draft?.decision || restoring || stale || !current?.proposal;
  const ids = file ? [...(file.member?.decisions ?? []), ...(draft?.decision ? [draft.decision.decision_id] : []), ...(draft?.conflictingDecision ? [draft.conflictingDecision.decision_id] : []), ...(receiptId ? [receiptId] : [])] : [];
  let validation = "";
  if (draft && !draft.attempt && !draft.decision && !stale) try { decisionBody(draft, "validate-only"); } catch (error) { validation = error instanceof Error ? error.message : String(error); }

  return <section aria-label="Package metadata review" className="min-w-0 space-y-4" data-metadata-review={expanded ? "expanded" : "compact"}>
    {problem && <p role="alert">{problem.message}</p>}
    {Object.entries(draftState.errors).filter(([packageId, message]) => !!message && (packageId === "*" || packageIds.has(packageId))).map(([packageId, message]) => <p key={packageId} role="alert">Package draft recovery unavailable: {message}</p>)}
    {(review.membership.isPending || review.pending.isPending) && !problem && <p role="status">Reading metadata reviews…</p>}
    {incomplete && <p role="status">Waiting state incomplete{review.pending.data?.truncated ? " · running-run limit reached" : ""}{review.unresolvedRuns.length ? ` · ${review.unresolvedRuns.length} run queries unavailable` : ""}</p>}
    {review.unresolvedRuns.map(run => <p role="alert" key={run.workflow_id} className="break-words text-sm">{run.error || "Review workflow identity mismatch"}</p>)}
    {review.progress.map((run, index) => (run.error || run.data?.error || run.data?.reminder_error) ? <p role="alert" key={review.runs[index].workflowId} className="break-words text-sm">{review.runs[index].packageLabel}: {run.error?.message || run.data?.error || run.data?.reminder_error}</p> : null)}
    {!problem && review.membership.isSuccess && review.pending.isSuccess && !p1.length && <p role="status">{incomplete ? "No matching files in the returned reviews." : "No files waiting for metadata review."}</p>}
    {!expanded ? <ul className="space-y-3">{p1.map(target => <li key={packageReviewFileKey(target)} className="min-w-0 text-sm">
      <strong className="break-words">{target.packageLabel}</strong><p className="break-all">{target.path}</p>
      <p className="text-pw-text-muted"><time dateTime={target.review!.waiting_since} title={target.review!.waiting_since}>Waiting {waitingText(target.review!.waiting_since, review.pending.dataUpdatedAt)}</time></p>
      <p>{target.review?.proposal?.fields.map(field => `${fieldLabel(field.field)}${field.value === null ? " (missing)" : ""}`).join(" · ") || "Proposal unavailable"}</p>
    </li>)}</ul> : <>
      {files.length > 0 && <div className="space-y-2"><label htmlFor={selectorId} className="text-sm">Package / file</label>
        <select id={selectorId} className="pw-button w-full" value={file ? packageReviewFileKey(file) : ""} onChange={event => setSelected(event.target.value)}>
          {files.map(target => <option key={packageReviewFileKey(target)} value={packageReviewFileKey(target)} title={target.workflowId}>{target.packageLabel} · {target.path}{files.some(other => other.packageId === target.packageId && other.fileKey === target.fileKey && other.workflowId !== target.workflowId) ? ` · run ${target.workflowId.slice(-12)}` : ""}</option>)}
        </select></div>}
      {file && draft && <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-2"><strong className="break-words">{file.packageLabel}</strong><ReviewStatusChip label={file.member?.stage ?? (current?.pause === "P1" ? "awaiting_metadata" : "Stage unavailable")} /></div>
        <p className="break-all text-sm">{file.path}</p>
        {file.member?.stage_error && <p role="alert">{file.member.stage_error}</p>}{file.member?.error && <p role="alert">{file.member.error}</p>}
        {stale && current?.pause === "P1" && <p role="alert">Metadata review changed. The package draft is retained.</p>}
        {draft.file.review?.proposal && !applied && <div className="overflow-x-auto"><table className="w-full text-left text-sm" aria-label="Proposed file metadata">
          <thead><tr className="border-b border-pw-border-subtle"><th className="p-2">Field</th><th className="p-2">Proposed value / source</th><th className="p-2">Approve</th><th className="p-2">Correction</th></tr></thead>
          <tbody>{draft.file.review.proposal.fields.map(field => {
            const supported = METADATA_FIELDS.includes(field.field as MetadataField);
            const hasCorrection = Object.keys(draft.corrections).some(key => (JSON.parse(key) as [string])[0] === field.field);
            return <tr key={field.field} className="border-b border-pw-border-subtle align-top">
              <th scope="row" className="p-2 font-medium">{fieldLabel(field.field)}</th>
              <td className="max-w-sm break-words p-2"><p className="whitespace-pre-wrap">{valueText(field.value)}</p><p className="mt-1 text-pw-text-muted">{field.source}</p></td>
              <td className="p-2">{supported && <ReviewSelection label={`Approve ${fieldLabel(field.field)}`} checked={draft.approved.includes(field.field as MetadataField)} disabledReason={editingLocked ? "Review locked" : hasCorrection ? "Correction selected" : undefined}
                onCheckedChange={checked => changeDraft(file, value => ({ ...value, approved: checked ? [...value.approved, field.field as MetadataField] : value.approved.filter(name => name !== field.field), error: undefined }))} />}</td>
              <td className="min-w-52 space-y-2 p-2">{supported ? (field.field === "identifier_person" ? field.targets ?? [] : [undefined]).map(target => <CorrectionInput key={target ?? field.field} field={field} target={target} edit={draft.corrections[correctionKey(field.field, target)]} disabled={editingLocked}
                onChange={edit => changeDraft(file, value => {
                  const corrections = { ...value.corrections };
                  if (edit) corrections[correctionKey(field.field, target)] = edit; else delete corrections[correctionKey(field.field, target)];
                  return { ...value, corrections, approved: edit ? value.approved.filter(name => name !== field.field) : value.approved, error: undefined };
                })} />) : <span>Unsupported field</span>}</td>
            </tr>;
          })}</tbody>
        </table></div>}
        {!applied && draft.file.review?.proposal && <ReviewRelevance value={draft.relevance} disabled={editingLocked} onChange={relevance => changeDraft(file, value => ({ ...value, relevance, relevanceChosen: true, error: undefined }))} />}
        {draft.error && <p role="alert" className="break-words">{draft.error}</p>}
        {applied ? <p role="status">Decision applied · {draft.decision!.decision_id}</p> : (draft.file.review?.proposal || draft.decision) && <div className="flex flex-wrap items-center gap-3">
          {!finalRejection && !draft.confirmedRefusal && <Button type="button" disabled={send.isPending || restoring || (!draft.attempt && !draft.decision && (stale || !!validation))} onClick={() => send.mutate(draft)}>
            {send.isPending ? "Sending…" : draft.decision && ["stored", "send_failed"].includes(draft.decision.delivery_state) ? "Retry delivery" : draft.attempt ? "Retry submission" : "Send"}
          </Button>}
          {!draft.attempt && validation && <span className="text-sm text-pw-text-muted">{validation}</span>}
          {draft.confirmedRefusal && <Button type="button" variant="outline" disabled={send.isPending || stale} onClick={() => changeDraft(file, previous => ({ ...previous, attempt: undefined, decision: undefined, ignoredDecisionId: previous.conflictingDecision?.decision_id ?? previous.ignoredDecisionId, confirmedRefusal: false, conflictingDecision: undefined, error: undefined, prior: [...(previous.prior ?? []), { ...previous, prior: undefined }] }))}>Edit draft</Button>}
        </div>}
        {(finalRejection || (stale && (applied || draft.confirmedRefusal || (!draft.attempt && !draft.decision)))) && current?.proposal && !send.isPending && <Button type="button" variant="outline" onClick={() => changeDraft(file, previous => ({ ...emptyDraft(file), ignoredDecisionId: draft.decision?.decision_id, prior: [...(previous.prior ?? []), { ...previous, decision: draft.decision, prior: undefined }] }))}>Review current proposal</Button>}
        {!!draft.prior?.length && <details><summary className="text-sm">Previous package drafts ({draft.prior.length})</summary><pre className="overflow-x-auto whitespace-pre-wrap break-words text-xs">{JSON.stringify(draft.prior.map(previous => ({ workflow_id: previous.file.workflowId, revision: previous.revision, approved_fields: previous.approved, corrections: previous.corrections, relevance: previous.relevance, decision_id: previous.decision?.decision_id })), null, 2)}</pre></details>}
        <MetadataReadback file={file} ids={ids} />
      </div>}
    </>}
  </section>;
}
