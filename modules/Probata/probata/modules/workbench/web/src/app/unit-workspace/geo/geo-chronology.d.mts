import type { GeoPoint, GeoPath } from "@/lib/geo-client";

export interface TimelineRow {
  key: string;
  id: string;
  at: string;
  instant: number;
  source?: string;
  utc?: string;
  coordinates?: string;
  link?: string;
  kind: "point" | "path" | "visit" | "activity" | "gap";
  edge: "start" | "end" | "point" | "instant";
  context?: string;
  pathTag?: string;
  label: string;
  item: string;
  address?: string;
  device?: 1 | 2;
  path?: string;
  seconds?: number;
  longInterval?: boolean;
  meters?: number;
}

export function sourceDay(value?: string): string | undefined;
export function chronology(
  events: readonly Record<string, unknown>[],
  points: GeoPoint[],
  paths: GeoPath[],
  start: string,
  end: string,
  devices?: ReadonlyMap<string, string>
): TimelineRow[];
export function deviceRows(rows: TimelineRow[], minutes?: number): TimelineRow[][];
export function clipMonth(start: string, end: string, month?: string): { start: string; end: string } | null;
