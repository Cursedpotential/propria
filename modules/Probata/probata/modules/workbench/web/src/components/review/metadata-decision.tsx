// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
import { useId, useRef, useState } from "react";
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "@tanstack/react-router";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ReviewSelection, ReviewStatusChip } from "@/platform-ui/review-controls";
import { useBrowserSearchParams } from "@/lib/router-compat";
import { newRequestKey, packageProcessParam } from "@/lib/intake-client";
import {
  METADATA_FIELDS,
  ReviewError,
  decisionInResponse,
  readDeviceHolderSuggestion,
  readPendingReviews,
  readReviewDecision,
  retryStoredDecision,
  sendMetadataDecision,
  type DecisionView,
  type DeviceHolderSuggestion,
  type JsonValue,
  type MetadataCorrection,
  type MetadataDecisionBody,
  type MetadataField,
  type MetadataProposal,
  type PendingResponse,
  type ProposedField,
  type Relevance,
  type SMSMetadata,
} from "@/lib/review-client";
import {
  PENDING_REVIEW_KEY,
  packageDraftKey,
  packageReviewFileKey,
  usePackageReviews,
  type PackageReviewFile,
} from "./use-package-reviews";
import { ReviewRelevance } from "./review-relevance";
import { typeLabel } from "@/lib/labels";
import { deciderName, formatReviewWait, plainStage, readableTime } from "./review-time";
import { useContainerPaths } from "./use-container-paths";
import { usePackageReviewDrafts } from "./use-package-review-drafts";

interface CorrectionDraft {
  text: string;
  rawId: string;
  note?: string;
  otherIdentity?: boolean;
}
interface MetadataDraft {
  file: PackageReviewFile;
  revision: number;
  approved: MetadataField[];
  corrections: Record<string, CorrectionDraft>;
  relevance: Relevance;
  relevanceChosen?: boolean;
  attempt?: MetadataDecisionBody;
  decision?: DecisionView;
  error?: string;
  ignoredDecisionId?: string;
  confirmedRefusal?: boolean;
  conflictingDecision?: DecisionView;
  prior?: MetadataDraft[];
}

/** Validate P1-specific stored fields without changing its package-owned recovery format.
 * Input: candidate draft. Output: phase-field validity; effects: none.
 * Pick with the shared package draft hook, whose base checks preserve file/run identity.
 */
function validMetadataDraft(draft: MetadataDraft): boolean {
  return (
    Array.isArray(draft.approved) &&
    !!draft.corrections &&
    typeof draft.corrections === "object" &&
    !Array.isArray(draft.corrections) &&
    ["relevant", "irrelevant", "unmarked"].includes(draft.relevance)
  );
}
const fieldNames: Record<MetadataField, string> = {
  file_created_at: "File created",
  device_timezone: "Device time zone",
  tz_source: "Time zone source",
  discovered_at: "Discovered",
  source_type: "Source type",
  source_party: "Source party",
  device_holder: "Device owner",
  backup_holder: "Backup holder",
  device_id: "Device ID",
  platform: "Platform",
  export_tool: "Export tool",
  acquired_at: "Acquired",
  acquisition_method: "Acquisition method",
  identifier_person: "Identifier → person",
  document_author: "Document author",
  document_date: "Document date",
  document_court: "Document court",
  document_type: "Document type",
};

/** Label a supported metadata field while retaining unknown future field names.
 * Input: wire name. Output: readable name; effects: none. Pick for proposal/readback rows.
 */
/** Where a proposed value came from, in plain words; internal step names stay in the tooltip (Matt 2026-11-23 16:17: "its comfusing"). */
function sourceNote(source: string): string {
  if (/^not proposed yet/i.test(source)) return "Not filled in yet. Set it here if you know it.";
  if (/last-modified/i.test(source)) return "From when the file was saved in storage.";
  if (/file creation date/i.test(source)) return "Taken from when the file was created.";
  if (/format registry/i.test(source)) return "From the file's format.";
  return source;
}
function fieldLabel(field: string): string {
  return fieldNames[field as MetadataField] ?? field;
}

function SMSBackupFacts({ sms }: { sms: SMSMetadata }) {
  const numbers = sms.own_lines ?? (sms.own_line ? [sms.own_line] : []);
  return (
    <dl className="space-y-2 text-sm" aria-label="SMS backup details">
      <div>
        <dt className="font-medium">Messages and conversations</dt>
        <dd>
          {sms.counts
            ? `${sms.counts.messages.toLocaleString()} messages in ${sms.counts.conversations.toLocaleString()} conversations`
            : "Unavailable"}
        </dd>
        <dd className="text-pw-text-muted">{sms.counts_source}</dd>
      </div>
      <div>
        <dt className="font-medium">Device-side numbers</dt>
        <dd>{numbers.length ? numbers.join(", ") : "No numbers identified"}</dd>
        <dd className="text-pw-text-muted">{sms.own_line_source}</dd>
      </div>
    </dl>
  );
}

/** Render JSON without collapsing null, empty text, false, zero or object structure.
 * Input: source JSON. Output: readable literal; effects: none. Pick for proposal and applied values.
 */
function valueText(value: JsonValue | undefined): string {
  return value === undefined
    ? "Not recorded"
    : value === null
      ? "Missing"
      : typeof value === "string"
        ? value || '""'
        : JSON.stringify(value, null, 2);
}

/** Identify one correction, preserving every proposed raw identifier target.
 * Inputs: field and optional target. Output: stable local key; effects: none. Pick within a package-owned draft.
 */
