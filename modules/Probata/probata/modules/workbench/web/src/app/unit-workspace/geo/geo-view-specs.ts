/** Geo Data view specs: every table and tab of the page, declared once as plain data (no functions, no JSX), so the
 * page, a CSV, and a report all read the same definition instead of each hard-coding its own column list.
 * A column names the row field it shows; a table names where its rows come from; a tab names what draws it.
 * Inputs: none. Output: GEO_TABLE_SPECS, GEO_TAB_SPECS, MAP_TABLES and columnValue (the one accessor). Effects: none.
 * The map and the two chart sets are named renderers that point at their components; they are not spec-driven.
 * Byline: Claude Code · Fable 5.2 · 2026-11-10. Owner 15:39: nothing hard-coded into a single screen or report.
 * Six views (Map, Tables, Charts, Analysis, Review, Reports) group the tabs: Claude Code · Opus 5.5 · 2026-11-12, owner-approved
 * redesign rev 3 (vestigia/docs/design/2026-11-11-geo-data-redesign-mockup.html). A tab id is still the URL's g_tab, so old links work.
 */
import type { GeoScope } from "@/lib/geo-client";

/** One column: `field` is the row field shown (`fields` = the first one that has a value); `format: "yes"` shows a
 * true value as "yes"; `format: "json"` shows an object as JSON; a link column shows `text` and opens the URL in `link`;
 * a `dual` column belongs to the two-phone logic and shows only while that switch is on. */
export interface ColumnSpec {
  id: string;
  title: string;
  width: number;
  grow?: number;
  field?: string;
  fields?: string[];
  format?: "yes" | "json" | "latlng";
  text?: string;
  link?: string;
  dual?: boolean;
}

/** Where a table's rows come from. `scope` = visits in the scope (fn::geo_query), with extra scope filters; `places` =
 * that query's top places; `window` = one record type inside the scope's dates; `events` = everything in the dates, flat;
 * `locations` = the whole-record place statistics; `part` = a named read of the source; `read` = a stored read function
 * called by name with the scope's dates (`rowsKey` = where its rows are, `id` = the fields that identify a row, `edge` =
 * narrowed to the trip edge in the view). */
export type RowSource =
  | { kind: "scope"; extra?: Partial<GeoScope> }
  | { kind: "places" }
  | { kind: "window"; part: "activities" | "paths" | "points"; limit: number; hideNoise?: boolean }
  | { kind: "events"; limit: number }
  | { kind: "locations" }
  | { kind: "read"; name: string; rowsKey?: string; id: string[]; edge?: boolean; options?: Record<string, unknown> }
  | { kind: "part"; part: string };

/** One table. `file` is its CSV name ({start} and {end} are the scope's dates); `select` is the kind of record a row is. */
export interface TableSpec {
  button?: string;
  label: string;
  labelNoiseHidden?: string;
  file: string;
  select?: "visit" | "activity" | "path" | "point";
  source: RowSource;
  columns: ColumnSpec[];
}

const col = (id: string, title: string, width: number, field: string, more: Partial<ColumnSpec> = {}): ColumnSpec => ({
  id,
  title,
  width,
  field,
  ...more,
});
const yes = (id: string, title: string, width: number, field: string): ColumnSpec => ({
  id,
  title,
  width,
  field,
  format: "yes",
});
const open = (id: string, title: string, width: number, link: string, text = "Open map"): ColumnSpec => ({
  id,
  title,
  width,
  text,
  link,
});

const VISIT_COLUMNS: ColumnSpec[] = [
  col("start", "Start (ET)", 160, "start_et"),
  col("end", "End (ET)", 160, "end_et"),
  col("dur", "Stay", 85, "duration_hm"),
  col("wd", "Weekday", 95, "weekday"),
  col("addr", "Address", 260, "address", { grow: 1 }),
  col("gname", "Google place", 200, "google_place_name"),
  col("pname", "Place name", 160, "place_name"),
  col("type", "Type", 120, "type"),
  yes("night", "Overnight", 85, "overnight"),
  yes("late", "Late night", 85, "late"),
  yes("nevent", "Night event", 95, "night_event"),
  yes("lstart", "Late start", 85, "late_start"),
  yes("home", "At home", 75, "at_home"),
  col("homemi", "Home mi", 75, "home_distance_mi"),
  open("gmap", "Google place link", 130, "google_place_url", "Google place"),
  open("map", "Maps link", 100, "map_link"),
];

