/** Geo Data reads for the Workspace Geo Data card: the Platform API's read-only `/api/geo` routes over Vestigia's
 * analysis/geo SurrealDB database (server/geo). Every route calls one stored SurrealDB function, so these shapes match
 * Surreal Studio's saved queries. Every time is Eastern text ("YYYY-MM-DD HH:MM:SS"); windows report their true count.
 * Same origin, session cookie; reads only.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10.
 */
import { useQuery } from "@tanstack/react-query";

export const GEO_API_BASE = "/api/geo";

export interface GeoSource { id: string; sha256: string; subject?: string | null; file_names: string[]; first_start?: string; last_end?: string; segment_count: number; point_count: number; loaded_at?: string }
export interface GeoSummary {
  source: string; subject?: string | null; first_et: string; last_et: string; timezone: string; crs: string;
  points: number; paths: number; visits_top_level: number; visits_nested: number; activities: number;
  visits_with_address: number; visits_with_google_place: number; points_with_address: number; review_open: number;
  visit_method: string; loaded_at?: string;
}
export interface GeoWindow<T> { rows: T[]; total_in_window: number; truncated: boolean; limit: number; from: string; to: string }
export interface GeoVisit {
  id: string; start_et: string; end_et: string; duration_hm: string; duration_s: number; type?: string | null; level0: boolean;
  lat: number; lng: number; visit_probability?: number | null; place_probability?: number | null;
  address?: string | null; place_name?: string | null; google_place_name?: string | null; google_address?: string | null;
  google_place_url?: string | null; map_link?: string | null; overnight: boolean; at_home?: boolean | null;
  home_address?: string | null; home_distance_mi?: number | null; radar_match?: string | null;
  radar_request_m?: number | null; radar_answer_m?: number | null;
}
export interface GeoActivity {
  id: string; start_et: string; end_et: string; duration_hm: string; type?: string | null; raw_type: string; distance_mi?: number | null;
  start?: [number, number] | null; end?: [number, number] | null;
  start_address?: string | null; start_place_name?: string | null; start_map_link?: string | null;
  end_address?: string | null; end_place_name?: string | null; end_map_link?: string | null; route_points?: number; overnight: boolean;
}
export interface GeoPath {
  id: string; start_et: string; end_et: string; duration_hm: string; distance_mi: number; alignment?: string | null;
  activity?: string | null; point_count: number; points: Array<[number, number, number]>; point_times_et: string[];
}
export interface GeoPoint {
  id: string; time_et: string; lng: number; lat: number; path: string; gap_prev_hm?: string | null; step_mi?: number | null;
  duplicate_of?: string | null; address?: string | null; place_name?: string | null; map_link?: string | null;
  radar_match?: string | null; radar_request_m?: number | null; radar_answer_m?: number | null;
}
export interface GeoHome { id: string; address: string; start_date: string; end_date?: string | null; location: { coordinates: [number, number] } | [number, number] | string; address_source?: string | null; map_link?: string | null }
export interface GeoLocationStat {
  id: string; loc_key: string; kind: "google_place" | "address"; google_place_name?: string | null; google_address?: string | null;
  google_place_url?: string | null; address?: string | null; place_name?: string | null; lat?: number | null; lng?: number | null;
  map_link?: string | null; top_type?: string | null; visits: number; days: number; months_active: number;
  first_visit: string; last_visit: string; span_days: number; longest_gap_days?: number | null;
  total_hm: string; avg_hm: string; median_hm: string; longest_hm: string; longest_on?: string | null; shortest_hm: string; shortest_on?: string | null;
  total_s: number; avg_s: number; overnights: number; overnight_pct: number; late_nights: number; late_night_pct: number;
  weekend_pct: number; at_home_pct: number; avg_home_mi?: number | null; earliest_arrival: string; latest_arrival: string;
  earliest_departure: string; latest_departure: string; peak_hour: number; top_weekday: string;
  by_weekday: Record<string, number>; by_hour: number[]; by_year: Record<string, number>; dd_off_visit_points: number;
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
  constructor(readonly status: number, message: string) { super(message); }
}

