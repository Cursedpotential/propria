import type { GeoPoint, GeoPath } from "@/lib/geo-client";

export interface TimelineRow {
  key: string;
  id: string;
  at: string;
  instant: number;
  source?: string;
  utc?: string;
  coordinates?: string;
  gap?: { start: string; end: string };
  kind: "point" | "path" | "visit" | "activity" | "gap";
  edge: "start" | "end" | "point" | "instant";
  context?: string;
  part?: "visit" | "path" | "fix";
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
  devices?: ReadonlyMap<string, string>,
  parts?: DeviceParts
): TimelineRow[];
export function deviceRows(rows: TimelineRow[], minutes?: number): TimelineRow[][];
export function clipFocus(start: string, end: string, key?: string): { start: string; end: string } | null;
export function clipMonth(start: string, end: string, month?: string): { start: string; end: string } | null;

export type ReviewBounds = { from: string; until: string };
export function reviewBounds(day: string, hour: number): ReviewBounds;
export function inWindow(bounds: ReviewBounds | undefined, start: string, end?: string | null): boolean;

export type DeviceParts = Map<
  string,
  {
    kind: "fix" | "visit" | "path";
    device: 1 | 2;
    fixes: { id: string; t: number; lat: number; lng: number; at: string }[];
    start: string;
    end: string;
    seconds: number;
  }[]
>;
export function deviceParts(
  points: GeoPoint[],
  devices: ReadonlyMap<string, string>,
  options?: { radius?: number; dwell?: number; pause?: number }
): DeviceParts;
