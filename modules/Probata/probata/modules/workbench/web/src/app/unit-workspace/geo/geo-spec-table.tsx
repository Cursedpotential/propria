/** Draws any Geo Data table from its spec (geo-view-specs.ts): one rows hook reads the spec's source for the current
 * scope and view, one grid shows the spec's columns. Every table in the Tables and Review views is this component.
 * Inputs: the table id, the source sha, the scope and the view; `selectable` ties row clicks to the view's selection;
 * `onRow` is called with the clicked row. Output: the grid (or the read error). Effects: reads /api/geo; writes the
 * selection to the URL when selectable.
 * Byline: Claude Code · Fable 5.2 · 2026-11-10; onExport (the view's Export menu takes the CSV) Claude Code · Opus 5.5 · 2026-11-12.
 */
import { usDate, shortDay, time12, pointText, mapUrl, recordedXY } from "./geo-display.mjs";
import { useMemo, useState } from "react";
import {
  useGeoBasis,
  useGeoLocationChoices,
  geoPlaceLabel,
  geoErrorText,
  useGeoEvents,
  useGeoScopedEvents,
  useGeoLocations,
  useGeoPart,
  useGeoQuery,
  useGeoRead,
  useGeoWindow,
} from "@/lib/geo-client";
import { SummaryState } from "../workspace-summary";
import { GeoGrid, type GeoColumn } from "./geo-grid";
import { GeoVerifiedLocation, type GeoVerifiedRecord, type GeoVerifiedOriginOption } from "./geo-verified-location";
import {
  nearRowFilter,
  hasFilters,
  addDays,
  easternMidnightUtc,
  spanDays,
  toApiScope,
  type ScopeState,
} from "./geo-scope";
import { columnValue, GEO_TABLE_SPECS, type ColumnSpec, type GeoTableId, type TableSpec } from "./geo-view-specs";
import type { GeoView } from "./geo-view-state";

/** Paths, points, activities and events are read only for windows this short. The whole record (2,512 days, 6,545 paths, 39,974
 * fixes, about 5.5 MB) draws fine, so the cap is the record itself (owner 2026-11-11: "paths are broke" at Whole record). */
export const MAX_TRACK_DAYS = 4000;
export type SpecRow = Record<string, unknown> & { id: string };

/** Noise by radius (owner 2026-11-10): a point is noise when its noise_m (the radius at which it joins its stay; 0 for
 * an exact copy) is within the radius. Rows without noise_m fall back to the stored flag. Twins and flips are not noise. */
export const isNoise = (m: number | null | undefined, flagged: boolean | undefined, radius: number) =>
  m === undefined ? !!flagged : m !== null && m <= radius;

const built = new Map<ColumnSpec[], GeoColumn<SpecRow>[]>();
const builtPlain = new Map<ColumnSpec[], GeoColumn<SpecRow>[]>();
/** The grid's columns for a spec's columns (built once per switch state, so the grid sees a stable list). The two-phone
 * columns are left out unless that switch is on. */
function gridColumns(all: ColumnSpec[], dual: boolean): GeoColumn<SpecRow>[] {
  const cache = dual ? built : builtPlain;
  const columns = dual ? all : all.filter((column) => !column.dual);
  let made = cache.get(all);
  if (!made) {
    made = columns.map((column) => ({
      id: column.id,
      title: column.title,
      width: column.width,
      grow: column.grow,
      value: (row: SpecRow) => columnValue(column, row),
      displayValue: (row: SpecRow, raw: string) => {
        if (column.field === "date_local") return usDate(raw);
        if (column.field === "weekday")
          return shortDay(String(row.date_local ?? row.start_et ?? row.time_et ?? "")) || raw.slice(0, 3);
        if (column.field === "start_et" || column.field === "time_et") return time12(raw);
        if (column.field === "end_et") return time12(raw, String(row.start_et ?? ""));
        return raw;
      },
      sortValue: (row: SpecRow) => {
        const field = column.field ?? "";
        if (field.endsWith("_hm")) {
          const numeric = row[field.replace(/_hm$/, "_s")];
          if (typeof numeric === "number") return numeric;
          const value = String(columnValue(column, row) ?? "");
          const match = /^(-)?(?:(\d+)h)?\s*(?:(\d+)m)?$/.exec(value);
          if (match && (match[2] || match[3]))
            return (match[1] ? -1 : 1) * (Number(match[2] ?? 0) * 3600 + Number(match[3] ?? 0) * 60);
        }
        return columnValue(column, row);
      },
      link: column.link
        ? (row: SpecRow) => {
            const key = column.link!;
            if (key === "to_map_link" || key === "google_place_url" || (row.loc_key && !row.start_et && !row.time_et))
              return row[key] as string | undefined;
            return mapUrl(pointText(recordedXY(row, key === "start_map_link" ? "start" : "end")));
          }
        : undefined,
    }));
    cache.set(all, made);
  }
  return made;
}

