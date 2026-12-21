/** The Graph card over Analysis, not over the selected source. Matt, 2026-11-24 07:21 EST: the graph is part of analysis;
 * he needs it to link things, see how people interleave, and find where accounts conflict. Three views, each item opening
 * at its source words: people and who is connected through which claims and events; events in order with who took part;
 * every statement about one event side by side, conflicts marked. Reads the live `GET /api/timeline` (events and claims
 * carry participants, speakers, described events and conflicts) until Codex's typed graph routes land; types are shown as
 * Analysis names them. Library: the app's own @antv/g6 through GraphModule. Claude Code · Opus 5.5 · 2026-11-24.
 */
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { readTimelinePage } from "@/lib/analysis-timeline-client";
import { typeLabel } from "@/lib/labels";
import {
  readTimelineState,
  TIMELINE_AXIS_LABEL,
  type ConflictDetails,
  type LinkedRef,
  type TimelineAxis,
  type TimelineClaim,
  type TimelineEvent,
} from "@/lib/analysis-timeline";
import { AppLink, useBrowserSearchParams } from "@/lib/router-compat";
import { ChatExtractionGraph } from "./chat-extraction-graph";
import { GraphModule } from "./graph-module";
import { SmsObservationGraph } from "./sms-observation-graph";
import { AnchorLinks } from "./analysis-timeline";
import { geoTrackHref, GeoTrackComparison, useGeoTrackAnalysis } from "./geo/geo-track-analysis";
import type { GeoPath } from "@/lib/geo-client";
import type { GraphLink, GraphNode } from "./relationship-graph";

type View = "people" | "events" | "event";

function readGraphPage(
  view: "events" | "claims",
  containerId: string,
  packageId: string,
  window: { from: string; to: string; axis: TimelineAxis }
) {
  return async ({ signal }: { signal: AbortSignal }) => {
    const query = new URLSearchParams({ view, limit: "200" });
    if (window.from) query.set("from", window.from);
    if (window.to) query.set("to", window.to);
    if (view === "claims") query.set("axis", window.axis);
    if (containerId) query.set("container", containerId);
    if (packageId) query.set("package", packageId);
    const result = await readTimelinePage(query, signal);
    return { items: result.items, cut: !!result.next_cursor };
  };
}

const name = (ref: LinkedRef | null | undefined) => ref?.name || ref?.ref || "Unknown";
const eventLabel = (event: TimelineEvent) => event.description || typeLabel(event.label);
const claimLabel = (claim: TimelineClaim) =>
  (claim.quote || claim.proposition || claim.kind_label || "Statement").slice(0, 60);
const when = (item: TimelineEvent) => item.time.occurred_start || item.time.occurred?.start || null;
const claimDate = (item: TimelineClaim, axis: TimelineAxis) => {
  if (axis === "said") return item.time.said_at ?? null;
  if (axis === "discovered") return item.time.discovered_at ?? null;
  return item.time.occurred_start || item.time.occurred?.start || null;
};
const day = (value: string | null) =>
  value ? new Date(value).toLocaleDateString(undefined, { dateStyle: "medium" }) : "No date";

export function AnalysisGraph({ containerId, packageId }: { containerId: string; packageId: string }) {
  const params = useBrowserSearchParams();
  const extractionRun = params.get("chat_extraction");
  const observation = params.get("sms_review");
  const geo = useGeoTrackAnalysis();
  if (extractionRun) return <ChatExtractionGraph key={extractionRun} runId={extractionRun} />;
  if (observation) return <SmsObservationGraph key={observation} candidateId={observation} />;
  return (
    <>
      <GeoTrackComparison selection={geo} />
      <AnalysisGraphBody
        containerId={geo.enabled ? "" : containerId}
        packageId={geo.enabled ? "" : packageId}
        track={geo.track}
        from={geo.enabled ? geo.startAt : ""}
        to={geo.enabled ? geo.endAt : ""}
      />
    </>
  );
}