function correctionKey(field: string, target?: string): string {
  return JSON.stringify([field, target ?? null]);
}

function smsMessageRange(field: ProposedField | undefined): { first: string; last: string } | undefined {
  const value = field?.value;
  if (
    field?.field !== "discovered_at" ||
    !/native message dates/i.test(field.source) ||
    !value ||
    typeof value !== "object" ||
    Array.isArray(value)
  )
    return undefined;
  const { from, to } = value;
  return typeof from === "string" && typeof to === "string" ? { first: from, last: to } : undefined;
}

function displayMetadataValue(value: JsonValue | undefined): string {
  if (typeof value === "string" && /^\d{4}-\d{2}-\d{2}T/.test(value) && Number.isFinite(Date.parse(value))) {
    return readableTime(value);
  }
  if (Array.isArray(value)) return value.map(displayMetadataValue).join(", ");
  if (value && typeof value === "object") {
    return Object.entries(value)
      .map(([label, item]) => `${typeLabel(label)}: ${displayMetadataValue(item)}`)
      .join("\n");
  }
  return valueText(value);
}

const identityFields = [
  { name: "device_holder", label: "Whose device was it?" },
  { name: "backup_holder", label: "Who held the backup?" },
] as const;
const timezoneFields = ["device_timezone", "tz_source"];
const otherIdentityOption = "__other_person__";
const mattSalem = "Matthew S. Salem";
const messagingCellOwners = new Map([
  ["sms", mattSalem],
  ["katrina_data", "Katrina Kinzel"],
]);

function isMessaging(proposal: MetadataProposal): boolean {
  return (
    !!proposal.sms || proposal.fields.some((field) => field.field === "source_type" && field.value === "messaging")
  );
}

function identityValue(
  draft: MetadataDraft,
  name: (typeof identityFields)[number]["name"],
  cellLabel: string | undefined,
  suggested?: DeviceHolderSuggestion | null
): { value: string; note?: string } {
  const edit = draft.corrections[correctionKey(name)];
  if (edit) return { value: edit.text };
  const proposed = draft.file.review?.proposal?.fields.find((field) => field.field === name)?.value;
  if (typeof proposed === "string" && proposed.trim()) return { value: proposed };
  const deviceOwner = messagingCellOwners.get(cellLabel ?? "");
  if (deviceOwner) {
    return name === "device_holder"
      ? { value: deviceOwner, note: "Confirmed device owner from the Cell assignment." }
      : { value: mattSalem, note: "Confirmed backup custody reported by Matt." };
  }
  if (name === "device_holder" && suggested) {
    return {
      value: suggested.name,
      note: "Confirmed phone-number registry match (" + suggested.person_id + ").",
    };
  }
  return { value: "" };
}

function canApprove(field: ProposedField): boolean {
  return (
    METADATA_FIELDS.includes(field.field as MetadataField) &&
    field.value !== null &&
    field.value !== undefined &&
    !smsMessageRange(field)
  );
}

/** Start a package-owned draft with the proposed values selected for explicit approval.
 * Input: selected file. Output: local draft; effects: none. Pick only for proposal staging.
 */
function emptyDraft(file: PackageReviewFile): MetadataDraft {
  const approved = (file.review?.proposal?.fields ?? [])
    .filter(canApprove)
    .map((field) => field.field as MetadataField);
  return {
    file,
    revision: file.review?.revision ?? file.member?.revision ?? 0,
    approved,
    corrections: {},
    relevance: file.member?.relevance ?? "unmarked",
  };
}

/** Parse a correction using the proposed JSON type, keeping unproposed text as text.
 * Inputs: proposal field and edited text. Output: exact JSON value or validation error; effects: none.
 * Pick when building a decision; null is explicit, names/dates remain full literal strings.
 */
function correctedValue(field: ProposedField, text: string): JsonValue {
  if (text.trim() === "null") return null;
  if (smsMessageRange(field)) {
    if (
      !/^\d{4}-\d{2}-\d{2}$/.test(text) ||
      !Number.isFinite(Date.parse(text)) ||
      new Date(text).toISOString().slice(0, 10) !== text
    )
      throw new Error("Enter the discovery date as YYYY-MM-DD.");
    return text;
  }
  if (field.field !== "identifier_person" && field.value !== null && typeof field.value !== "string") {
    try {
      const parsed: JsonValue = JSON.parse(text);
      if (typeof field.value === "number" && (typeof parsed !== "number" || !Number.isFinite(parsed)))
        throw new Error();
      if (typeof field.value === "boolean" && typeof parsed !== "boolean") throw new Error();
      return parsed;
    } catch {
      throw new Error(
        `${fieldLabel(field.field)}: enter a valid ${typeof field.value === "object" ? "JSON value" : typeof field.value}.`
      );
    }
  }
  if (text.startsWith('"')) {
    try {
      const parsed: unknown = JSON.parse(text);
      if (typeof parsed === "string") return parsed;
    } catch {
      /* Literal unquoted names remain text. */
    }
  }
  return text;
}

/** Build one P1 body from explicit choices, refusing unsupported fields and lost target identity.
 * Inputs: package-owned draft and request key. Output: model-compatible body; effects: none.
 * Pick immediately before initial Send; retries reuse the frozen result rather than rebuild it.
 */
