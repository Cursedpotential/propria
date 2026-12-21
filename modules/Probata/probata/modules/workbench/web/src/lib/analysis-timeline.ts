/** Workbench Timeline and Claims over the Analysis graph: response types, URL state and pure display helpers.
 *
 * Reads `GET /api/timeline` (contract `workbench-analysis-timeline/v1`). Event time, statement time and discovery
 * time stay separate; an imprecise or unknown date is shown as stated, never given a date. An anchor opens its source
 * only when the server returns every reader pin; otherwise the missing pins are named.
 * Byline: Claude Code · Opus 5.5 · 2026-11-22 (MVP Phase 6, timeline-20261122).
 */

import type { ClaimCitation } from "./chat-claim-review";

export type TimelineView = "events" | "claims" | "undated" | "places";
export type ReviewState = "candidate" | "source_checked" | "reviewed" | "rejected";
export const REVIEW_STATES: ReviewState[] = ["candidate", "source_checked", "reviewed", "rejected"];

export interface TimeBound {
  start?: string | null;
  end?: string | null;
  precision?: string | null;
  stated_words?: string | null;
  relative_anchor?: string | null;
  relative_offset?: string | null;
  tz_name?: string | null;
  basis?: string | null;
}
export interface LinkedRef {
  ref: string;
  kind: string;
  name?: string | null;
}
/** One typed Analysis edge as the timeline read returns it (Codex b12aa23b3, 2026-11-24): its id, basis, status and the
 * source spans that support it; `who`, `event` or `other` names the far end. */
export interface GraphEdge {
  id: string;
  basis?: string | null;
  status?: string | null;
  reason?: string | null;
  source_span_refs: unknown[];
  who?: LinkedRef | null;
  event?: LinkedRef | null;
  other?: LinkedRef | null;
}
export interface ConflictDetails {
  incoming: GraphEdge[];
  outgoing: GraphEdge[];
}
export interface ReaderPin {
  unit_id: string;
  occurrence_id: string;
  version_id: string;
  generation_id: string;
  ordinal: number;
  conversation_id?: string;
}
export interface TimelineAnchor {
  origin: "anchors" | "context_anchors";
  stored: Record<string, unknown>;
  open: ReaderPin | null;
  missing_pins: string[];
  citation?: ClaimCitation;
}
export interface ItemTime {
  occurred?: TimeBound | null;
  occurred_stated?: TimeBound | null;
  occurred_start?: string | null;
  occurred_end?: string | null;
  said_at?: string | null;
  discovered_at?: string | null;
  uncertainties?: string[];
  unresolved_time?: string[];
  window_match?: "within" | "overlaps" | null;
  axis?: "occurred" | "said";
  start?: string | null;
  end?: string | null;
  when_stated?: TimeBound | null;
}
export interface ItemReview {
  review_state?: ReviewState | null;
  kept?: string | null;
  relevance?: string | null;
  stage?: string | null;
  factual_status?: string | null;
  chronology?: string | null;
}
export interface EventAccount {
  account_kind: string;
  account: Record<string, unknown> & { id?: string; quote?: string; anchors?: TimelineAnchor[]; review_state?: string };
  speakers: Array<LinkedRef | null>;
  conflicts: Array<LinkedRef | null>;
  basis?: string | null;
  status?: string | null;
  mentions?: GraphEdge[];
  conflict_details?: ConflictDetails;
}
export interface TimelineEvent {
  kind: "event";
  label: "event_candidate" | "reconciled_event" | "identity_reviewed_event" | "unresolved_event" | "event";
  id: string;
  description?: string | null;
  resolution_state?: string | null;
  disputed_attributes: string[];
  time: ItemTime;
  review: ItemReview;
  anchors: TimelineAnchor[];
  accounts: EventAccount[];
  accounts_total: number;
  participants: Array<{ who: LinkedRef | null; role?: string | null; status?: string | null }>;
  applied_same_event: string[];
  reconciliations: Array<{ id: string; proposed_resolution?: string; rationale?: string }>;
  occurred_before?: { earlier: GraphEdge[]; later: GraphEdge[] };
  conflict_details?: ConflictDetails;
}
export interface TimelineClaim {
  kind: "claim";
  label: "attributed_claim";
  id: string;
  statement_kind?: string | null;
  kind_label?: string | null;
  quote?: string | null;
  proposition?: string | null;
  stance?: string | null;
  hedge?: string | null;
  knowledge_basis?: string | null;
  attribution_note?: string | null;
  time: ItemTime;
  review: ItemReview;
  anchors: TimelineAnchor[];
  speakers: Array<{ who: LinkedRef | null; role?: string | null; status?: string | null }>;
  describes_events: string[];
  conflicts: Array<LinkedRef | null>;
  mentions?: GraphEdge[];
  conflict_details?: ConflictDetails;
}
export interface TimelinePlace {
  kind: "timeline_entry";
  label: string;
  id: string;
  lane?: string | null;
  basis: LinkedRef | null;
  time: ItemTime;
  place: { place_name?: string | null; address?: Record<string, string | null> | null };
  review: ItemReview;
  mismatches: Array<{ other: string; basis?: string; review_state?: string }>;
}
export type TimelineItem = TimelineEvent | TimelineClaim | TimelinePlace;
export interface TimelinePage {
  contract: "workbench-analysis-timeline/v1";
  view: TimelineView;
  kind: string | null;
  axis: string | null;
  store: { namespace: string; database: string };
  window: {
    from: string | null;
    to: string | null;
    from_input: string | null;
    to_input: string | null;
    to_exclusive: true;
    date_only_zone: string;
    applies: boolean;
  };
  filters: Record<string, unknown>;
  items: TimelineItem[];
  offset: number;
  truncated: boolean;
  next_cursor: string | null;
  evidence_promoted: false;
}

