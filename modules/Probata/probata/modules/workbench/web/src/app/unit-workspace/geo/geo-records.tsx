/** Geo Data record list beside the map (owner 2026-11-11 23:21: "the map with the detailed points beside it"; rebuilt
 * 2026-11-12 after the owner's review: "three different layer selectors all on screen", "the list is sloppy").
 * The Layers panel on the map is the only layer selector. This list has no selector of its own: it shows whatever is drawn,
 * as one list in time order grouped by Eastern day (the layout of Reitti's main view and Google's Timeline day view: a place,
 * the move after it, the next place). One line per row: time, a dot in the map layer's colour, the name, the length.
 * A path row gives its point count, miles and alignment with activities, and opens to its first and last point and every
 * point in it (from the path already loaded; opening a row reads nothing). The open row shows every field of the record,
 * each coordinate as "lat, lng" text (Google order) with a copy button, and the Google Maps links.
 * Inputs: the rows to list (built by the map view from the drawn layers), the loaded paths and points, the selection, the
 * home bases. Output: the list. Effects: a row click writes the selection to the URL (the map flies to it); copy writes the
 * clipboard; links open a new tab.
 * Byline: Claude Code · Fable 5.2 · 2026-11-12. Fields from the Inspector in geo-module.tsx (Claude Code · Opus 5.5 · 2026-11-10).
 */
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import {
  useGeoLocationChoices,
  geoPlaceLabel,
  useGeoBasis,
  type GeoHome,
  type GeoPath,
  type GeoPoint,
  type GeoQueryRow,
} from "@/lib/geo-client";
import { ACTIVITY_COLOR, ALIGNMENT_COLORS, GPS_POINT_COLOR, type GeoSelection } from "./geo-colors";
import { homePoint } from "./geo-scope";
import { useBrowserSearchParams } from "@/lib/router-compat";
import { columnValue, GEO_TABLE_SPECS } from "./geo-view-specs";

import { GeoVerifiedLocation, type GeoVerifiedRecord, type GeoVerifiedOriginOption } from "./geo-verified-location";
import { GeoProviderDetails } from "./geo-provider-details";

const PAGE = 100;
const has = <T,>(v: T | null | undefined): v is T => v !== null && v !== undefined && v !== "";
type Kind = "visit" | "activity" | "path" | "point" | "gap";
/** One row of the list: its kind, the record it selects on the map (none for a gap), its start, and the record's fields. */
export interface GeoListRow {
  key: string;
  kind: Kind;
  ref: string | null;
  start_et: string;
  row: Record<string, unknown>;
  activity?: GeoListRow;
}
const KIND_LABEL: Record<Kind, string> = {
  visit: "Visit",
  activity: "Activity",
  path: "GPS path",
  point: "GPS point",
  gap: "Gap",
};
const DOT: Record<Kind, string> = {
  visit: "#5AA8F7",
  activity: ACTIVITY_COLOR,
  path: "#9AA1A9",
  point: GPS_POINT_COLOR,
  gap: "transparent",
};

/** A coordinate as "lat, lng" text (Google order), with a copy button. Inputs: lat and lng in degrees. */
export function Coords({ lat, lng }: { lat: number; lng: number }) {
  const text = `${lat}, ${lng}`;
  return (
    <span className="pw-geo-coords">
      <span className="pw-geo-mono">{text}</span>
      <button
        type="button"
        className="pw-geo-btn pw-geo-icon pw-geo-icon--small"
        title="Copy coordinates"
        aria-label={`Copy ${text}`}
        onClick={(e) => {
          e.stopPropagation();
          void navigator.clipboard?.writeText(text).catch(() => undefined);
        }}
      >
        ⧉
      </button>
    </span>
  );
}
/** A link that opens in a new tab, or a dash. */
const link = (label: string, href?: string | null) =>
  href ? (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {label}
    </a>
  ) : (
    "—"
  );
/** [lng, lat] (the API's order) as a Coords element. */
const lngLat = (c: unknown): ReactNode =>
  Array.isArray(c) && c.length >= 2 ? <Coords lat={Number(c[1])} lng={Number(c[0])} /> : "—";
/** The lat/lng a Google Maps link points at, or null. */
function fromMapLink(href: unknown): [number, number] | null {
  const m = typeof href === "string" ? /query=(-?[\d.]+),(-?[\d.]+)/.exec(href) : null;
  return m ? [Number(m[1]), Number(m[2])] : null;
}
/** The street part of an address ("4024 Davison Rd"), and the rest ("Burton, MI 48509 US"). */
const street = (address: unknown) =>
  String(address ?? "")
    .split(",")[0]
    .trim();
