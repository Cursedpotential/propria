/** Shared Geo Data colours and types, kept apart from the map so the map (and MapLibre) stays in its own lazy chunk.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10.
 */
export type GeoSelection = { kind: "visit" | "activity" | "path" | "point" | "home" | "location"; id: string } | null;
export interface GeoLayers {
  visits: boolean;
  activities: boolean;
  paths: boolean;
  points: boolean;
  homes: boolean;
  heat: boolean;
}
export const VISIT_COLOR = "#66B5FF";
export const PATH_COLOR = "#B797FF";
export const ACTIVITY_COLOR = "#7FE0D0";
export const GPS_POINT_COLOR = "#FFB454";
/** The second-device layer (twin and flip fixes). */
export const DUAL_COLOR = "#FF8793";
/** Where the map opens: Genesee County, Michigan, [lng, lat] (owner 2026-11-11 23:26), and its zoom. */
export const GENESEE_CENTER: [number, number] = [-83.685, 43.105];
export const GENESEE_ZOOM = 10;
import type { GoogleBasemap } from "./geo-google-basemap";

export type Basemap =
  | GoogleBasemap
  | "carto-dark"
  | "carto-light"
  | "satellite"
  | "esri-streets"
  | "osm"
  | "ofm-dark"
  | "ofm-liberty"
  | "stadia-dark"
  | "stadia-bright";

export const TYPE_COLORS: Record<string, string> = {
  HOME: "#58D7AF",
  INFERRED_HOME: "#2FB38C",
  WORK: "#C6A0FF",
  INFERRED_WORK: "#9E7BE0",
  SEARCHED_ADDRESS: "#FFB86B",
  ALIASED_LOCATION: "#FF8793",
  UNKNOWN: "#5AA8F7",
};
export const ALIGNMENT_COLORS: Record<string, string> = {
  aligned: "#5AA8F7",
  partial: "#FFB86B",
  multi_activity: "#C6A0FF",
  no_activity: "#FF5C70",
  single_point: "#9AA1A9",
};
