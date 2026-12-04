// Byline: Codex · GPT-6 · 2026-10-21. Native correction composition, no new store.
import type { MatterMode } from "@/lib/shared/types";

export const reviewMarks = ["hindsight", "known_original", "evidence_candidate", "send_to_surreal"] as const;
export type ReviewMark = (typeof reviewMarks)[number];
export type Choice = "leave" | "set" | "clear";
export type Change = { action: "leave" | "clear" } | { action: "set"; value: unknown };
export type ScalarType = "text" | "number" | "boolean" | "null";
export type FieldEdit = Pick<ReviewCommand, "kind" | "field" | "change" | "note">;
export type SourcePin = { source_version_ref: string; source_ref: string; scope: "source"; locator: "$" };
export type SelectionQuery = {
  source_versions?: string[];
  declared_format?: string;
  name_contains?: string;
  marked?: ReviewMark;
};
export type SelectionRequest = {
  selection_id: string;
  anchor_version: string;
  query: SelectionQuery;
  excluded_versions: string[];
};
export type SavedSelection = {
  selection_id: string;
  anchor_version: string;
  request: SelectionRequest;
  members: SourcePin[];
  matched_count: number;
  revision: string;
  receipt_ref: string;
};
export type ReviewState = {
  subject: SourcePin;
  fields: Record<
    string,
    { value?: unknown; cleared?: boolean; note?: string | null; revision: string; receipt_ref: string }
  >;
  evidence_candidate_eligible: boolean;
  evidence_candidate_reason: string;
};
export type ReviewCommand = {
  command_id: string;
  subject: SourcePin;
  expected_revision: string;
  kind: "mark" | "metadata";
  field: string;
  change: Change;
  note: Change;
};
export type CommandOutcome = {
  command_id: string;
  status: "applied" | "unchanged" | "rejected" | "unknown";
  revision?: string;
  receipt_ref?: string;
  detail?: string;
};
export type ReviewApi = {
  state: (version: string) => Promise<ReviewState>;
  apply: (command: ReviewCommand) => Promise<CommandOutcome>;
};

