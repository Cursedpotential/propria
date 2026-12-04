// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
import type {
  ChunkCorrection,
  ChunkDecisionBody,
  ChunkPlan,
  DecisionView,
  PlanTurn,
  Relevance,
} from "@/lib/review-client";
import type { PackageReviewFile } from "./use-package-reviews";

export interface BoundaryEdit {
  kind: "chunk_boundary" | "segment_boundary";
  target: string;
  action: "split_before" | "end_after" | "merge_next";
  turn: string;
}
export interface LabelEdit {
  kind: "speaker" | "occurred_at" | "route_label";
  target: string;
  scope: "item" | "identifier" | "file";
  text: string;
}
export interface ChunkDraft {
  file: PackageReviewFile;
  revision: number;
  planRef: string;
  approve: boolean;
  boundaries: Record<string, BoundaryEdit>;
  labels: Record<string, LabelEdit>;
  relevance: Record<string, Relevance>;
  attempt?: ChunkDecisionBody;
  decision?: DecisionView;
  error?: string;
  confirmedRefusal?: boolean;
  conflictingDecision?: DecisionView;
  ignoredDecisionId?: string;
  prior?: ChunkDraft[];
}

/** Initialize one package/file's P2 draft without implicit plan approval.
 * Input: actual file observation. Output: empty choices pinned to its advertised plan; effects: none.
 * Pick with package draft storage; reconcile explicitly when workflow/ref/revision changes.
 */
export function emptyChunkDraft(file: PackageReviewFile): ChunkDraft {
  return {
    file,
    revision: file.review?.pause === "P2" ? file.review.revision : 0,
    planRef: file.review?.pause === "P2" ? (file.review.plan_ref ?? "") : (file.member?.plan_ref ?? ""),
    approve: false,
    boundaries: {},
    labels: {},
    relevance: {},
  };
}

/** Select segment turns by their actual plan order, never by an inferred ordinal range.
 * Inputs: plan and segment ID. Output: ordered source turns; effects: none.
 * Pick for boundary options and source links; numeric ordinals may move backwards in a parent chain.
 */
export function segmentTurns(plan: ChunkPlan, segmentId: string): PlanTurn[] {
  const segment = plan.segments.find((item) => item.segment_id === segmentId);
  if (!segment) return [];
  const first = plan.turns.findIndex(
    (turn) => turn.ordinal === segment.first_ordinal && turn.conversation_id === segment.conversation_id
  );
  const last = plan.turns.findIndex(
    (turn) => turn.ordinal === segment.last_ordinal && turn.conversation_id === segment.conversation_id
  );
  return first < 0 || last < first
    ? []
    : plan.turns.slice(first, last + 1).filter((turn) => turn.conversation_id === segment.conversation_id);
}

/** Offer only existing source-turn boundary targets and legal adjacent merges.
 * Inputs: actual plan, boundary kind and exact target. Output: ordered split/end candidates and merge availability.
 * Effects: none. Pick for controls/validation; backend still owns geometry/size computation and refusals.
 */
export function boundaryOptions(plan: ChunkPlan, kind: BoundaryEdit["kind"], target: string) {
  if (kind === "chunk_boundary") {
    const index = plan.chunks.findIndex((chunk) => `chunk:${chunk.chunk_id}` === target);
    const chunk = plan.chunks[index];
    if (!chunk) return { split: [] as PlanTurn[], end: [] as PlanTurn[], merge: false };
    const turns = chunk.turn_ordinals
      .map((ordinal) =>
        plan.turns.find((turn) => turn.ordinal === ordinal && turn.conversation_id === chunk.conversation_id)
      )
      .filter((turn): turn is PlanTurn => !!turn);
    const segment = segmentTurns(plan, chunk.segment_id);
    const start = segment.findIndex((turn) => turn.ordinal === chunk.first_ordinal);
    return {
      split: turns.slice(1),
      end: start < 0 ? [] : segment.slice(start),
      merge: plan.chunks[index + 1]?.segment_id === chunk.segment_id,
    };
  }
  const index = plan.segments.findIndex((segment) => `segment:${segment.segment_id}` === target);
  const segment = plan.segments[index];
  if (!segment) return { split: [] as PlanTurn[], end: [] as PlanTurn[], merge: false };
  const turns = segmentTurns(plan, segment.segment_id);
  const next = plan.segments[index + 1];
  const merge = !!next && next.conversation_id === segment.conversation_id;
  return { split: turns.slice(1), end: [...turns, ...(merge ? segmentTurns(plan, next.segment_id) : [])], merge };
}

/** Parse an explicit ISO timestamp with offset or an explicit missing-date choice.
 * Input: owner text. Output: exact string/null; effects: none, no time-zone guesses.
 * Pick for P2 date choices; the original plan remains immutable alongside the attributed decision.
 */
