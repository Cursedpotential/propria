/** Geo Data reads for the Workspace Geo Data card: the Platform API's read-only `/api/geo` routes over Vestigia's
 * analysis/geo SurrealDB database (server/geo). Every route calls one stored SurrealDB function, so these shapes match
 * Surreal Studio's saved queries. Every time is Eastern text ("YYYY-MM-DD HH:MM:SS"); windows report their true count.
 * Same origin, session cookie; reads only.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10.
 */
import { useInfiniteQuery, useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext } from "react";

export const GEO_API_BASE = "/api/geo";
/** One location interpretation shared by every Geo view; a revision separates cached answers after an assignment. */
export type GeoLocationBasis = "recorded" | "verified";
export interface GeoCorrectionNotice {
  operation: "assign" | "undo";
  affectedCount: number;
  destination?: { placeId: string; label: string };
}
export interface GeoBasisState {
  location_basis: GeoLocationBasis;
  verification_revision?: number;
  source: string;
  onSaved: (revision: number, notice?: GeoCorrectionNotice) => void;
}
export const GeoBasisContext = createContext<GeoBasisState>({
  location_basis: "verified",
  source: "",
  onSaved: () => undefined,
});
/** Read the module's applied location basis; unassigned records always retain their recorded location. */
export const useGeoBasis = () => useContext(GeoBasisContext);
/** Append an explicit basis to a GET; the server resolves the authoritative assignment revision. */
const basisPath = (path: string, basis: GeoBasisState) =>
  path +
  (path.includes("?") ? "&" : "?") +
  new URLSearchParams({
    location_basis: basis.location_basis,
    ...(typeof basis.verification_revision === "number"
      ? { verification_revision: String(basis.verification_revision) }
      : {}),
  }).toString();
const basisOptions = (basis: GeoBasisState) => ({
  location_basis: basis.location_basis,
  verification_revision: basis.verification_revision,
});
/** Read the source's current verification revision without fetching provider payloads or changing records. */
export function useGeoVerificationStatus(sha: string) {
  return useQuery({
    queryKey: ["geo", sha, "verification-status"],
    enabled: !!sha,
    retry: false,
    staleTime: 15_000,
    refetchInterval: 30_000,
    queryFn: ({ signal }) => geoGet<{ revision: number }>(`/sources/${sha}/verified-locations/status`, signal),
  });
}

/** Projected location metadata is separate from every provider's original fields. */
export interface GeoLocationProjection {
  recorded_xy?: [number, number];
  recorded_start_xy?: [number, number];
  recorded_end_xy?: [number, number];
  effective_place?: { place_id?: string; label?: string; address?: string | null; point?: [number, number] } | null;
  verified_location?: unknown;
  recorded_location?: unknown;
  location_basis?: GeoLocationBasis;
  verification_revision?: number;
}
/** Prefer an explicitly applied canonical place label, retaining provider labels in their own columns. */
export function geoPlaceLabel(value: unknown): string {
  const row = value && typeof value === "object" ? (value as Record<string, unknown>) : undefined;
  const applied = row?.effective_place;
  const label = applied && typeof applied === "object" && "label" in applied ? applied.label : undefined;
  return String(label || row?.google_place_name || row?.google_place || row?.place_name || row?.address || "");
}
export const GEO_LEDGER_CONTRACT = "google-timeline-ledger/1" as const;
export interface GeoSource {
  contract?: typeof GEO_LEDGER_CONTRACT;
  locator?: string;
  size_bytes?: number;
  expected?: Record<string, number>;

  id: string;
  sha256: string;
  subject?: string | null;
  file_names: string[];
  first_start?: string;
  last_end?: string;
  segment_count: number;
  point_count: number;
  loaded_at?: string;
}
export interface GeoSummary {
  contract?: never;

  source: string;
  subject?: string | null;
  first_et: string;
  last_et: string;
  timezone: string;
  crs: string;
  points: number;
  paths: number;
  visits_top_level: number;
  visits_nested: number;
  activities: number;
  visits_with_address: number;
  visits_with_google_place: number;
  points_with_address: number;
  review_open: number;
  visit_method: string;
  loaded_at?: string;
}
export interface GeoLedgerSummary {
  contract: typeof GEO_LEDGER_CONTRACT;
  source: string;
  source_sha256: string;
  first_utc: string | null;
  last_utc: string | null;
  first_et: string | null;
  last_et: string | null;
  timezone: string;
  segment_count: number;
  points: number;
  paths: number;
  recorded_visits: number;
  activities: number;
  timeline_memories: number;
  event_counts: Record<string, number>;
}
export function isGeoLedgerSummary(s: GeoSummary | GeoLedgerSummary | undefined): s is GeoLedgerSummary {
  return s?.contract === GEO_LEDGER_CONTRACT;
}

