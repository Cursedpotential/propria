/** Geo Data scope state: the scope bar's choices (read from and written to the URL by geo-view-state.ts), turned into
 * the API scope (UTC window). Eastern dates become UTC with the right daylight-saving offset for that date.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10. Owner 09:58 / 10:04: configurable context for the map, tables and charts.
 */
import type { GeoHome, GeoScope } from "@/lib/geo-client";

export const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"] as const;
export const VISIT_TYPES = [
  "HOME",
  "INFERRED_HOME",
  "WORK",
  "INFERRED_WORK",
  "SEARCHED_ADDRESS",
  "ALIASED_LOCATION",
  "UNKNOWN",
] as const;

/** What the scope bar holds; dates are Eastern calendar days, the end day included. */
/** The night label a scope is narrowed to ("" = every visit). One at a time, so each label can be looked at on its own. */
export type NightLabel =
  "" | "night_event" | "overnight" | "overnight_home" | "late_night" | "late_start" | "home_unknown";
export const NIGHT_LABELS: Array<[NightLabel, string, string]> = [
  ["", "All visits", "every visit in the scope"],
  ["overnight", "Overnights (away)", "there at 03:00 or 4 h+ inside 23:00-06:00, and not at home"],
  ["overnight_home", "Overnights at home", "the same rule, at the home base"],
  ["late_night", "Late nights", "20 min+ inside 00:00-04:00"],
  ["night_event", "Night events", "any part inside 22:00-07:00, or crossing midnight"],
  ["late_start", "Late starts", "the stay starts 23:00-04:59"],
  ["home_unknown", "Home unknown", "days with no home base on file"],
];
const NIGHT_KEYS: Record<Exclude<NightLabel, "">, keyof GeoScope> = {
  night_event: "night_event_only",
  overnight: "overnight_only",
  overnight_home: "overnight_home_only",
  late_night: "late_only",
  late_start: "late_start_only",
  home_unknown: "home_unknown_only",
};
export interface ScopeState {
  start: string;
  end: string;
  bucket: "day" | "week" | "month" | "quarter" | "year";
  hourFrom: number | null;
  hourTo: number | null;
  weekdays: string[];
  locKeys: string[];
  near: { lat: number; lng: number; miles: number; label: string } | null;
  home: "any" | "only" | "exclude" | "unknown";
  types: string[];
  minMin: number | null;
  maxMin: number | null;
  overnightOnly: boolean;
  lateOnly: boolean;
  night: NightLabel;
}

export const DEFAULT_INITIAL_WINDOW_DAYS = 90;

export function defaultScope(first: string, last: string): ScopeState {
  return {
    start: first.slice(0, 10),
    end: last.slice(0, 10),
    bucket: "month",
    hourFrom: null,
    hourTo: null,
    weekdays: [],
    locKeys: [],
    near: null,
    home: "any",
    types: [],
    minMin: null,
    maxMin: null,
    overnightOnly: false,
    lateOnly: false,
    night: "",
  };
}

/** Bounded initial scope (most recent 90 days ending at `last`, clamped to `first`) so opening Geo never triggers a multi-year scan. */
export function initialWindowScope(
  first: string,
  last: string,
  maxDays: number = DEFAULT_INITIAL_WINDOW_DAYS
): ScopeState {
  const firstDay = first.slice(0, 10);
  const lastDay = last.slice(0, 10);
  const clampedStart = addDays(lastDay, -(Math.max(1, maxDays) - 1));
  const start = clampedStart > firstDay ? clampedStart : firstDay;
  return {
    ...defaultScope(start, lastDay),
    bucket: "week",
  };
}