function dateValue(text: string): string | null {
  if (text.trim() === "null") return null;
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/.exec(text);
  if (!match || !Number.isFinite(Date.parse(text)))
    throw new Error("Enter an ISO date and time with an offset, or null.");
  const [, year, month, day, hour, minute, second = "0"] = match;
  const calendar = new Date(0);
  calendar.setUTCFullYear(Number(year), Number(month) - 1, Number(day));
  if (
    calendar.getUTCFullYear() !== Number(year) ||
    calendar.getUTCMonth() !== Number(month) - 1 ||
    calendar.getUTCDate() !== Number(day) ||
    Number(hour) > 23 ||
    Number(minute) > 59 ||
    Number(second) > 59
  )
    throw new Error("The corrected date or time is invalid.");
  return text;
}

/** Build P2 choices solely from actual plan targets and documented correction grammar.
 * Inputs: package-owned draft, matching immutable plan and request key. Output: exact API body; effects: none.
 * Pick before initial Send; labels precede geometry so they resolve against the shown source targets.
 */
export function chunkDecisionBody(draft: ChunkDraft, plan: ChunkPlan, requestKey: string): ChunkDecisionBody {
  if (
    plan.package_id !== draft.file.packageId ||
    plan.file_key !== draft.file.fileKey ||
    plan.plan_ref !== draft.planRef ||
    plan.plan_revision !== draft.revision
  )
    throw new Error("Chunk plan identity or revision changed.");
  const corrections: ChunkCorrection[] = [];
  for (const edit of Object.values(draft.labels)) {
    if (edit.kind === "speaker") {
      const turns =
        edit.scope === "identifier"
          ? plan.turns.filter((turn) => turn.raw_speaker === edit.target)
          : plan.turns.filter((turn) => `turn:${turn.ordinal}` === edit.target);
      if (
        !turns.length ||
        turns.some((turn) => turn.role === "assistant") ||
        !edit.text.trim() ||
        !["item", "identifier"].includes(edit.scope)
      )
        throw new Error("Speaker correction requires an existing non-assistant source target and full name.");
      corrections.push({ kind: edit.kind, scope: edit.scope, target: edit.target, value: edit.text });
    } else if (edit.kind === "occurred_at") {
      const valid =
        edit.scope === "file"
          ? edit.target === plan.file_key
          : edit.scope === "item" &&
            (plan.turns.some((turn) => `turn:${turn.ordinal}` === edit.target) ||
              plan.chunks.some((chunk) => `chunk:${chunk.chunk_id}` === edit.target));
      if (!valid) throw new Error("Date correction target is not in this plan.");
      corrections.push({ kind: edit.kind, scope: edit.scope, target: edit.target, value: dateValue(edit.text) });
    } else {
      if (
        edit.scope !== "item" ||
        !plan.segments.some((segment) => `conversation:${segment.conversation_id}` === edit.target) ||
        !["keep", "leave_behind"].includes(edit.text)
      )
        throw new Error("Choose a label for an existing conversation.");
      corrections.push({ kind: edit.kind, scope: edit.scope, target: edit.target, value: edit.text });
    }
  }
  for (const edit of Object.values(draft.boundaries)) {
    const options = boundaryOptions(plan, edit.kind, edit.target);
    const candidates = edit.action === "split_before" ? options.split : options.end;
    if (
      edit.action === "merge_next" ? !options.merge : !candidates.some((turn) => `turn:${turn.ordinal}` === edit.turn)
    )
      throw new Error("Choose an existing source turn for the boundary change.");
    corrections.push({
      kind: edit.kind,
      target: edit.target,
      scope: "item",
      value: edit.action === "merge_next" ? { merge_next: true } : { [edit.action]: edit.turn },
    });
  }
  const allowed = new Set([
    plan.file_key,
    ...plan.chunks.map((chunk) => `chunk:${chunk.chunk_id}`),
    ...plan.segments.map((segment) => `segment:${segment.segment_id}`),
    ...plan.segments.map((segment) => `conversation:${segment.conversation_id}`),
  ]);
  const relevance = Object.entries(draft.relevance).map(([target, value]) => {
    if (!allowed.has(target) || !["relevant", "irrelevant", "unmarked"].includes(value))
      throw new Error("Relevance target is not in this plan.");
    return { target, value };
  });
  const boundaries = Object.keys(draft.boundaries).length > 0;
  if (!boundaries && !draft.approve) throw new Error("Approve the plan or correct a boundary.");
  return {
    request_key: requestKey,
    file_key: plan.file_key,
    plan_revision: plan.plan_revision,
    approve: boundaries ? false : draft.approve,
    corrections,
    relevance,
  };
}