/** Row limit for a table that reads any date range: the server's own cap, above every table's whole-record count (39,974 points). */
const ALL_ROWS = 50000;

/** The rows a table spec asks for, for this scope and view. Reads share the page's cache, so a table and the map that
 * need the same rows fetch them once. `enabled` false reads nothing (the record list beside the map before Draw map). */
export function useSpecRows(
  spec: TableSpec,
  sha: string,
  scope: ScopeState,
  view: GeoView,
  enabled = true,
  anySpan = false
): { rows: SpecRow[]; error: unknown; short: boolean; loading: boolean } {
  const source = spec.source;
  const short = (anySpan || spanDays(scope) <= MAX_TRACK_DAYS) && enabled;
  const from = easternMidnightUtc(scope.start),
    to = easternMidnightUtc(addDays(scope.end, 1));
  const query = useGeoQuery(
    sha,
    !enabled
      ? null
      : source.kind === "scope"
        ? toApiScope(scope, { limit: ALL_ROWS, ...source.extra })
        : source.kind === "places"
          ? toApiScope(scope)
          : source.kind === "locations" && !view.locationAll
            ? toApiScope(scope, { include_locations: true })
            : (source.kind === "window" || source.kind === "events") && hasFilters(scope)
              ? toApiScope(scope)
              : null
  );
  // The flat table reads the GPS points only while their box is ticked.
  const withPoints = source.kind === "events" && view.kinds.point;
  const windowed = useGeoWindow<SpecRow>(
    sha,
    source.kind === "window" ? source.part : "points",
    from,
    to,
    source.kind === "window" && !anySpan ? source.limit : ALL_ROWS,
    (source.kind === "window" || withPoints) && short
  );
  const events = useGeoEvents(
    sha,
    from,
    to,
    source.kind === "events" ? (anySpan ? ALL_ROWS : source.limit) : 5000,
    source.kind === "events" && short && !hasFilters(scope)
  );
  const scopedEvents = useGeoScopedEvents(
    sha,
    toApiScope(scope),
    Object.keys(view.kinds).filter((k) => k !== "point" && view.kinds[k as keyof GeoView["kinds"]]),
    ALL_ROWS,
    source.kind === "events" && short && hasFilters(scope)
  );
  const locations = useGeoLocations(sha, "visits", source.kind === "locations" && view.locationAll && enabled);
  const part = useGeoPart<SpecRow[]>(
    sha,
    source.kind === "part" ? source.part : "review",
    source.kind === "part" && enabled
  );
  const readOptions = useMemo(
    () =>
      source.kind !== "read"
        ? {}
        : {
            from,
            to,
            ...source.options,
            ...(source.edge && view.edge ? { from_key: view.edge.from, to_key: view.edge.to } : {}),
          },
    [source, from, to, view.edge]
  );
  const read = useGeoRead<unknown>(
    sha,
    source.kind === "read" ? source.name : "trips",
    readOptions,
    enabled && source.kind === "read" && (!source.edge || !!view.edge)
  );
  const near = useMemo(() => nearRowFilter(scope), [scope]);
  const days = useMemo(
    () => (hasFilters(scope) ? new Set((query.data?.days ?? []).map((d) => d.day.slice(0, 10))) : null),
    [scope, query.data]
  );
  const rows = useMemo<SpecRow[]>(() => {
    const contextRow = (row: SpecRow) => !days || days.has(String(row.time_et ?? row.start_et ?? "").slice(0, 10));
    if (source.kind === "read") {
      const found = (
        source.rowsKey ? (read.data as Record<string, unknown> | undefined)?.[source.rowsKey] : read.data
      ) as Array<Record<string, unknown>> | undefined;
      return (found ?? []).map((row) => ({ ...row, id: source.id.map((field) => String(row[field])).join(" > ") }));
    }
    if (source.kind === "scope") return (query.data?.rows ?? []) as unknown as SpecRow[];
    if (source.kind === "places")
      return (query.data?.top_places ?? []).map((place) => ({ ...place, id: place.loc_key })) as unknown as SpecRow[];
    if (source.kind === "window") {
      const all = near
        ? (windowed.data?.rows ?? []).filter((row) => near(row as Record<string, unknown>) && contextRow(row))
        : (windowed.data?.rows ?? []).filter(contextRow);
      return source.hideNoise && view.noise
        ? all.filter(
            (row) => !isNoise(row.noise_m as number | null | undefined, row.noise as boolean | undefined, view.radius)
          )
        : all;
    }
    if (source.kind === "events") {
      const listed = (
        (hasFilters(scope) ? (scopedEvents.data?.rows ?? []) : (events.data ?? [])) as unknown as SpecRow[]
      ).filter(
        (row) => view.kinds[row.kind as keyof GeoView["kinds"]] && (!near || near(row as Record<string, unknown>))
      );
      if (!withPoints) return listed;
      const points = (windowed.data?.rows ?? [])
        .filter((row) => contextRow(row) && (!near || near(row as Record<string, unknown>)))
        .map(
          (row) =>
            ({
              ...row,
              kind: "point",
              start_et: row.time_et,
              date_local: String(row.time_et ?? "").slice(0, 10),
              type: row.noise_reason,
            }) as SpecRow
        );
      return [...listed, ...points].sort((x, y) => String(x.start_et ?? "").localeCompare(String(y.start_et ?? "")));
    }
    if (source.kind === "locations")
      return (view.locationAll ? (locations.data ?? []) : (query.data?.location_stats ?? [])).map((row) => ({
        ...row,
        id: row.loc_key,
      })) as unknown as SpecRow[];
    return part.data ?? [];
  }, [
    source,
    query.data,
    windowed.data,
    events.data,
    scopedEvents.data,
    scope,
    locations.data,
    part.data,
    read.data,
    view.noise,
    view.radius,
    view.kinds,
    near,
    withPoints,
    view.locationAll,
    days,
  ]);
  const error =
    source.kind === "scope" || source.kind === "places"
      ? query.error
      : source.kind === "window"
        ? windowed.error || query.error
        : source.kind === "events"
          ? (hasFilters(scope) ? scopedEvents.error || query.error : events.error) ||
            (withPoints ? windowed.error : null)
          : source.kind === "locations"
            ? view.locationAll
              ? locations.error
              : query.error
            : source.kind === "read"
              ? read.error
              : part.error;
  const loading =
    source.kind === "scope" || source.kind === "places"
      ? query.isFetching
      : source.kind === "window"
        ? windowed.isFetching || (hasFilters(scope) && query.isFetching)
        : source.kind === "events"
          ? (hasFilters(scope) ? scopedEvents.isFetching || query.isFetching : events.isFetching) ||
            (withPoints && windowed.isFetching)
          : source.kind === "locations"
            ? view.locationAll
              ? locations.isFetching
              : query.isFetching
            : source.kind === "read"
              ? read.isFetching
              : part.isFetching;
  return { rows, error, short, loading };
}