const cityOf = (address: unknown) =>
  String(address ?? "")
    .split(", ")
    .slice(1)
    .join(", ");
/** A Google type as words ("IN_PASSENGER_VEHICLE" becomes "in passenger vehicle"). */
const words = (v: unknown) =>
  String(v ?? "")
    .replaceAll("_", " ")
    .toLowerCase();

type Fields = Array<[string, ReactNode]>;
/** A start and end as one line: the date once when both fall on the same day ("2024-05-01 11:28:00 – 11:59:00 ET"). */
const span = (a: string, b: string) => `${a} – ${a.slice(0, 10) === b.slice(0, 10) ? b.slice(11) : b} ET`;
/** The fields whose values may run onto more lines; every other value stays on one line. */
const WRAPS = new Set(["Note", "Address", "At home", "Method", "From", "To"]);
/** Every field of a path, with its first and last point and its alignment with activities. */
function pathFields(p: GeoPath): Fields {
  return [
    ["Path", span(p.start_et, p.end_et)],
    ["Duration", p.duration_hm],
    ["Points", String(p.point_count)],
    ["Miles", String(p.distance_mi)],
    ["First point", lngLat(p.points[0])],
    ["Last point", lngLat(p.points[p.points.length - 1])],
    ["Alignment", words(p.alignment) || "—"],
    ["Noise points", String(p.noise_points ?? 0)],
    ["ID", p.code ?? "—"],
    ["Note", "One Google array; no travel is implied between sparse points."],
    ["Record", p.id],
  ];
}
/** Every field of one record, by kind (the old inspector's fields, plus coordinates). An event row (the list in a window of
 * 92 days or less) shows every column of the events table that has a value. */
function recordFields(item: GeoListRow, path: GeoPath | undefined, dual: boolean): Fields {
  const row = item.row;
  if (item.kind === "path" && path) return pathFields(path);
  if (item.kind === "point") {
    const p = row as unknown as GeoPoint;
    return [
      ["Path record", p.path],
      ["Duplicate of", p.duplicate_of ?? "—"],
      ["Point", `${p.time_et} ET`],
      ["ID", p.code ?? "—"],
      ["Noise", p.noise ? (p.noise_reason ?? "yes") : "no"],
      ...(dual
        ? ([
            ["Twin record", p.twin_of ?? "—"],
            ["Twin (both phones)", has(p.twin_m) ? `${p.twin_m} m from the previous fix` : "no"],
            ["Flip (other phone)", p.flip ? "yes" : "no"],
          ] as Fields)
        : []),
      ["Address", p.address ?? "—"],
      ["Place name", p.place_name ?? "—"],
      ["Coordinates", <Coords key="coordinates" lat={p.lat} lng={p.lng} />],
      ["Maps link", link("Google Maps", p.map_link)],
      ["Since previous", p.gap_prev_hm ?? "—"],
      ["Step", has(p.step_mi) ? `${p.step_mi} mi` : "—"],
      ["Radar match", p.radar_match ?? "—"],
      ["To Radar request", has(p.radar_request_m) ? `${p.radar_request_m} m` : "—"],
      ["To Radar answer", has(p.radar_answer_m) ? `${p.radar_answer_m} m` : "—"],
      ["Record", p.id],
    ];
  }
  if (item.kind === "visit" && !("kind" in row)) {
    const v = row as unknown as GeoQueryRow;
    return [
      ["Visit", span(v.start_et, v.end_et)],
      ["Stay", v.duration_hm],
      ["Type (Google)", v.type],
      ["Address", v.address ?? "—"],
      ["Place name", v.place_name ?? "—"],
      ["Google place", v.google_place_name ?? "—"],
      ["Google address", v.google_address ?? "Not supplied in this view"],
      ["Radar match", v.radar_match ?? "Not supplied in this view"],
      ["Coordinates", <Coords key="coordinates" lat={v.lat} lng={v.lng} />],
      ["Google place link", link("Open Google place", v.google_place_url)],
      ["Maps link", link("Google Maps", v.map_link)],
      ["Overnight", v.overnight ? "yes" : "no"],
      ["Late night", v.late ? "yes" : "no"],
      [
        "At home",
        v.at_home
          ? `yes (${v.home_address})`
          : v.home_address
            ? `no, ${v.home_distance_mi} mi from ${v.home_address}`
            : "no home in effect",
      ],
      ["Method", "Source-supplied visit (Google Timeline); not inferred"],
      ["Record", v.id],
    ];
  }
  const at =
    has(row.lat) && has(row.lng) ? ([Number(row.lat), Number(row.lng)] as [number, number]) : fromMapLink(row.map_link);
  const from = fromMapLink(row.from_map_link);
  const cols = GEO_TABLE_SPECS.events.columns.filter(
    (c) => (dual || !("dual" in c && c.dual)) && !("link" in c && c.link)
  );
  return [
    ...cols
      .map((c) => [c.title, columnValue(c, row)] as [string, unknown])
      .filter(([, v]) => has(v))
      .map(([k, v]) => [k, String(v)] as [string, ReactNode]),
    ...(from
      ? ([
          ["From coordinates", <Coords key="from-coordinates" lat={from[0]} lng={from[1]} />],
          ["From map", link("Google Maps", row.from_map_link as string | null)],
        ] as Fields)
      : []),
    ...(at
      ? ([
          [
            item.kind === "activity" ? "To coordinates" : "Coordinates",
            <Coords key="coordinates" lat={at[0]} lng={at[1]} />,
          ],
        ] as Fields)
      : []),
    ["Maps link", link("Google Maps", row.map_link as string | null)],
    ...(item.ref ? ([["Record", item.ref]] as Fields) : []),
  ];
}
/** One line for a row: time, name, the muted text beside it, and its length. `betweenVisits` is true when the list also
 * shows visits: an activity then sits between the place it left and the place it reached, so its row gives only the type
 * and miles (the from → to text did not fit the list and repeated the rows around it; owner 2026-11-12 "figure out best
 * fix"). With visits not drawn, the activity row leads with from → to. The whole text is the row's hover title. */