async function request<T>(path: string, mode: MatterMode, body?: unknown): Promise<T> {
  const response = await fetch(`${import.meta.env.VITE_API_URL || ""}/api/proffer/bulk-review${path}?mode=${mode}`, {
    method: body === undefined ? "GET" : "POST",
    cache: "no-store",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(typeof error.detail === "string" ? error.detail : `Review request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

/** Bind review calls to explicit operating mode.
 * Inputs: Dev/Live. Output: typed client; side effects occur only on invoked calls.
 * Use for review state and commands, never extraction or Surreal transfer.
 */
export function bulkReviewApi(mode: MatterMode): ReviewApi {
  return {
    state: (id) => request(`/sources/${encodeURIComponent(id)}`, mode),
    apply: (command) => request("/commands", mode, command),
  };
}

/** Save a complete supported query snapshot, including exclusions, through the native ledger.
 * Inputs: stable request ID/query/mode. Output: exact saved manifest; effects: one annotation write.
 * Retry the same request after an unknown result; do not regenerate its selection ID.
 */
export function saveReviewSelection(body: SelectionRequest, mode: MatterMode): Promise<SavedSelection> {
  return request("/selections", mode, body);
}

/** Reopen saved membership without re-evaluating a changing catalog query.
 * Inputs: saved anchor/ID/mode. Output: exact manifest; effects: read only.
 */
export function reopenReviewSelection(anchor: string, id: string, mode: MatterMode): Promise<SavedSelection> {
  return request(`/selections/${encodeURIComponent(anchor)}/${encodeURIComponent(id)}`, mode);
}

/** Freeze independently retryable mark commands using displayed per-field revisions.
 * Inputs: exact membership, states, choices and UUID factory. Output: commands plus item refusals.
 * Effects: none. AI candidate refusals never block other marks or eligible members.
 */
export function planReviewMarks(
  selection: SavedSelection,
  states: ReviewState[],
  choices: Record<ReviewMark, Choice>,
  id = () => crypto.randomUUID()
): { commands: ReviewCommand[]; refused: string[] } {
  const byVersion = new Map(states.map((state) => [state.subject.source_version_ref, state]));
  const commands: ReviewCommand[] = [];
  const refused: string[] = [];
  for (const pin of selection.members) {
    const state = byVersion.get(pin.source_version_ref);
    if (!state || state.subject.source_ref !== pin.source_ref) {
      refused.push(`${pin.source_ref}: current review state unavailable`);
      continue;
    }
    for (const mark of reviewMarks) {
      const choice = choices[mark];
      if (choice === "leave") continue;
      if (mark === "evidence_candidate" && choice === "set" && !state.evidence_candidate_eligible) {
        refused.push(`${pin.source_ref}: ${state.evidence_candidate_reason}`);
        continue;
      }
      commands.push({
        command_id: id(),
        subject: pin,
        expected_revision: state.fields[`mark:${mark}`]?.revision ?? "",
        kind: "mark",
        field: mark,
        change: choice === "set" ? { action: "set", value: true } : { action: "clear" },
        note: { action: "leave" },
      });
    }
  }
  return { commands, refused };
}

/** Parse an explicit scalar editor value without coercing blanks, zero or false.
 * Inputs: selected type and entered text. Output: a JSON scalar or validation error.
 * Effects: none; use before freezing metadata commands, never on retry.
 */
export function parseReviewScalar(type: ScalarType, text: string): string | number | boolean | null {
  if (type === "text") return text;
  if (type === "null") return null;
  if (type === "boolean") {
    if (text === "true" || text === "false") return text === "true";
    throw new Error("Choose true or false.");
  }
  if (!/^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(text) || !Number.isFinite(Number(text))) {
    throw new Error("Enter a finite number; an empty value is not zero.");
  }
  return Number(text);
}

/** Freeze scalar metadata or a note-only edit against each selected field revision.
 * Inputs: saved membership, displayed states, one typed edit and UUID factory.
 * Output: independent commands and unavailable-item refusals. Effects: none.
 * Mark values remain owned by planReviewMarks; notes can annotate any existing mark.
 */
export function planReviewField(
  selection: SavedSelection,
  states: ReviewState[],
  edit: FieldEdit,
  id = () => crypto.randomUUID()
): { commands: ReviewCommand[]; refused: string[] } {
  if (!/^[a-z][a-z0-9_.-]{0,99}$/.test(edit.field))
    throw new Error(
      "Use a field name starting with a lowercase letter, followed by lowercase letters, numbers, dots, underscores or hyphens (up to 100 characters)."
    );
  if (edit.kind === "mark" && (!reviewMarks.includes(edit.field as ReviewMark) || edit.change.action !== "leave"))
    throw new Error("Use the independent mark controls to change a mark.");
  if (
    edit.change.action === "set" &&
    ((typeof edit.change.value === "object" && edit.change.value !== null) ||
      (typeof edit.change.value === "number" && !Number.isFinite(edit.change.value)) ||
      !["string", "number", "boolean", "object"].includes(typeof edit.change.value))
  )
    throw new Error("Metadata must be text, a finite number, a boolean or null.");
  if (edit.note.action === "set" && (typeof edit.note.value !== "string" || edit.note.value.length > 4000))
    throw new Error("Notes must be text of at most 4000 characters.");
  if (edit.change.action === "leave" && edit.note.action === "leave") return { commands: [], refused: [] };
  const byVersion = new Map(states.map((state) => [state.subject.source_version_ref, state]));
  const commands: ReviewCommand[] = [];
  const refused: string[] = [];
  for (const pin of selection.members) {
    const state = byVersion.get(pin.source_version_ref);
    if (
      !state ||
      state.subject.source_ref !== pin.source_ref ||
      state.subject.scope !== pin.scope ||
      state.subject.locator !== pin.locator
    ) {
      refused.push(`${pin.source_ref}: current review state unavailable`);
      continue;
    }
    commands.push({
      ...structuredClone(edit),
      command_id: id(),
      subject: { ...pin },
      expected_revision: state.fields[`${edit.kind}:${edit.field}`]?.revision ?? "",
    });
  }
  return { commands, refused };
}

/** Submit a fixed command set and keep per-command unknown outcomes for exact retry.
 * Inputs: frozen commands/client and prior results. Output: complete outcome list.
 * Effects: one explicit review request at a time; applied and rejected results are not retried.
 * This bounded browser interaction is not a durable processing workflow.
 */
export async function submitReviewCommands(
  commands: ReviewCommand[],
  api: ReviewApi,
  prior: CommandOutcome[] = []
): Promise<CommandOutcome[]> {
  const outcomes: CommandOutcome[] = [];
  for (const command of commands) {
    const earlier = prior.find((item) => item.command_id === command.command_id);
    if (earlier && earlier.status !== "unknown") {
      outcomes.push(earlier);
      continue;
    }
    try {
      const result = await api.apply(command);
      if (
        result.command_id !== command.command_id ||
        !["applied", "unchanged", "rejected", "unknown"].includes(result.status) ||
        (result.status === "applied" && (!result.revision || !result.receipt_ref))
      )
        throw new Error("Uncorrelated review receipt");
      outcomes.push(result);
    } catch {
      outcomes.push({
        command_id: command.command_id,
        status: "unknown",
        detail: "Outcome unknown. Retry the unchanged command to reconcile.",
      });
    }
  }
  return outcomes;
}
