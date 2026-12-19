/** Geo Data view state, held in the URL by TanStack Router (the /workspace route validates it with parseGeoSearch).
 * Everything that decides what the page shows is here: the scope (and the compare scope), the tab, the record kind
 * listed beside the map, the map layers, the noise switch and radius, the map style, playback, the selected record, the kinds shown
 * in the events table, and the finding being followed. So a view is a link: the same URL gives the same page and the
 * same report, and nothing about a view lives only in a component's memory.
 * Inputs: the route's search. Output: useGeoView() returns the typed view and one `set(patch)` that writes the URL in a
 * single navigation. Effects: navigation (replace) only.
 * Byline: Claude Code · Fable 5.2 · 2026-11-10. Owner 15:39: "isn't this precisely what TanStack… is made for?"
 * Redesign rev 3 (Claude Code · Opus 5.5 · 2026-11-12): the map opens with only the home bases drawn (owner 2026-11-11 21:54:
 * nothing loads until Draw map); the export (geo_source), the charts added under Add chart (g_charts) and each chart's own
 * grouping (g_cb) are part of the view.
 */
import { useNavigate, useSearch } from "@tanstack/react-router";
import { useCallback, useMemo } from "react";
import type { Basemap, GeoLayers, GeoSelection } from "./geo-colors";
import { NIGHT_LABELS, type NightLabel, type ScopeState } from "./geo-scope";
import { GEO_TAB_SPECS, MAP_TABLES } from "./geo-view-specs";

/** A tab and a record kind beside the map are ids from the spec registry (geo-view-specs.ts); nothing is listed twice. */
export type GeoTab = (typeof GEO_TAB_SPECS)[number]["id"];
export type GeoTable = (typeof MAP_TABLES)[number];
const TAB_IDS = GEO_TAB_SPECS.map((t) => t.id);
export const EVENT_KINDS = [
  ["visit", "Visits"],
  ["activity", "Activities"],
  ["path", "Paths"],
  ["point", "GPS points"],
  ["gap", "Gaps"],
] as const;
/** The kinds ticked when a link names none: everything but the GPS points, which are a large read. */
const DEFAULT_KINDS: string[] = ["visit", "activity", "path", "gap"];
export type EventKind = (typeof EVENT_KINDS)[number][0];
/** Open on the street and building style. An explicit bookmarked basemap still takes precedence. */
const DEFAULT_BASEMAP: Basemap = "stadia-bright";
const BASEMAPS: Basemap[] = [
  "carto-dark",
  "carto-light",
  "osm",
  "esri-streets",
  "satellite",
  "ofm-dark",
  "ofm-liberty",
  "stadia-dark",
  "stadia-bright",
  "google-roadmap",
  "google-hybrid",
];
const LAYER_KEYS = ["visits", "activities", "paths", "points", "homes", "heat"] as const;
const DEFAULT_LAYERS: Array<keyof GeoLayers> = ["homes"];
const BUCKETS = ["day", "week", "month", "quarter", "year"] as const;
/** A chart's own grouping. */
export type ChartBucket = (typeof BUCKETS)[number];
const SELECTION_KINDS = ["visit", "activity", "path", "point", "home", "location"] as const;

/** A drill-down in progress (a place's visits, or one record's day on the map): what it is, and where "back" returns to
 * when the link was opened directly (otherwise Back is the browser's own history). */
export interface GeoFollow {
  title: string;
  backTab: GeoTab;
  backStart: string;
  backEnd: string;
  backLoc?: string[];
  backScope?: ScopeState;
  backSelection?: GeoSelection;
}

/** The whole view. */
export interface GeoView {
  scope: ScopeState | null;
  scopeB: ScopeState | null;
  tab: GeoTab;
  table: GeoTable;
  layers: GeoLayers;
  noise: boolean;
  radius: number;
  basemap: Basemap;
  play: boolean;
  selection: GeoSelection;
  kinds: Record<EventKind, boolean>;
  follow: GeoFollow | null;
  /** The trip-graph edge whose individual trips are listed (loc_keys of the place left and the place reached). */
  edge: { from: string; to: string } | null;
  /** The two-phone logic (twin and flip columns, the twin chart, the second-device map layer): off unless drawn. */
  dual: boolean;
  /** A calendar month, or the Monday of a zoomed week. */
  monthFocus?: string;
  /** The loaded export (its sha256) picked in the header; null = the first one listed. */
  source: string | null;
  /** Selected table record day; retained in deep links and cleared on scope changes. */
  detailDay: string | null;
  locationAll: boolean;
  locationBasis: "recorded" | "verified";
  /** Charts added under Add chart, by id (geo-scope-charts.tsx). */
  charts: string[];
  /** Each chart's own grouping, by chart id; a chart with none follows the applied range. */
  chartBy: Record<string, ChartBucket>;
}