function AnalysisGraphBody({
  containerId,
  packageId,
  track,
  from,
  to,
}: {
  containerId: string;
  packageId: string;
  track?: GeoPath;
  from: string;
  to: string;
}) {
  const params = useBrowserSearchParams();
  const axis = params.has("tl_axis") || track ? readTimelineState(params).axis : "said";
  const window = { from, to, axis } as const;
  const events = useQuery({
    queryKey: ["analysis-graph", "events", containerId, packageId, from, to],
    queryFn: readGraphPage("events", containerId, packageId, window),
    retry: false,
    staleTime: 60_000,
  });
  const claims = useQuery({
    queryKey: ["analysis-graph", "claims", containerId, packageId, from, to, axis],
    queryFn: readGraphPage("claims", containerId, packageId, window),
    retry: false,
    staleTime: 60_000,
  });
  const [view, setView] = useState<View>("people");
  const [selected, setSelected] = useState<string>("");
  const eventList = useMemo(
    () => (events.data?.items ?? []).filter((item): item is TimelineEvent => item.kind === "event"),
    [events.data]
  );
  const claimList = useMemo(
    () => (claims.data?.items ?? []).filter((item): item is TimelineClaim => item.kind === "claim"),
    [claims.data]
  );
  const cut = !!events.data?.cut || !!claims.data?.cut;

  /* People view: person, event and statement nodes; edges say how each is joined, in the relation's own words. */
  const graph = useMemo(() => {
    const nodes = new Map<string, GraphNode>(),
      links: GraphLink[] = [];
    const eventIds = new Set(eventList.map((event) => event.id));
    const nodeOf = (ref: string) => (eventIds.has(ref) ? `event:${ref}` : `claim:${ref}`);
    const person = (ref: LinkedRef | null) => {
      if (!ref) return "";
      const id = `person:${ref.ref}`;
      nodes.set(id, { id, label: name(ref), kind: "person" });
      return id;
    };
    for (const event of eventList) {
      nodes.set(`event:${event.id}`, { id: `event:${event.id}`, label: eventLabel(event), kind: "event" });
      for (const part of event.participants) {
        const id = person(part.who);
        if (id) links.push({ source: id, target: `event:${event.id}`, label: part.role || "took part" });
      }
      /* Stated order only, never inferred from dates (occurred_before), and same-event only once a reconciliation applied it. */
      for (const edge of event.occurred_before?.later ?? [])
        if (edge.event) links.push({ source: `event:${event.id}`, target: `event:${edge.event.ref}`, label: "before" });
      for (const other of event.applied_same_event)
        links.push({ source: `event:${event.id}`, target: `event:${other}`, label: "same event as" });
      for (const edge of event.conflict_details?.outgoing ?? [])
        if (edge.other)
          links.push({
            source: `event:${event.id}`,
            target: nodeOf(edge.other.ref),
            label: `conflicts${edge.basis ? ` (${edge.basis})` : ""}`,
          });
    }
    for (const claim of claimList) {
      nodes.set(`claim:${claim.id}`, { id: `claim:${claim.id}`, label: claimLabel(claim), kind: "claim" });
      for (const speaker of claim.speakers) {
        const id = person(speaker.who);
        if (id) links.push({ source: id, target: `claim:${claim.id}`, label: "said" });
      }
      for (const event of claim.describes_events)
        if (nodes.has(`event:${event}`))
          links.push({ source: `claim:${claim.id}`, target: `event:${event}`, label: "describes" });
      for (const edge of claim.mentions ?? []) {
        const id = person(edge.who ?? null);
        if (id) links.push({ source: `claim:${claim.id}`, target: id, label: "mentions" });
      }
      const conflicts = claim.conflict_details?.outgoing;
      if (conflicts) {
        for (const edge of conflicts)
          if (edge.other)
            links.push({
              source: `claim:${claim.id}`,
              target: nodeOf(edge.other.ref),
              label: `conflicts${edge.basis ? ` (${edge.basis})` : ""}`,
            });
      } else
        for (const other of claim.conflicts)
          if (other) links.push({ source: `claim:${claim.id}`, target: `claim:${other.ref}`, label: "conflicts with" });
    }
    if (track) {
      nodes.set("gps:track", { id: "gps:track", kind: "source", label: "Recorded GPS track" });
      const endpoints = track.points.length > 1 ? [0, track.points.length - 1] : track.points.length ? [0] : [];
      for (const index of endpoints) {
        const id = `gps:${index}`;
        nodes.set(id, { id, kind: "location", label: index === 0 ? "First GPS point" : "Last GPS point" });
        links.push({ source: "gps:track", target: id, label: "recorded point" });
      }
    }
    return { nodes: [...nodes.values()], links };
  }, [eventList, claimList, track]);

  const ordered = useMemo(
    () => eventList.slice().sort((a, b) => (when(a) ?? "9999").localeCompare(when(b) ?? "9999")),
    [eventList]
  );
  const focus = eventList.find((event) => `event:${event.id}` === selected || event.id === selected);
  /* Merged tellings (Matt 2026-11-24 07:53): events joined by an applied same_event_as are shown side by side, each with its
   * own words, date and source; nothing is collapsed into one text. */
  const tellings = focus
    ? eventList.filter(
        (event) =>
          event.id !== focus.id &&
          (focus.applied_same_event.includes(event.id) || event.applied_same_event.includes(focus.id))
      )
    : [];
  const statements = focus ? claimList.filter((claim) => claim.describes_events.includes(focus.id)) : [];
  const selectedClaim = claimList.find((claim) => `claim:${claim.id}` === selected);
  const selectedPerson = selected.startsWith("person:") ? selected.slice(7) : "";

  if (!track && (events.isPending || claims.isPending))
    return (
      <p className="pw-summary-description" role="status">
        Reading Analysis…
      </p>
    );
  if (!track && (events.isError || claims.isError))
    return (
      <div className="pw-module-state">
        <p className="pw-waiting-note" role="alert">
          Couldn&apos;t read Analysis: {(events.error ?? claims.error)!.message}
        </p>
        <button
          type="button"
          className="pw-button"
          onClick={() => {
            void events.refetch();
            void claims.refetch();
          }}
        >
          Retry
        </button>
      </div>
    );
  if (!track && !eventList.length && !claimList.length)
    return (
      <p className="pw-summary-description">
        Nothing is in Analysis for this yet. It fills in as reviewed claims and events are published.
      </p>
    );
  const open = (id: string) => {
    setSelected(id);
    if (id.startsWith("event:")) setView("event");
  };

  return (
    <div className="ag">
      {track && (events.isError || claims.isError) && (
        <p className="pw-waiting-note" role="alert">
          Claims or events unavailable: {(events.error ?? claims.error)?.message}
        </p>
      )}
      {cut && (
        <p className="pw-waiting-note" role="alert">
          This view is cut off: it shows the first {eventList.length.toLocaleString()} events and{" "}
          {claimList.length.toLocaleString()} statements, and more exist. Narrow it to one cell or package.
        </p>
      )}
      <div className="pw-summary-tabs pw-module-tabs" role="group" aria-label="Graph view">
        {(
          [
            ["people", "People and links"],
            ["events", "Events by date"],
            ["event", "One event"],
          ] as const
        ).map(([value, label]) => (
          <button type="button" key={value} aria-pressed={view === value} onClick={() => setView(value)}>
            {label}
          </button>
        ))}
      </div>
      {view === "people" && (
        <div className="ag-split">
          <GraphModule
            nodes={graph.nodes}
            links={graph.links}
            caption={
              track
                ? "GPS track, people, events and statements in this window"
                : "People, events and statements in Analysis"
            }
            onSelect={open}
          />
          <aside className="ag-side" aria-label="Selected">
            {claimList.length > 0 && (
              <label>
                Claim{" "}
                <select aria-label="Claim in graph" value={selectedClaim ? selected : ""}
                  onChange={(event) => open(event.target.value)}>
                  <option value="">Choose a claim</option>
                  {claimList.map((claim) => <option key={claim.id} value={`claim:${claim.id}`}>{claimLabel(claim)}</option>)}
                </select>
              </label>
            )}
            {selectedClaim && (
              <>
                <p className="ag-type">{selectedClaim.kind_label || selectedClaim.statement_kind || "Statement"}</p>
                <p>{selectedClaim.quote || selectedClaim.proposition}</p>
                <p className="pw-summary-description">
                  {selectedClaim.speakers.map((s) => name(s.who)).join(", ") || selectedClaim.attribution_note || "Unknown speaker"} ·{" "}
                  {TIMELINE_AXIS_LABEL[axis]} · {day(claimDate(selectedClaim, axis))}
                </p>
                <AnchorLinks anchors={selectedClaim.anchors} params={params} />
              </>
            )}
            {selectedPerson && (
              <>
                <p className="ag-type">Person</p>
                <p>{graph.nodes.find((node) => node.id === selected)?.label}</p>
                <ul className="ag-list">
                  {graph.links
                    .filter((link) => link.source === selected)
                    .map((link) => (
                      <li key={link.target}>
                        <button type="button" className="ag-link" onClick={() => open(link.target)}>
                          {link.label}: {graph.nodes.find((node) => node.id === link.target)?.label}
                        </button>
                      </li>
                    ))}
                </ul>
              </>
            )}
            {track && selected.startsWith("gps:") && (
              <AppLink
                className="pw-button"
                href={geoTrackHref(params, "geo", selected === "gps:track" ? undefined : Number(selected.slice(4)))}
              >
                {selected === "gps:track" ? "Open recorded track in GPS" : "Open this GPS point"}
              </AppLink>
            )}
            {!selectedClaim && !selectedPerson && !selected.startsWith("gps:") && (
              <p className="pw-summary-description">Pick a person, event or statement.</p>
            )}
          </aside>
        </div>
      )}
      {view === "events" && (
        <ol className="ag-events">
          {ordered.map((event) => (
            <li key={event.id}>
              <button type="button" className="ag-link" onClick={() => open(`event:${event.id}`)}>
                <span className="ag-when">{day(when(event))}</span> {eventLabel(event)}
              </button>
              <span className="pw-summary-description">
                {" "}
                · {event.participants.map((part) => name(part.who)).join(", ") || "no one named"}
              </span>
            </li>
          ))}
        </ol>
      )}
      {view === "event" &&
        (focus ? (
          <div className="ag-event">
            <p className="ag-type">
              {typeLabel(focus.label)} · {day(when(focus))}
            </p>
            <h3>{eventLabel(focus)}</h3>
            <p className="pw-summary-description">
              Took part: {focus.participants.map((part) => name(part.who)).join(", ") || "no one named"}
            </p>
            <AnchorLinks anchors={focus.anchors} params={params} />
            {tellings.length > 0 && (
              <div className="ag-accounts" aria-label="Other tellings of this event">
                {tellings.map((event) => (
                  <section key={event.id} className="ag-account">
                    <p className="ag-type">Same event, another telling · {day(when(event))}</p>
                    <p>{eventLabel(event)}</p>
                    <p className="pw-summary-description">
                      Took part: {event.participants.map((part) => name(part.who)).join(", ") || "no one named"}
                    </p>
                    <AnchorLinks anchors={event.anchors} params={params} />
                  </section>
                ))}
              </div>
            )}
            <div className="ag-accounts">
              {focus.accounts.map((account, i) => (
                <section
                  key={account.account.id ?? i}
                  className={`ag-account${account.conflicts.some(Boolean) ? " ag-account--conflict" : ""}`}
                >
                  <p className="ag-type">
                    {typeLabel(account.account_kind)}
                    {account.conflicts.some(Boolean) ? " · conflicts" : ""}
                  </p>
                  {account.account.quote && <blockquote>{account.account.quote}</blockquote>}
                  <p className="pw-summary-description">{account.speakers.map(name).join(", ") || "Speaker unknown"}</p>
                  <ConflictLines details={account.conflict_details} />
                  <AnchorLinks anchors={account.account.anchors ?? []} params={params} />
                </section>
              ))}
              {statements.map((claim) => (
                <section
                  key={claim.id}
                  className={`ag-account${claim.conflicts.some(Boolean) ? " ag-account--conflict" : ""}`}
                >
                  <p className="ag-type">
                    {claim.kind_label || claim.statement_kind || "Statement"}
                    {claim.conflicts.some(Boolean) ? " · conflicts" : ""}
                  </p>
                  <blockquote>{claim.quote || claim.proposition}</blockquote>
                  <p className="pw-summary-description">
                    {claim.speakers.map((s) => name(s.who)).join(", ") || "Speaker unknown"} · said{" "}
                    {day(claim.time.said_at ?? null)}
                  </p>
                  <ConflictLines details={claim.conflict_details} />
                  <AnchorLinks anchors={claim.anchors} params={params} />
                </section>
              ))}
            </div>
          </div>
        ) : (
          <p className="pw-summary-description">Pick an event in &quot;Events by date&quot; or on the graph.</p>
        ))}
    </div>
  );
}

/** Why two accounts conflict, in the edge's own basis and reason, both directions. */
function ConflictLines({ details }: { details?: ConflictDetails }) {
  const edges = [...(details?.outgoing ?? []), ...(details?.incoming ?? [])];
  if (!edges.length) return null;
  return (
    <ul className="ag-conflicts">
      {edges.map((edge) => (
        <li key={edge.id}>
          Conflicts with {name(edge.other)}
          {edge.basis ? ` · ${typeLabel(edge.basis)}` : ""}
          {edge.reason ? `: ${edge.reason}` : ""}
        </li>
      ))}
    </ul>
  );
}