/** GET one /api/geo route and return its JSON; a non-2xx answer becomes GeoApiError carrying the server's detail. */
export async function geoGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${GEO_API_BASE}${path}`, { credentials: "same-origin", signal, headers: { Accept: "application/json" } });
  if (!response.ok) {
    let detail = response.statusText;
    try { const body = await response.json(); detail = typeof body?.detail === "string" ? body.detail : JSON.stringify(body?.detail ?? body); } catch { /* keep status text */ }
    throw new GeoApiError(response.status, detail);
  }
  return response.json() as Promise<T>;
}

/** One sentence naming the service and the failure, for the card's error state. */
export function geoErrorText(error: unknown): string {
  if (error instanceof GeoApiError) return `Geo database returned ${error.status}: ${error.message}`;
  return error instanceof Error ? `Geo database could not be reached: ${error.message}` : "Geo database could not be reached.";
}

const windowQuery = (from: string, to: string, limit: number) => `from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}&limit=${limit}`;

export const geoKeys = {
  sources: ["geo", "sources"] as const,
  summary: (sha: string) => ["geo", sha, "summary"] as const,
  window: (sha: string, kind: string, from: string, to: string) => ["geo", sha, kind, from, to] as const,
  locations: (sha: string, order: GeoLocationOrder) => ["geo", sha, "locations", order] as const,
  part: (sha: string, part: string) => ["geo", sha, part] as const,
  homes: ["geo", "homes"] as const,
};

/** Loaded geo exports. */
export function useGeoSources() {
  return useQuery({ queryKey: geoKeys.sources, queryFn: ({ signal }) => geoGet<GeoSource[]>("/sources", signal), staleTime: 60_000, retry: false });
}
/** Card summary for one export; disabled until a source is known. */
export function useGeoSummary(sha: string) {
  return useQuery({ queryKey: geoKeys.summary(sha), queryFn: ({ signal }) => geoGet<GeoSummary>(`/sources/${sha}/summary`, signal), enabled: !!sha, staleTime: 60_000, retry: false });
}
/** One windowed read: visits, activities, paths or points in [from, to). */
export function useGeoWindow<T>(sha: string, kind: "visits" | "activities" | "paths" | "points", from: string, to: string, limit: number, enabled = true) {
  return useQuery({
    queryKey: geoKeys.window(sha, kind, from, to), enabled: !!sha && enabled, staleTime: 60_000, retry: false,
    queryFn: ({ signal }) => geoGet<GeoWindow<T>>(`/sources/${sha}/${kind}?${windowQuery(from, to, limit)}`, signal),
  });
}
/** Visited-location analytics rows (stored table geo_location_stats). */
export function useGeoLocations(sha: string, order: GeoLocationOrder) {
  return useQuery({ queryKey: geoKeys.locations(sha, order), enabled: !!sha, staleTime: 60_000, retry: false,
    queryFn: ({ signal }) => geoGet<GeoLocationStat[]>(`/sources/${sha}/locations?order=${order}&limit=2000`, signal) });
}
/** Any other per-source read (monthly, hour-grid, overnights, late-night, cells, review, dual-device). */
export function useGeoPart<T>(sha: string, part: string, enabled = true) {
  return useQuery({ queryKey: geoKeys.part(sha, part), enabled: !!sha && enabled, staleTime: 60_000, retry: false,
    queryFn: ({ signal }) => geoGet<T>(`/sources/${sha}/${part}`, signal) });
}
/** The home bases. */
export function useGeoHomes() {
  return useQuery({ queryKey: geoKeys.homes, queryFn: ({ signal }) => geoGet<GeoHome[]>("/homes", signal), staleTime: 300_000, retry: false });
}
