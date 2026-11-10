/** Geo Data scope state: the scope bar's choices, kept in the URL so a view can be bookmarked and shared, and turned into
 * the API scope (UTC window). Eastern dates become UTC with the right daylight-saving offset for that date.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10. Owner 09:58 / 10:04: configurable context for the map, tables and charts.
 */
import type { GeoScope } from "@/lib/geo-client";

export const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"] as const;
export const VISIT_TYPES = ["HOME", "INFERRED_HOME", "WORK", "INFERRED_WORK", "SEARCHED_ADDRESS", "ALIASED_LOCATION", "UNKNOWN"] as const;

/** What the scope bar holds; dates are Eastern calendar days, the end day included. */
/** The night label a scope is narrowed to ("" = every visit). One at a time, so each label can be looked at on its own. */
export type NightLabel = "" | "night_event" | "overnight" | "overnight_home" | "late_night" | "late_start" | "home_unknown";
export const NIGHT_LABELS: Array<[NightLabel, string, string]> = [
  ["", "All visits", "every visit in the scope"],
  ["overnight", "Overnights (away)", "there at 03:00 or 4 h+ inside 23:00-06:00, and not at home"],
  ["overnight_home", "Overnights at home", "the same rule, at the home base"],
  ["late_night", "Late nights", "20 min+ inside 00:00-04:00"],
  ["night_event", "Night events", "any part inside 22:00-07:00, or crossing midnight"],
  ["late_start", "Late starts", "the stay starts 23:00-04:59"],
  ["home_unknown", "Home unknown", "days with no home base on file"],
];
const NIGHT_KEYS: Record<Exclude<NightLabel, "">, keyof GeoScope> = { night_event: "night_event_only", overnight: "overnight_only", overnight_home: "overnight_home_only",
  late_night: "late_only", late_start: "late_start_only", home_unknown: "home_unknown_only" };
export interface ScopeState {
  start: string; end: string; bucket: "day" | "week" | "month" | "year";
  hourFrom: number | null; hourTo: number | null; weekdays: string[]; locKeys: string[];
  near: { lat: number; lng: number; miles: number; label: string } | null; home: "any" | "only" | "exclude"; types: string[];
  minMin: number | null; maxMin: number | null; overnightOnly: boolean; lateOnly: boolean; night: NightLabel;
}

export function defaultScope(first: string, last: string): ScopeState {
  return { start: first.slice(0, 10), end: last.slice(0, 10), bucket: "month", hourFrom: null, hourTo: null, weekdays: [], locKeys: [],
    near: null, home: "any", types: [], minMin: null, maxMin: null, overnightOnly: false, lateOnly: false, night: "" };
}

/** UTC instant of Eastern midnight starting `day` (America/New_York, DST-aware). */
export function easternMidnightUtc(day: string): string {
  const noon = new Date(`${day}T12:00:00Z`);
  const offset = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", timeZoneName: "shortOffset" })
    .formatToParts(noon).find(p => p.type === "timeZoneName")?.value ?? "GMT-5";
  const hours = -Number(offset.replace("GMT", "") || "-5");
  const d = new Date(`${day}T00:00:00Z`); d.setUTCHours(hours);
  return d.toISOString();
}
export function addDays(day: string, n: number): string {
  const d = new Date(`${day}T00:00:00Z`); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10);
}
export function spanDays(state: ScopeState): number {
  return Math.round((Date.parse(`${state.end}T00:00:00Z`) - Date.parse(`${state.start}T00:00:00Z`)) / 86_400_000) + 1;
}

/** The scope the API takes: [Eastern start midnight, Eastern midnight after the end day). */
export function toApiScope(state: ScopeState, extra: Partial<GeoScope> = {}): GeoScope {
  return {
    from: easternMidnightUtc(state.start), to: easternMidnightUtc(addDays(state.end, 1)), bucket: state.bucket,
    ...(state.hourFrom !== null && state.hourTo !== null ? { hour_from: state.hourFrom, hour_to: state.hourTo } : {}),
    ...(state.weekdays.length ? { weekdays: state.weekdays } : {}), ...(state.locKeys.length ? { loc_keys: state.locKeys } : {}),
    ...(state.near ? { near: { lat: state.near.lat, lng: state.near.lng, miles: state.near.miles } } : {}),
    home: state.home, ...(state.types.length ? { types: state.types } : {}),
    ...(state.minMin !== null ? { min_s: state.minMin * 60 } : {}), ...(state.maxMin !== null ? { max_s: state.maxMin * 60 } : {}),
    overnight_only: state.overnightOnly, late_only: state.lateOnly, ...(state.night ? { [NIGHT_KEYS[state.night]]: true } : {}), ...extra,
  };
}