/** One table, from its spec. */
export function GeoSpecTable({
  table,
  sha,
  scope,
  view,
  set,
  selectable = false,
  onRow,
  height,
  showError = true,
  onExport,
  anySpan = false,
  focus,
  onOpen,
  selectedRowId,
}: {
  table: GeoTableId;
  sha: string;
  scope: ScopeState;
  view: GeoView;
  set: (patch: Partial<GeoView>) => void;
  selectable?: boolean;
  onRow?: (row: SpecRow) => void;
  height?: number;
  showError?: boolean;
  onExport?: (download: () => void) => void;
  /** True on the Tables tab: the table reads any date range, the whole record included (owner 2026-11-12 23:38). */
  anySpan?: boolean;
  focus?: { start: string; end: string } | null;
  onOpen?: (row: SpecRow) => void;
  selectedRowId?: string | null;
}) {
  const basis = useGeoBasis();
  const spec: TableSpec = GEO_TABLE_SPECS[table];
  const columns = useMemo(() => {
    const original = gridColumns(spec.columns, view.dual);
    if (!spec.columns.some((column) => column.field === "address" || column.field === "place_name")) return original;
    const location: GeoColumn<SpecRow> = {
      id: "applied-location",
      title: basis.location_basis === "verified" ? "Location (Verified view)" : "Location (Recorded view)",
      width: 220,
      value: (row: SpecRow) => geoPlaceLabel(row),
    };
    if (table === "places" || table === "locations") {
      const priority = ["visits", table === "places" ? "time" : "total", "days"];
      return [
        location,
        ...priority.flatMap((id) => original.filter((column) => column.id === id)),
        ...original.filter((column) => !priority.includes(column.id)),
      ];
    }
    const firstPlace = Math.max(
      0,
      spec.columns.findIndex((column) => column.field === "address" || column.field === "place_name")
    );
    return [...original.slice(0, firstPlace), location, ...original.slice(firstPlace)];
  }, [spec.columns, table, view.dual, basis.location_basis]);
  const { rows: loadedRows, error, short, loading } = useSpecRows(spec, sha, scope, view, true, anySpan);
  const rows = useMemo(
    () =>
      !focus
        ? loadedRows
        : loadedRows.filter((row) => {
            const start = String(row.start_et ?? row.time_et ?? "").slice(0, 10);
            const end = String(row.end_et || start).slice(0, 10);
            return start <= focus.end && end >= focus.start;
          }),
    [loadedRows, focus]
  );

  const kind = selectable ? spec.select : undefined;
  const correctionKey = JSON.stringify([sha, table, scope, focus, basis.location_basis, basis.verification_revision]);
  const [correction, setCorrection] = useState<{ key: string; ids: string[] } | null>(null);
  const selecting = correction?.key === correctionKey;
  const correctionRows = selecting ? rows.filter((row) => correction.ids.includes(row.id)) : [];
  const correctionKind = table === "visits" ? "visit" : table === "points" ? "point" : null;
  const selectedRecords: GeoVerifiedRecord[] = correctionKind
    ? correctionRows.map((row) => ({ sha, kind: correctionKind, id: row.id }))
    : [];
  const destinations = useGeoLocationChoices(selecting ? sha : "", "recorded");
  const recordedOrigins: GeoVerifiedOriginOption[] = (destinations.data ?? [])
    .filter((place) => place.first_record)
    .map((place) => ({
      sha,
      kind: "visit",
      id: place.first_record!,
      label: geoPlaceLabel(place),
      address: place.address ?? undefined,
      point: typeof place.lng === "number" && typeof place.lat === "number" ? [place.lng, place.lat] : undefined,
    }));

  if ((spec.source.kind === "window" || spec.source.kind === "events") && !short) return null;
  if (loading && !rows.length) return <SummaryState title="Reading…">{null}</SummaryState>;
  if (error)
    return showError ? (
      <SummaryState title="Read failed" error>
        {geoErrorText(error)}
      </SummaryState>
    ) : null;
  return (
    <>
      {table === "locations" ? (
        <p className="pw-geo-muted">
          {view.locationAll ? "Whole-record location totals" : "Location totals for the applied filters"} · select cells
          to copy; open Visits for supporting records.
        </p>
      ) : null}
      {(spec.source.kind === "events" || spec.source.kind === "window") && hasFilters(scope) ? (
        <p className="pw-geo-muted">
          Top-level visits match the applied filters. Other events provide context on matching Eastern days.
        </p>
      ) : null}
      {correctionKind ? (
        <div className="pw-geo-row">
          <button
            type="button"
            className="pw-geo-btn"
            aria-pressed={selecting}
            onClick={() => setCorrection(selecting ? null : { key: correctionKey, ids: [] })}
          >
            {selecting ? "Finish selecting" : "Select records for correction"}
          </button>
          {selecting ? (
            <>
              <span>{correctionRows.length} selected</span>
              <button
                type="button"
                className="pw-geo-btn"
                disabled={!rows.length || rows.length > 1000}
                onClick={() => setCorrection({ key: correctionKey, ids: rows.map((row) => row.id) })}
              >
                Select all {rows.length} shown
              </button>
              <button
                type="button"
                className="pw-geo-btn"
                disabled={!correctionRows.length}
                onClick={() => setCorrection({ key: correctionKey, ids: [] })}
              >
                Clear selection
              </button>
              {rows.length > 1000 ? <span>Choose up to 1,000 records per correction.</span> : null}
            </>
          ) : null}
        </div>
      ) : null}
      {selectedRecords.length ? (
        <GeoVerifiedLocation
          record={selectedRecords[0]}
          selectedRecords={selectedRecords}
          recordedOriginCandidates={recordedOrigins}
          onSaved={basis.onSaved}
          explicitSelection
        />
      ) : null}
      {selecting && destinations.error ? (
        <p role="alert" className="pw-geo-error">
          Destination places could not be read. {geoErrorText(destinations.error)}
        </p>
      ) : null}
      <GeoGrid
        label={
          spec.labelNoiseHidden && view.noise ? spec.labelNoiseHidden : table === "locations" ? "locations" : spec.label
        }
        fileName={spec.file.replace("{start}", focus?.start ?? scope.start).replace("{end}", focus?.end ?? scope.end)}
        rows={rows}
        columns={columns}
        height={height}
        onExport={onExport}
        selectedId={selectedRowId ?? (kind && view.selection?.kind === kind ? view.selection.id : null)}
        selectedRows={selecting ? correctionRows.map((row) => row.id) : undefined}
        onRowsSelected={
          selecting ? (chosen) => setCorrection({ key: correctionKey, ids: chosen.map((row) => row.id) }) : undefined
        }
        onOpen={selecting ? undefined : onOpen}
        openLabel={table === "places" || table === "locations" ? "Open visits" : "Open details"}
        onSelect={
          !selecting && (kind || onRow)
            ? (row) => {
                if (kind) set({ selection: { kind, id: row.id } });
                onRow?.(row);
              }
            : undefined
        }
      />
    </>
  );
}