export const TIMELINE_AXES = ["occurred", "said", "discovered"] as const;
export type TimelineAxis = (typeof TIMELINE_AXES)[number];
export const TIMELINE_AXIS_LABEL: Record<TimelineAxis, string> = {
  occurred: "Event time",
  said: "Statement time",
  discovered: "Discovery time",
};

/** Filters and window kept in the Workspace URL so a reload or deep link reopens the same read. */
export interface TimelineUrlState {
  from: string;
  to: string;
  review: ReviewState[];
  axis: TimelineAxis;
  undated: boolean;
  kind: "event" | "claim" | "place";
  subject: string;
  lane: "" | "believed" | "literal";
  container: string;
  package: string;
}
const KEYS = {
  from: "tl_from",
  to: "tl_to",
  review: "tl_review",
  axis: "tl_axis",
  undated: "tl_undated",
  kind: "tl_kind",
  subject: "tl_subject",
  lane: "tl_lane",
  container: "tl_container",
  package: "tl_package",
} as const;
const BOUND = /^\d{4}-\d{2}-\d{2}(T[\d:.]+(Z|[+-]\d{2}:\d{2}))?$/;

/** Parse the URL; anything malformed is dropped rather than guessed. */
export function readTimelineState(params: URLSearchParams): TimelineUrlState {
  const pick = <T extends string>(value: string | null, allowed: readonly T[], fallback: T): T =>
    allowed.includes(value as T) ? (value as T) : fallback;
  const bound = (value: string | null) => (value && BOUND.test(value) ? value : "");
  return {
    from: bound(params.get(KEYS.from)),
    to: bound(params.get(KEYS.to)),
    review: (params.get(KEYS.review) || "")
      .split(",")
      .filter((s): s is ReviewState => REVIEW_STATES.includes(s as ReviewState)),
    axis: pick(params.get(KEYS.axis), TIMELINE_AXES, "occurred"),
    undated: params.get(KEYS.undated) === "1",
    kind: pick(params.get(KEYS.kind), ["event", "claim", "place"] as const, "event"),
    subject: params.get(KEYS.subject) || "",
    lane: pick(params.get(KEYS.lane), ["", "believed", "literal"] as const, ""),
    container: params.get(KEYS.container) || "",
    package: params.get(KEYS.package) || "",
  };
}

/** Write a change into the current URL without dropping any other Workspace pin. */
export function timelineStateHref(
  params: URLSearchParams,
  patch: Partial<TimelineUrlState>,
  pathname = "/workspace"
): string {
  const next = new URLSearchParams(params);
  const state = { ...readTimelineState(params), ...patch };
  const values: Record<keyof TimelineUrlState, string> = {
    from: state.from,
    to: state.to,
    review: state.review.join(","),
    axis: patch.axis ?? (params.has(KEYS.axis) ? state.axis : ""),
    undated: state.undated ? "1" : "",
    kind: state.kind === "event" ? "" : state.kind,
    subject: state.subject,
    lane: state.lane,
    container: state.container,
    package: state.package,
  };
  for (const [key, param] of Object.entries(KEYS) as Array<[keyof TimelineUrlState, string]>) {
    if (values[key]) next.set(param, values[key]);
    else next.delete(param);
  }
  return `${pathname}?${next}`;
}