export const GEO_TABLE_SPECS = {
  visits: {
    button: "Visits",
    label: "visits in scope",
    file: "visits-{start}-{end}.csv",
    select: "visit",
    source: { kind: "scope" },
    columns: VISIT_COLUMNS,
  },
  activities: {
    button: "Activities",
    label: "activities in this window",
    file: "activities-{start}-{end}.csv",
    select: "activity",
    source: { kind: "window", part: "activities", limit: 10000 },
    columns: [
      col("start", "Start (ET)", 160, "start_et"),
      col("end", "End (ET)", 160, "end_et"),
      col("dur", "Duration", 90, "duration_hm"),
      { id: "type", title: "Type", width: 150, fields: ["type", "raw_type"] },
      col("mi", "Miles", 70, "distance_mi"),
      col("fplace", "From place", 170, "start_place_name"),
      col("faddr", "From address", 250, "start_address", { grow: 1 }),
      col("tplace", "To place", 170, "end_place_name"),
      col("taddr", "To address", 250, "end_address", { grow: 1 }),
      col("pts", "Route points", 100, "route_points"),
      yes("night", "Overnight", 85, "overnight"),
      open("fmap", "From map", 95, "start_map_link"),
      open("tmap", "To map", 95, "end_map_link"),
    ],
  },
  paths: {
    button: "Paths",
    label: "paths in this window",
    file: "paths-{start}-{end}.csv",
    select: "path",
    source: { kind: "window", part: "paths", limit: 10000 },
    columns: [
      col("code", "ID", 150, "code"),
      col("start", "Start (ET)", 160, "start_et"),
      col("end", "End (ET)", 160, "end_et"),
      col("dur", "Duration", 90, "duration_hm"),
      col("pts", "Points", 70, "point_count"),
      col("noise", "Noise points", 100, "noise_points"),
      col("mi", "Miles (point to point)", 150, "distance_mi"),
      col("align", "Alignment with activities", 180, "alignment", { grow: 1 }),
    ],
  },
  points: {
    button: "Points",
    label: "points in this window",
    labelNoiseHidden: "points in this window (noise hidden)",
    file: "points-{start}-{end}.csv",
    select: "point",
    source: { kind: "window", part: "points", limit: 50000, hideNoise: true },
    columns: [
      col("code", "ID", 170, "code"),
      col("time", "Time (ET)", 160, "time_et"),
      col("addr", "Address", 260, "address", { grow: 1 }),
      col("pname", "Place name", 170, "place_name"),
      col("gap", "Since previous", 110, "gap_prev_hm"),
      col("step", "Step mi", 80, "step_mi"),
      col("noise", "Noise", 150, "noise_reason"),
      col("twin", "Twin m", 75, "twin_m", { dual: true }),
      { ...yes("flip", "Flip", 60, "flip"), dual: true },
      { id: "coords", title: "Coordinates", width: 190, fields: ["lat", "lng"], format: "latlng" },
      open("map", "Maps link", 100, "map_link"),
    ],
  },
  events: {
    button: "All records",
    label: "records in these dates, in time order",
    file: "events-{start}-{end}.csv",
    source: { kind: "events", limit: 20000 },
    columns: [
      { id: "code", title: "ID", width: 150, fields: ["code", "id"] },
      col("kind", "Kind", 75, "kind"),
      col("date", "Date", 100, "date_local"),
      col("wd", "Weekday", 95, "weekday"),
      col("start", "Start (ET)", 160, "start_et"),
      col("end", "End (ET)", 160, "end_et"),
      col("dur", "Duration", 90, "duration_hm"),
      col("fplace", "From place", 170, "from_place"),
      col("faddr", "From address", 240, "from_address"),
      col("place", "At / to place", 170, "place_name"),
      col("addr", "At / to address", 260, "address", { grow: 1 }),
      col("gname", "Google place", 190, "google_place"),
      open("map", "Maps link", 100, "map_link"),
      col("mi", "Miles", 70, "distance_mi"),
      col("type", "Type", 130, "type"),
      yes("home", "At home", 75, "at_home"),
      yes("nevent", "Night event", 95, "night_event"),
      yes("night", "Overnight", 85, "overnight"),
      yes("late", "Late night", 85, "late_night"),
      yes("lstart", "Late start", 85, "late_start"),
      col("gapnext", "Gap to next", 100, "gap_to_next_hm"),
      col("next", "Next event", 150, "next_event"),
      yes("moved", "Gap moved", 90, "gap_moved"),
      col("pts", "Points", 70, "points"),
      col("twins", "Twin points", 95, "twin_points", { dual: true }),
      col("flips", "Flip points", 90, "flip_points", { dual: true }),
      col("noisep", "Noise points", 100, "noise_points"),
    ],
  },
  places: {
    label: "places in scope (top 50 by visits)",
    file: "places-{start}-{end}.csv",
    source: { kind: "places" },
    columns: [
      col("addr", "Address", 300, "address", { grow: 1 }),
      col("gname", "Google place", 220, "google_place_name"),
      col("visits", "Visits", 80, "visits"),
      col("time", "Time", 100, "total_hm"),
      col("on", "Overnights", 95, "overnights"),
      col("ln", "Late nights", 95, "late_nights"),
      open("map", "Maps link", 100, "map_link"),
    ],
  },
  overnights: {
    label: "overnight visits in scope",
    file: "overnights.csv",
    select: "visit",
    source: { kind: "scope", extra: { overnight_only: true, limit: 5000 } },
    columns: VISIT_COLUMNS,
  },
  late: {
    label: "late-night visits in scope (starting 23:00–04:59 ET)",
    file: "late-night.csv",
    select: "visit",
    source: { kind: "scope", extra: { late_only: true, limit: 5000 } },
    columns: VISIT_COLUMNS,
  },
  locations: {
    label: "visited locations, whole record",
    file: "visited-locations.csv",
    source: { kind: "locations" },
    columns: [
      col("addr", "Address", 250, "address", { grow: 1 }),
      col("gname", "Google place", 210, "google_place_name"),
      col("type", "Type", 110, "top_type"),
      col("visits", "Visits", 70, "visits"),
      col("days", "Days", 65, "days"),
      col("first", "First visit (ET)", 160, "first_visit"),
      col("last", "Last visit (ET)", 160, "last_visit"),
      col("gap", "Longest gap days", 120, "longest_gap_days"),
      col("total", "Total time", 100, "total_hm"),
      col("avg", "Avg stay", 85, "avg_hm"),
      col("median", "Median stay", 95, "median_hm"),
      col("longest", "Longest", 85, "longest_hm"),
      col("longon", "Longest on (ET)", 160, "longest_on"),
      col("shortest", "Shortest", 80, "shortest_hm"),
      col("on", "Overnights", 90, "overnights"),
      col("onp", "Overnight %", 95, "overnight_pct"),
      col("ln", "Late nights", 90, "late_nights"),
      col("lnp", "Late-night %", 100, "late_night_pct"),
      col("wk", "Weekend %", 90, "weekend_pct"),
      col("hp", "At home %", 85, "at_home_pct"),
      col("hmi", "Avg home mi", 95, "avg_home_mi"),
      col("ea", "Earliest arrival", 115, "earliest_arrival"),
      col("la", "Latest arrival", 105, "latest_arrival"),
      col("ph", "Peak hour", 80, "peak_hour"),
      col("tw", "Top weekday", 105, "top_weekday"),
      col("dd", "DRAFT off-visit points", 150, "dd_off_visit_points", { dual: true }),
      open("gmap", "Google place link", 130, "google_place_url", "Google place"),
      open("map", "Maps link", 100, "map_link"),
    ],
  },
  trips: {
    label: "trips between places in these dates (most frequent first)",
    file: "trips-{start}-{end}.csv",
    source: { kind: "read", name: "trips", rowsKey: "rows", id: ["from_key", "to_key"], options: { limit: 2000 } },
    columns: [
      col("faddr", "From", 250, "from_address", { grow: 1 }),
      col("fplace", "From place", 180, "from_place"),
      col("taddr", "To", 250, "to_address", { grow: 1 }),
      col("tplace", "To place", 180, "to_place"),
      col("trips", "Trips", 70, "trips"),
      col("share", "% of departures", 115, "share_pct"),
      col("median", "Median time", 100, "median_hm"),
      col("avg", "Average time", 105, "avg_hm"),
      col("mi", "Miles (straight)", 110, "avg_mi"),
      col("first", "First (ET)", 160, "first_et"),
      col("last", "Last (ET)", 160, "last_et"),
      open("map", "To map", 90, "to_map_link"),
    ],
  },
  legs: {
    label: "trips on this route, in time order",
    file: "trips-on-route-{start}-{end}.csv",
    source: { kind: "read", name: "trip-legs", id: ["seq"], edge: true, options: { limit: 5000 } },
    columns: [
      col("left", "Left (ET)", 160, "depart_et"),
      col("arrived", "Arrived (ET)", 160, "arrive_et"),
      col("between", "Time between", 110, "between_hm"),
      col("mi", "Miles (straight)", 110, "miles"),
      col("faddr", "From", 250, "from_address", { grow: 1 }),
      col("fplace", "From place", 180, "from_place"),
      col("taddr", "To", 250, "to_address", { grow: 1 }),
      col("tplace", "To place", 180, "to_place"),
      open("map", "To map", 90, "to_map_link"),
    ],
  },
  review: {
    label: "open review findings",
    file: "review.csv",
    source: { kind: "part", part: "review" },
    columns: [
      col("rule", "Rule", 200, "rule"),
      col("start", "Start (ET)", 160, "start_et"),
      col("end", "End (ET)", 160, "end_et"),
      col("dur", "Duration", 90, "duration_hm"),
      col("detail", "Detail", 400, "detail", { grow: 1, format: "json" }),
    ],
  },
} satisfies Record<string, TableSpec>;
export type GeoTableId = keyof typeof GEO_TABLE_SPECS;