function decisionBody(
  draft: MetadataDraft,
  requestKey: string,
  cellLabel: string | undefined,
  suggested?: DeviceHolderSuggestion | null
): MetadataDecisionBody {
  const proposal = draft.file.review?.proposal;
  if (!proposal || proposal.file_key !== draft.file.fileKey || proposal.revision !== draft.revision)
    throw new Error("Metadata proposal identity or revision changed.");
  if (isMessaging(proposal)) {
    const confirmations: MetadataCorrection[] = identityFields.map(({ name, label }) => {
      const identity = identityValue(draft, name, cellLabel, suggested);
      const value = identity.value.trim();
      if (!value) throw new Error(label);
      return { field: name, value, ...(identity.note ? { note: identity.note } : {}) };
    });
    return {
      request_key: requestKey,
      file_key: draft.file.fileKey,
      revision: draft.revision,
      approved_fields: proposal.fields
        .filter(
          (field) =>
            canApprove(field) &&
            !identityFields.some(({ name }) => name === field.field) &&
            !(field.field === "discovered_at" && /from the file creation date/i.test(field.source))
        )
        .map((field) => field.field as MetadataField),
      corrections: confirmations,
      relevance: draft.relevance,
    };
  }
  const approved = draft.approved.filter((name) =>
    proposal.fields.some((field) => field.field === name && canApprove(field))
  );
  const corrections: MetadataCorrection[] = [];
  for (const [key, edit] of Object.entries(draft.corrections)) {
    const [name, target] = JSON.parse(key) as [string, string | null];
    const field = proposal.fields.find((item) => item.field === name);
    if (!field || !METADATA_FIELDS.includes(name as MetadataField))
      throw new Error(`Unsupported metadata field: ${name}`);
    if (approved.includes(name as MetadataField))
      throw new Error(`${fieldLabel(name)} is both approved and corrected.`);
    if (name === "identifier_person" && (!target || !field.targets?.includes(target)))
      throw new Error("Choose a proposed raw identifier.");
    const value = correctedValue(field, edit.text);
    if (name === "source_type" && !["messaging", "ai_chat", "document", "media", "other"].includes(String(value)))
      throw new Error("Choose a source type.");
    if (name === "source_party" && !["first", "second", "third", "unresolved"].includes(String(value)))
      throw new Error("Choose a source party.");
    if (name === "source_party" && value === "unresolved" && !edit.rawId.trim())
      throw new Error("An unresolved source party requires its raw identifier.");
    corrections.push({
      field: name as MetadataField,
      value,
      ...(target ? { target } : {}),
      ...(name === "source_party" && value === "unresolved" ? { raw_id: edit.rawId } : {}),
      ...(edit.note ? { note: edit.note } : {}),
    });
  }
  if (!approved.length && !corrections.length && (!draft.relevanceChosen || draft.relevance === "unmarked"))
    throw new Error("Choose a field, correction or relevance.");
  return {
    request_key: requestKey,
    file_key: draft.file.fileKey,
    revision: draft.revision,
    approved_fields: approved,
    corrections,
    relevance: draft.relevance,
  };
}

/** Edit one proposal field's correction beside its recorded value, without writing it.
 * Inputs: field, target, draft change callback and lock state. Output: controlled editor; effects: local callback.
 * Pick inside P1; source type/party stay distinct and structured source values stay JSON.
 */
function CorrectionInput({
  field,
  target,
  edit,
  disabled,
  onChange,
}: {
  field: ProposedField;
  target?: string;
  edit?: CorrectionDraft;
  disabled: boolean;
  onChange: (edit?: CorrectionDraft) => void;
}) {
  const id = useId();
  const value = edit?.text ?? "";
  const editDate = !!smsMessageRange(field);
  const choices =
    field.field === "source_type"
      ? ["messaging", "ai_chat", "document", "media", "other"]
      : field.field === "source_party"
        ? ["first", "second", "third", "unresolved"]
        : null;
  return (
    <div className="min-w-0 space-y-2">
      {target && <p className="break-all text-sm">{target}</p>}
      <label className="sr-only" htmlFor={id}>
        {fieldLabel(field.field)} correction{target ? ` for ${target}` : ""}
      </label>
      {choices ? (
        <select
          id={id}
          className="pw-button w-full"
          value={value}
          disabled={disabled}
          onChange={(event) =>
            onChange(event.target.value ? { text: event.target.value, rawId: edit?.rawId ?? "" } : undefined)
          }
        >
          <option value="">No correction</option>
          {choices.map((choice) => (
            <option key={choice} value={choice}>
              {field.field === "source_party" && choice !== "unresolved"
                ? `${typeLabel(choice)} party`
                : typeLabel(choice)}
            </option>
          ))}
        </select>
      ) : (
        <Input
          id={id}
          type={editDate ? "date" : "text"}
          value={value}
          disabled={disabled}
          placeholder="Correction"
          onChange={(event) => onChange({ text: event.target.value, rawId: edit?.rawId ?? "" })}
        />
      )}
      {field.field === "source_party" && value === "unresolved" && (
        <>
          <label className="sr-only" htmlFor={`${id}-raw`}>
            Unresolved raw identifier
          </label>
          <Input
            id={`${id}-raw`}
            placeholder="Raw identifier"
            value={edit?.rawId ?? ""}
            disabled={disabled}
            onChange={(event) => onChange({ text: value, rawId: event.target.value })}
          />
        </>
      )}
      {edit && (
        <Button type="button" variant="ghost" size="sm" disabled={disabled} onClick={() => onChange(undefined)}>
          Clear correction
        </Button>
      )}
    </div>
  );
}

/** Read back actual applied metadata choices for the selected package/file/run.
 * Inputs: file pins and known decision IDs. Output: attributed choices or real read errors; effects: GET only.
 * Pick after delivery/reload; accepted names do not masquerade as a merged value snapshot.
 */