type Search = Record<string, unknown>;
const text = (v: unknown): string | undefined =>
  typeof v === "string" && v !== "" ? v : typeof v === "number" ? String(v) : undefined;
const numberOf = (v: unknown): number | undefined =>
  typeof v === "number" && Number.isFinite(v)
    ? v
    : typeof v === "string" && v !== "" && Number.isFinite(Number(v))
      ? Number(v)
      : undefined;
const flag = (v: unknown): boolean | undefined =>
  v === true || v === 1 || v === "1" || v === "true"
    ? true
    : v === false || v === 0 || v === "0" || v === "false"
      ? false
      : undefined;
/** A list written as an array, or (older links) as comma-separated text. */
const list = (v: unknown): string[] =>
  Array.isArray(v)
    ? v.map(String).filter(Boolean)
    : typeof v === "string"
      ? v.split(",").filter(Boolean)
      : typeof v === "number"
        ? [String(v)]
        : [];
const oneOf = <T extends string>(v: unknown, allowed: readonly T[]): T | undefined =>
  (allowed as readonly string[]).includes(String(v)) ? (v as T) : undefined;

/** Read one scope ("g_" is scope A, "gb_" the compare scope) from the search; null when the link carries none. */
export function scopeFromSearch(search: Search, prefix: string): ScopeState | null {
  const start = text(search[`${prefix}start`]),
    end = text(search[`${prefix}end`]);
  if (!start || !end) return null;
  const rawNear = search[`${prefix}near`];
  const parts = typeof rawNear === "string" ? rawNear.split(",") : null;
  const near =
    rawNear && typeof rawNear === "object" && !Array.isArray(rawNear)
      ? {
          lat: Number((rawNear as Search).lat),
          lng: Number((rawNear as Search).lng),
          miles: Number((rawNear as Search).miles),
          label: String((rawNear as Search).label ?? ""),
        }
      : parts && parts.length >= 3
        ? {
            lat: Number(parts[0]),
            lng: Number(parts[1]),
            miles: Number(parts[2]),
            label: decodeURIComponent(parts.slice(3).join(",")),
          }
        : null;
  return {
    start,
    end,
    bucket: oneOf(search[`${prefix}bucket`], ["day", "week", "month", "quarter", "year"] as const) ?? "month",
    hourFrom: numberOf(search[`${prefix}hf`]) ?? null,
    hourTo: numberOf(search[`${prefix}ht`]) ?? null,
    weekdays: list(search[`${prefix}wd`]),
    locKeys: list(search[`${prefix}loc`]),
    near: near && [near.lat, near.lng, near.miles].every(Number.isFinite) ? near : null,
    home: oneOf(search[`${prefix}home`], ["any", "only", "exclude", "unknown"] as const) ?? "any",
    types: list(search[`${prefix}types`]),
    minMin: numberOf(search[`${prefix}min`]) ?? null,
    maxMin: numberOf(search[`${prefix}max`]) ?? null,
    overnightOnly: flag(search[`${prefix}on`]) === true,
    lateOnly: flag(search[`${prefix}ln`]) === true,
    night: (oneOf(
      search[`${prefix}night`],
      NIGHT_LABELS.map((n) => n[0])
    ) ?? "") as NightLabel,
  };
}

/** One scope as search keys; a default value is written as undefined so the link stays short. A null scope clears it. */
export function scopeToSearch(prefix: string, s: ScopeState | null): Search {
  const k = (name: string) => `${prefix}${name}`;
  return {
    [k("start")]: s?.start,
    [k("end")]: s?.end,
    [k("bucket")]: s && s.bucket !== "month" ? s.bucket : undefined,
    [k("hf")]: s?.hourFrom ?? undefined,
    [k("ht")]: s?.hourTo ?? undefined,
    [k("wd")]: s?.weekdays.length ? s.weekdays : undefined,
    [k("loc")]: s?.locKeys.length ? s.locKeys : undefined,
    [k("near")]: s?.near ?? undefined,
    [k("home")]: s && s.home !== "any" ? s.home : undefined,
    [k("types")]: s?.types.length ? s.types : undefined,
    [k("min")]: s?.minMin ?? undefined,
    [k("max")]: s?.maxMin ?? undefined,
    [k("on")]: s?.overnightOnly ? true : undefined,
    [k("ln")]: s?.lateOnly ? true : undefined,
    [k("night")]: s?.night || undefined,
  };
}