function summary(
  item: GeoListRow,
  path: GeoPath | undefined,
  betweenVisits: boolean
): { time: string; name: string; sub: string; length: string; travel?: string; full?: string } {
  const row = item.row,
    s = item.start_et,
    e = String(row.end_et ?? "");
  const time = e && e.slice(11, 16) !== s.slice(11, 16) ? `${s.slice(11, 16)} – ${e.slice(11, 16)}` : s.slice(11, 16);
  const length = String(row.duration_hm ?? "");
  const distance = path?.distance_mi ?? row.distance_mi;
  const miles = has(distance) ? `${String(distance)} mi` : "";
  const travel = [length || path?.duration_hm, miles].filter(Boolean).join(" · ");
  if (item.kind === "activity") {
    const a = street(row.from_address ?? row.from_place ?? row.start_address ?? row.start_place_name),
      b = street(row.address ?? row.place_name ?? row.end_address ?? row.end_place_name);
    const how = words(row.type ?? row.raw_type).replace(/^in /, "") || "activity",
      route = a || b ? `${a || "?"} → ${b || "?"}` : "";
    return betweenVisits || !route
      ? { time, name: how, sub: "", length, travel, full: route ? `${how} · ${route}` : how }
      : { time, name: route, sub: how, length, travel };
  }
  if (item.kind === "path") {
    const n = path?.point_count ?? Number(row.points ?? row.point_count ?? 0);
    return {
      time,
      name: `${n.toLocaleString()} ${n === 1 ? "point" : "points"}`,
      sub: words(path?.alignment ?? row.alignment),
      length,
      travel,
    };
  }
  if (item.kind === "gap") return { time, name: "No data", sub: row.gap_moved ? `moved ${miles}` : "", length };
  if (item.kind === "point")
    return {
      time,
      name: street(row.address) || String(row.place_name ?? row.code ?? "Point"),
      sub: cityOf(row.address),
      length: String(row.gap_prev_hm ?? ""),
    };
  const st = street(row.address),
    named = geoPlaceLabel(row);
  const name = st || named || "—";
  return { time, name, sub: named && named !== name ? named : cityOf(row.address), length };
}
const DAY_NAME = new Intl.DateTimeFormat("en-US", {
  weekday: "long",
  month: "short",
  day: "numeric",
  year: "numeric",
  timeZone: "UTC",
});