type GeoSourceCatalog = { contract?: typeof GEO_LEDGER_CONTRACT; items: GeoSource[] };
export function decodeGeoSourceCatalog(result: GeoSource[] | GeoSourceCatalog): GeoSourceCatalog {
  if (Array.isArray(result)) return { items: result };
  if (
    result?.contract !== GEO_LEDGER_CONTRACT ||
    !Array.isArray(result.items) ||
    result.items.some((item) => item.contract !== GEO_LEDGER_CONTRACT)
  ) {
    throw new Error("Geo source catalog did not identify the current ledger contract.");
  }
  return result;
}

export interface GeoWindow<T> {
  rows: T[];
  total_in_window: number;
  truncated: boolean;
  limit: number;
  from: string;
  to: string;
}
export interface GeoVisit extends GeoLocationProjection {
  id: string;
  start_et: string;
  end_et: string;
  duration_hm: string;
  duration_s: number;
  type?: string | null;
  level0: boolean;
  lat: number;
  lng: number;
  visit_probability?: number | null;
  place_probability?: number | null;
  address?: string | null;
  place_name?: string | null;
  google_place_name?: string | null;
  google_address?: string | null;
  google_place_url?: string | null;
  map_link?: string | null;
  overnight: boolean;
  at_home?: boolean | null;
  home_address?: string | null;
  home_distance_mi?: number | null;
  radar_match?: string | null;
  radar_request_m?: number | null;
  radar_answer_m?: number | null;
}
export interface GeoActivity extends GeoLocationProjection {
  id: string;
  start_et: string;
  end_et: string;
  duration_hm: string;
  type?: string | null;
  raw_type: string;
  distance_mi?: number | null;
  start?: [number, number] | null;
  end?: [number, number] | null;
  start_address?: string | null;
  start_place_name?: string | null;
  start_map_link?: string | null;
  end_address?: string | null;
  end_place_name?: string | null;
  end_map_link?: string | null;
  route_points?: number;
  overnight: boolean;
}
export interface GeoPath extends GeoLocationProjection {
  id: string;
  start_et: string;
  end_et: string;
  duration_hm: string;
  distance_mi: number;
  alignment?: string | null;
  point_record_ids?: string[];
  activity?: string | null;
  point_count: number;
  recorded_points?: Array<[number, number, number]>;
  points: Array<[number, number, number]>;
  point_times_et: string[];
  point_noise?: boolean[];
  point_noise_m?: Array<number | null>;
  noise_points?: number;
  code?: string | null;
}
export interface GeoPoint extends GeoLocationProjection {
  time_utc?: string;
  id: string;
  time_et: string;
  lng: number;
  lat: number;
  path: string;
  gap_prev_hm?: string | null;
  step_mi?: number | null;
  duplicate_of?: string | null;
  address?: string | null;
  place_name?: string | null;
  map_link?: string | null;
  code?: string | null;
  noise?: boolean;
  noise_m?: number | null;
  noise_reason?: string | null;
  twin_of?: string | null;
  twin_m?: number | null;
  flip?: boolean;
  radar_match?: string | null;
  radar_request_m?: number | null;
  radar_answer_m?: number | null;
}
export interface GeoHome {
  id: string;
  address: string;
  start_date: string;
  end_date?: string | null;
  location: { coordinates: [number, number] } | [number, number] | string;
  address_source?: string | null;
  map_link?: string | null;
}
export interface GeoLocationStat extends GeoLocationProjection {
  id: string;
  loc_key: string;
  kind: "google_place" | "address";
  google_place_name?: string | null;
  google_address?: string | null;
  google_place_url?: string | null;
  address?: string | null;
  place_name?: string | null;
  lat?: number | null;
  lng?: number | null;
  map_link?: string | null;
  top_type?: string | null;
  visits: number;
  days: number;
  months_active: number;
  first_visit: string;
  last_visit: string;
  span_days: number;
  longest_gap_days?: number | null;
  total_hm: string;
  avg_hm: string;
  median_hm: string;
  longest_hm: string;
  longest_on?: string | null;
  shortest_hm: string;
  shortest_on?: string | null;
  total_s: number;
  avg_s: number;
  overnights: number;
  overnight_pct: number;
  late_nights: number;
  late_night_pct: number;
  weekend_pct: number;
  at_home_pct: number;
  avg_home_mi?: number | null;
  earliest_arrival: string;
  latest_arrival: string;
  earliest_departure: string;
  latest_departure: string;
  peak_hour: number;
  top_weekday: string;
  by_weekday: Record<string, number>;
  by_hour: number[];
  by_year: Record<string, number>;
  dd_off_visit_points: number;
}
export interface GeoMonthly {
  visits_by_type: Array<{ month: string; type?: string | null; n: number }>;
  overnights: Array<{ month: string; at_home: number; away: number }>;
  late_night: Array<{ month: string; n: number }>;
  points: Array<{ month: string; n: number }>;
}
export type GeoLocationOrder = "visits" | "overnights" | "late_nights" | "time" | "recent";