/** The route's validateSearch: every other key passes through untouched (other Workspace modules own them); the Geo
 * Data keys are checked, and a value that is not allowed is dropped so the page falls back to its default. */
export function parseGeoSearch(raw: Search): Search {
  const out: Search = { ...raw };
  const keep = (key: string, value: unknown) => {
    if (value === undefined) delete out[key];
    else out[key] = value;
  };
  keep("g_basis", oneOf(raw.g_basis, ["recorded", "verified"] as const));
  keep("g_tab", oneOf(raw.g_tab, TAB_IDS));
  keep("g_table", oneOf(raw.g_table, MAP_TABLES));
  keep("g_map", oneOf(raw.g_map, BASEMAPS));
  keep(
    "g_radius",
    numberOf(raw.g_radius) === undefined ? undefined : Math.max(0, Math.min(500, numberOf(raw.g_radius) as number))
  );
  keep("g_noise", flag(raw.g_noise));
  keep("g_dual", flag(raw.g_dual));
  keep(
    "g_focus",
    /^\d{4}-(0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?$/.test(String(raw.g_focus)) ? String(raw.g_focus) : undefined
  );
  keep("g_play", flag(raw.g_play));
  if (raw.g_layers !== undefined)
    keep(
      "g_layers",
      list(raw.g_layers).filter((l) => (LAYER_KEYS as readonly string[]).includes(l))
    );
  if (raw.g_kinds !== undefined)
    keep(
      "g_kinds",
      list(raw.g_kinds).filter((l) => EVENT_KINDS.some((e) => e[0] === l))
    );
  if (raw.g_charts !== undefined) keep("g_charts", list(raw.g_charts));
  return out;
}

/** The typed view from a validated search. */
export function viewFromSearch(search: Search): GeoView {
  const layerList = search.g_layers === undefined ? DEFAULT_LAYERS : (list(search.g_layers) as Array<keyof GeoLayers>);
  const kindList = search.g_kinds === undefined ? DEFAULT_KINDS : list(search.g_kinds);
  const sel = text(search.g_sel);
  const cut = sel ? sel.indexOf(":") : -1;
  const selKind = sel && cut > 0 ? oneOf(sel.slice(0, cut), SELECTION_KINDS) : undefined;
  const f = search.g_follow && typeof search.g_follow === "object" ? (search.g_follow as Search) : null;
  return {
    scope: scopeFromSearch(search, "g_"),
    scopeB: scopeFromSearch(search, "gb_"),
    tab: oneOf(search.g_tab, TAB_IDS) ?? "map",
    table: oneOf(search.g_table, MAP_TABLES) ?? "visits",
    layers: Object.fromEntries(LAYER_KEYS.map((key) => [key, layerList.includes(key)])) as unknown as GeoLayers,
    noise: flag(search.g_noise) ?? false,
    dual: flag(search.g_dual) ?? false,
    monthFocus: typeof search.g_focus === "string" ? search.g_focus : undefined,
    radius: numberOf(search.g_radius) ?? 150,
    basemap: oneOf(search.g_map, BASEMAPS) ?? DEFAULT_BASEMAP,
    play: flag(search.g_play) ?? false,
    selection: sel && selKind ? { kind: selKind, id: sel.slice(cut + 1) } : null,
    kinds: Object.fromEntries(EVENT_KINDS.map((e) => [e[0], kindList.includes(e[0])])) as Record<EventKind, boolean>,
    edge: text(search.g_ef) && text(search.g_et) ? { from: String(search.g_ef), to: String(search.g_et) } : null,
    locationBasis: oneOf(search.g_basis, ["recorded", "verified"] as const) ?? "verified",
    source: text(search.geo_source) ?? null,
    locationAll: flag(search.g_la) ?? false,
    detailDay: /^\d{4}-\d{2}-\d{2}$/.test(String(search.g_day ?? "")) ? String(search.g_day) : null,
    charts: list(search.g_charts),
    chartBy:
      search.g_cb && typeof search.g_cb === "object" && !Array.isArray(search.g_cb)
        ? (Object.fromEntries(
            Object.entries(search.g_cb as Search).filter(([, v]) => (BUCKETS as readonly string[]).includes(String(v)))
          ) as Record<string, ChartBucket>)
        : {},
    follow:
      f && text(f.title)
        ? {
            title: String(f.title),
            backTab: oneOf(f.backTab, TAB_IDS) ?? "review",
            backStart: String(f.backStart ?? ""),
            backEnd: String(f.backEnd ?? ""),
            backLoc: f.backLoc === undefined ? undefined : list(f.backLoc),
            backScope:
              f.backScope && typeof f.backScope === "object"
                ? (scopeFromSearch(scopeToSearch("g_", f.backScope as ScopeState), "g_") ?? undefined)
                : undefined,
            backSelection: f.backSelection as GeoSelection | undefined,
          }
        : null,
  };
}

/** A partial view as search keys (defaults become undefined, which removes the key from the link). */
export function viewToSearch(patch: Partial<GeoView>): Search {
  const out: Search = {};
  if ("monthFocus" in patch || "scope" in patch || "source" in patch) out.g_focus = patch.monthFocus;
  if ("scope" in patch) Object.assign(out, scopeToSearch("g_", patch.scope ?? null));
  if ("scopeB" in patch) Object.assign(out, scopeToSearch("gb_", patch.scopeB ?? null));
  if (patch.tab !== undefined) out.g_tab = patch.tab === "map" ? undefined : patch.tab;
  if (patch.table !== undefined) out.g_table = patch.table === "visits" ? undefined : patch.table;
  if (patch.layers !== undefined) {
    const on = LAYER_KEYS.filter((key) => patch.layers?.[key]);
    out.g_layers =
      on.length === DEFAULT_LAYERS.length && DEFAULT_LAYERS.every((key) => on.includes(key)) ? undefined : on;
  }
  if (patch.noise !== undefined) out.g_noise = patch.noise ? true : undefined;
  if (patch.dual !== undefined) out.g_dual = patch.dual ? true : undefined;
  if (patch.radius !== undefined) out.g_radius = patch.radius === 150 ? undefined : patch.radius;
  if (patch.basemap !== undefined) out.g_map = patch.basemap === DEFAULT_BASEMAP ? undefined : patch.basemap;
  if (patch.play !== undefined) out.g_play = patch.play ? true : undefined;
  if ("selection" in patch) out.g_sel = patch.selection ? `${patch.selection.kind}:${patch.selection.id}` : undefined;
  if (patch.kinds !== undefined) {
    const on = EVENT_KINDS.map((e) => e[0]).filter((kind) => patch.kinds?.[kind]);
    out.g_kinds =
      on.length === DEFAULT_KINDS.length && on.every((kind) => DEFAULT_KINDS.includes(kind)) ? undefined : on;
  }
  if ("follow" in patch) out.g_follow = patch.follow ?? undefined;
  if ("edge" in patch) {
    out.g_ef = patch.edge?.from;
    out.g_et = patch.edge?.to;
  }
  if ("locationBasis" in patch) out.g_basis = patch.locationBasis;
  if ("locationAll" in patch) out.g_la = patch.locationAll || undefined;
  if ("detailDay" in patch) out.g_day = patch.detailDay ?? undefined;
  if ("source" in patch) out.geo_source = patch.source ?? undefined;
  if (patch.charts !== undefined) out.g_charts = patch.charts.length ? patch.charts : undefined;
  if (patch.chartBy !== undefined) out.g_cb = Object.keys(patch.chartBy).length ? patch.chartBy : undefined;
  return out;
}

/** The view and its writers. `set` takes any part of the view and writes it in a single navigation, so several changes
 * made together (a scope, a tab and a selection) can never overwrite each other; `{ push: true }` makes the change a
 * history entry for browser Back. The in-app Back restores the explicit parent view; it never guesses the number of
 * browser-history entries after browser Back/Forward, direct links or another module's navigation. */
export function useGeoView(): {
  view: GeoView;
  set: (patch: Partial<GeoView>, options?: { push?: boolean }) => void;
  back: (fallback: Partial<GeoView>) => void;
} {
  const search = useSearch({ strict: false }) as Search;
  const navigate = useNavigate();
  const view = useMemo(() => viewFromSearch(search), [search]);
  const set = useCallback(
    (patch: Partial<GeoView>, options?: { push?: boolean }) => {
      void navigate({
        to: ".",
        replace: !options?.push,
        resetScroll: false,
        search: ((previous: Search) => ({ ...previous, ...viewToSearch(patch) })) as never,
      });
    },
    [navigate]
  );
  const back = useCallback(
    (fallback: Partial<GeoView>) => {
      set(fallback);
    },
    [set]
  );
  return { view, set, back };
}