/** The home bases, before anything is drawn: address, dates and "lat, lng"; a click flies the map there. */
function HomeList({ homes, onFocus }: { homes: GeoHome[]; onFocus: (lngLat: [number, number]) => void }) {
  return (
    <>
      <div className="pw-geo-side-head">
        <h3>Home bases</h3>
      </div>
      <div className="pw-geo-side-list">
        {homes.map((h) => {
          const p = homePoint(h);
          return (
            <div
              key={h.id}
              className="pw-geo-rec pw-geo-rec--home"
              role="button"
              tabIndex={0}
              onClick={() => p && onFocus(p)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && p) onFocus(p);
              }}
            >
              <span className="pw-geo-pin" aria-hidden="true">
                ⌂
              </span>
              <span className="pw-geo-rec-name">{h.address}</span>
              <span className="pw-geo-rec-sub">
                {h.start_date} – {h.end_date ?? "now"}
                {p ? (
                  <>
                    {" "}
                    · <Coords lat={p[1]} lng={p[0]} />
                  </>
                ) : null}
              </span>
            </div>
          );
        })}
      </div>
    </>
  );
}
/** Match actual point records to path-array occurrences without collapsing equal timestamps or reusing a record.
 * Inputs: the original ordered path arrays and loaded point metadata. Output: one optional real record per source occurrence.
 * Effects: none; missing metadata stays missing rather than creating a point identity. */
function pathPointRecords(path: GeoPath, points: GeoPoint[]): Array<GeoPoint | undefined> {
  if (path.point_record_ids?.length === path.points.length) {
    const byId = new Map(points.map((point) => [point.id, point]));
    return path.point_record_ids.map((id) => byId.get(id));
  }
  const key = (time: string, lng: number, lat: number) => JSON.stringify([time, lng, lat]);
  const queues = new Map<string, GeoPoint[]>();
  const seen = new Set<string>();
  for (const point of points) {
    if (point.path !== path.id || seen.has(point.id)) continue;
    seen.add(point.id);
    const id = key(point.time_et, point.lng, point.lat),
      queue = queues.get(id) ?? [];
    queue.push(point);
    queues.set(id, queue);
  }
  return path.points.map((coordinate, index) =>
    queues.get(key(path.point_times_et[index] ?? "", coordinate[0], coordinate[1]))?.shift()
  );
}

/** The original path's point occurrences in array order. A matched row selects its real metadata; an unmatched row
 * focuses only its source coordinate and explicitly states metadata is unavailable. No reads or invented records. */
function PathPoints({
  path,
  points,
  onFocus,
  onSelect,
  selecting,
  selectedIds,
  onToggle,
}: {
  selecting?: boolean;
  selectedIds: string[];
  onToggle: (id: string) => void;
  path: GeoPath;
  points: GeoPoint[];
  onFocus: (lngLat: [number, number]) => void;
  onSelect: (selection: GeoSelection) => void;
}) {
  const matched = useMemo(() => pathPointRecords(path, points), [path, points]);
  const fix = useBrowserSearchParams().get("g_fix");
  const prefix = `path:${path.id}:`;
  const rawIndex = fix?.startsWith(prefix) ? fix.slice(prefix.length) : undefined;
  const index = rawIndex && /^\d+$/.test(rawIndex) ? Number(rawIndex) : null;
  const linkedPoint = index === null ? undefined : path.points[index];
  const linkedLng = linkedPoint?.[0],
    linkedLat = linkedPoint?.[1];
  const [pointOverride, setPointOverride] = useState<{ link: string | null; index: number } | null>(null);
  useEffect(() => {
    if (linkedLng !== undefined && linkedLat !== undefined) onFocus([linkedLng, linkedLat]);
  }, [linkedLng, linkedLat, onFocus]);
  // The path's records can arrive after the inspector mounts. Resolve its linked point as the path loads.
  const focusedIndex = pointOverride && pointOverride.link === fix ? pointOverride.index : linkedPoint ? index : null;
  const current = focusedIndex === null ? null : Math.min(focusedIndex, path.points.length - 1);
  const focusPoint = (index: number) => {
    const coordinate = path.points[index];
    if (!coordinate) return;
    setPointOverride({ link: fix, index });
    onFocus([coordinate[0], coordinate[1]]);
  };
  return (
    <div className="pw-geo-pathpoints" role="group" aria-label="Points in this path">
      <h4 className="pw-geo-points-title">GPS points · {path.points.length.toLocaleString()}</h4>
      {path.points.length > 0 && (
        <div className="pw-geo-track-stepper" role="group" aria-label="Follow recorded track">
          <button
            type="button"
            className="pw-geo-btn"
            disabled={current === null || current < 1}
            onClick={() => focusPoint((current ?? 0) - 1)}
          >
            Previous point
          </button>
          <button
            type="button"
            className="pw-geo-btn"
            disabled={current === path.points.length - 1}
            onClick={() => focusPoint((current ?? -1) + 1)}
          >
            {current === null ? "Start track" : "Next point"}
          </button>
          {path.points.length > 1 && (
            <input
              type="range"
              aria-label="Track point"
              min={1}
              max={path.points.length}
              value={(current ?? 0) + 1}
              onChange={(event) => focusPoint(Number(event.target.value) - 1)}
            />
          )}
          {current !== null && (
            <span role="status">
              Point {current + 1} of {path.points.length} {path.point_times_et[current]?.slice(11, 19) || ""}
            </span>
          )}
        </div>
      )}
      {path.points.map((c, i) => {
        const t = path.point_times_et[i] ?? "",
          known = matched[i];
        const select = () => {
          if (known) onSelect({ kind: "point", id: known.id });
          focusPoint(i);
        };
        return (
          <div
            key={`${path.id}:${i}`}
            className="pw-geo-pathpoint"
            role="button"
            tabIndex={0}
            aria-current={current === i ? "step" : undefined}
            aria-label={`Point ${i + 1}, ${t}${known ? ", open point details" : ", focus coordinate; metadata unavailable"}`}
            onClick={select}
            onKeyDown={(e) => {
              if ((e.key === "Enter" || e.key === " ") && e.target === e.currentTarget) {
                e.preventDefault();
                select();
              }
            }}
          >
            {selecting && known ? (
              <input
                type="checkbox"
                aria-label={`Select point ${i + 1} for correction`}
                checked={selectedIds.includes(known.id)}
                onClick={(event) => event.stopPropagation()}
                onChange={() => onToggle(known.id)}
              />
            ) : null}
            <span className="pw-geo-rec-time">{t.slice(11, 19)}</span>
            <Coords lat={c[1]} lng={c[0]} />
            <span className="pw-geo-rec-sub">
              {[known?.address, path.point_noise?.[i] ? "noise" : "", !known ? "Point metadata unavailable" : ""]
                .filter(Boolean)
                .join(" · ")}
            </span>
          </div>
        );
      })}
    </div>
  );
}

