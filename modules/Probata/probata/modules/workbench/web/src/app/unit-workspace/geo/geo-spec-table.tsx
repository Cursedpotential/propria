/** Draws any Geo Data table from its spec (geo-view-specs.ts): one rows hook reads the spec's source for the current
 * scope and view, one grid shows the spec's columns. Every table in the Tables and Review views is this component.
 * Inputs: the table id, the source sha, the scope and the view; `selectable` ties row clicks to the view's selection;
 * `onRow` is called with the clicked row. Output: the grid (or the read error). Effects: reads /api/geo; writes the
 * selection to the URL when selectable.
 * Byline: Claude Code · Fable 5.2 · 2026-11-10; onExport (the view's Export menu takes the CSV) Claude Code · Opus 5.5 · 2026-11-12.
 */
import { useMemo } from "react";
import { geoErrorText, useGeoEvents, useGeoLocations, useGeoPart, useGeoQuery, useGeoRead, useGeoWindow } from "@/lib/geo-client";
import { SummaryState } from "../workspace-summary";
import { GeoGrid, type GeoColumn } from "./geo-grid";
import { nearRowFilter, addDays, easternMidnightUtc, spanDays, toApiScope, type ScopeState } from "./geo-scope";
import { columnValue, GEO_TABLE_SPECS, type ColumnSpec, type GeoTableId, type TableSpec } from "./geo-view-specs";
import type { GeoView } from "./geo-view-state";

/** Paths, points, activities and events are read only for windows this short. The whole record (2,512 days, 6,545 paths, 39,974
 * fixes, about 5.5 MB) draws fine, so the cap is the record itself (owner 2026-11-11: "paths are broke" at Whole record). */
export const MAX_TRACK_DAYS = 4000;
export type SpecRow = Record<string, unknown> & { id: string };

/** Noise by radius (owner 2026-11-10): a point is noise when its noise_m (the radius at which it joins its stay; 0 for
 * an exact copy) is within the radius. Rows without noise_m fall back to the stored flag. Twins and flips are not noise. */
export const isNoise = (m: number | null | undefined, flagged: boolean | undefined, radius: number) => m === undefined ? !!flagged : m !== null && m <= radius;

const built = new Map<ColumnSpec[], GeoColumn<SpecRow>[]>();
const builtPlain = new Map<ColumnSpec[], GeoColumn<SpecRow>[]>();
/** The grid's columns for a spec's columns (built once per switch state, so the grid sees a stable list). The two-phone
 * columns are left out unless that switch is on. */
function gridColumns(all: ColumnSpec[], dual: boolean): GeoColumn<SpecRow>[] {
  const cache = dual ? built : builtPlain;
  const columns = dual ? all : all.filter(column => !column.dual);
  let made = cache.get(all);
  if (!made) {
    made = columns.map(column => ({ id: column.id, title: column.title, width: column.width, grow: column.grow, value: (row: SpecRow) => columnValue(column, row),
      link: column.link ? (row: SpecRow) => row[column.link as string] as string | null | undefined : undefined }));
    cache.set(all, made);
  }
  return made;
}

/** Row limit for a table that reads any date range: the server's own cap, above every table's whole-record count (39,974 points). */
const ALL_ROWS = 50000;

/** The rows a table spec asks for, for this scope and view. Reads share the page's cache, so a table and the map that
 * need the same rows fetch them once. `enabled` false reads nothing (the record list beside the map before Draw map). */
