import type { GeoPoint, GeoPath } from "@/lib/geo-client";

export interface TimelineRow {
  key: string;
  id: string;
  at: string;
  instant: number;
  kind: "point" | "path" | "visit" | "activity" | "gap";
  edge: "start" | "end" | "point";
  label: string;
  item: string;
  path?: string;
  seconds?: number;
  longInterval?: boolean;
  meters?: number;
}

export function chronology(
  events: readonly Record<string, unknown>[],
  points: GeoPoint[],
  paths: GeoPath[],
  start: string,
  end: string
): TimelineRow[];
export function clipMonth(start: string, end: string, month?: string): { start: string; end: string } | null;