function MetadataReadback({ file, ids }: { file: PackageReviewFile; ids: string[] }) {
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
              Reading decision {unique[index]}…
            </p>
          );
        if (read.isError)
          return (
            <p key={unique[index]} role="alert">
              {read.error.message}
            </p>
          );
        const decision = read.data;
        if (decision.pause !== "metadata") return null;
        if (decision.workflow_id !== file.workflowId || decision.file_key !== file.fileKey)
          return (
            <p key={unique[index]} role="alert">
              Decision source does not match this package file.
            </p>
          );
        const payload = decision.payload;
        const approved = Array.isArray(payload.approved_fields)
          ? payload.approved_fields.filter((field): field is string => typeof field === "string")
          : [];
        const corrections = Array.isArray(payload.corrections) ? payload.corrections : [];
        return (
          <section
            key={decision.decision_id}
            className="space-y-2 border-t border-pw-border-subtle pt-3"
            aria-label="Stored metadata decision"
          >
            <p className="text-sm">
              {decision.delivery_state === "applied"
                ? "Approved"
                : decision.delivery_state === "rejected"
                  ? "Not accepted"
                  : "Sent, not applied yet"}{" "}
              by {deciderName(decision.actor_subject)} on {readableTime(decision.stored_at)}.
            </p>
            <details className="text-xs text-pw-text-muted">
              <summary>More</summary>
              <code className="break-all">{decision.decision_id}</code> · {decision.actor_subject}
            </details>
            {approved.length > 0 && <p className="text-sm">You kept: {approved.map(fieldLabel).join(", ")}.</p>}
            {corrections.map((item, index) =>
              item && typeof item === "object" && !Array.isArray(item) ? (
                <div key={index} className="break-words text-sm">
                  <strong>{fieldLabel(String(item.field))}</strong>
                  {item.target && <> · {valueText(item.target)}</>}:{" "}
                  <span className="whitespace-pre-wrap">{displayMetadataValue(item.value)}</span>
                  {item.raw_id && <> · {valueText(item.raw_id)}</>}
                </div>
              ) : null
            )}
            {payload.relevance && payload.relevance !== "unmarked" && (
              <p className="text-sm">Marked {typeLabel(String(payload.relevance)).toLowerCase()}.</p>
            )}
            {decision.error && <p role="alert">{decision.error}</p>}
          </section>
        );
      })}
    </div>
  );
}

/** Stage and send package-owned P1 choices inside the existing Metadata card.
 * Inputs: selected cell and compact/expanded mode. Output: real pending files, editors and readbacks.
 * Effects: reads on focus/poll; only explicit Send/Retry writes. Pick for E1, never legacy overlays.
 */
