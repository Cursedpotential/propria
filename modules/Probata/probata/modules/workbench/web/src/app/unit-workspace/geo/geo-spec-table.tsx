/** Draws any Geo Data table from its spec (geo-view-specs.ts): one rows hook reads the spec's source for the current
 * scope and view, one grid shows the spec's columns. Every tab's table and every table under the map is this component.
 * Inputs: the table id, the source sha, the scope and the view; `selectable` ties row clicks to the view's selection;
 * `onRow` is called with the clicked row. Output: the grid (or the read error). Effects: reads /api/geo; writes the
 * selection to the URL when selectable.
 * Byline: Claude Code · Fable 5.2 · 2026-11-10.
 */
import { useMemo } from "react";
import { geoErrorText, useGeoEvents, useGeoLocations, useGeoPart, useGeoQuery, useGeoWindow } from "@/lib/geo-client";
import { SummaryState } from "../workspace-summary";
import { GeoGrid, type GeoColumn } from "./geo-grid";
import { addDays, easternMidnightUtc, spanDays, toApiScope, type ScopeState } from "./geo-scope";
import { columnValue, GEO_TABLE_SPECS, type ColumnSpec, type GeoTableId, type TableSpec } from "./geo-view-specs";
import type { GeoView } from "./geo-view-state";

/** Paths, points, activities and events are read only for windows this short. */
export const MAX_TRACK_DAYS = 92;
export type SpecRow = Record<string, unknown> & { id: string };

/** Noise by radius (owner 2026-11-10): a point is noise when its noise_m (the radius at which it joins its stay; 0 for
 * an exact copy) is within the radius. Rows without noise_m fall back to the stored flag. Twins and flips are not noise. */
export const isNoise = (m: number | null | undefined, flagged: boolean | undefined, radius: number) => m === undefined ? !!flagged : m !== null && m <= radius;

const built = new Map<ColumnSpec[], GeoColumn<SpecRow>[]>();
/** The grid's columns for a spec's columns (built once, so the grid sees a stable list). */
function gridColumns(columns: ColumnSpec[]): GeoColumn<SpecRow>[] {
  let made = built.get(columns);
  if (!made) {
    made = columns.map(column => ({ id: column.id, title: column.title, width: column.width, grow: column.grow, value: (row: SpecRow) => columnValue(column, row),
      link: column.link ? (row: SpecRow) => row[column.link as string] as string | null | undefined : undefined }));
    built.set(columns, made);
  }
  return made;
}

/** The rows a table spec asks for, for this scope and view. Reads share the page's cache, so a table and the map that
 * need the same rows fetch them once. */
export function useSpecRows(spec: TableSpec, sha: string, scope: ScopeState, view: GeoView): { rows: SpecRow[]; error: unknown; short: boolean } {
  const source = spec.source;
  const short = spanDays(scope) <= MAX_TRACK_DAYS;
  const from = easternMidnightUtc(scope.start), to = easternMidnightUtc(addDays(scope.end, 1));
  const query = useGeoQuery(sha, source.kind === "scope" ? toApiScope(scope, source.extra) : source.kind === "places" ? toApiScope(scope) : null);
  const windowed = useGeoWindow<SpecRow>(sha, source.kind === "window" ? source.part : "paths", from, to, source.kind === "window" ? source.limit : 2000, source.kind === "window" && short);
  const events = useGeoEvents(sha, from, to, source.kind === "events" ? source.limit : 5000, source.kind === "events" && short);
  const locations = useGeoLocations(sha, "visits");
  const part = useGeoPart<SpecRow[]>(sha, source.kind === "part" ? source.part : "review", source.kind === "part");
  const rows = useMemo<SpecRow[]>(() => {
    if (source.kind === "scope") return (query.data?.rows ?? []) as unknown as SpecRow[];
    if (source.kind === "places") return (query.data?.top_places ?? []).map(place => ({ ...place, id: place.loc_key })) as unknown as SpecRow[];
    if (source.kind === "window") {
      const all = windowed.data?.rows ?? [];
      return source.hideNoise && view.noise ? all.filter(row => !isNoise(row.noise_m as number | null | undefined, row.noise as boolean | undefined, view.radius)) : all;
    }
    if (source.kind === "events") return ((events.data ?? []) as unknown as SpecRow[]).filter(row => view.kinds[row.kind as keyof GeoView["kinds"]]);
    if (source.kind === "locations") return (locations.data ?? []) as unknown as SpecRow[];
    return part.data ?? [];
  }, [source, query.data, windowed.data, events.data, locations.data, part.data, view.noise, view.radius, view.kinds]);
  const error = source.kind === "scope" || source.kind === "places" ? query.error : source.kind === "window" ? windowed.error : source.kind === "events" ? events.error
    : source.kind === "locations" ? locations.error : part.error;
  return { rows, error, short };
}

/** One table, from its spec. */
export function GeoSpecTable({ table, sha, scope, view, set, selectable = false, onRow, height, showError = true }: { table: GeoTableId; sha: string; scope: ScopeState; view: GeoView;
  set: (patch: Partial<GeoView>) => void; selectable?: boolean; onRow?: (row: SpecRow) => void; height?: number; showError?: boolean }) {
  const spec: TableSpec = GEO_TABLE_SPECS[table];
  const { rows, error, short } = useSpecRows(spec, sha, scope, view);
  const kind = selectable ? spec.select : undefined;
  if ((spec.source.kind === "window" || spec.source.kind === "events") && !short) return null;
  if (error) return showError ? <SummaryState title="Read failed" error>{geoErrorText(error)}</SummaryState> : null;
  return <GeoGrid label={spec.labelNoiseHidden && view.noise ? spec.labelNoiseHidden : spec.label} fileName={spec.file.replace("{start}", scope.start).replace("{end}", scope.end)}
    rows={rows} columns={gridColumns(spec.columns)} height={height} selectedId={kind && view.selection?.kind === kind ? view.selection.id : null}
    onSelect={kind || onRow ? row => { if (kind) set({ selection: { kind, id: row.id } }); onRow?.(row); } : undefined} />;
}