const list = (v: string | null) => (v ? v.split(",").filter(Boolean) : []);
const num = (v: string | null) => (v === null || v === "" || Number.isNaN(Number(v)) ? null : Number(v));

/** Read a scope from the URL under a prefix ("g_" for A, "gb_" for the compare scope); null when absent. */
export function scopeFromParams(params: URLSearchParams, prefix: string, fallback: ScopeState): ScopeState | null {
  if (!params.has(`${prefix}start`)) return null;
  const near = params.get(`${prefix}near`)?.split(",");
  return {
    start: params.get(`${prefix}start`) || fallback.start, end: params.get(`${prefix}end`) || fallback.end,
    bucket: (params.get(`${prefix}bucket`) as ScopeState["bucket"]) || "month",
    hourFrom: num(params.get(`${prefix}hf`)), hourTo: num(params.get(`${prefix}ht`)),
    weekdays: list(params.get(`${prefix}wd`)), locKeys: list(params.get(`${prefix}loc`)),
    near: near && near.length >= 3 ? { lat: Number(near[0]), lng: Number(near[1]), miles: Number(near[2]), label: decodeURIComponent(near.slice(3).join(",")) } : null,
    home: (params.get(`${prefix}home`) as ScopeState["home"]) || "any", types: list(params.get(`${prefix}types`)),
    minMin: num(params.get(`${prefix}min`)), maxMin: num(params.get(`${prefix}max`)),
    overnightOnly: params.get(`${prefix}on`) === "1", lateOnly: params.get(`${prefix}ln`) === "1",
    night: (NIGHT_LABELS.find(n => n[0] === params.get(`${prefix}night`))?.[0] ?? "") as NightLabel,
  };
}

/** Write a scope into URL parameters under a prefix (null removes it). */
export function scopeToParams(params: URLSearchParams, prefix: string, state: ScopeState | null): URLSearchParams {
  const next = new URLSearchParams(params);
  for (const key of [...next.keys()]) if (key.startsWith(prefix)) next.delete(key);
  if (!state) return next;
  const set = (k: string, v: string | number | null | undefined) => { if (v !== null && v !== undefined && v !== "") next.set(prefix + k, String(v)); };
  set("start", state.start); set("end", state.end); set("bucket", state.bucket); set("hf", state.hourFrom); set("ht", state.hourTo);
  set("wd", state.weekdays.join(",")); set("loc", state.locKeys.join(",")); set("home", state.home === "any" ? "" : state.home);
  set("types", state.types.join(",")); set("min", state.minMin); set("max", state.maxMin);
  if (state.near) set("near", `${state.near.lat},${state.near.lng},${state.near.miles},${encodeURIComponent(state.near.label)}`);
  if (state.overnightOnly) set("on", "1"); if (state.lateOnly) set("ln", "1"); set("night", state.night);
  return next;
}

/** One line describing a scope, for chart titles and comparisons. */
export function describeScope(state: ScopeState, places: Map<string, string>): string {
  const parts = [`${state.start} – ${state.end} ET`];
  if (state.hourFrom !== null && state.hourTo !== null) parts.push(`arrivals ${String(state.hourFrom).padStart(2, "0")}:00–${String(state.hourTo).padStart(2, "0")}:00`);
  if (state.weekdays.length) parts.push(state.weekdays.map(d => d.slice(0, 3)).join("/"));
  if (state.locKeys.length) parts.push(state.locKeys.length === 1 ? (places.get(state.locKeys[0]) ?? "1 place") : `${state.locKeys.length} places`);
  if (state.near) parts.push(`within ${state.near.miles} mi of ${state.near.label}`);
  if (state.home !== "any") parts.push(state.home === "only" ? "at home only" : "away from home");
  if (state.types.length) parts.push(state.types.join("/"));
  if (state.minMin !== null || state.maxMin !== null) parts.push(`stay ${state.minMin ?? 0}–${state.maxMin ?? "∞"} min`);
  if (state.night) parts.push(NIGHT_LABELS.find(n => n[0] === state.night)?.[1].toLowerCase() ?? state.night);
  if (state.overnightOnly) parts.push("overnights"); if (state.lateOnly) parts.push("late nights");
  return parts.join(" · ");
}