/** UTC instant of Eastern midnight starting `day` (America/New_York, DST-aware). */
export function easternMidnightUtc(day: string): string {
  const midnight = new Date(`${day}T05:00:00Z`);
  const offset =
    new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", timeZoneName: "shortOffset" })
      .formatToParts(midnight)
      .find((p) => p.type === "timeZoneName")?.value ?? "GMT-5";
  const hours = -Number(offset.replace("GMT", "") || "-5");
  const d = new Date(`${day}T00:00:00Z`);
  d.setUTCHours(hours);
  return d.toISOString();
}
export function addDays(day: string, n: number): string {
  const d = new Date(`${day}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}
export function spanDays(state: ScopeState): number {
  return Math.round((Date.parse(`${state.end}T00:00:00Z`) - Date.parse(`${state.start}T00:00:00Z`)) / 86_400_000) + 1;
}

/** True when anything beyond the date window is filtering: the map then limits paths, points and activities to the days
 * that have a visit in scope (owner 2026-11-11: the radius chip was set but the map drew every path in the window). */
export function hasFilters(state: ScopeState): boolean {
  return (
    state.hourFrom !== null ||
    state.weekdays.length > 0 ||
    state.locKeys.length > 0 ||
    state.near !== null ||
    state.home !== "any" ||
    state.types.length > 0 ||
    state.minMin !== null ||
    state.maxMin !== null ||
    state.overnightOnly ||
    state.lateOnly ||
    state.night !== ""
  );
}

/** ISO-8601 week label (YYYY-Www) of a day, matching SurrealQL time::format(…, '%G-W%V'). */
export function isoWeek(day: string): string {
  const d = new Date(`${day}T00:00:00Z`),
    wd = (d.getUTCDay() + 6) % 7;
  d.setUTCDate(d.getUTCDate() - wd + 3); // the Thursday of this week decides its year
  const y = d.getUTCFullYear(),
    jan4 = new Date(Date.UTC(y, 0, 4));
  const week = 1 + Math.round(((d.getTime() - jan4.getTime()) / 86400000 - 3 + ((jan4.getUTCDay() + 6) % 7)) / 7);
  return `${y}-W${String(week).padStart(2, "0")}`;
}
/** Every bucket label from the first day to the last day (inclusive), so charts show empty periods as zero instead of
 * skipping them (review 2026-11-11, SurrealDB time-buckets guidance). Labels match the server's: day YYYY-MM-DD, week
 * YYYY-Www, month YYYY-MM, quarter YYYY-Qn, year YYYY. */
export function allBuckets(bucket: string, first: string, last: string): string[] {
  const out: string[] = [];
  for (let day = first, guard = 0; day <= last && guard < 6000; day = addDays(day, 1), guard++) {
    const label =
      bucket === "day"
        ? day
        : bucket === "week"
          ? isoWeek(day)
          : bucket === "year"
            ? day.slice(0, 4)
            : bucket === "quarter"
              ? `${day.slice(0, 4)}-Q${Math.floor((Number(day.slice(5, 7)) - 1) / 3) + 1}`
              : day.slice(0, 7);
    if (out[out.length - 1] !== label) out.push(label);
  }
  return out;
}

const EARTH_M = 6371008.8;
/** Great-circle metres between two lng/lat points. */
export function metresBetween(aLng: number, aLat: number, bLng: number, bLat: number): number {
  const r = (x: number) => (x * Math.PI) / 180,
    dLat = r(bLat - aLat),
    dLng = r(bLng - aLng);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(r(aLat)) * Math.cos(r(bLat)) * Math.sin(dLng / 2) ** 2;
  return 2 * EARTH_M * Math.asin(Math.sqrt(h));
}
/** Every coordinate a row carries: a point's lng/lat, a path's fixes, an activity's start and end, or an event's map link. */
function coordsOf(row: Record<string, unknown>): Array<[number, number]> {
  if (typeof row.lng === "number" && typeof row.lat === "number") return [[row.lng, row.lat]];
  if (Array.isArray(row.points))
    return (row.points as number[][]).filter((p) => p.length >= 2).map((p) => [p[0], p[1]]);
  const out: Array<[number, number]> = [];
  for (const k of ["start", "end"]) {
    const c = row[k];
    if (Array.isArray(c) && c.length >= 2) out.push([Number(c[0]), Number(c[1])]);
  }
  if (!out.length && typeof row.map_link === "string") {
    const m = /query=(-?[\d.]+),(-?[\d.]+)/.exec(row.map_link);
    if (m) out.push([Number(m[2]), Number(m[1])]);
  }
  return out;
}
/** With a radius set, a test for any recorded row (GPS fix, path, activity, event): it touches the radius, and when weekdays or
 * arrival hours are set, its own time falls on them. Null when no radius is set (then the day-based rule applies). */
export function nearRowFilter(state: ScopeState): ((row: Record<string, unknown>) => boolean) | null {
  if (!state.near) return null;
  const { lat, lng, miles } = state.near,
    max = miles * 1609.344;
  const days = state.weekdays as readonly string[],
    hf = state.hourFrom,
    ht = state.hourTo;
  return (row) => {
    const c = coordsOf(row);
    if (!c.length || !c.some(([x, y]) => metresBetween(x, y, lng, lat) <= max)) return false;
    const t = String(row.time_et ?? row.start_et ?? "");
    if (days.length && t.length >= 10) {
      const wd = WEEKDAYS[(new Date(`${t.slice(0, 10)}T00:00:00Z`).getUTCDay() + 6) % 7];
      if (!days.includes(wd)) return false;
    }
    if (hf !== null && ht !== null && t.length >= 13) {
      const h = Number(t.slice(11, 13));
      if (hf <= ht ? h < hf || h >= ht : h < hf && h >= ht) return false;
    }
    return true;
  };
}

/** The scope the API takes: [Eastern start midnight, Eastern midnight after the end day). */
export function toApiScope(state: ScopeState, extra: Partial<GeoScope> = {}): GeoScope {
  return {
    from: easternMidnightUtc(state.start),
    to: easternMidnightUtc(addDays(state.end, 1)),
    bucket: state.bucket,
    ...(state.hourFrom !== null && state.hourTo !== null ? { hour_from: state.hourFrom, hour_to: state.hourTo } : {}),
    ...(state.weekdays.length ? { weekdays: state.weekdays } : {}),
    ...(state.locKeys.length ? { loc_keys: state.locKeys } : {}),
    ...(state.near ? { near: { lat: state.near.lat, lng: state.near.lng, miles: state.near.miles } } : {}),
    home: state.home,
    ...(state.types.length ? { types: state.types } : {}),
    ...(state.minMin !== null ? { min_s: state.minMin * 60 } : {}),
    ...(state.maxMin !== null ? { max_s: state.maxMin * 60 } : {}),
    overnight_only: state.overnightOnly,
    late_only: state.lateOnly,
    ...(state.night ? { [NIGHT_KEYS[state.night]]: true } : {}),
    ...extra,
  };
}

/** One line describing a scope, for chart titles and comparisons. */
export function describeScope(state: ScopeState, places: Map<string, string>): string {
  const parts = [`${state.start} – ${state.end} ET`];
  if (state.hourFrom !== null && state.hourTo !== null)
    parts.push(`arrivals ${String(state.hourFrom).padStart(2, "0")}:00–${String(state.hourTo).padStart(2, "0")}:00`);
  if (state.weekdays.length) parts.push(state.weekdays.map((d) => d.slice(0, 3)).join("/"));
  if (state.locKeys.length)
    parts.push(
      state.locKeys.length === 1 ? (places.get(state.locKeys[0]) ?? "1 place") : `${state.locKeys.length} places`
    );
  if (state.near) parts.push(`within ${state.near.miles} mi of ${state.near.label}`);
  if (state.home !== "any")
    parts.push(
      state.home === "only" ? "at home only" : state.home === "unknown" ? "home unknown" : "known away from home"
    );
  if (state.types.length) parts.push(state.types.join("/"));
  if (state.minMin !== null || state.maxMin !== null)
    parts.push(`stay ${state.minMin ?? 0}–${state.maxMin ?? "∞"} min`);
  if (state.night) parts.push(NIGHT_LABELS.find((n) => n[0] === state.night)?.[1].toLowerCase() ?? state.night);
  if (state.overnightOnly) parts.push("overnights");
  if (state.lateOnly) parts.push("late nights");
  return parts.join(" · ");
}

/** A home base's [lng, lat], whichever shape the API sent. */
export function homePoint(home: GeoHome): [number, number] | null {
  const loc = home.location as unknown;
  if (Array.isArray(loc)) return [Number(loc[0]), Number(loc[1])];
  if (loc && typeof loc === "object" && Array.isArray((loc as { coordinates?: unknown }).coordinates)) {
    const c = (loc as { coordinates: [number, number] }).coordinates;
    return [Number(c[0]), Number(c[1])];
  }
  return null;
}