/** The Platform API's own error sentence for a failed geo read. */
export class GeoApiError extends Error {
  constructor(
    readonly status: number,
    message: string
  ) {
    super(message);
  }
}

/** GET one /api/geo route and return its JSON; a non-2xx answer becomes GeoApiError carrying the server's detail. */
export async function geoGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${GEO_API_BASE}${path}`, {
    credentials: "same-origin",
    signal,
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = typeof body?.detail === "string" ? body.detail : JSON.stringify(body?.detail ?? body);
    } catch {
      /* keep status text */
    }
    throw new GeoApiError(response.status, detail);
  }
  return response.json() as Promise<T>;
}

/** One sentence naming the service and the failure, for the card's error state. */
export function geoErrorText(error: unknown): string {
  if (error instanceof GeoApiError) return `Geo database returned ${error.status}: ${error.message}`;
  return error instanceof Error
    ? `Geo database could not be reached: ${error.message}`
    : "Geo database could not be reached.";
}

const windowQuery = (from: string, to: string, limit: number) =>
  `from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}&limit=${limit}`;

export const geoKeys = {
  sources: ["geo", "sources"] as const,
  summary: (sha: string) => ["geo", sha, "summary"] as const,
  window: (sha: string, kind: string, from: string, to: string) => ["geo", sha, kind, from, to] as const,
  locations: (sha: string, order: GeoLocationOrder) => ["geo", sha, "locations", order] as const,
  part: (sha: string, part: string) => ["geo", sha, part] as const,
  homes: ["geo", "homes"] as const,
};

function geoSourceOptions() {
  return {
    queryKey: geoKeys.sources,
    queryFn: async ({ signal }: { signal: AbortSignal }): Promise<GeoSourceCatalog> => {
      const result = await geoGet<GeoSource[] | GeoSourceCatalog>("/sources", signal);
      return decodeGeoSourceCatalog(result);
    },
    staleTime: 60_000,
    retry: false as const,
  };
}
export function useGeoSourceCatalog() {
  return useQuery(geoSourceOptions());
}
/** Loaded geo exports, compatible with the historical array response. */
export function useGeoSources() {
  return useQuery({ ...geoSourceOptions(), select: (catalog) => catalog.items });
}
/** Card summary for one export; disabled until a source is known. */
export function useGeoSummary(sha: string) {
  return useQuery({
    queryKey: geoKeys.summary(sha),
    queryFn: ({ signal }) => geoGet<GeoSummary | GeoLedgerSummary>(`/sources/${sha}/summary`, signal),
    enabled: !!sha,
    staleTime: 60_000,
    retry: false,
  });
}
/** One windowed read: visits, activities, paths or points in [from, to). */
export function useGeoWindow<T>(
  sha: string,
  kind: "visits" | "activities" | "paths" | "points",
  from: string,
  to: string,
  limit: number,
  enabled = true,
  recordedOnly = false
) {
  const applied = useGeoBasis();
  const basis: GeoBasisState =
    recordedOnly && applied.location_basis !== "recorded"
      ? { ...applied, location_basis: "recorded", verification_revision: undefined }
      : applied;
  return useQuery({
    queryKey: [...geoKeys.window(sha, kind, from, to), limit, basisOptions(basis)],
    enabled: !!sha && enabled,
    staleTime: 60_000,
    retry: false,
    queryFn: ({ signal }) =>
      geoGet<GeoWindow<T>>(basisPath(`/sources/${sha}/${kind}?${windowQuery(from, to, limit)}`, basis), signal),
  });
}
/** Visited-location analytics rows (stored table geo_location_stats). */
export function useGeoLocations(sha: string, order: GeoLocationOrder, enabled = true) {
  const basis = useGeoBasis();
  return useQuery({
    queryKey: [...geoKeys.locations(sha, order), basisOptions(basis)],
    enabled: !!sha && enabled,
    staleTime: 60_000,
    retry: false,
    queryFn: ({ signal }) =>
      geoGet<GeoLocationStat[]>(basisPath(`/sources/${sha}/locations?order=${order}&limit=2000`, basis), signal),
  });
}
/** Any other per-source read (monthly, hour-grid, overnights, late-night, cells, review, dual-device). */
export function useGeoPart<T>(sha: string, part: string, enabled = true) {
  const basis = useGeoBasis();
  return useQuery({
    queryKey: [...geoKeys.part(sha, part), basisOptions(basis)],
    enabled: !!sha && enabled,
    staleTime: 60_000,
    retry: false,
    queryFn: ({ signal }) => geoGet<T>(basisPath(`/sources/${sha}/${part}`, basis), signal),
  });
}
/** The home bases. */
export function useGeoHomes() {
  return useQuery({
    queryKey: geoKeys.homes,
    queryFn: ({ signal }) => geoGet<GeoHome[]>("/homes", signal),
    staleTime: 300_000,
    retry: false,
  });
}

/* ---------- scope bar (owner 2026-11-10 09:58 / 10:04): one scope for the map, tables and charts ---------- */

export interface GeoScope {
  location_basis?: GeoLocationBasis;
  verification_revision?: number;
  include_locations?: boolean;
  from?: string;
  to?: string;
  bucket?: "day" | "week" | "month" | "quarter" | "year";
  hour_from?: number;
  hour_to?: number;
  weekdays?: string[];
  loc_keys?: string[];
  near?: { lat: number; lng: number; miles: number };
  home?: "any" | "only" | "exclude" | "unknown";
  types?: string[];
  min_s?: number;
  max_s?: number;
  overnight_only?: boolean;
  late_only?: boolean;
  night_event_only?: boolean;
  late_start_only?: boolean;
  overnight_home_only?: boolean;
  home_unknown_only?: boolean;
  limit?: number;
}
export interface GeoQueryRow extends GeoLocationProjection {
  google_address?: string | null;
  visit_probability?: number | null;
  place_probability?: number | null;
  radar_match?: string | null;
  radar_request_m?: number | null;
  radar_answer_m?: number | null;
  id: string;
  start_et: string;
  end_et: string;
  duration_s: number;
  duration_hm: string;
  type: string;
  weekday: string;
  hour: number;
  arrive_h: number;
  leave_h: number;
  overnight: boolean;
  late: boolean;
  night_event?: boolean;
  late_start?: boolean;
  overnight_home?: boolean;
  home_unknown?: boolean;
  at_home?: boolean | null;
  loc_key?: string | null;
  address?: string | null;
  place_name?: string | null;
  google_place_name?: string | null;
  google_place_url?: string | null;
  map_link?: string | null;
  home_address?: string | null;
  home_distance_mi?: number | null;
  lat: number;
  lng: number;
  bucket: string;
}
export interface GeoQueryResult {
  from_et: string;
  to_et: string;
  bucket: string;
  total_visits: number;
  total_in_window: number;
  total_time_hm: string;
  overnights: number;
  late_nights: number;
  night_events?: number;
  late_starts?: number;
  days_with_visits: number;
  places: number;
  truncated: boolean;
  rows: GeoQueryRow[];
  location_stats?: GeoLocationStat[] | null;
  home_counts?: { home: number; away: number; unknown: number };
  series: Array<{
    bucket: string;
    visits: number;
    total_s: number;
    total_hm: string;
    overnight_home: number;
    overnight_away: number;
    late_nights: number;
    night_events?: number;
    late_starts?: number;
    places: number;
  }>;
  days: Array<{ day: string; weekday: string; visits: number; total_s: number }>;
  grid: Array<{ weekday: string; hour: number; n: number }>;
  durations: Array<{ bin: string; n: number }>;
  arrivals: Array<{
    start_et: string;
    arrive_h: number;
    leave_h: number;
    duration_hm: string;
    address?: string | null;
    google_place_name?: string | null;
  }>;
  top_places: Array<
    GeoLocationProjection & {
      place_name?: string | null;
      loc_key: string;
      visits: number;
      total_hm: string;
      total_s: number;
      overnights: number;
      late_nights: number;
      address?: string | null;
      google_place_name?: string | null;
      map_link?: string | null;
    }
  >;
}
export interface GeoLocationChoice extends GeoLocationProjection {
  first_record?: string;
  loc_key: string;
  address?: string | null;
  google_place_name?: string | null;
  place_name?: string | null;
  google_address?: string | null;
  visits: number;
  lat?: number | null;
  lng?: number | null;
  map_link?: string | null;
}

/** POST one scope to /api/geo/sources/{sha}/query. */
export async function geoQuery(sha: string, scope: GeoScope, signal?: AbortSignal): Promise<GeoQueryResult> {
  const response = await fetch(`${GEO_API_BASE}/sources/${sha}/query`, {
    method: "POST",
    credentials: "same-origin",
    signal,
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(scope),
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = typeof body?.detail === "string" ? body.detail : JSON.stringify(body?.detail ?? body);
    } catch {
      /* keep status text */
    }
    throw new GeoApiError(response.status, detail);
  }
  return response.json() as Promise<GeoQueryResult>;
}
/** Call one stored read function by name (POST /read/{name}) with any options; the server allows only read functions. */
export async function geoRead<T>(
  sha: string,
  name: string,
  options: Record<string, unknown>,
  signal?: AbortSignal
): Promise<T> {
  const response = await fetch(`${GEO_API_BASE}/sources/${sha}/read/${name}`, {
    method: "POST",
    credentials: "same-origin",
    signal,
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(options),
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      detail = typeof body?.detail === "string" ? body.detail : JSON.stringify(body?.detail ?? body);
    } catch {
      /* keep status text */
    }
    throw new GeoApiError(response.status, detail);
  }
  return response.json() as Promise<T>;
}
/** A stored read function's answer, cached per name and options. */
export function useGeoRead<T>(sha: string, name: string, options: Record<string, unknown>, enabled = true) {
  const basis = useGeoBasis();
  return useQuery({
    queryKey: ["geo", sha, "read", name, options, basisOptions(basis)],
    enabled: !!sha && enabled,
    staleTime: 60_000,
    retry: false,
    queryFn: ({ signal }) => geoRead<T>(sha, name, { ...options, ...basisOptions(basis) }, signal),
  });
}
/** The scoped query, cached per scope. */
export function useGeoQuery(sha: string, scope: GeoScope | null) {
  const basis = useGeoBasis();
  return useQuery({
    queryKey: ["geo", sha, "query", scope, basisOptions(basis)],
    enabled: !!sha && !!scope,
    staleTime: 60_000,
    retry: false,
    queryFn: ({ signal }) => geoQuery(sha, { ...scope!, ...basisOptions(basis) }, signal),
  });
}
/** Every visited location for the place picker. */
type GapFix = { xy?: [number, number]; utc?: string };
export type GapPoints = { before: GapFix; after: GapFix };
export function geoGapPoints(sha: string, start: string, end: string, signal?: AbortSignal) {
  return geoGet<GapPoints>(`/sources/${sha}/gap-points?${new URLSearchParams({ start, end })}`, signal);
}

/** One data gap (table geo_gap): no recorded data between two events. */
export interface GeoGap {
  key: unknown;
  gap_start_et: string;
  gap_end_et: string;
  gap_hm: string;
  gap_s: number;
  distance_mi?: number | null;
  moved?: boolean | null;
  after_night: boolean;
  before_address?: string | null;
  before_place?: string | null;
  after_address?: string | null;
  after_place?: string | null;
}
/** One twin fix (both phones on her). */
export interface GeoTwin {
  point: string;
  twin_m: number;
  time_et: string;
  address?: string | null;
  place_name?: string | null;
  map_link?: string | null;
}
/** One row of the flat events table (geo_event): a visit, activity, path or data gap; the id is its readable code. */
export interface GeoEvent extends GeoLocationProjection {
  start_recorded?: string | null;
  end_recorded?: string | null;
  start_utc?: string | null;
  end_utc?: string | null;
  id: string;
  code?: string | null;
  kind: "visit" | "activity" | "path" | "gap";
  level?: number | null;
  date_local: string;
  weekday?: string | null;
  start_et: string;
  end_et?: string | null;
  duration_hm?: string | null;
  type?: string | null;
  from_place?: string | null;
  from_address?: string | null;
  from_map_link?: string | null;
  place_name?: string | null;
  address?: string | null;
  google_place?: string | null;
  map_link?: string | null;
  google_place_url?: string | null;
  distance_mi?: number | null;
  points?: number | null;
  at_home?: boolean | null;
  home_distance_mi?: number | null;
  night_event?: boolean | null;
  overnight?: boolean | null;
  late_night?: boolean | null;
  late_start?: boolean | null;
  gap_to_next_hm?: string | null;
  next_event?: string | null;
  gap_moved?: boolean | null;
  gap_after_night?: boolean | null;
  twin_points?: number | null;
  flip_points?: number | null;
  noise_points?: number | null;
}
/** Every event in [from, to), flat and in time order (table geo_event). */
export function useGeoEvents(sha: string, from: string, to: string, limit: number, enabled = true) {
  const basis = useGeoBasis();
  return useQuery({
    queryKey: ["geo", sha, "events", from, to, limit, basisOptions(basis)] as const,
    enabled: !!sha && enabled,
    staleTime: 60_000,
    retry: false,
    queryFn: ({ signal }) =>
      geoGet<GeoEvent[]>(basisPath(`/sources/${sha}/events?${windowQuery(from, to, limit)}`, basis), signal),
  });
}
export function useGeoLocationChoices(sha: string, interpretation?: GeoLocationBasis) {
  const current = useGeoBasis();
  const basis = interpretation
    ? { ...current, location_basis: interpretation, verification_revision: undefined }
    : current;
  return useQuery({
    queryKey: ["geo", sha, "location-choices", basisOptions(basis)],
    enabled: !!sha,
    staleTime: 300_000,
    retry: false,
    queryFn: ({ signal }) => geoGet<GeoLocationChoice[]>(basisPath(`/sources/${sha}/location-choices`, basis), signal),
  });
}

/* ---------- redesign rev 3 (Claude Code · Opus 5.5 · 2026-11-12): owner flags and the analysis registry ---------- */

/** One record the owner flagged by hand (GET /api/geo/flags, fn::owner_flags on the geo graph database). */
export interface GeoFlag {
  id: string;
  trip: string;
  kind: string;
  start_et?: string | null;
  end_et?: string | null;
  duration_hm?: string | null;
  duration_s?: number | null;
  miles?: number | null;
  from_address?: string | null;
  to_address?: string | null;
  from_map_link?: string | null;
  to_map_link?: string | null;
  radar_estimate?: string | null;
  days?: string[] | null;
  route_text?: string | null;
  found_by?: string | null;
  verdict?: string | null;
  note?: string | null;
  reviewed?: boolean;
}
/** The owner's flagged records, oldest first. Read-only; answers 502 until vestigia db/graph/016_flags.surql is applied. */
export function useGeoFlags(enabled = true) {
  const basis = useGeoBasis();
  return useQuery({
    queryKey: ["geo", "flags", basis.source, basisOptions(basis)],
    enabled: !!basis.source && enabled,
    staleTime: 60_000,
    retry: false,
    queryFn: ({ signal }) =>
      geoGet<GeoFlag[]>(basisPath(`/flags?export=${encodeURIComponent(basis.source)}`, basis), signal),
  });
}
/** Keys for the optional basemap providers (GET /api/geo/basemap-keys): Stadia's key, or null when the service has none. Read-only. */
export function useGeoBasemapKeys() {
  return useQuery({
    queryKey: ["geo", "basemap-keys"],
    staleTime: 3_600_000,
    retry: false,
    queryFn: ({ signal }) => geoGet<{ stadia: string | null }>("/basemap-keys", signal),
  });
}
/** One report template (GET /api/geo/reports): its sections name the registered analysis each runs, or null when that read
 * does not exist yet; `ready` is true when at least one section can run. */
export interface GeoReportDef {
  name: string;
  title: string;
  group: string;
  description: string;
  sections: Array<{ heading: string; analysis: string | null }>;
  ready: boolean;
}
/** One saved run of a report (GET /api/geo/reports/runs); its results stay on the server and are rendered from there. */
export interface GeoReportRun {
  id: string;
  def: string;
  title: string;
  subject?: string | null;
  params: { start?: string | null; end?: string | null } & Record<string, unknown>;
  status: "running" | "done" | "failed" | "interrupted";
  made_et: string;
  sections: number;
  failed: number;
  /** Client-derived counts for a done run with errors; absent until its saved sections are checked. */
  not_built?: number;
  status_error?: string;
}
/** Send JSON to one /api/geo route (POST or DELETE) and return its JSON; a non-2xx answer becomes GeoApiError. */
async function geoSend<T>(path: string, method: "POST" | "DELETE", body?: unknown): Promise<T> {
  const response = await fetch(`${GEO_API_BASE}${path}`, {
    method,
    credentials: "same-origin",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const answer = await response.json();
      detail = typeof answer?.detail === "string" ? answer.detail : JSON.stringify(answer?.detail ?? answer);
    } catch {
      /* keep status text */
    }
    throw new GeoApiError(response.status, detail);
  }
  return response.json() as Promise<T>;
}
export const STALL_DEFAULT_MINUTES = 20;
export const STALL_MAX_MINUTES = 1440;
export type GeoStallPoint = Pick<GeoPoint, "id" | "time_et" | "lng" | "lat">;
interface GeoStallCursor {
  after_utc: string;
  segment: number;
  seq: number;
}
export interface GeoStall extends GeoStallCursor {
  id: string;
  path: string;
  before: GeoStallPoint;
  after: GeoStallPoint;
  gap_s: number;
  distance_m: number;
  resumed_elsewhere: boolean;
  note: string | null;
}
interface GeoStallPage {
  rows: GeoStall[];
  next: GeoStallCursor | null;
}

export function useGeoStalls(sha: string, scope: GeoScope, minutes: number, elsewhere: boolean, saved: boolean) {
  const { from, to } = scope;
  return useInfiniteQuery({
    queryKey: ["geo", "stalls", sha, from, to, minutes, elsewhere, saved],
    enabled: !!sha && !!from && !!to,
    initialPageParam: null as GeoStallCursor | null,
    queryFn: ({ signal, pageParam }) => {
      const query = new URLSearchParams({
        from: from ?? "",
        to: to ?? "",
        minutes: String(minutes),
        elsewhere: String(elsewhere),
        saved: String(saved),
      });
      if (pageParam) {
        query.set("after_utc", pageParam.after_utc);
        query.set("after_segment", String(pageParam.segment));
        query.set("after_seq", String(pageParam.seq));
      }
      return geoGet<GeoStallPage>(`/sources/${encodeURIComponent(sha)}/stalls?${query}`, signal);
    },
    getNextPageParam: (page) => page.next,
  });
}

export function useSaveGeoStall(sha: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ stall, note }: { stall: GeoStall; note: string }) =>
      geoSend<{ saved: true; note: string }>(`/sources/${encodeURIComponent(sha)}/stalls/flag`, "POST", {
        after_utc: stall.after_utc,
        segment: stall.segment,
        seq: stall.seq,
        before_id: stall.before.id,
        note,
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["geo", "stalls", sha] }),
  });
}

/** Every report template in catalogue order. Read-only. */
export function useGeoReportDefs() {
  return useQuery({
    queryKey: ["geo", "report-defs"],
    staleTime: 300_000,
    retry: false,
    queryFn: ({ signal }) => geoGet<GeoReportDef[]>("/reports", signal),
  });
}
/** Read saved runs, newest first, polling while running and checking errors on done runs against their saved sections.
 * Inputs: none. Output: runs with missing-section counts and per-run read errors, plus retryStatus(id).
 * Effects: read-only list/detail requests; terminal detail counts are cached. The list owns running/interrupted status. */
export function useGeoReportRuns() {
  const runs = useQuery({
    queryKey: ["geo", "report-runs"],
    retry: false,
    queryFn: ({ signal }) => geoGet<GeoReportRun[]>("/reports/runs", signal),
    refetchInterval: (query) => ((query.state.data ?? []).some((r) => r.status === "running") ? 3000 : false),
  });
  const checking = (runs.data ?? []).filter((r) => r.status === "done" && r.failed > 0);
  const details = useQueries({
    queries: checking.map((run) => ({
      queryKey: ["geo", "report-run-status", run.id, run.status, run.sections, run.failed],
      staleTime: Infinity,
      retry: false,
      queryFn: async ({ signal }: { signal: AbortSignal }) => {
        const detail = await geoGet<{ sections: Array<{ error?: string | null }> }>(
          `/reports/runs/${encodeURIComponent(run.id)}/render?format=json`,
          signal
        );
        if (
          !Array.isArray(detail.sections) ||
          detail.sections.length !== run.sections ||
          detail.sections.filter((s) => s.error).length !== run.failed
        ) {
          throw new Error("Report section counts changed. Refresh saved reports.");
        }
        return detail.sections.filter((s) => s.error === "Not built").length;
      },
    })),
  });
  return {
    ...runs,
    data: runs.data?.map((run) => {
      const detail = details[checking.findIndex((r) => r.id === run.id)];
      return detail
        ? { ...run, not_built: detail.data, status_error: detail.error ? geoErrorText(detail.error) : undefined }
        : run;
    }),
    retryStatus: (id: string) => details[checking.findIndex((r) => r.id === id)]?.refetch(),
  };
}
/** Start a saved run of one report (POST /api/geo/reports/{name}/run). Inputs: the export, UTC from/to, the Eastern dates to
 * print, and analysis options. Output: the new run's id. Effects: the server saves the run and its sections. */
export const startGeoReport = (
  name: string,
  body: { source: string; from?: string; to?: string; start?: string; end?: string } & Record<string, unknown>
) => geoSend<{ id: string; status: string }>(`/reports/${name}/run`, "POST", body);
/** Delete one saved run and its stored sections (DELETE /api/geo/reports/runs/{id}). */
export const deleteGeoReportRun = (id: string) => geoSend<{ deleted: boolean }>(`/reports/runs/${id}`, "DELETE");
/** The address that renders one saved run as an HTML page or as Markdown. */
export const geoReportUrl = (id: string, format: "html" | "md") =>
  `${GEO_API_BASE}/reports/runs/${id}/render?format=${format}`;
/** One registered analysis (GET /api/geo/analyses): its name, group, stored function and that function's own description. */
export interface GeoAnalysis {
  name: string;
  group: string;
  function: string;
  description: string;
}
/** Every registered analysis and detector. Read-only. */
export function useGeoAnalyses() {
  return useQuery({
    queryKey: ["geo", "analyses"],
    staleTime: 300_000,
    retry: false,
    queryFn: ({ signal }) => geoGet<GeoAnalysis[]>("/analyses", signal),
  });
}
/** The answer of POST /api/geo/analyses/run: each analysis's result (or its error) by name. */
export interface GeoAnalysisRun {
  window: { from?: string | null; to?: string | null };
  results: Record<string, { group: string; seconds?: number; result?: unknown; error?: string }>;
}
/** Run several analyses over one window (POST /api/geo/analyses/run). Inputs: names, UTC from/to and any shared option
 * (ratio). Output: every result by name. Effects: one request; reads only. */
export async function runGeoAnalyses(
  body: {
    analyses: string[];
    from?: string;
    to?: string;
    ratio?: number;
    export?: string;
    location_basis?: GeoLocationBasis;
    verification_revision?: number;
  },
  signal?: AbortSignal
): Promise<GeoAnalysisRun> {
  const response = await fetch(`${GEO_API_BASE}/analyses/run`, {
    method: "POST",
    credentials: "same-origin",
    signal,
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const b = await response.json();
      detail = typeof b?.detail === "string" ? b.detail : JSON.stringify(b?.detail ?? b);
    } catch {
      /* keep status text */
    }
    throw new GeoApiError(response.status, detail);
  }
  return response.json() as Promise<GeoAnalysisRun>;
}

/** Read filtered events without treating same-day movement context as an exact visit match.
 * Inputs: source identity, complete applied scope, selected kinds and cap. Output: rows, total and scope semantics.
 * Effects: a read-only POST cached by every input; use instead of the date-only endpoint when visit filters are applied. */
export function useGeoScopedEvents(sha: string, scope: GeoScope, kinds: string[], limit: number, enabled = true) {
  const basis = useGeoBasis();
  return useQuery({
    queryKey: ["geo", sha, "scoped-events", scope, kinds, limit, basisOptions(basis)],
    enabled: !!sha && enabled,
    staleTime: 60_000,
    retry: false,
    queryFn: async ({ signal }) => {
      const response = await fetch(`${GEO_API_BASE}/sources/${sha}/events/query`, {
        method: "POST",
        credentials: "same-origin",
        signal,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...scope, kinds, limit, ...basisOptions(basis) }),
      });
      if (!response.ok) throw new GeoApiError(response.status, await response.text());
      return response.json() as Promise<{
        rows: Array<GeoEvent & { scope_match: string }>;
        total: number;
        truncated: boolean;
        effective_scope: { matching: string; context_days: number | null };
      }>;
    },
  });
}

export interface GeoAnnotation {
  entry: string;
  device: string;
  person: string;
  evidence: boolean;
  category: string;
  label: string;
  note: string;
  raised_at: string;
  targets: { id: string; kind: "point" | "path" | "visit" | "activity"; at: string }[];
}

export function useGeoAnnotations(sha: string, enabled: boolean) {
  const client = useQueryClient();
  const key = ["geo", sha, "annotations"];
  const url = `/sources/${encodeURIComponent(sha)}/annotations`;
  const list = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => geoGet<GeoAnnotation[]>(url, signal),
    enabled: enabled && !!sha,
    staleTime: 30_000,
    retry: false,
  });
  const save = useMutation({
    mutationFn: (data: Omit<GeoAnnotation, "targets" | "raised_at"> & { ids: string[] }) =>
      geoSend<GeoAnnotation>(url, "POST", data),
    onSuccess: async (item) => {
      await client.cancelQueries({ queryKey: key });
      client.setQueryData<GeoAnnotation[]>(key, (old) => [item, ...(old ?? []).filter((x) => x.entry !== item.entry)]);
      void client.invalidateQueries({ queryKey: key });
    },
  });
  return { list, save };
}