/** The record kinds the list beside the map offers, in order. */
export const MAP_TABLES = [
  "visits",
  "activities",
  "paths",
  "points",
  "events",
] as const satisfies readonly GeoTableId[];

/** The seven views of the page, in order. Each tab belongs to one; the view's button opens its first tab (or the tab last open). */
export const GEO_VIEWS = [
  ["map", "Map"],
  ["tables", "Tables"],
  ["summaries", "Summaries"],
  ["charts", "Charts"],
  ["analysis", "Analysis"],
  ["review", "Review"],
  ["reports", "Reports"],
] as const;
export type GeoViewId = (typeof GEO_VIEWS)[number][0];

/** One tab: `group` is the view it sits in; `render` names what draws it; a "table" tab shows `table`. `rowAction` is what a row
 * click does: "follow" opens the row's day on the map with the record selected; "instances" lists the visits at the row's
 * place (and a click on one of those follows it); "legs" lists the individual trips behind a trip-graph row. `badge` names the
 * one way the tab does not follow the filter bar ("All dates": the whole record; "Filters not applied": the dates only).
 * A `hidden` tab is not offered in its view's picker: it is reached by a row click and shown while it is open. */
export interface TabSpec {
  id: string;
  label: string;
  group: GeoViewId;
  render: "map" | "table" | "charts" | "analysis" | "dual-device" | "accuracy" | "patterns" | "flagged" | "reports";
  table?: GeoTableId;
  badge?: "All dates" | "Filters not applied";
  rowAction?: "follow" | "instances" | "legs";
  hidden?: boolean;
}
export const GEO_TAB_SPECS = [
  { id: "map", label: "Map", group: "map", render: "map" },
  { id: "events", label: "All records", group: "tables", render: "table", table: "events" },
  { id: "visits", label: "Visits", group: "tables", render: "table", table: "visits", rowAction: "follow" },
  { id: "places", label: "Places", group: "summaries", render: "table", table: "places", rowAction: "instances" },
  {
    id: "overnights",
    label: "Overnights",
    group: "summaries",
    render: "table",
    table: "overnights",
    rowAction: "follow",
  },
  { id: "late", label: "Late nights", group: "summaries", render: "table", table: "late", rowAction: "follow" },
  {
    id: "trips",
    label: "Routes",
    group: "summaries",
    render: "table",
    table: "trips",
    rowAction: "legs",
    badge: "Filters not applied",
  },
  {
    id: "legs",
    label: "Trips on a route",
    group: "summaries",
    render: "table",
    table: "legs",
    rowAction: "follow",
    hidden: true,
    badge: "Filters not applied",
  },
  { id: "activities", label: "Activities", group: "tables", render: "table", table: "activities" },
  { id: "paths", label: "Paths", group: "tables", render: "table", table: "paths" },
  { id: "points", label: "GPS points", group: "tables", render: "table", table: "points" },
  {
    id: "locations",
    label: "All visited locations",
    group: "summaries",
    render: "table",
    table: "locations",
    badge: "All dates",
  },
  { id: "charts", label: "Charts", group: "charts", render: "charts" },
  { id: "anomalies", label: "Charts", group: "charts", render: "charts", hidden: true },
  { id: "analysis", label: "Detectors", group: "analysis", render: "analysis", badge: "Filters not applied" },
  { id: "patterns", label: "Patterns", group: "analysis", render: "patterns", badge: "Filters not applied" },
  { id: "dual", label: "Second device (draft)", group: "analysis", render: "dual-device", badge: "All dates" },
  { id: "flagged", label: "Flagged", group: "review", render: "flagged", rowAction: "follow", badge: "All dates" },
  { id: "accuracy", label: "Place accuracy", group: "review", render: "accuracy", badge: "All dates" },
  {
    id: "review",
    label: "Findings",
    group: "review",
    render: "table",
    table: "review",
    rowAction: "follow",
    badge: "All dates",
  },
  { id: "reports", label: "Reports", group: "reports", render: "reports" },
] as const satisfies readonly TabSpec[];
export type GeoTabId = (typeof GEO_TAB_SPECS)[number]["id"];
/** The tab spec for an id (the map when unknown). */
export const tabSpec = (id: string): TabSpec => GEO_TAB_SPECS.find((t) => t.id === id) ?? GEO_TAB_SPECS[0];
/** The tabs a view offers in its picker, in order. */
export const tabsOf = (group: GeoViewId): TabSpec[] =>
  GEO_TAB_SPECS.filter((t) => t.group === group && !("hidden" in t && t.hidden));

/** The one accessor: what a column shows for a row. */
export function columnValue(column: ColumnSpec, row: Record<string, unknown>): string | number | null | undefined {
  if (column.text !== undefined) return column.text;
  const raw = (column.fields ?? [column.field ?? column.id])
    .map((field) => row[field])
    .find((value) => value !== null && value !== undefined);
  if (column.format === "yes") return raw ? "yes" : "";
  if (column.format === "json") return raw ? JSON.stringify(raw) : "";
  if (column.format === "latlng") {
    const [lat, lng] = (column.fields ?? []).map((field) => row[field]);
    return lat === null || lat === undefined || lng === null || lng === undefined
      ? ""
      : `${String(lat)}, ${String(lng)}`;
  }
  return raw as string | number | null | undefined;
}