/** The record list: home bases until records are drawn, then everything drawn in time order by day, one page at a time. */
export function GeoRecords({
  sha,
  drawn,
  homes,
  rows,
  paths,
  points,
  loading,
  selection,
  trackComparison,
  onSelect,
  onFocus,
  dual,
}: {
  sha: string;
  drawn: boolean;
  homes: GeoHome[];
  rows: GeoListRow[];
  paths: GeoPath[];
  points: GeoPoint[];
  loading: boolean;
  selection: GeoSelection;
  trackComparison?: ReactNode;
  onSelect: (selection: GeoSelection) => void;
  onFocus: (lngLat: [number, number]) => void;
  dual: boolean;
}) {
  const basis = useGeoBasis();
  const locationChoices = useGeoLocationChoices(sha, "recorded");
  const [bulkSelectionMode, setBulkSelectionMode] = useState(false);
  const [bulkIds, setBulkIds] = useState<string[]>([]);
  const bulkRecords = useMemo<GeoVerifiedRecord[]>(() => {
    const actual = new Map<string, GeoVerifiedRecord>();
    for (const item of rows)
      if (item.ref && (item.kind === "visit" || item.kind === "point"))
        actual.set(item.ref, { sha, kind: item.kind, id: item.ref });
    for (const point of points) actual.set(point.id, { sha, kind: "point", id: point.id });
    return bulkIds.flatMap((id) => (actual.has(id) ? [actual.get(id)!] : []));
  }, [rows, points, bulkIds, sha]);
  const originCandidates = useMemo(() => {
    const actual = new Map<string, GeoVerifiedOriginOption>(
      (locationChoices.data ?? [])
        .filter((place) => place.first_record)
        .map((place) => [
          place.first_record!,
          {
            sha,
            kind: "visit" as const,
            id: place.first_record!,
            label: geoPlaceLabel(place),
            address: place.address ?? undefined,
            point:
              typeof place.lng === "number" && typeof place.lat === "number"
                ? ([place.lng, place.lat] as [number, number])
                : undefined,
            start_et: undefined as string | undefined,
          },
        ])
    );
    for (const item of rows)
      if (item.kind === "visit" && item.ref && !actual.has(item.ref))
        actual.set(item.ref, {
          sha,
          kind: "visit",
          id: item.ref,
          label: String(item.row.address ?? item.row.place_name ?? item.row.google_place ?? item.ref),
          address: typeof item.row.address === "string" ? item.row.address : undefined,
          point:
            typeof item.row.lng === "number" && typeof item.row.lat === "number"
              ? [item.row.lng, item.row.lat]
              : undefined,
          start_et: item.start_et,
        });
    return [...actual.values()];
  }, [rows, sha, locationChoices.data]);
  const toggleBulk = (id: string) =>
    setBulkIds((current) => (current.includes(id) ? current.filter((value) => value !== id) : [...current, id]));
  const [openLocal, setOpenLocal] = useState<string | null>(null);
  const selectedPoint = useMemo(
    () => (selection?.kind === "point" ? points.find((p) => p.id === selection.id) : undefined),
    [selection, points]
  );
  const directRow = selection && rows.find((row) => row.ref === selection.id || row.activity?.ref === selection.id);
  const selectedPath = selectedPoint && rows.find((row) => row.kind === "path" && row.ref === selectedPoint.path);
  const selectedKey = (directRow || selectedPath || undefined)?.key ?? null;
  const openKey = selectedKey ?? openLocal;
  const localSelection = useRef<string | null>(null);
  const revealedSelection = useRef<string | null>(null);
  const selectFromList = (next: GeoSelection) => {
    localSelection.current = next?.id ?? null;
    onSelect(next);
  };
  const [wanted, setPage] = useState(0);
  const listRef = useRef<HTMLDivElement>(null);
  const clickedRow = useRef<{ element: HTMLElement; offset: number } | null>(null);
  useLayoutEffect(() => {
    // Closing the prior record can remove many point rows above the new selection.
    const saved = clickedRow.current;
    const list = listRef.current;
    if (!saved || !list) return;
    clickedRow.current = null;
    const top = saved.element.getBoundingClientRect().top - list.getBoundingClientRect().top;
    list.scrollTop += top - saved.offset;
  }, [openKey]);
  const [previousList, setPreviousList] = useState<{ page: number; top: number } | null>(null);
  const restoringTop = useRef<number | null>(null);
  const pages = Math.max(1, Math.ceil(rows.length / PAGE));
  const page = Math.min(wanted, pages - 1);
  const selectedId = selection?.id;
  useEffect(() => {
    if (!selectedId) {
      revealedSelection.current = null;
      return;
    }
    if (revealedSelection.current === selectedId || (!selectedKey && !selectedPoint)) return;
    if (localSelection.current === selectedId) {
      localSelection.current = null;
      revealedSelection.current = selectedId;
      return;
    }
    const list = listRef.current;
    if (!list) return;
    const index = rows.findIndex((row) => row.key === selectedKey);
    if (index >= 0 && Math.floor(index / PAGE) !== page) {
      setPreviousList((previous) => previous ?? { page, top: list.scrollTop });
      setPage(Math.floor(index / PAGE));
      return;
    }
    const target = list.querySelector(selectedKey ? ".pw-geo-rec[aria-expanded='true']" : "[data-geo-selected-point]");
    if (!target) return;
    const viewport = list.getBoundingClientRect();
    const bounds = target.getBoundingClientRect();
    if (bounds.top < viewport.top || bounds.bottom > viewport.bottom) {
      setPreviousList((previous) => previous ?? { page, top: list.scrollTop });
      list.scrollTop += bounds.top - viewport.top;
    }
    revealedSelection.current = selectedId;
  }, [page, rows, selectedId, selectedKey, selectedPoint]);
  useEffect(() => {
    if (restoringTop.current !== null && listRef.current) {
      listRef.current.scrollTop = restoringTop.current;
      restoringTop.current = null;
    }
  }, [page, previousList]);
  const goToPage = (next: number) => {
    if (listRef.current) listRef.current.scrollTop = 0;
    setPage(next);
  };
  const shown = rows.slice(page * PAGE, page * PAGE + PAGE);
  const perDay = useMemo(() => {
    const m = new Map<string, number>();
    for (const r of rows) {
      const d = r.start_et.slice(0, 10);
      m.set(d, (m.get(d) ?? 0) + 1);
    }
    return m;
  }, [rows]);
  const pathByKey = useMemo(
    () => new Map(paths.flatMap((p) => [[p.id, p], ...(p.code ? [[p.code, p]] : [])] as Array<[string, GeoPath]>)),
    [paths]
  );
  if (!drawn && !selectedPoint)
    return (
      <aside className="pw-geo-side" aria-label="Home bases">
        <HomeList homes={homes} onFocus={onFocus} />
      </aside>
    );
  const selectedPointDetail = selectedPoint ? (
    <section key="point-detail" data-geo-selected-point aria-label="Selected GPS point">
      <div className="pw-geo-side-head">
        <h3>Selected GPS point</h3>
        {pathByKey.has(selectedPoint.path) ? (
          <button
            type="button"
            className="pw-geo-btn"
            onClick={() => selectFromList({ kind: "path", id: selectedPoint.path })}
          >
            Back to parent path
          </button>
        ) : null}
      </div>
      <dl className="pw-geo-detail">
        {recordFields(
          {
            key: selectedPoint.id,
            kind: "point",
            ref: selectedPoint.id,
            start_et: selectedPoint.time_et,
            row: selectedPoint as unknown as Record<string, unknown>,
          },
          undefined,
          dual
        ).map(([k, v]) => (
          <div key={k} className={WRAPS.has(k) ? "pw-geo-wrap" : undefined}>
            <dt>{k}</dt>
            <dd title={typeof v === "string" ? v : undefined}>{v}</dd>
          </div>
        ))}
      </dl>
      <GeoVerifiedLocation
        record={{ sha, kind: "point", id: selectedPoint.id }}
        selectedRecords={bulkRecords}
        recordedOriginCandidates={originCandidates}
        onSaved={basis.onSaved}
      />
      <GeoProviderDetails sha={sha} kind="point" id={selectedPoint.id} />
    </section>
  ) : null;
  const items: ReactNode[] = [];
  const hasVisits = rows.some((r) => r.kind === "visit");
  let day = "";
  for (const item of shown) {
    const d = item.start_et.slice(0, 10);
    if (d !== day) {
      day = d;
      items.push(
        <div key={`d-${d}`} className="pw-geo-day">
          {d ? DAY_NAME.format(new Date(`${d}T12:00:00Z`)) : "—"} · {(perDay.get(d) ?? 0).toLocaleString()}
        </div>
      );
    }
    const path =
      item.kind === "path" ? (pathByKey.get(item.ref ?? "") ?? pathByKey.get(String(item.row.code ?? ""))) : undefined;
    const s = summary(item, path, hasVisits),
      open = openKey === item.key;
    const dot = item.kind === "path" ? (ALIGNMENT_COLORS[String(path?.alignment ?? "")] ?? DOT.path) : DOT[item.kind];
    const toggle = (element: HTMLElement) => {
      const list = listRef.current;
      if (list) {
        clickedRow.current = {
          element,
          offset: element.getBoundingClientRect().top - list.getBoundingClientRect().top,
        };
      }
      if (item.ref && item.kind !== "gap") {
        setOpenLocal(null);
        selectFromList(open ? null : { kind: item.kind, id: item.ref });
      } else {
        if (selection) selectFromList(null);
        setOpenLocal(open ? null : item.key);
      }
    };
    if (bulkSelectionMode && item.ref && (item.kind === "visit" || item.kind === "point"))
      items.push(
        <label key={`select-${item.key}`} className="pw-geo-verified-select">
          <input type="checkbox" checked={bulkIds.includes(item.ref)} onChange={() => toggleBulk(item.ref!)} />
          Select {item.kind} for bulk assignment · {item.start_et}
        </label>
      );
    items.push(
      <div
        key={item.key}
        role="button"
        tabIndex={0}
        className={`pw-geo-rec pw-geo-rec--${item.kind}`}
        aria-expanded={open}
        onClick={(e) => toggle(e.currentTarget)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && e.target === e.currentTarget) toggle(e.currentTarget);
        }}
      >
        <span className="pw-geo-rec-time">{s.time}</span>
        <i className="pw-geo-dot" style={{ background: dot }} aria-hidden="true" />
        <span className="pw-geo-rec-name" title={s.full ?? [s.name, s.sub].filter(Boolean).join(" · ")}>
          <span className="pw-geo-rec-kind">
            {item.kind === "path" && item.activity ? "Trip · GPS path" : KIND_LABEL[item.kind]}
          </span>
          {s.name}
          {item.activity ? (
            <span className="pw-geo-rec-sub">{summary(item.activity, undefined, hasVisits).name}</span>
          ) : null}
          {s.sub ? <span className="pw-geo-rec-sub">{s.sub}</span> : null}
          {s.travel === undefined && s.length ? (
            <span className="pw-geo-rec-sub">
              {item.kind === "point" ? `Since prior point: ${s.length}` : s.length}
            </span>
          ) : null}
        </span>
        <span className="pw-geo-rec-len">{s.travel}</span>
      </div>
    );
    if (open) {
      if (path) {
        if (trackComparison) items.push(<div key={`compare-${item.key}`}>{trackComparison}</div>);
        items.push(
          <PathPoints
            selecting={bulkSelectionMode}
            selectedIds={bulkIds}
            onToggle={toggleBulk}
            key={`p-${item.key}`}
            path={path}
            points={points}
            onFocus={onFocus}
            onSelect={selectFromList}
          />
        );
      }
      if (selectedPath?.key === item.key && !directRow) items.push(selectedPointDetail);
      items.push(
        <dl key={`x-${item.key}`} className="pw-geo-detail">
          {recordFields(item, path, dual).map(([k, v]) => (
            <div key={k} className={WRAPS.has(k) ? "pw-geo-wrap" : undefined}>
              <dt>{k}</dt>
              <dd title={typeof v === "string" ? v : undefined}>{v}</dd>
            </div>
          ))}
        </dl>
      );
      const activityRef = item.activity?.ref;
      if (item.activity && activityRef) {
        const activity = item.activity;
        items.push(
          <details key={`a-${item.key}`} className="pw-geo-record-section">
            <summary>Aligned activity details</summary>
            <dl className="pw-geo-detail">
              {recordFields(activity, undefined, dual).map(([label, value]) => (
                <div key={label} className={WRAPS.has(label) ? "pw-geo-wrap" : undefined}>
                  <dt>{label}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
            <GeoVerifiedLocation
              record={{ sha, kind: "activity", id: activityRef }}
              selectedRecords={bulkRecords}
              recordedOriginCandidates={originCandidates}
              onSaved={basis.onSaved}
            />
            <GeoProviderDetails sha={sha} kind="activity" id={activityRef} />
          </details>
        );
      }
      if (item.kind === "point" && selectedPoint && pathByKey.has(selectedPoint.path))
        items.push(
          <button
            key={`back-${item.key}`}
            type="button"
            className="pw-geo-btn"
            onClick={() => onSelect({ kind: "path", id: selectedPoint.path })}
          >
            Back to parent path
          </button>
        );
      if (item.ref && item.kind !== "gap")
        items.push(
          <GeoVerifiedLocation
            key={`verified-${item.key}`}
            record={{ sha, kind: item.kind, id: item.ref }}
            selectedRecords={bulkRecords}
            recordedOriginCandidates={originCandidates}
            onSaved={basis.onSaved}
          />
        );
      if (item.ref && item.kind !== "gap")
        items.push(<GeoProviderDetails key={`provider-${item.key}`} sha={sha} kind={item.kind} id={item.ref} />);
    }
  }
  return (
    <aside className="pw-geo-side" aria-label="Records">
      <div className="pw-geo-side-head">
        <button
          type="button"
          className="pw-geo-btn"
          aria-pressed={bulkSelectionMode}
          onClick={() => {
            setBulkSelectionMode((value) => !value);
            setBulkIds([]);
          }}
        >
          {bulkSelectionMode ? "Finish selecting" : "Select records for correction"}
        </button>
        {bulkRecords.length ? (
          <div className="pw-geo-row">
            <span>{bulkRecords.length} explicitly selected</span>
            <button className="pw-geo-btn" onClick={() => setBulkIds([])}>
              Clear selection
            </button>
          </div>
        ) : null}
        {previousList ? (
          <button
            type="button"
            className="pw-geo-btn"
            onClick={() => {
              restoringTop.current = previousList.top;
              setPage(previousList.page);
              setPreviousList(null);
            }}
          >
            Back to previous list position
          </button>
        ) : null}
        <div className="pw-geo-row">
          <h3>Records</h3>
          <span className="pw-geo-grow" />
          <span className="pw-geo-muted">
            {rows.length
              ? `${(page * PAGE + 1).toLocaleString()} – ${Math.min(rows.length, page * PAGE + PAGE).toLocaleString()} of ${rows.length.toLocaleString()}`
              : loading
                ? "Reading…"
                : "None"}
          </span>
          <button
            type="button"
            className="pw-geo-btn pw-geo-icon"
            aria-label="Previous page"
            disabled={page === 0}
            onClick={() => goToPage(page - 1)}
          >
            ‹
          </button>
          <button
            type="button"
            className="pw-geo-btn pw-geo-icon"
            aria-label="Next page"
            disabled={page >= pages - 1}
            onClick={() => goToPage(page + 1)}
          >
            ›
          </button>
        </div>
      </div>
      <div className="pw-geo-record-columns">
        <span>Time (ET)</span>
        <span>Record</span>
        <span>Travel summary</span>
      </div>
      <div className="pw-geo-side-list" ref={listRef}>
        {!directRow && !selectedPath ? selectedPointDetail : null}
        {items.length ? items : <p className="pw-geo-empty">{loading ? "Reading…" : "No records in this range"}</p>}
      </div>
    </aside>
  );
}