/** The API query for one view and the URL state. */
export function timelineQuery(
  view: Exclude<TimelineView, "undated">,
  state: TimelineUrlState,
  options: { limit?: number; cursor?: string | null } = {}
): URLSearchParams {
  const query = new URLSearchParams();
  const kind = view === "events" ? "event" : view === "claims" ? "claim" : "place";
  query.set("view", state.undated ? "undated" : view);
  if (state.undated) query.set("kind", kind);
  if (!state.undated && state.from) query.set("from", state.from);
  if (!state.undated && state.to) query.set("to", state.to);
  if (view === "claims" && !state.undated && state.axis !== "occurred") query.set("axis", state.axis);
  for (const review of state.review) query.append("review", review);
  if (view !== "places" && state.container) query.set("container", state.container);
  if (view !== "places" && state.package) query.set("package", state.package);
  if (view === "places") {
    if (state.subject) query.set("subject", state.subject);
    if (state.lane) query.set("lane", state.lane);
  }
  query.set("limit", String(options.limit ?? 50));
  if (options.cursor) query.set("cursor", options.cursor);
  return query;
}

/** A time bound in its own precision: "2025-03" for a month, the stated words beside it, never a made-up day. */
export function formatTimeBound(bound: TimeBound | null | undefined): string {
  if (!bound) return "No time recorded";
  const day = (value?: string | null) => (value ? value.slice(0, 10) : "");
  const words = bound.stated_words ? ` ("${bound.stated_words}")` : "";
  switch (bound.precision) {
    case "exact":
      return `${bound.start ?? "?"}${words}`;
    case "day":
      return `${day(bound.start)}${words}`;
    case "month":
      return `${(bound.start ?? "").slice(0, 7)} (month)${words}`;
    case "year":
      return `${(bound.start ?? "").slice(0, 4)} (year)${words}`;
    case "season":
    case "range":
      return `${day(bound.start) || "?"} – ${day(bound.end) || "?"} (${bound.precision})${words}`;
    case "relative":
      return `Relative${bound.relative_offset ? ` ${bound.relative_offset}` : ""}${bound.relative_anchor ? ` to ${bound.relative_anchor}` : ""}${words}`;
    case "unknown":
      return `Unknown${words}`;
    default:
      return bound.start ? `${bound.start}${words}` : `Not placed${words}`;
  }
}

export const ITEM_LABELS: Record<string, string> = {
  event_candidate: "Event candidate",
  reconciled_event: "Reconciled event",
  identity_reviewed_event: "Event, identity reviewed",
  unresolved_event: "Unresolved event",
  event: "Event",
  attributed_claim: "Attributed claim",
  believed_place: "Believed place",
  literal_place: "Literal place",
};
export const REVIEW_LABELS: Record<string, string> = {
  candidate: "Candidate",
  source_checked: "Source checked",
  reviewed: "Reviewed",
  rejected: "Rejected",
};

/** A speaker or participant by its own kind: a person by the stored full name (or the record id untouched when the
 * name was not returned), an identifier that stays an identifier. */
export function refLabel(ref: LinkedRef | null | undefined): string {
  if (!ref) return "Unknown";
  if (ref.kind === "person") return ref.name || ref.ref;
  return ref.kind === "identifier" ? `Identifier ${ref.ref.slice(ref.ref.indexOf(":") + 1)}` : ref.ref;
}

/** Month buckets over the page's dated items for the card's bar strip; undated items are not drawn. */
export function monthBuckets(items: TimelineItem[]): { bars: number[]; axis: string[] } {
  const months = items
    .map((item) => (item.kind === "timeline_entry" ? item.time.start : item.time.occurred_start)?.slice(0, 7))
    .filter((m): m is string => !!m)
    .sort();
  if (!months.length) return { bars: [], axis: [] };
  const all: string[] = [];
  let [year, month] = months[0].split("-").map(Number);
  const [lastYear, lastMonth] = months[months.length - 1].split("-").map(Number);
  while ((year < lastYear || (year === lastYear && month <= lastMonth)) && all.length < 120) {
    all.push(`${year}-${String(month).padStart(2, "0")}`);
    month += 1;
    if (month > 12) {
      month = 1;
      year += 1;
    }
  }
  const bars = all.map((m) => months.filter((x) => x === m).length);
  const step = Math.max(1, Math.ceil(all.length / 5));
  return { bars, axis: all.filter((_, i) => i % step === 0).slice(0, 5) };
}
