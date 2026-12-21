// Byline: Codex · GPT-6 · 2026-11-22 (source words, attribution and owner relevance).
/** Workbench Timeline and Claims cards over the Analysis graph (`GET /api/timeline`, analysis/main).
 *
 * Events, attributed claims and place entries are separate kinds with separate labels. Event time, statement time and
 * discovery time are shown separately; an imprecise date keeps its precision and stated words; an undated item is
 * listed under Undated and never given a date. Each anchor opens its exact source through `retainedReaderHref` when
 * every reader pin is present, and otherwise names the missing pins. Filters and the date window live in the URL.
 * Live proof waits for the Phase 4 tables and Phase 5 rows; until then the card shows the server's 503 in its words.
 * Byline: Claude Code · Opus 5.5 · 2026-11-22 (MVP Phase 6, timeline-20261122).
 */
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Clock3, Lightbulb, MapPin } from "lucide-react";
import { AppLink, useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { retainedReaderHref } from "@/lib/intermediate-client";
import { chatReaderHref } from "@/lib/ai-chat-reader";
import { PersonInbox } from "@/components/chats/person-inbox";
import { ChatClaimReview } from "@/components/chats/chat-claim-review";
import { readTimelinePage } from "@/lib/analysis-timeline-client";
import { useGeoTrackAnalysis } from "./geo/geo-track-analysis";
import { TimesketchExplore } from "./geo/timesketch-explore";
import {
  formatTimeBound,
  ITEM_LABELS,
  monthBuckets,
  readTimelineState,
  refLabel,
  REVIEW_LABELS,
  REVIEW_STATES,
  TIMELINE_AXES,
  TIMELINE_AXIS_LABEL,
  timelineQuery,
  timelineStateHref,
  type TimelineAnchor,
  type TimelineClaim,
  type TimelineEvent,
  type TimelineItem,
  type TimelinePage,
  type TimelinePlace,
  type TimelineUrlState,
} from "@/lib/analysis-timeline";

type Tone = "blue" | "soft" | "positive" | "danger" | "neutral";
const reviewTone: Record<string, Tone> = {
  candidate: "soft",
  source_checked: "blue",
  reviewed: "positive",
  rejected: "danger",
};

function StateNote({ title, error, children }: { title: string; error?: boolean; children: ReactNode }) {
  return (
    <div className="pw-summary">
      <p className={`pw-status${error ? " pw-status--error" : ""}`}>{title}</p>
      <p className="pw-summary-description" role={error ? "alert" : undefined}>
        {children}
      </p>
    </div>
  );
}
function ReviewPill({ state }: { state?: string | null }) {
  return (
    <span className={`pw-pill pw-pill--${reviewTone[state || ""] || "neutral"}`}>
      {REVIEW_LABELS[state || ""] || "No review state"}
    </span>
  );
}

/** One bounded page for a card; the key carries every value that selects rows. */
function useTimelinePage(view: "events" | "claims", state: TimelineUrlState, limit: number) {
  const query = timelineQuery(view, state, { limit });
  return useQuery({
    queryKey: ["analysis-timeline", query.toString()],
    queryFn: ({ signal }) => readTimelinePage(query, signal),
    retry: false,
    staleTime: 30_000,
  });
}

function windowCaption(state: TimelineUrlState, view: "events" | "claims" | "places"): string {
  if (state.undated) return "Undated items";
  const axis = view === "claims" ? TIMELINE_AXIS_LABEL[state.axis] : view === "places" ? "Place start" : "Event time";
  const range = state.from || state.to ? `${state.from || "…"} to before ${state.to || "…"}` : "All dated items";
  return `${range}, by ${axis.toLowerCase()}`;
}

/** Compact Timeline card: event count and month bars for the first page of the selected window. */
export function AnalysisTimelineSummary() {
  const state = readTimelineState(useBrowserSearchParams());
  const page = useTimelinePage("events", state, 50);
  if (page.isPending)
    return (
      <StateNote title="Reading Analysis events…">
        Events, their accounts and time precision from analysis/main.
      </StateNote>
    );
  if (page.isError)
    return (
      <StateNote title="Analysis timeline unavailable" error>
        {page.error.message}
      </StateNote>
    );
  const { bars, axis } = monthBuckets(page.data.items);
  const max = Math.max(1, ...bars);
  const count = `${page.data.items.length}${page.data.truncated ? "+" : ""}`;
  const caption = `${windowCaption(state, "events")}${page.data.truncated ? ` · bars show the first ${page.data.items.length} only` : ""}`;
  return (
    <div className="pw-summary">
      <div className="pw-timeline">
        <div className="pw-timeline-head">
          <div>
            <strong>{count} events</strong>
            <span>{caption}</span>
          </div>
        </div>
        <svg className="pw-timeline-chart" viewBox="0 0 400 80" preserveAspectRatio="none" aria-hidden="true">
          <line x1="0" y1="79.5" x2="400" y2="79.5" className="pw-timeline-axis" />
          {bars.map((value, i) => {
            const w = 400 / Math.max(bars.length, 1);
            const h = (value / max) * 72;
            return (
              <rect
                key={i}
                x={i * w + 1}
                y={80 - h}
                width={Math.max(w - 2, 2)}
                height={h}
                className={value === max ? "pw-timeline-bar pw-timeline-bar--peak" : "pw-timeline-bar"}
              />
            );
          })}
        </svg>
        <div className="pw-timeline-axis-labels">
          {(axis.length ? axis : ["—"]).map((tick, i) => (
            <span key={i}>{tick}</span>
          ))}
        </div>
      </div>
    </div>
  );
}

/** Compact Claims card: the first attributed claims with their review state. */
export function AnalysisClaimsSummary() {
  const state = readTimelineState(useBrowserSearchParams());
  const page = useTimelinePage("claims", state, 4);
  if (page.isPending)
    return (
      <StateNote title="Reading attributed claims…">Claims, speakers and review state from analysis/main.</StateNote>
    );
  if (page.isError)
    return (
      <StateNote title="Analysis claims unavailable" error>
        {page.error.message}
      </StateNote>
    );
  const claims = page.data.items as TimelineClaim[];
  return (
    <div className="pw-summary">
      <p className="pw-summary-description">
        {claims.length}
        {page.data.truncated ? "+" : ""} attributed claims ·{" "}
        {state.undated ? "undated by occurrence" : `by ${TIMELINE_AXIS_LABEL[state.axis].toLowerCase()}`}
      </p>
      <ul className="pw-claims">
        {claims.length ? (
          claims.map((claim) => (
            <li key={claim.id}>
              <Lightbulb size={16} strokeWidth={1.75} aria-hidden="true" />
              <span title={claim.quote || undefined}>{claim.quote || claim.proposition || claim.id}</span>
              <ReviewPill state={claim.review.review_state} />
            </li>
          ))
        ) : (
          <li>
            <Lightbulb size={16} aria-hidden="true" />
            <span>No attributed claims in this window.</span>
            <span />
          </li>
        )}
      </ul>
    </div>
  );
}

export function AnchorLinks({ anchors, params }: { anchors: TimelineAnchor[]; params: URLSearchParams }) {
  if (!anchors.length) return <p className="pw-summary-description">No source anchor recorded.</p>;
  return (
    <ul className="pw-summary-description">
      {anchors.map((anchor, i) => {
        const quote = typeof anchor.stored.exact_text === "string" ? anchor.stored.exact_text : "";
        return (
          <li key={i} className="min-w-0 space-y-1">
            {quote && (
              <blockquote className="m-0 whitespace-pre-wrap break-words border-l-2 border-pw-border-subtle pl-3">
                {quote}
              </blockquote>
            )}
            {anchor.citation ? (
              <AppLink href={chatReaderHref(anchor.citation.package_id, new URLSearchParams({
                citation: JSON.stringify(anchor.citation),
              }))}>
                Open exact chat passage
              </AppLink>
            ) : anchor.open ? (
              <AppLink
                href={retainedReaderHref(
                  params,
                  {
                    unit_id: anchor.open.unit_id,
                    occurrence_id: anchor.open.occurrence_id,
                    version_id: anchor.open.version_id,
                    generation_id: anchor.open.generation_id,
                  },
                  anchor.open.ordinal,
                  anchor.open.conversation_id
                )}
              >
                Open exact source turn {anchor.open.ordinal}
              </AppLink>
            ) : (
              <span>Source pin incomplete: missing {anchor.missing_pins.join(", ")}</span>
            )}
          </li>
        );
      })}
    </ul>
  );
}

function TimeRows({ item }: { item: TimelineEvent | TimelineClaim }) {
  const t = item.time;
  return (
    <dl className="pw-field-list">
      <div className="pw-field-row">
        <dt className="pw-field-label">Event time</dt>
        <dd className="pw-field-value">
          <span>
            {formatTimeBound(t.occurred)}
            {t.window_match === "overlaps" ? " · overlaps the window" : ""}
          </span>
        </dd>
      </div>
      {t.occurred_stated && (
        <div className="pw-field-row">
          <dt className="pw-field-label">As stated</dt>
          <dd className="pw-field-value">
            <span>{formatTimeBound(t.occurred_stated)}</span>
          </dd>
        </div>
      )}
      <div className="pw-field-row">
        <dt className="pw-field-label">Said at</dt>
        <dd className="pw-field-value">
          <span>{t.said_at || "Not recorded"}</span>
        </dd>
      </div>
      {t.discovered_at && (
        <div className="pw-field-row">
          <dt className="pw-field-label">Discovered</dt>
          <dd className="pw-field-value">
            <span>{t.discovered_at}</span>
          </dd>
        </div>
      )}
      {!!t.unresolved_time?.length && (
        <div className="pw-field-row">
          <dt className="pw-field-label">Unresolved</dt>
          <dd className="pw-field-value">
            <span>{t.unresolved_time.join("; ")}</span>
          </dd>
        </div>
      )}
      {!!t.uncertainties?.length && (
        <div className="pw-field-row">
          <dt className="pw-field-label">Uncertainty</dt>
          <dd className="pw-field-value">
            <span>{t.uncertainties.join("; ")}</span>
          </dd>
        </div>
      )}
    </dl>
  );
}

/** Show recorded stage and relevance without treating review as factual support; effects: none. */
function ReviewMeaning({ item }: { item: TimelineClaim | TimelineEvent }) {
  return (
    <p className="pw-summary-description">
      Stage: {item.review.stage || "not recorded"} · Relevance:{" "}
      {item.review.relevance?.replaceAll("_", " ") || "not recorded"}
    </p>
  );
}

function EventRow({ event, params }: { event: TimelineEvent; params: URLSearchParams }) {
  return (
    <li className="pw-record-card">
      <div className="pw-source-title">
        <h3>{event.description || event.id}</h3>
        <span className="pw-pill pw-pill--blue" title={`resolution_state: ${event.resolution_state ?? "none"}`}>
          {ITEM_LABELS[event.label]}
        </span>
        <ReviewPill state={event.review.review_state} />
      </div>
      <p className="pw-summary-description">
        Resolution state: {event.resolution_state || "not recorded"}
        {event.applied_same_event.length ? ` · same event as ${event.applied_same_event.join(", ")}` : ""}
      </p>
      <ReviewMeaning item={event} />
      <TimeRows item={event} />
      {!!event.disputed_attributes.length && (
        <p className="pw-summary-description">Disputed: {event.disputed_attributes.join(", ")}</p>
      )}
      <AnchorLinks anchors={event.anchors} params={params} />
      <p className="pw-summary-description">
        Participants:{" "}
        {event.participants.length
          ? event.participants.map((p) => `${refLabel(p.who)}${p.role ? ` (${p.role})` : ""}`).join(", ")
          : "None recorded"}
      </p>
      <details>
        <summary>
          {event.accounts_total} account{event.accounts_total === 1 ? "" : "s"}
          {event.reconciliations.length ? ` · ${event.reconciliations.length} reconciliation(s)` : ""}
        </summary>
        <ul>
          {event.accounts.map((account, i) => (
            <li key={account.account.id || i}>
              <p>
                <strong>{account.account_kind === "claim" ? "Attributed claim" : account.account_kind}</strong> by{" "}
                {account.speakers.map(refLabel).join(", ") || "no recorded speaker"} ·{" "}
                {REVIEW_LABELS[account.account.review_state || ""] || "No review state"}
              </p>
              {account.account.quote ? <p>“{account.account.quote}”</p> : <p>No recorded quote.</p>}
              {!!account.conflicts.length && <p>Conflicts with: {account.conflicts.map((c) => c?.ref).join(", ")}</p>}
              <AnchorLinks anchors={account.account.anchors || []} params={params} />
            </li>
          ))}
        </ul>
        {event.reconciliations.map((r) => (
          <p key={r.id} className="pw-summary-description">
            Reconciliation {r.id}: {r.proposed_resolution} — {r.rationale}
          </p>
        ))}
      </details>
    </li>
  );
}

function ClaimRow({ claim, params }: { claim: TimelineClaim; params: URLSearchParams }) {
  return (
    <li className="pw-record-card">
      <div className="pw-source-title">
        <h3>{claim.quote ? `“${claim.quote}”` : "Attributed claim"}</h3>
        <span className="pw-pill pw-pill--blue">
          {ITEM_LABELS[claim.label]}
          {claim.kind_label && claim.kind_label !== "claim" ? ` · ${claim.kind_label.replaceAll("_", " ")}` : ""}
        </span>
        <ReviewPill state={claim.review.review_state} />
      </div>
      <p className="pw-summary-description">
        {claim.speakers.length
          ? claim.speakers.map((s) => `${refLabel(s.who)}${s.role ? ` (${s.role})` : ""}`).join(", ")
          : "No linked speaker"}{" "}
        · {claim.statement_kind || "statement kind not recorded"} · {claim.stance || "stance not recorded"}
        {claim.hedge ? ` · hedge: ${claim.hedge}` : ""} · factual status {claim.review.factual_status || "not recorded"}
      </p>
      {claim.attribution_note && <p className="pw-summary-description">Source attribution: {claim.attribution_note}</p>}
      <p className="pw-summary-description">Knowledge basis: {claim.knowledge_basis || "not recorded"}</p>
      <ReviewMeaning item={claim} />
      {claim.proposition && claim.proposition !== claim.quote && (
        <p className="pw-summary-description">Proposition: {claim.proposition}</p>
      )}
      <TimeRows item={claim} />
      {!!claim.conflicts.length && (
        <p className="pw-summary-description">Conflicts with: {claim.conflicts.map((c) => c?.ref).join(", ")}</p>
      )}
      {!!claim.describes_events.length && (
        <p className="pw-summary-description">Describes: {claim.describes_events.join(", ")}</p>
      )}
      <AnchorLinks anchors={claim.anchors} params={params} />
    </li>
  );
}

function PlaceRow({ entry }: { entry: TimelinePlace }) {
  return (
    <li className="pw-record-card">
      <div className="pw-source-title">
        <h3>
          <MapPin size={16} aria-hidden="true" /> {entry.place.place_name || "Unnamed place"}
        </h3>
        <span className="pw-pill pw-pill--blue">{ITEM_LABELS[entry.label] || entry.label}</span>
        <ReviewPill state={entry.review.review_state} />
      </div>
      <p className="pw-summary-description">
        {entry.time.start || "Undated"}
        {entry.time.end ? ` – ${entry.time.end}` : ""} · stated {formatTimeBound(entry.time.when_stated)}
      </p>
      <p className="pw-summary-description">
        Rests on {entry.basis ? `${entry.basis.kind} ${entry.basis.ref}` : "no recorded basis"}
        {entry.mismatches.length ? ` · ${entry.mismatches.length} lane mismatch(es)` : ""}
      </p>
    </li>
  );
}

function Filters({
  section,
  state,
  containerId,
  packageId,
  onChange,
}: {
  section: "timeline" | "claims";
  state: TimelineUrlState;
  containerId: string;
  packageId: string;
  onChange: (patch: Partial<TimelineUrlState>) => void;
}) {
  return (
    <div
      className="pw-summary-tabs pw-module-tabs flex-wrap gap-2"
      role="group"
      aria-label={section === "claims" ? "Claims filters" : "Timeline filters"}
    >
      <label>
        From{" "}
        <input
          type="date"
          value={state.from.slice(0, 10)}
          onChange={(e) => onChange({ from: e.target.value })}
          disabled={state.undated}
        />
      </label>
      <label>
        Before (exclusive){" "}
        <input
          type="date"
          value={state.to.slice(0, 10)}
          onChange={(e) => onChange({ to: e.target.value })}
          disabled={state.undated}
        />
      </label>
      <button type="button" aria-pressed={state.undated} onClick={() => onChange({ undated: !state.undated })}>
        Undated only
      </button>
      {(section === "claims" || state.kind === "claim") && (
        <label>
          Time axis{" "}
          <select
            value={state.axis}
            disabled={state.undated}
            onChange={(e) => onChange({ axis: e.target.value as TimelineUrlState["axis"] })}
          >
            {TIMELINE_AXES.map((axis) => (
              <option key={axis} value={axis}>{TIMELINE_AXIS_LABEL[axis]}</option>
            ))}
          </select>
        </label>
      )}
      {section === "timeline" && (
        <button type="button" aria-pressed={state.kind === "claim"}
          onClick={() => onChange(state.kind === "claim" ? { kind: "event" } : { kind: "claim", axis: "said" })}>
          Claims
        </button>
      )}
      {section === "timeline" && (
        <button
          type="button"
          aria-pressed={state.kind === "place"}
          onClick={() => onChange({ kind: state.kind === "place" ? "event" : "place" })}
        >
          Place lanes
        </button>
      )}
      {section === "timeline" && state.kind === "place" && (
        <label>
          Person key{" "}
          <input
            value={state.subject}
            maxLength={160}
            onChange={(e) => onChange({ subject: e.target.value })}
          />
        </label>
      )}
      {REVIEW_STATES.map((review) => (
        <button
          type="button"
          key={review}
          aria-pressed={state.review.includes(review)}
          onClick={() =>
            onChange({
              review: state.review.includes(review)
                ? state.review.filter((r) => r !== review)
                : [...state.review, review],
            })
          }
        >
          {REVIEW_LABELS[review]}
        </button>
      ))}
      {containerId && (
        <button
          type="button"
          aria-pressed={state.container === containerId}
          onClick={() => onChange({ container: state.container === containerId ? "" : containerId })}
        >
          Selected cell only
        </button>
      )}
      {packageId && (
        <button
          type="button"
          aria-pressed={state.package === packageId}
          onClick={() => onChange({ package: state.package === packageId ? "" : packageId })}
        >
          Selected package only
        </button>
      )}
    </div>
  );
}

/** Expanded Timeline or Claims: filters in the URL, bounded pages with Load more, exact source links. */
export function AnalysisTimelineModule({
  section,
  containerId,
  packageId,
}: {
  section: "timeline" | "claims";
  containerId: string;
  packageId: string;
}) {
  const params = useBrowserSearchParams();
  const geoTrack = useGeoTrackAnalysis();
  const navigate = useAppNavigate();
  const state = readTimelineState(params);
  const view = section === "claims" || state.kind === "claim" ? "claims" : state.kind === "place" ? "places" : "events";
  const reviewId = params.get("chat_review");
  const needsSubject = view === "places" && !state.subject;
  const pages = useInfiniteQuery({
    queryKey: ["analysis-timeline-module", view, timelineQuery(view, state).toString()],
    queryFn: ({ pageParam, signal }) => readTimelinePage(timelineQuery(view, state, { cursor: pageParam }), signal),
    initialPageParam: null as string | null,
    getNextPageParam: (last: TimelinePage) => last.next_cursor,
    enabled: !needsSubject && !(section === "timeline" && geoTrack.enabled),
    retry: false,
  });
  const onChange = (patch: Partial<TimelineUrlState>) => void navigate.replace(timelineStateHref(params, patch));
  const items: TimelineItem[] = pages.data?.pages.flatMap((page) => page.items) ?? [];
  const Icon = section === "claims" ? Lightbulb : Clock3;
  if (section === "timeline" && geoTrack.enabled)
    return (
      <div className="pw-module-content">
        <TimesketchExplore selection={geoTrack} />
      </div>
    );
  return (
    <div className="pw-module-content">
      {section === "claims" && <PersonInbox />}
      {reviewId && section === "claims" && <ChatClaimReview key={reviewId} id={reviewId} />}
      <Filters section={section} state={state} containerId={containerId} packageId={packageId} onChange={onChange} />
      <p className="pw-summary-description px-5 pt-3">
        <Icon size={14} aria-hidden="true" /> {windowCaption(state, view)} · Dates without a time start at midnight ET
      </p>
      {needsSubject ? (
        <div className="px-5 pb-4">
          <StateNote title="Choose a person">
            Place lanes are read for one person at a time. Enter the person key.
          </StateNote>
        </div>
      ) : pages.isPending ? (
        <div className="px-5 pb-4">
          <StateNote title="Reading Analysis…">One bounded page at a time.</StateNote>
        </div>
      ) : pages.isError ? (
        <div className="px-5 pb-4">
          <StateNote title="Analysis read unavailable" error>
            {pages.error.message}
          </StateNote>
        </div>
      ) : !items.length ? (
        <div className="px-5 pb-4">
          <StateNote title="No items">
            Analysis returned no{" "}
            {view === "claims" ? "attributed claims" : view === "places" ? "place entries" : "events"} for these
            filters.
          </StateNote>
        </div>
      ) : (
        <ul className="m-0 grid list-none gap-2 px-5 pb-4 pt-2">
          {items.map((item) =>
            item.kind === "event" ? (
              <EventRow key={item.id} event={item} params={params} />
            ) : item.kind === "claim" ? (
              <ClaimRow key={item.id} claim={item} params={params} />
            ) : (
              <PlaceRow key={item.id} entry={item} />
            )
          )}
        </ul>
      )}
      {pages.hasNextPage && (
        <div className="px-5 pb-4">
          <button
            type="button"
            className="pw-button"
            disabled={pages.isFetchingNextPage}
            onClick={() => void pages.fetchNextPage()}
          >
            {pages.isFetchingNextPage ? "Reading…" : "Load more"}
          </button>
        </div>
      )}
    </div>
  );
}
