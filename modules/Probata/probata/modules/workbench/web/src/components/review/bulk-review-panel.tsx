// Byline: Codex · GPT-6 · 2026-10-21. Business composition of U18's copied Origin UI controls.
import { useId, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { RadioGroup, RadioGroupItem } from "@/platform-ui/donors/origin-ui/radio-group";
import { ReviewBulkMarkChoices } from "@/platform-ui/review-extraction-controls";
import {
  bulkReviewApi,
  parseReviewScalar,
  planReviewField,
  planReviewMarks,
  reviewMarks,
  submitReviewCommands,
  type Choice,
  type CommandOutcome,
  type ReviewApi,
  type ReviewCommand,
  type ReviewMark,
  type FieldEdit,
  type ScalarType,
  type ReviewState,
  type SavedSelection,
  type SourcePin,
} from "@/lib/bulk-review-client";
import type { MatterMode } from "@/lib/shared/types";

const labels: Record<ReviewMark, string> = {
  hindsight: "Hindsight",
  known_original: "Known original",
  evidence_candidate: "Evidence candidate",
  send_to_surreal: "Send to Surreal",
};
const initialChoices: Record<ReviewMark, Choice> = {
  hindsight: "leave",
  known_original: "leave",
  evidence_candidate: "leave",
  send_to_surreal: "leave",
};
type Pending = { commands: ReviewCommand[]; outcomes: CommandOutcome[] };

/** Render accessible independent edit choices with the existing Origin UI donor.
 * Inputs: label, choice and change callback. Output: radio group; effects: draft changes only.
 * Use for scalar values and notes; mark values use ReviewBulkMarkChoices.
 */
function FieldChoice({ label, value, onChange }: { label: string; value: Choice; onChange: (value: Choice) => void }) {
  const id = useId();
  return (
    <fieldset className="space-y-2">
      <legend id={id}>{label}</legend>
      <RadioGroup
        aria-labelledby={id}
        value={value}
        onValueChange={(choice) => onChange(choice as Choice)}
        className="flex flex-wrap gap-4"
      >
        {(["leave", "set", "clear"] as const).map((choice) => (
          <label key={choice} className="flex min-h-11 items-center gap-2" htmlFor={`${id}-${choice}`}>
            <RadioGroupItem id={`${id}-${choice}`} value={choice} />
            {choice === "leave" ? "Leave" : choice === "set" ? "Set" : "Clear"}
          </label>
        ))}
      </RadioGroup>
    </fieldset>
  );
}

/** Describe a saved scalar without conflating unset, cleared, null, false, zero or empty text.
 * Input: one projected field. Output: readable value; effects: none.
 */
function describeValue(field: ReviewState["fields"][string] | undefined): string {
  if (!field || !("value" in field)) return "Not set";
  if (field.cleared) return "Cleared";
  return JSON.stringify(field.value) ?? "Not set";
}

/** Review a persisted source selection with independent marks and receipt-aware retry.
 * Inputs: exact saved manifest, operating mode, optional API adapter and source-opening callback.
 * Output: paged source list plus donor-backed Leave/Set/Clear controls and individual results.
 * Effects: read state, explicit correction requests and tab-local pending-command recovery only.
 * U02/U04 host this component; key it by saved selection revision when changing membership.
 */
type Props = {
  selection: SavedSelection;
  mode: MatterMode;
  onOpenSource: (pin: SourcePin) => void;
  api?: ReviewApi;
};

export function BulkReviewPanel(props: Props) {
  return (
    <SelectionPanel key={`${props.mode}:${props.selection.selection_id}:${props.selection.revision}`} {...props} />
  );
}

function SelectionPanel({ selection, mode, onOpenSource, api: suppliedApi }: Props) {
  const api = useMemo(() => suppliedApi ?? bulkReviewApi(mode), [suppliedApi, mode]);
  const recoveryKey = `probata:bulk-review:${mode}:${selection.selection_id}:${selection.revision}`;
  const query = useQuery<ReviewState[]>({
    queryKey: ["bulk-review", mode, selection.selection_id, selection.revision],
    queryFn: () => Promise.all(selection.members.map((p) => api.state(p.source_version_ref))),
    retry: false,
  });
  const states = query.data ?? [];
  const [choices, setChoices] = useState(initialChoices);
  const [target, setTarget] = useState<"metadata" | ReviewMark>("metadata");
  const [field, setField] = useState("");
  const [valueChoice, setValueChoice] = useState<Choice>("leave");
  const [scalarType, setScalarType] = useState<ScalarType>("text");
  const [scalarText, setScalarText] = useState("");
  const [booleanText, setBooleanText] = useState("false");
  const [noteChoice, setNoteChoice] = useState<Choice>("leave");
  const [noteText, setNoteText] = useState("");
  const editorId = useId();
  let edit: FieldEdit | undefined;
  let editError = "";
  const editRequested = (target === "metadata" && valueChoice !== "leave") || noteChoice !== "leave";
  try {
    edit = {
      kind: target === "metadata" ? "metadata" : "mark",
      field: target === "metadata" ? field : target,
      change:
        target !== "metadata"
          ? { action: "leave" }
          : valueChoice === "set"
            ? {
                action: "set",
                value: parseReviewScalar(scalarType, scalarType === "boolean" ? booleanText : scalarText),
              }
            : { action: valueChoice },
      note: noteChoice === "set" ? { action: "set", value: noteText } : { action: noteChoice },
    };
    if (editRequested) planReviewField(selection, [], edit);
  } catch (reason) {
    editError = reason instanceof Error ? reason.message : "Check the field value.";
  }
  const selectedFieldKey = `${target === "metadata" ? "metadata" : "mark"}:${target === "metadata" ? field : target}`;
  const [pending, setPending] = useState<Pending | null>(() => {
    try {
      const raw = sessionStorage.getItem(recoveryKey);
      if (!raw) return null;
      const value = JSON.parse(raw) as Pending;
      if (
        !Array.isArray(value.commands) ||
        !Array.isArray(value.outcomes) ||
        value.commands.length > 400 ||
        value.commands.some(
          (c) =>
            !selection.members.some(
              (p) => p.source_version_ref === c.subject?.source_version_ref && p.source_ref === c.subject?.source_ref
            )
        )
      )
        return null;
      return value;
    } catch {
      return null;
    }
  });
  const [refused, setRefused] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const loading = query.isFetching;
  const [page, setPage] = useState(0);
  const [filter, setFilter] = useState<ReviewMark | "all">("all");
  const unknownCount =
    pending?.commands.filter(
      (command) => !pending.outcomes.some((r) => r.command_id === command.command_id && r.status !== "unknown")
    ).length ?? 0;
  const unknown = unknownCount > 0;
  const byVersion = new Map(states.map((state) => [state.subject.source_version_ref, state]));
  const visible = selection.members.filter(
    (p) => filter === "all" || byVersion.get(p.source_version_ref)?.fields[`mark:${filter}`]?.value === true
  );
  const pageCount = Math.max(1, Math.ceil(visible.length / 10));
  const currentPage = Math.min(page, pageCount - 1);
  const eligible = states.filter((s) => s.evidence_candidate_eligible).length;
  const persistPending = (value: Pending) => {
    // Store command references and edits only, never source bodies. Failure to retain
    // retry identity stops dispatch; changing an unknown command could duplicate it.
    sessionStorage.setItem(recoveryKey, JSON.stringify(value));
    setPending(value);
  };
  const save = async (retry: boolean, fieldEdit = false) => {
    setError(null);
    setBusy(true);
    try {
      const plan =
        retry && pending
          ? { commands: pending.commands, refused }
          : fieldEdit && edit
            ? planReviewField(selection, states, edit)
            : planReviewMarks(selection, states, choices);
      setRefused(plan.refused);
      const before = { commands: plan.commands, outcomes: retry ? (pending?.outcomes ?? []) : [] };
      persistPending(before);
      const outcomes = await submitReviewCommands(plan.commands, api, before.outcomes);
      persistPending({ commands: plan.commands, outcomes });
      setChoices(initialChoices);
      setValueChoice("leave");
      setNoteChoice("leave");
      await query.refetch();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not retain this save for recovery");
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="min-w-0 space-y-4" aria-label="Saved selection review">
      <header className="space-y-1">
        <h2 className="text-lg font-semibold">Review selected sources</h2>
        <p>
          {selection.members.length} saved sources from {selection.matched_count} matches.{" "}
          {selection.request.excluded_versions.length} excluded.
        </p>
        <p className="text-sm text-pw-text-muted">
          Membership stays fixed across pages. Marks do not start processing or send data.
        </p>
      </header>
      {loading && <p role="status">Reading saved review marks…</p>}
      {(error || query.error) && (
        <div role="alert">
          <p>{error || query.error?.message}</p>
          <Button
            variant="outline"
            onClick={() => {
              setError(null);
              void query.refetch();
            }}
          >
            Reload marks
          </Button>
        </div>
      )}
      <label className="flex flex-wrap items-center gap-2">
        Show in saved selection
        <select
          className="min-h-11 rounded-pw-control border bg-pw-canvas px-2 text-pw-text-primary"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value as ReviewMark | "all");
            setPage(0);
          }}
        >
          <option value="all">All saved sources</option>
          {reviewMarks.map((mark) => (
            <option key={mark} value={mark}>
              {labels[mark]}
            </option>
          ))}
        </select>
      </label>
      <ul className="divide-y" aria-label="Selected sources">
        {visible.slice(currentPage * 10, currentPage * 10 + 10).map((pin) => (
          <li key={pin.source_version_ref} className="space-y-1 py-3">
            <button
              className="min-h-11 w-full break-all text-left underline underline-offset-4 focus-visible:outline focus-visible:outline-2"
              onClick={() => onOpenSource(pin)}
            >
              {pin.source_ref}
            </button>
            <p className="text-sm text-pw-text-muted">
              {reviewMarks
                .filter((m) => byVersion.get(pin.source_version_ref)?.fields[`mark:${m}`]?.value === true)
                .map((m) => labels[m])
                .join(", ") || "No saved marks"}
            </p>
            {(field || target !== "metadata") && (
              <p className="break-words text-sm" data-testid="field-readback">
                {target === "metadata" ? field : labels[target]}:{" "}
                {describeValue(byVersion.get(pin.source_version_ref)?.fields[selectedFieldKey])}; Note:{" "}
                {JSON.stringify(byVersion.get(pin.source_version_ref)?.fields[selectedFieldKey]?.note) ?? "Not set"}
              </p>
            )}
          </li>
        ))}
      </ul>
      {!visible.length && <p>No sources match this view. The saved selection is unchanged.</p>}
      <nav aria-label="Selection pages" className="flex flex-wrap items-center gap-3">
        <Button variant="outline" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>
          Previous
        </Button>
        <span>
          Page {currentPage + 1} of {pageCount}
        </span>
        <Button variant="outline" disabled={currentPage + 1 >= pageCount} onClick={() => setPage(currentPage + 1)}>
          Next
        </Button>
      </nav>
      <fieldset
        disabled={busy || unknown || loading || !!error || query.isError || mode !== "LIVE"}
        className="min-w-0"
      >
        <ReviewBulkMarkChoices
          selectionSummary={`Changes apply to all ${selection.members.length} saved sources, including other pages and sources hidden by this view. ${eligible} eligible for Evidence candidate.`}
          marks={reviewMarks.map((mark) => ({
            id: mark,
            label: labels[mark],
            choice: choices[mark],
            description:
              mark === "evidence_candidate"
                ? "For later evidence review. Ineligible sources are reported separately."
                : undefined,
            setDisabledReason:
              mark === "evidence_candidate" && eligible === 0
                ? "No verified primary sources in this selection"
                : undefined,
          }))}
          onChoiceChange={(mark, choice) => setChoices((old) => ({ ...old, [mark]: choice }))}
        >
          <Button
            onClick={() => void save(false)}
            disabled={!selection.members.length || Object.values(choices).every((v) => v === "leave")}
          >
            Save marks for {selection.members.length} sources
          </Button>
        </ReviewBulkMarkChoices>
      </fieldset>
      <fieldset
        aria-label="Metadata and notes"
        disabled={busy || unknown || loading || !!error || query.isError || mode !== "LIVE"}
        className="min-w-0 space-y-3 rounded-pw-inset border p-4"
      >
        <legend className="px-1 font-semibold">Metadata and notes</legend>
        <p>
          Changes apply to all {selection.members.length} saved sources. Leave preserves each source’s current value or
          note. Clear removes it. Setting Null saves an explicit null value.
        </p>
        <label className="grid gap-1">
          Edit target
          <select
            className="min-h-11 rounded-pw-control border bg-pw-canvas px-2"
            value={target}
            onChange={(event) => setTarget(event.target.value as typeof target)}
          >
            <option value="metadata">Metadata field</option>
            {reviewMarks.map((mark) => (
              <option key={mark} value={mark}>
                {labels[mark]} note
              </option>
            ))}
          </select>
        </label>
        {target === "metadata" && (
          <>
            <label className="grid gap-1">
              Metadata field name
              <Input
                value={field}
                onChange={(event) => setField(event.target.value)}
                maxLength={100}
                list={`${editorId}-fields`}
              />
            </label>
            <datalist id={`${editorId}-fields`}>
              {[
                ...new Set(
                  states.flatMap((state) =>
                    Object.keys(state.fields)
                      .filter((key) => key.startsWith("metadata:"))
                      .map((key) => key.slice(9))
                  )
                ),
              ]
                .sort()
                .map((name) => (
                  <option key={name} value={name} />
                ))}
            </datalist>
            <FieldChoice label="Value action" value={valueChoice} onChange={setValueChoice} />
            {valueChoice === "set" && (
              <>
                <label className="grid gap-1">
                  Value type
                  <select
                    className="min-h-11 rounded-pw-control border bg-pw-canvas px-2"
                    value={scalarType}
                    onChange={(event) => setScalarType(event.target.value as ScalarType)}
                  >
                    <option value="text">Text</option>
                    <option value="number">Number</option>
                    <option value="boolean">Boolean</option>
                    <option value="null">Null</option>
                  </select>
                </label>
                {scalarType === "boolean" ? (
                  <label className="grid gap-1">
                    Boolean value
                    <select
                      className="min-h-11 rounded-pw-control border bg-pw-canvas px-2"
                      value={booleanText}
                      onChange={(event) => setBooleanText(event.target.value)}
                    >
                      <option value="false">False</option>
                      <option value="true">True</option>
                    </select>
                  </label>
                ) : (
                  scalarType !== "null" && (
                    <label className="grid gap-1">
                      Field value
                      <Input
                        value={scalarText}
                        inputMode={scalarType === "number" ? "decimal" : "text"}
                        onChange={(event) => setScalarText(event.target.value)}
                        aria-invalid={!!editError}
                        aria-describedby={editError ? `${editorId}-error` : undefined}
                      />
                    </label>
                  )
                )}
              </>
            )}
          </>
        )}
        {target !== "metadata" && <p>The mark’s current value stays unchanged.</p>}
        <FieldChoice label="Note action" value={noteChoice} onChange={setNoteChoice} />
        {noteChoice === "set" && (
          <label className="grid gap-1">
            Optional note
            <Textarea value={noteText} onChange={(event) => setNoteText(event.target.value)} maxLength={4000} />
          </label>
        )}
        {editRequested && editError && (
          <p role="alert" id={`${editorId}-error`}>
            {editError}
          </p>
        )}
        <Button
          onClick={() => void save(false, true)}
          disabled={!selection.members.length || !editRequested || !!editError}
        >
          Save field and note for {selection.members.length} sources
        </Button>
      </fieldset>
      {unknown && (
        <div role="status" className="space-y-2">
          <p>Some save outcomes are unknown. Reconcile those unchanged commands before making another edit.</p>
          <Button disabled={busy || mode !== "LIVE"} onClick={() => void save(true)}>
            Reconcile unknown saves
          </Button>
        </div>
      )}
      {busy && <p role="status">Saving independent review changes…</p>}
      {pending && (
        <div aria-live="polite">
          <p>
            {pending.outcomes.filter((r) => r.status === "applied").length} changes saved;{" "}
            {pending.outcomes.filter((r) => r.status === "rejected").length} rejected; {unknownCount} unknown.
          </p>
          <ul>
            {pending.outcomes
              .filter((r) => r.detail)
              .map((r) => (
                <li key={r.command_id} className="break-words">
                  {pending.commands.find((c) => c.command_id === r.command_id)?.subject.source_ref}: {r.detail}
                </li>
              ))}
          </ul>
        </div>
      )}
      {!!refused.length && (
        <ul aria-label="Skipped changes">
          {refused.map((reason, index) => (
            <li key={index} className="break-words">
              {reason}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