export function MetadataDecision({
  containerId,
  expanded = false,
  onlyFile,
  proposalRefreshing = false,
}: {
  containerId: string;
  expanded?: boolean;
  onlyFile?: Pick<PackageReviewFile, "packageId" | "workflowId" | "fileKey">;
  proposalRefreshing?: boolean;
}) {
  const pathOf = useContainerPaths([containerId]);
  const {
    drafts,
    errors: storageErrors,
    changeDraft,
  } = usePackageReviewDrafts<MetadataDraft>({
    prefix: "propria:package-review:",
    contract: "propria.package-review-drafts/v1",
    empty: emptyDraft,
    valid: validMetadataDraft,
  });
  const review = usePackageReviews(
    containerId,
    Object.values(drafts).map((draft) => draft.file)
  );
  const params = useBrowserSearchParams();
  const router = useRouter();
  const client = useQueryClient();
  const selectorId = useId();
  const [selected, setSelected] = useState("");
  const locked = useRef(new Set<string>());
  const packageIds = new Set(review.membership.data?.packages.map((pkg) => pkg.unit_id));
  const inScope = (file: PackageReviewFile) =>
    !onlyFile ||
    (file.packageId === onlyFile.packageId &&
      file.workflowId === onlyFile.workflowId &&
      file.fileKey === onlyFile.fileKey);
  const reviewFiles = review.files.filter(inScope);
  const p1 = reviewFiles.filter((file) => file.review?.pause === "P1");
  const targets = new Map(
    reviewFiles
      .filter((file) => file.review?.pause === "P1" || !!file.member?.stage)
      .map((file) => [packageReviewFileKey(file), file])
  );
  for (const draft of Object.values(drafts))
    if (inScope(draft.file) && packageIds.has(draft.file.packageId) && !targets.has(packageReviewFileKey(draft.file)))
      targets.set(packageReviewFileKey(draft.file), { ...draft.file, review: undefined });
  const files = [...targets.values()];
  const file =
    targets.get(selected) ??
    files.find(
      (target) =>
        params.get(`review_file_${target.packageId}`) === target.fileKey &&
        params.get(packageProcessParam(target.packageId)) === target.workflowId
    ) ??
    p1[0] ??
    files[0];
  const receiptId =
    file &&
    params.get(`review_file_${file.packageId}`) === file.fileKey &&
    params.get(packageProcessParam(file.packageId)) === file.workflowId
      ? params.get(`review_decision_${file.packageId}`)
      : null;
  const resumed = useQuery({
    queryKey: ["review", "decision", receiptId],
    queryFn: ({ signal }) => readReviewDecision(receiptId!, signal),
    enabled: !!receiptId && expanded,
    retry: false,
    refetchOnWindowFocus: "always",
  });
  const localDraft = file ? (drafts[packageDraftKey(file)] ?? emptyDraft(file)) : undefined;
  const restored =
    resumed.data?.workflow_id === file?.workflowId &&
    resumed.data?.file_key === file?.fileKey &&
    resumed.data?.pause === "metadata"
      ? resumed.data
      : undefined;
  const usableRestored =
    restored &&
    restored.workflow_id === localDraft?.file.workflowId &&
    !localDraft?.confirmedRefusal &&
    restored.decision_id !== localDraft?.conflictingDecision?.decision_id &&
    restored.revision === localDraft?.revision &&
    restored.decision_id !== localDraft?.ignoredDecisionId &&
    (restored.delivery_state === "applied" || !localDraft?.decision);
  const draft = localDraft && usableRestored ? { ...localDraft, decision: restored } : localDraft;

  /** Pin a known delivery address/decision to its package using existing shareable URL state.
   * Inputs: file and optional stored decision. Output: navigation promise; effects: URL only.
   * Pick before Send and after storage so reload can read the same run/receipt without a list route.
   */
  async function pin(target: PackageReviewFile, decision?: DecisionView) {
    const next = new URLSearchParams(window.location.search);
    if (
      !decision &&
      (next.get(packageProcessParam(target.packageId)) !== target.workflowId ||
        next.get(`review_file_${target.packageId}`) !== target.fileKey)
    )
      next.delete(`review_decision_${target.packageId}`);
    next.set(packageProcessParam(target.packageId), target.workflowId);
    next.set(`review_file_${target.packageId}`, target.fileKey);
    if (decision) next.set(`review_decision_${target.packageId}`, decision.decision_id);
    await router.navigate({ href: window.location.pathname + "?" + next, replace: true, resetScroll: false });
  }

  /** Deliver one frozen draft or retry its stored decision while preserving ambiguous attempts.
   * Input: package-owned draft. Output: actual receipt; effects: explicit review POST and query refresh.
   * Pick from Send/Retry only; initial Send independently refetches membership and exact P1 revision.
   */
  async function deliver({
    draft: value,
    suggested,
  }: {
    draft: MetadataDraft;
    suggested?: DeviceHolderSuggestion | null;
  }): Promise<void> {
    const key = packageDraftKey(value.file);
    if (locked.current.has(key)) return;
    locked.current.add(key);
    let attempt = value.attempt;
    const earlierAttempt = !!value.attempt || !!value.decision;
    const proposal = value.file.review?.proposal;
    const messagingReview = !!proposal && isMessaging(proposal);
    try {
      const retryStored = value.decision && ["stored", "send_failed"].includes(value.decision.delivery_state);
      if (!attempt && !retryStored) {
        const [membership, fresh] = await Promise.all([
          review.membership.refetch(),
          readPendingReviews(value.file.workflowId),
        ]);
        if (membership.error) throw membership.error;
        if (!membership.data?.packages.some((pkg) => pkg.unit_id === value.file.packageId))
          throw new Error("Package membership changed. Review the current package.");
        const freshRun = fresh.runs.find((run) => run.workflow_id === value.file.workflowId);
        if (freshRun?.error) throw new Error(freshRun.error);
        const waiting =
          freshRun?.pending?.package_id === value.file.packageId &&
          freshRun.pending.workflow_id === value.file.workflowId
            ? freshRun.pending.reviews.find((item) => item.file_key === value.file.fileKey && item.pause === "P1")
            : undefined;
        if (!waiting || waiting.revision !== value.revision || waiting.proposal?.revision !== value.revision)
          throw new Error("Metadata review changed. Review the current proposal.");
        attempt = decisionBody(value, newRequestKey(), membership.data.container.label, suggested);
      }
      if (!attempt && !retryStored) throw new Error("Decision body unavailable.");
      if (
        !changeDraft(value.file, (current) => ({
          ...current,
          attempt,
          ...(value.decision ? { decision: value.decision } : {}),
          confirmedRefusal: false,
          error: undefined,
        }))
      )
        throw new Error("Package draft could not be saved. Submission was not sent.");
      if (!messagingReview) await pin(value.file, value.decision);
      const decision = retryStored
        ? await retryStoredDecision(value.decision!.decision_id)
        : await sendMetadataDecision(value.file.workflowId, attempt!);
      if (decision.workflow_id !== value.file.workflowId || decision.target_key !== value.file.fileKey)
        throw new Error("Decision does not match this package file.");
      changeDraft(value.file, (current) => ({ ...current, attempt, decision, error: decision.error ?? undefined }));
      if (messagingReview && decision.delivery_state === "applied" && decision.outcome?.outcome === "released") {
        await client.cancelQueries({ queryKey: PENDING_REVIEW_KEY, exact: true });
        client.setQueryData<PendingResponse>(
          PENDING_REVIEW_KEY,
          (pending) =>
            pending && {
              ...pending,
              runs: pending.runs.map((run) => {
                const waiting = run.pending;
                if (run.workflow_id !== value.file.workflowId || waiting?.package_id !== value.file.packageId)
                  return run;
                return {
                  ...run,
                  pending: {
                    ...waiting,
                    reviews: waiting.reviews.filter(
                      (item) =>
                        item.pause !== "P1" ||
                        item.file_key !== value.file.fileKey ||
                        item.revision !== decision.revision
                    ),
                  },
                };
              }),
            }
        );
        setSelected("");
        const url = new URL(window.location.href);
        const filePin = "review_file_" + value.file.packageId;
        if (url.searchParams.get(filePin) === value.file.fileKey) {
          url.searchParams.delete(filePin);
          url.searchParams.delete("review_decision_" + value.file.packageId);
          await router.navigate({ href: url.pathname + url.search, replace: true, resetScroll: false });
        }
      } else {
        await pin(value.file, decision);
      }
    } catch (error) {
      const actual = error instanceof ReviewError ? decisionInResponse(error.body) : null;
      const keyConflict =
        error instanceof ReviewError &&
        error.status === 409 &&
        !!error.body &&
        typeof error.body === "object" &&
        "decision" in error.body;
      const decision =
        !keyConflict && actual?.workflow_id === value.file.workflowId && actual.target_key === value.file.fileKey
          ? actual
          : undefined;
      // A refusal of a retry cannot prove that its earlier attempt was never stored.
      const confirmedRefusal =
        keyConflict ||
        (!earlierAttempt && error instanceof ReviewError && !actual && [403, 409, 422].includes(error.status));
      changeDraft(value.file, (current) => ({
        ...current,
        attempt,
        confirmedRefusal,
        ...(keyConflict && actual ? { conflictingDecision: actual } : {}),
        ...(decision ? { decision } : {}),
        error: error instanceof Error ? error.message : String(error),
      }));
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
  const cellLabel = review.membership.data?.container.label;
  const holderQuery = useQuery({
    queryKey: ["review", "device-holder", file?.workflowId, file?.fileKey, current?.revision],
    queryFn: ({ signal }) => readDeviceHolderSuggestion(file!.workflowId, file!.fileKey, current!.revision, signal),
    enabled:
      expanded &&
      !!file &&
      current?.pause === "P1" &&
      !messagingCellOwners.has(cellLabel ?? "") &&
      !!current?.proposal?.sms &&
      current.proposal.fields.some((field) => field.field === "device_holder" && field.value === null),
    retry: false,
  });
  const stale =
    !!draft &&
    (!current ||
      current.pause !== "P1" ||
      current.revision !== draft.revision ||
      draft.file.workflowId !== file.workflowId);
  const applied = draft?.decision?.delivery_state === "applied" && draft.decision.revision === draft.revision;
  const finalRejection = draft?.decision?.delivery_state === "rejected";
  const restoring = !!receiptId && (resumed.isPending || resumed.isError);
  const editingLocked =
    proposalRefreshing ||
    send.isPending ||
    !!draft?.attempt ||
    !!draft?.decision ||
    restoring ||
    stale ||
    !current?.proposal;
  const holder = stale ? null : holderQuery.data?.suggestion;
  const proposal = draft?.file.review?.proposal;
  const messaging = !!proposal && isMessaging(proposal);
  const ids = file
    ? [
        ...(file.member?.decisions ?? []),
        ...(draft?.decision ? [draft.decision.decision_id] : []),
        ...(draft?.conflictingDecision ? [draft.conflictingDecision.decision_id] : []),
        ...(receiptId ? [receiptId] : []),
      ]
    : [];
  let validation = "";
  if (draft && !draft.attempt && !draft.decision && !stale)
    try {
      decisionBody(draft, "validate-only", cellLabel, holder);
    } catch (error) {
      validation = error instanceof Error ? error.message : String(error);
    }

  if (applied && messaging && (!current || current.revision === draft?.revision) && !receiptId) return null;

  return (
    <section
      aria-label="Package metadata review"
      className="min-w-0 space-y-4"
      data-metadata-review={expanded ? "expanded" : "compact"}
    >
      {problem && <p role="alert">{problem.message}</p>}
      {Object.entries(storageErrors)
        .filter(([packageId, message]) => !!message && (packageId === "*" || packageIds.has(packageId)))
        .map(([packageId, message]) => (
          <p key={packageId} role="alert">
            Package draft recovery unavailable: {message}
          </p>
        ))}
      {(review.membership.isPending || review.pending.isPending) && !problem && (
        <p role="status">Reading metadata reviews…</p>
      )}
      {incomplete && (
        <p role="status">
          Waiting state incomplete{review.pending.data?.truncated ? " · running-run limit reached" : ""}
          {review.unresolvedRuns.length ? ` · ${review.unresolvedRuns.length} run queries unavailable` : ""}
        </p>
      )}
      {review.unresolvedRuns.map((run) => (
        <p role="alert" key={run.workflow_id} className="break-words text-sm">
          {run.error || "Review workflow identity mismatch"}
        </p>
      ))}
      {!problem && review.membership.isSuccess && review.pending.isSuccess && !p1.length && (
        <p role="status">
          {incomplete ? "No matching files in the returned reviews." : "No files waiting for metadata review."}
        </p>
      )}
      {!expanded ? (
        <ul className="space-y-3">
          {p1.map((target) => (
            <li key={packageReviewFileKey(target)} className="min-w-0 text-sm">
              <strong className="break-words">{pathOf(target.packageId, target.path)}</strong>
              <p className="break-all text-xs text-pw-text-muted">Originally at {target.path}</p>
              <p className="text-pw-text-muted">
                <time dateTime={target.review!.waiting_since} title={target.review!.waiting_since}>
                  Waiting {formatReviewWait(target.review!.waiting_since, review.pending.dataUpdatedAt)}
                </time>
              </p>
              <p>
                {target.review?.proposal && isMessaging(target.review.proposal)
                  ? "Confirm the device owner and backup holder"
                  : target.review?.proposal?.fields
                      .map((field) => fieldLabel(field.field) + (field.value === null ? " (missing)" : ""))
                      .join(" · ") || "Proposal unavailable"}
              </p>
            </li>
          ))}
        </ul>
      ) : (
        <>
          {files.length > 1 && (
            <div className="space-y-2">
              <label htmlFor={selectorId} className="text-sm">
                Package / file
              </label>
              <select
                id={selectorId}
                className="pw-button w-full"
                value={file ? packageReviewFileKey(file) : ""}
                onChange={(event) => setSelected(event.target.value)}
              >
                {files.map((target) => (
                  <option
                    key={packageReviewFileKey(target)}
                    value={packageReviewFileKey(target)}
                    title={target.workflowId}
                  >
                    {pathOf(target.packageId, target.path)}
                  </option>
                ))}
              </select>
            </div>
          )}
          {file && draft && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-2">
                <strong className="break-words">{pathOf(file.packageId, file.path)}</strong>
                <ReviewStatusChip
                  label={plainStage(
                    file.member?.stage ?? (current?.pause === "P1" ? "awaiting_metadata" : "Stage unavailable")
                  )}
                />
              </div>
              {!messaging && <p className="break-all text-xs text-pw-text-muted">Originally at {file.path}</p>}
              {file.member?.stage_error && <p role="alert">{file.member.stage_error}</p>}
              {file.member?.error && <p role="alert">{file.member.error}</p>}
              {stale && current?.pause === "P1" && (
                <p role="alert">Metadata review changed. The package draft is retained.</p>
              )}
              {proposal &&
                !applied &&
                (() => {
                  const range = proposal.fields.map(smsMessageRange).find(Boolean);
                  const summaryFields = messaging
                    ? proposal.fields.filter((field) => field.field === "file_created_at" && canApprove(field))
                    : proposal.fields.filter(canApprove);
                  return (
                    <>
                      {messaging && (
                        <div className="grid gap-3 sm:grid-cols-2">
                          {identityFields.map(({ name, label }) => {
                            const key = correctionKey(name);
                            const identity = identityValue(draft, name, cellLabel, holder);
                            const other = draft.corrections[key]?.otherIdentity;
                            const choices = new Set(messagingCellOwners.values());
                            if (holder?.name) choices.add(holder.name);
                            if (identity.value && !other) choices.add(identity.value);
                            const update = (edit: CorrectionDraft) =>
                              changeDraft(file, (value) => ({
                                ...value,
                                corrections: { ...value.corrections, [key]: edit },
                                error: undefined,
                              }));
                            return (
                              <div key={name} className="min-w-0 space-y-1 text-sm">
                                <label className="block space-y-1">
                                  <span className="block font-medium">{label}</span>
                                  <select
                                    className="pw-button w-full"
                                    value={other ? otherIdentityOption : identity.value}
                                    required
                                    disabled={editingLocked}
                                    onChange={({ target }) =>
                                      update(
                                        target.value === otherIdentityOption
                                          ? { text: "", rawId: "", otherIdentity: true }
                                          : { text: target.value, rawId: "" }
                                      )
                                    }
                                  >
                                    <option value="" disabled>
                                      Choose a person
                                    </option>
                                    {[...choices].map((person) => (
                                      <option key={person}>{person}</option>
                                    ))}
                                    <option value={otherIdentityOption}>Someone else</option>
                                  </select>
                                </label>
                                {other && (
                                  <Input
                                    aria-label={label + " Name"}
                                    placeholder="Enter their name"
                                    value={identity.value}
                                    disabled={editingLocked}
                                    onChange={({ target }) =>
                                      update({ text: target.value, rawId: "", otherIdentity: true })
                                    }
                                  />
                                )}
                              </div>
                            );
                          })}
                        </div>
                      )}
                      {(summaryFields.length > 0 || range) && (
                        <dl
                          className="space-y-2 text-sm"
                          aria-label={messaging ? "Backup summary" : "Metadata to review"}
                        >
                          {summaryFields.map((field) => (
                            <div key={field.field}>
                              <dt className="font-medium">
                                {proposal.sms ? "Backup created" : fieldLabel(field.field)}
                              </dt>
                              <dd className="break-words">{displayMetadataValue(field.value)}</dd>
                            </div>
                          ))}
                          {range && (
                            <>
                              <div>
                                <dt className="font-medium">First message</dt>
                                <dd>
                                  <time dateTime={range.first}>{readableTime(range.first)}</time>
                                </dd>
                              </div>
                              <div>
                                <dt className="font-medium">Last message</dt>
                                <dd>
                                  <time dateTime={range.last}>{readableTime(range.last)}</time>
                                </dd>
                              </div>
                            </>
                          )}
                        </dl>
                      )}
                      <details className="space-y-3">
                        <summary className="cursor-pointer font-medium">
                          {messaging ? "Backup details" : "Edit metadata or view details"}
                        </summary>
                        {messaging && <p className="break-all text-xs text-pw-text-muted">Originally at {file.path}</p>}
                        {proposal.sms && <SMSBackupFacts sms={proposal.sms} />}
                        <dl className="space-y-3 text-sm" aria-label="Proposed metadata and corrections">
                          {proposal.fields
                            .filter((field) => !(messaging && identityFields.some(({ name }) => name === field.field)))
                            .map((field) => {
                              const name = field.field as MetadataField;
                              const supported = METADATA_FIELDS.includes(name);
                              const internalCheck = messaging || timezoneFields.includes(name);
                              const hasCorrection = Object.keys(draft.corrections).some(
                                (key) => (JSON.parse(key) as [string])[0] === name
                              );
                              return (
                                <div key={field.field} className="space-y-2 border-t border-pw-border-subtle pt-2">
                                  <dt className="font-medium">{fieldLabel(name)}</dt>
                                  <dd className="space-y-2 break-words">
                                    <p className="whitespace-pre-wrap">
                                      {smsMessageRange(field)
                                        ? "Discovery date not established."
                                        : displayMetadataValue(field.value)}
                                    </p>
                                    <p className="text-pw-text-muted">{sourceNote(field.source)}</p>
                                    {!internalCheck && canApprove(field) && (
                                      <ReviewSelection
                                        label={`Keep ${fieldLabel(name)}`}
                                        checked={draft.approved.includes(name)}
                                        disabledReason={
                                          editingLocked
                                            ? "Review locked"
                                            : hasCorrection
                                              ? "Correction selected"
                                              : undefined
                                        }
                                        onCheckedChange={(checked) =>
                                          changeDraft(file, (value) => ({
                                            ...value,
                                            approved: checked
                                              ? [...value.approved, name]
                                              : value.approved.filter((item) => item !== name),
                                            error: undefined,
                                          }))
                                        }
                                      />
                                    )}
                                    {!internalCheck &&
                                      supported &&
                                      (name === "identifier_person" ? (field.targets ?? []) : [undefined]).map(
                                        (target) => (
                                          <CorrectionInput
                                            key={target ?? name}
                                            field={field}
                                            target={target}
                                            edit={draft.corrections[correctionKey(name, target)]}
                                            disabled={editingLocked}
                                            onChange={(edit) =>
                                              changeDraft(file, (value) => {
                                                const corrections = { ...value.corrections };
                                                if (edit) corrections[correctionKey(name, target)] = edit;
                                                else delete corrections[correctionKey(name, target)];
                                                return {
                                                  ...value,
                                                  corrections,
                                                  approved: edit
                                                    ? value.approved.filter((item) => item !== name)
                                                    : value.approved,
                                                  error: undefined,
                                                };
                                              })
                                            }
                                          />
                                        )
                                      )}
                                  </dd>
                                </div>
                              );
                            })}
                        </dl>
                      </details>
                    </>
                  );
                })()}
              {!applied && proposal && !messaging && (
                <ReviewRelevance
                  value={draft.relevance}
                  disabled={editingLocked}
                  onChange={(relevance) =>
                    changeDraft(file, (value) => ({ ...value, relevance, relevanceChosen: true, error: undefined }))
                  }
                />
              )}
              {draft.error && (
                <p role="alert" className="break-words">
                  {draft.error}
                </p>
              )}
              {applied ? (
                <p role="status">Saved. Processing carries on from here.</p>
              ) : (
                (draft.file.review?.proposal || draft.decision) && (
                  <div className="flex flex-wrap items-center gap-3">
                    {!finalRejection && !draft.confirmedRefusal && (
                      <Button
                        type="button"
                        disabled={
                          proposalRefreshing ||
                          send.isPending ||
                          restoring ||
                          (!draft.attempt && !draft.decision && (stale || !!validation))
                        }
                        onClick={() => send.mutate({ draft, suggested: holder })}
                      >
                        {send.isPending
                          ? "Saving…"
                          : draft.decision && ["stored", "send_failed"].includes(draft.decision.delivery_state)
                            ? "Retry delivery"
                            : draft.attempt
                              ? "Retry submission"
                              : messaging
                                ? "Continue"
                                : "Approve metadata"}
                      </Button>
                    )}
                    {!draft.attempt && validation && (
                      <span className="text-sm text-pw-text-muted">
                        {messaging ? "Choose both names to continue." : validation}
                      </span>
                    )}
                    {draft.confirmedRefusal && (
                      <Button
                        type="button"
                        variant="outline"
                        disabled={send.isPending || stale}
                        onClick={() =>
                          changeDraft(file, (previous) => ({
                            ...previous,
                            attempt: undefined,
                            decision: undefined,
                            ignoredDecisionId: previous.conflictingDecision?.decision_id ?? previous.ignoredDecisionId,
                            confirmedRefusal: false,
                            conflictingDecision: undefined,
                            error: undefined,
                            prior: [...(previous.prior ?? []), { ...previous, prior: undefined }],
                          }))
                        }
                      >
                        Edit draft
                      </Button>
                    )}
                  </div>
                )
              )}
              {(finalRejection ||
                (stale && (applied || draft.confirmedRefusal || (!draft.attempt && !draft.decision)))) &&
                current?.proposal &&
                !send.isPending && (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() =>
                      changeDraft(file, (previous) => ({
                        ...emptyDraft(file),
                        ignoredDecisionId: draft.decision?.decision_id,
                        prior: [...(previous.prior ?? []), { ...previous, decision: draft.decision, prior: undefined }],
                      }))
                    }
                  >
                    Review current proposal
                  </Button>
                )}
              {!!draft.prior?.length && (
                <details>
                  <summary className="text-sm">Previous package drafts ({draft.prior.length})</summary>
                  <pre className="overflow-x-auto whitespace-pre-wrap break-words text-xs">
                    {JSON.stringify(
                      draft.prior.map((previous) => ({
                        workflow_id: previous.file.workflowId,
                        revision: previous.revision,
                        approved_fields: previous.approved,
                        corrections: previous.corrections,
                        relevance: previous.relevance,
                        decision_id: previous.decision?.decision_id,
                      })),
                      null,
                      2
                    )}
                  </pre>
                </details>
              )}
              <MetadataReadback file={file} ids={ids} />
            </div>
          )}
        </>
      )}
    </section>
  );
}
