import type { TimelineRow } from "./geo-chronology.mjs";

export type Fix = { id: string; lng: number; lat: number };
export type Pixel = { x: number; y: number };
export type Box = { left: number; top: number; width: number; height: number };
export type Batch = (kind: "point" | "visit", ids: string[]) => string | undefined;

// Project actual symbols' centers. A cluster can contain points on either side of a boundary.
export function hitsInBox(rows: readonly Fix[], project: (xy: [number, number]) => Pixel, box: Box) {
  const ids = new Set<string>();
  for (const row of rows) {
    if (!Number.isFinite(row.lng) || !Number.isFinite(row.lat) || Math.abs(row.lat) > 90 || Math.abs(row.lng) > 180)
      continue;
    const { x, y } = project([row.lng, row.lat]);
    if (x >= box.left && x <= box.left + box.width && y >= box.top && y <= box.top + box.height) ids.add(row.id);
  }
  return [...ids];
}

export const maxBatch = 1000; // AnnotationRequest.ids in server/geo/annotations.py

// Use the inspector's ordered, source-clock timeline. Never fill the time between observations.
export function framesFor(rows: TimelineRow[], hidden: Set<string>, device: number, path: string) {
  return rows.filter(
    (row) =>
      row.kind === "point" &&
      Number.isFinite(row.instant) &&
      !hidden.has(row.id) &&
      (!device || row.device === device) &&
      (!path || row.path === path)
  );
}

export function interruption(a: TimelineRow, b: TimelineRow | undefined, pause: number) {
  if (!b) return "";
  const minutes = (b.instant - a.instant) / 60000;
  if (minutes >= pause && minutes > 0) return Math.round(minutes).toLocaleString() + " min between points";
  if (b.longInterval && a.path === b.path && a.device === b.device) return "Long interval";
  return "";
}

export function selectRows(rows: TimelineRow[], kind: "visit" | "point", ids: string[]) {
  const wanted = new Set(ids);
  const matches = new Map<string, TimelineRow>();
  for (const row of rows) if (row.kind === kind && wanted.has(row.id) && !matches.has(row.id)) matches.set(row.id, row);
  return matches;
}