export function useSpecRows(spec: TableSpec, sha: string, scope: ScopeState, view: GeoView, enabled = true, anySpan = false): { rows: SpecRow[]; error: unknown; short: boolean; loading: boolean } {
  const source = spec.source;
  const short = (anySpan || spanDays(scope) <= MAX_TRACK_DAYS) && enabled;
  const from = easternMidnightUtc(scope.start), to = easternMidnightUtc(addDays(scope.end, 1));
  const query = useGeoQuery(sha, !enabled ? null : source.kind === "scope" ? toApiScope(scope, source.extra) : source.kind === "places" ? toApiScope(scope) : null);
  // The flat table reads the GPS points only while their box is ticked.
  const withPoints = source.kind === "events" && view.kinds.point;
  const windowed = useGeoWindow<SpecRow>(sha, source.kind === "window" ? source.part : "points", from, to, source.kind === "window" && !anySpan ? source.limit : ALL_ROWS, (source.kind === "window" || withPoints) && short);
  const events = useGeoEvents(sha, from, to, source.kind === "events" ? (anySpan ? ALL_ROWS : source.limit) : 5000, source.kind === "events" && short);
  const locations = useGeoLocations(sha, "visits", source.kind === "locations" && enabled);
  const part = useGeoPart<SpecRow[]>(sha, source.kind === "part" ? source.part : "review", source.kind === "part" && enabled);
  const readOptions = useMemo(() => source.kind !== "read" ? {} : { from, to, ...source.options, ...(source.edge && view.edge ? { from_key: view.edge.from, to_key: view.edge.to } : {}) },
    [source, from, to, view.edge]);
  const read = useGeoRead<unknown>(sha, source.kind === "read" ? source.name : "trips", readOptions, enabled && source.kind === "read" && (!source.edge || !!view.edge));
  const near = useMemo(() => nearRowFilter(scope), [scope]);
  const rows = useMemo<SpecRow[]>(() => {
    if (source.kind === "read") {
      const found = (source.rowsKey ? (read.data as Record<string, unknown> | undefined)?.[source.rowsKey] : read.data) as Array<Record<string, unknown>> | undefined;
      return (found ?? []).map(row => ({ ...row, id: source.id.map(field => String(row[field])).join(" > ") }));
    }
    if (source.kind === "scope") return (query.data?.rows ?? []) as unknown as SpecRow[];
    if (source.kind === "places") return (query.data?.top_places ?? []).map(place => ({ ...place, id: place.loc_key })) as unknown as SpecRow[];
    if (source.kind === "window") {
      const all = near ? (windowed.data?.rows ?? []).filter(row => near(row as Record<string, unknown>)) : windowed.data?.rows ?? [];
      return source.hideNoise && view.noise ? all.filter(row => !isNoise(row.noise_m as number | null | undefined, row.noise as boolean | undefined, view.radius)) : all;
    }
    if (source.kind === "events") {
      const listed = ((events.data ?? []) as unknown as SpecRow[]).filter(row => view.kinds[row.kind as keyof GeoView["kinds"]] && (!near || near(row as Record<string, unknown>)));
      if (!withPoints) return listed;
      const points = (windowed.data?.rows ?? []).filter(row => !near || near(row as Record<string, unknown>)).map(row => ({ ...row, kind: "point", start_et: row.time_et,
        date_local: String(row.time_et ?? "").slice(0, 10), type: row.noise_reason } as SpecRow));
      return [...listed, ...points].sort((x, y) => String(x.start_et ?? "").localeCompare(String(y.start_et ?? "")));
    }
    if (source.kind === "locations") return (locations.data ?? []) as unknown as SpecRow[];
    return part.data ?? [];
  }, [source, query.data, windowed.data, events.data, locations.data, part.data, read.data, view.noise, view.radius, view.kinds, near, withPoints]);
  const error = source.kind === "scope" || source.kind === "places" ? query.error : source.kind === "window" ? windowed.error : source.kind === "events" ? events.error
    : source.kind === "locations" ? locations.error : source.kind === "read" ? read.error : part.error;
  const loading = source.kind === "scope" || source.kind === "places" ? query.isFetching : source.kind === "window" ? windowed.isFetching : source.kind === "events" ? events.isFetching || (withPoints && windowed.isFetching)
    : source.kind === "locations" ? locations.isFetching : source.kind === "read" ? read.isFetching : part.isFetching;
  return { rows, error, short, loading };
}

/** One table, from its spec. */
export function GeoSpecTable({ table, sha, scope, view, set, selectable = false, onRow, height, showError = true, onExport, anySpan = false }: { table: GeoTableId; sha: string; scope: ScopeState; view: GeoView;
  set: (patch: Partial<GeoView>) => void; selectable?: boolean; onRow?: (row: SpecRow) => void; height?: number; showError?: boolean; onExport?: (download: () => void) => void;
  /** True on the Tables tab: the table reads any date range, the whole record included (owner 2026-11-12 23:38). */
  anySpan?: boolean }) {
  const spec: TableSpec = GEO_TABLE_SPECS[table];
  const { rows, error, short, loading } = useSpecRows(spec, sha, scope, view, true, anySpan);
  const kind = selectable ? spec.select : undefined;
  if ((spec.source.kind === "window" || spec.source.kind === "events") && !short) return null;
  if (loading && !rows.length) return <SummaryState title="Reading…">{null}</SummaryState>;
  if (error) return showError ? <SummaryState title="Read failed" error>{geoErrorText(error)}</SummaryState> : null;
  return <GeoGrid label={spec.labelNoiseHidden && view.noise ? spec.labelNoiseHidden : spec.label} fileName={spec.file.replace("{start}", scope.start).replace("{end}", scope.end)}
    rows={rows} columns={gridColumns(spec.columns, view.dual)} height={height} onExport={onExport} selectedId={kind && view.selection?.kind === kind ? view.selection.id : null}
    onSelect={kind || onRow ? row => { if (kind) set({ selection: { kind, id: row.id } }); onRow?.(row); } : undefined} />;
}
