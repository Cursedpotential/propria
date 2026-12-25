import type { GeoCorrectionNotice } from "@/lib/geo-client";
/** Expanded Geo Data module (redesign rev 3, owner-approved 2026-11-11; vestigia/docs/design/2026-11-11-geo-data-redesign-mockup.html
 * and -notes.md). Top to bottom: the title and the export picker (person and timeline, from GET /api/geo/sources), the record
 * totals, the filter bar every view follows (geo-scope-bar.tsx), and one card of six views: Map (map with a Layers panel and
 * the record list beside it), Tables, Charts, Analysis, Review and Reports, each with its Export menu and, when it does not
 * follow the filters, a label saying so ("All dates", "Filters not applied").
 * The page holds no state of its own: the view is in the URL (geo-view-state.ts, through TanStack Router); tables are drawn
 * from the spec registry (geo-view-specs.ts). Layer changes apply immediately. Times are Eastern.
 * Inputs: none (`geo_source` in the URL picks an export when several are loaded). Effects: reads /api/geo (Run analysis posts a
 * read); opening a link opens a new tab; view changes write the URL; Export downloads files.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10; URL state and view specs Claude Code · Fable 5.2 · 2026-11-10; redesign rev 3
 * Claude Code · Opus 5.5 · 2026-11-12.
 */
import { MapTools, LayerOptions } from "./geo-map-tools";
import { PointReplay } from "./geo-point-replay";
import type { FeatureGroup } from "./geo-basemap-features";
import type { Batch } from "./geo-explore-model";
import { useBrowserSearchParams } from "@/lib/router-compat";
import { useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import {
  GeoBasisContext,
  useGeoBasis,
  useGeoVerificationStatus,
  geoErrorText,
  geoGapPoints,
  useGeoBasemapKeys,
  useGeoFlags,
  useGeoAnnotations,
  type GeoAnnotation,
  useGeoHomes,
  useGeoLocationChoices,
  useGeoPart,
  useGeoQuery,
  useGeoSources,
  useGeoSourceCatalog,
  GEO_LEDGER_CONTRACT,
  isGeoLedgerSummary,
  useGeoSummary,
  useGeoWindow,
  type GeoActivity,
  type GeoMonthly,
  type GeoPath,
  type GeoPoint,
  type GeoQueryResult,
  type GeoVisit,
  type GeoWindow,
} from "@/lib/geo-client";
import { SummaryFields, SummaryState } from "../workspace-summary";
import {
  ACTIVITY_COLOR,
  GPS_POINT_COLOR,
  VISIT_COLOR,
  PATH_COLOR,
  ALIGNMENT_COLORS,
  DUAL_COLOR,
  TYPE_COLORS,
  type Basemap,
  type GeoSelection,
} from "./geo-colors";
import type { ExportItem } from "./geo-analysis";
import { downloadCsv } from "./geo-grid";
import { shortDay, usDate } from "./geo-display.mjs";
import { Grip, usePaneSize } from "./geo-pane";
import { TrackTimeline } from "./geo-track-timeline";
import { GeoMark } from "./geo-mark";
import { SavedNotes, type NoteTools } from "./geo-annotation-editor";
import { mapAssets } from "./geo-map-assets";
import {
  chronology,
  clipFocus,
  sourceDay,
  deviceParts,
  reviewBounds,
  inWindow,
  type ReviewBounds,
} from "./geo-chronology.mjs";
import { defaults, deviceReview, type DeviceEpisode } from "./geo-device-review.mjs";
import { DeviceReview } from "./geo-device-review-bar";
import { GeoRecords, type GeoListRow } from "./geo-records";
import { GeoTrackViewLinks } from "./geo-track-analysis";
import { GeoScopeBar } from "./geo-scope-bar";
import {
  nearRowFilter,
  hasFilters,
  defaultScope,
  initialWindowScope,
  spanDays,
  toApiScope,
  easternMidnightUtc,
  addDays,
  type ScopeState,
} from "./geo-scope";
import { GeoSpecTable, isNoise as noiseAt, MAX_TRACK_DAYS, useSpecRows } from "./geo-spec-table";
import {
  columnValue,
  GEO_TABLE_SPECS,
  GEO_VIEWS,
  tabsOf,
  tabSpec,
  type GeoViewId,
  type TableSpec,
} from "./geo-view-specs";
import { EVENT_KINDS, useGeoView, type GeoView } from "./geo-view-state";
import { GOOGLE_BASEMAPS, googleTilesKey } from "./geo-google-basemap";
import "./geo.css";

const GeoLocationExplorer = lazy(() =>
  import("./geo-location-explorer").then((m) => ({ default: m.GeoLocationExplorer }))
);
const GeoMap = lazy(() => import("./geo-map").then((m) => ({ default: m.GeoMap })));
const GeoCharts = lazy(() => import("./geo-scope-charts").then((m) => ({ default: m.GeoCharts })));
const GeoAccuracy = lazy(() => import("./geo-accuracy").then((m) => ({ default: m.GeoAccuracy })));
const GeoPatterns = lazy(() => import("./geo-patterns").then((m) => ({ default: m.GeoPatterns })));
const GeoAnalysisView = lazy(() => import("./geo-analysis").then((m) => ({ default: m.GeoAnalysisView })));
const GeoStalls = lazy(() => import("./geo-stalls").then((m) => ({ default: m.GeoStalls })));
const GeoFlagged = lazy(() => import("./geo-review").then((m) => ({ default: m.GeoFlagged })));
const GeoReports = lazy(() => import("./geo-reports").then((m) => ({ default: m.GeoReports })));

type Set = (patch: Partial<GeoView>, options?: { push?: boolean }) => void;
type Register = (items: ExportItem[]) => void;
/** Layers with a chronological record list. */
const DRAWN = ["visits", "activities", "paths", "points", "heat"] as const;
type Ticks = Record<(typeof DRAWN)[number], boolean>;
const LAYERS = {
  visits: ["Visits", "visit"],
  activities: ["Activities", "activity"],
  paths: ["Paths", "path"],
  points: ["GPS points", "point"],
  heat: ["Heatmap", null],
} as const;
const EMPTY: never[] = [];

function useNotes(sha: string, enabled: boolean, view: GeoView, set: Set): NoteTools {
  const notes = useGeoAnnotations(sha, enabled);
  const devices = useMemo(() => {
    const map = new Map<string, string>();
    for (const item of notes.list.data ?? []) {
      if (!item.device) continue;
      for (const t of item.targets) if (t.kind === "point" && !map.has(t.id)) map.set(t.id, item.device);
    }
    return map;
  }, [notes.list.data]);
  const jump = (target: GeoAnnotation["targets"][number]) => {
    const day = target.at.slice(0, 10);
    set(
      {
        tab: "map",
        scope: defaultScope(day, day),
        monthFocus: undefined,
        detailDay: null,
        follow: null,
        selection: { kind: target.kind, id: target.id },
        layers: { ...view.layers, visits: true, points: true, paths: true, activities: true },
      },
      { push: true }
    );
  };
  return { ...notes, devices, jump };
}
const fallback = <p className="pw-geo-empty">Loading…</p>;

/** Keep one map mounted while the inspector, selected point and month change. */
function MapView({
  month,
  bounds,
  sha,
  scope,
  a,
  view,
  set,
  registerExport,
}: {
  sha: string;
  scope: ScopeState;
  a: GeoQueryResult | undefined;
  view: GeoView;
  set: Set;
  registerExport: Register;
  bounds?: ReviewBounds;
  month?: { start: string; end: string } | null;
}) {
  const basis = useGeoBasis();
  const { layers, basemap, play: playback, selection, noise: hideNoise, radius } = view;
  const width = usePaneSize("timeline", 37, 22, 68);
  const height = usePaneSize("map", 600, 320, 1500);
  const [layersOpen, setLayersOpen] = useState(false);
  const batchRef = useRef<Batch>(null);
  const layout = useRef<HTMLDivElement>(null);
  const [wide, setWide] = useState(false);
  const [quiet, setQuiet] = useState(false);
  const [groups, setGroups] = useState<FeatureGroup[]>([]);
  const [hiddenBase, setHiddenBase] = useState<string[]>([]);
  const [opacity, setOpacity] = useState(85);
  const [tool, setTool] = useState<"area" | "replay" | null>(null);
  const [preview, setPreview] = useState("");
  const [toolError, setToolError] = useState("");
  useEffect(() => {
    function changed() {
      setWide(document.fullscreenElement === layout.current);
    }
    document.addEventListener("fullscreenchange", changed);
    return () => document.removeEventListener("fullscreenchange", changed);
  }, []);
  function closeTools() {
    setTool(null);
    setPreview("");
    setToolError("");
  }
  function openTool(next: "area" | "replay") {
    closeTools();
    setLayersOpen(false);
    if (tool === next && pane === "timeline" && !playback) return;
    setPane("timeline");
    setFocus(null);
    setOpened(undefined);
    if (
      playback ||
      (next === "replay" && !layers.paths && !layers.points) ||
      (next === "area" && !layers.points && !layers.visits)
    ) {
      set({ play: false, layers: { ...layers, points: true, visits: next === "area" ? true : layers.visits } });
    }
    setTool(next);
  }
  const [layersRight, setLayersRight] = useState(false);
  const [layersWide, setLayersWide] = useState(false);
  const linkedFix = useBrowserSearchParams().get("g_fix");
  const [pane, setPane] = useState<"timeline" | "details" | "review">(
    selection?.kind === "path" && linkedFix?.startsWith(`path:${selection.id}:`) ? "details" : "timeline"
  );
  const reviewing = pane === "review";
  const [rings, setRings] = useState(false);
  const scan = rings || reviewing;
  const [classify, setClassify] = useState(false);
  const tools = useNotes(
    sha,
    DRAWN.some((k) => layers[k]),
    view,
    set
  );
  const locations = useGeoLocationChoices(sha);
  const [rules, setRules] = useState(defaults);
  const [stayRadius, setStayRadius] = useState(50);
  const [stayMinutes, setStayMinutes] = useState(5);
  const [opened, setOpened] = useState<DeviceEpisode>();
  const drawn = DRAWN.some((k) => layers[k]) || reviewing;
  const [focus, setFocus] = useState<[number, number] | null>(null);
  const short = spanDays(scope) <= MAX_TRACK_DAYS;
  const from = easternMidnightUtc(scope.start),
    to = easternMidnightUtc(addDays(scope.end, 1));
  const paths = useGeoWindow<GeoPath>(sha, "paths", from, to, 10000, short && (layers.paths || playback));
  const points = useGeoWindow<GeoPoint>(
    sha,
    "points",
    from,
    to,
    50000,
    short && (layers.points || layers.paths || layers.heat || reviewing || selection?.kind === "point")
  );
  // The review window must retain the original time sequence, including points
  // hidden by search, layer visibility, noise or a reviewed location override.
  const recorded = useGeoWindow<GeoPoint>(sha, "points", from, to, 50000, short && scan, true);
  const start = month?.start ?? scope.start;
  const end = month?.end ?? scope.end;
  const hasMonth = !!month;
  const within = useCallback(
    (at: string, until = at) =>
      inWindow(bounds, at, until) && (!hasMonth || (at.slice(0, 10) <= end && (until || at).slice(0, 10) >= start)),
    [start, end, hasMonth, bounds]
  );
  const review = useMemo(
    () =>
      scan && short && recorded.data && !recorded.error
        ? deviceReview(
            recorded.data.rows.filter((p) => within(p.time_et)),
            rules
          )
        : null,
    [scan, short, recorded.data, recorded.error, rules, within]
  );
  const episode = reviewing && opened && review?.episodes.includes(opened) ? opened : undefined;
  const activities = useGeoWindow<GeoActivity>(sha, "activities", from, to, 10000, short && layers.activities);
  const markers = useMemo(() => {
    if (!rings || !review) return;
    const unique = new Map<string, GeoPoint>();
    for (const group of review.episodes) for (const p of group.points) unique.set(p.id, p);
    return [...unique.values()];
  }, [rings, review]);
  // With any filter beyond the dates on, the movement layers follow the visits: only days with a visit in scope are drawn.
  const scopedDays = useMemo(
    () => (hasFilters(scope) ? new Set((a?.days ?? []).map((d) => d.day.slice(0, 10))) : null),
    [scope, a]
  );
  const near = useMemo(() => nearRowFilter(scope), [scope]);
  const keepRow = useCallback(
    (row: Record<string, unknown>, et: string) =>
      within(et, String(row.end_et || et)) && (near ? near(row) : !scopedDays || scopedDays.has(et.slice(0, 10))),
    [near, scopedDays, within]
  );
  const allActivities = useMemo(
    () => (activities.data?.rows ?? []).filter((x) => keepRow(x as unknown as Record<string, unknown>, x.start_et)),
    [activities.data, keepRow]
  );
  const allPaths = useMemo(
    () => (paths.data?.rows ?? []).filter((p) => keepRow(p as unknown as Record<string, unknown>, p.start_et)),
    [paths.data, keepRow]
  );
  const allPoints = useMemo(
    () => (points.data?.rows ?? []).filter((p) => keepRow(p as unknown as Record<string, unknown>, p.time_et)),
    [points.data, keepRow]
  );
  const parts = useMemo(
    () => deviceParts(allPoints, tools.devices, { radius: stayRadius, dwell: stayMinutes, pause: rules.pause }),
    [allPoints, tools.devices, stayRadius, stayMinutes, rules.pause]
  );
  // The GPS record inspector must also resolve a signal outside the ordinary filters.
  const inspectPoints = useMemo(() => {
    if (!review || selection?.kind !== "point" || allPoints.some((p) => p.id === selection.id)) return allPoints;
    const extra = episode?.points.find((p) => p.id === selection.id);
    return extra ? [...allPoints, extra] : allPoints;
  }, [review, episode, selection, allPoints]);
  const isNoise = useCallback(
    (m: number | null | undefined, flagged: boolean | undefined) => noiseAt(m, flagged, radius),
    [radius]
  );
  const shownPaths = useMemo(
    () =>
      !hideNoise && !hasMonth && !bounds
        ? allPaths
        : allPaths.map((p) => {
            const keep = p.points.map(
              (_, i) =>
                within(p.point_times_et[i] ?? p.start_et) &&
                (!hideNoise || !isNoise(p.point_noise_m?.[i], p.point_noise?.[i]))
            );
            return keep.every(Boolean)
              ? p
              : {
                  ...p,
                  points: p.points.filter((_, i) => keep[i]),
                  recorded_points: p.recorded_points?.filter((_, i) => keep[i]),
                  point_times_et: p.point_times_et.filter((_, i) => keep[i]),
                  point_record_ids: p.point_record_ids?.filter((_, i) => keep[i]),
                };
          }),
    [allPaths, hideNoise, isNoise, hasMonth, within, bounds]
  );
  const shownPoints = useMemo(
    () => (hideNoise ? allPoints.filter((p) => !isNoise(p.noise_m, p.noise)) : allPoints),
    [allPoints, hideNoise, isNoise]
  );
  const noiseCount = allPoints.length
    ? allPoints.filter((p) => isNoise(p.noise_m, p.noise)).length
    : allPaths.reduce(
        (n, p) => n + p.points.filter((_, i) => isNoise(p.point_noise_m?.[i], p.point_noise?.[i])).length,
        0
      );
  const homes = useGeoHomes();
  const stadiaKey = useGeoBasemapKeys().data?.stadia ?? null;
  const visitRows = a;
  const visits: GeoVisit[] = useMemo(
    () =>
      !layers.visits
        ? []
        : (visitRows?.rows ?? []).filter((r) => within(r.start_et, r.end_et)).map((r) => ({ ...r, level0: true })),
    [visitRows, layers.visits, within]
  );
  // Project interval boundaries and loaded points together before paginating.
  const spec: TableSpec = short ? GEO_TABLE_SPECS.events : GEO_TABLE_SPECS.visits;
  const listView = useMemo(
    () => ({
      ...view,
      kinds: {
        visit: layers.visits,
        activity: layers.activities,
        path: layers.paths,
        point: false,
        gap: layers.visits || layers.activities || layers.paths,
      },
    }),
    [view, layers.visits, layers.activities, layers.paths]
  );
  const loaded = useSpecRows(spec, sha, scope, listView, drawn && (short || layers.visits), short);
  const records = {
    ...loaded,
    rows: useMemo(
      () => loaded.rows.filter((r) => within(String(r.start_et), String(r.end_et || r.start_et))),
      [loaded.rows, within]
    ),
  };
  const timeline = useMemo(
    () =>
      chronology(
        records.rows,
        layers.points || layers.paths ? allPoints : [],
        layers.paths ? allPaths : [],
        start,
        end,
        tools.devices,
        parts
      ).filter((row) => inWindow(bounds, row.at)),
    [records.rows, allPoints, allPaths, layers.points, layers.paths, start, end, tools.devices, bounds, parts]
  );
  const hidden = useMemo(
    () => new globalThis.Set(hideNoise ? allPoints.filter((p) => isNoise(p.noise_m, p.noise)).map((p) => p.id) : []),
    [allPoints, hideNoise, isNoise]
  );
  const replaying = tool === "replay" && !playback && pane === "timeline" && (layers.points || layers.paths);
  const area = tool === "area" && !playback && pane === "timeline" && (layers.points || layers.visits);
  const previewPoint = replaying && preview ? shownPoints.find((p) => p.id === preview) : undefined;
  const current: GeoSelection = previewPoint ? { kind: "point", id: previewPoint.id } : replaying ? null : selection;
  const cursor =
    previewPoint ??
    (!replaying && selection?.kind === "point"
      ? (episode?.points.find((p) => p.id === selection.id) ?? allPoints.find((p) => p.id === selection.id))
      : undefined);
  const listRows = useMemo<GeoListRow[]>(() => {
    if (pane !== "details" && drawn) return [];
    const out: GeoListRow[] = records.rows.map((r) =>
      short
        ? {
            key: r.id,
            kind: r.kind as GeoListRow["kind"],
            ref: r.kind === "gap" || !r.ref ? null : String(r.ref),
            start_et: String(r.start_et ?? ""),
            row: r,
          }
        : { key: r.id, kind: "visit" as const, ref: r.id, start_et: String(r.start_et ?? ""), row: r }
    );
    // Use the explicit path-to-activity reference. Keep ambiguous or unloaded records independent.
    const pathById = new Map(allPaths.map((path) => [path.id, path]));
    const activityById = new Map(out.filter((item) => item.kind === "activity").map((item) => [item.ref, item]));
    const aligned = new Map<string, GeoListRow[]>();
    for (const item of out) {
      const path = item.kind === "path" && item.ref ? pathById.get(item.ref) : undefined;
      const activity = path?.alignment === "aligned" && path.activity ? activityById.get(path.activity) : undefined;
      if (activity?.ref) {
        const matches = aligned.get(activity.ref) ?? [];
        matches.push(item);
        aligned.set(activity.ref, matches);
      }
    }
    const grouped = new Set<string>();
    for (const [ref, matches] of aligned) {
      if (matches.length !== 1) continue;
      const activity = activityById.get(ref);
      if (activity) {
        matches[0].activity = activity;
        grouped.add(activity.key);
      }
    }
    const visiblePaths = new Set(
      out.flatMap((item) => (item.kind === "path" && item.ref && pathById.has(item.ref) ? [item.ref] : []))
    );
    // Owned GPS points are available under their path. Points without a visible parent get their own row.
    if (short && layers.points)
      for (const p of shownPoints) {
        if (visiblePaths.has(p.path)) continue;
        out.push({
          key: p.id,
          kind: "point",
          ref: p.id,
          start_et: p.time_et,
          row: p as unknown as Record<string, unknown>,
        });
      }
    return out.filter((item) => !grouped.has(item.key)).sort((x, y) => x.start_et.localeCompare(y.start_et));
  }, [records.rows, short, layers.points, allPaths, shownPoints, pane, drawn]);
  const onSelect = (next: GeoSelection) => {
    closeTools();
    setFocus(null);
    set({ selection: next });
  };
  const readError = paths.error || points.error || homes.error || activities.error || records.error;
  const partial = !!(
    points.data?.truncated ||
    paths.data?.truncated ||
    visitRows?.truncated ||
    loaded.rows.length >= 50000 ||
    readError
  );
  const waiting = records.loading || points.isFetching || paths.isFetching;
  const windowKey = JSON.stringify([sha, start, end, bounds, basis.location_basis, scope, hideNoise, radius, layers]);
  const accept: Batch = (kind, ids) => {
    if (!batchRef.current) return "Timeline unavailable";
    return batchRef.current(kind, ids);
  };
  const count = (label: "activities" | "paths" | "points", w: GeoWindow<unknown> | undefined, shown: number) =>
    w ? (
      <div className="gt-count">
        <GeoMark kind={LAYERS[label][1]} /> <span>{label}</span> <strong>{shown.toLocaleString()}</strong>
        {w.truncated ? <span> (cut at {w.limit.toLocaleString()})</span> : null}
      </div>
    ) : null;
  useEffect(() => {
    registerExport([
      {
        label: "Map image",
        run: () =>
          (document.querySelector(".pw-geo-map .maplibregl-export-control") as HTMLButtonElement | null)?.click(),
      },
      ...(drawn && records.rows.length
        ? [
            {
              label: "Records (CSV)",
              run: () => {
                const cols = spec.columns.filter((c) => reviewing || !c.dual);
                downloadCsv(
                  spec.file.replace("{start}", scope.start).replace("{end}", scope.end),
                  cols.map((c) => c.title),
                  records.rows.map((r) => cols.map((c) => String((c.link ? r[c.link] : columnValue(c, r)) ?? "")))
                );
              },
            },
          ]
        : []),
    ]);
  });
  return (
    <div
      className="pw-geo-split gt-layout"
      ref={layout}
      onKeyDown={(e) => {
        if (e.key === "Escape" && !(e.target as HTMLElement).closest(".gt-popup")) {
          closeTools();
          setLayersOpen(false);
        }
      }}
      style={{ "--gt-width": width.size + "%", "--gt-height": height.size + "px" } as CSSProperties}
    >
      <div
        className="pw-geo-mapbox gx-host"
        data-layers-right={layersRight}
        data-replay={playback && short}
        data-quiet={quiet}
        data-area={area}
        data-player={replaying}
      >
        <Suspense
          fallback={
            <div className="pw-geo-map">
              <p className="pw-geo-map-state">Loading map…</p>
            </div>
          }
        >
          <GeoMap
            scopeKey={`${sha}:${basis.location_basis}`}
            visits={visits}
            activities={short && layers.activities ? allActivities : EMPTY}
            paths={short ? shownPaths : EMPTY}
            points={short ? shownPoints : EMPTY}
            signals={recorded.error ? undefined : (episode?.points ?? markers)}
            onSignal={(id) => {
              const match = episode?.points.some((p) => p.id === id)
                ? episode
                : review?.episodes.find((r) => r.points.some((p) => p.id === id));
              if (match) {
                setOpened(match);
                setPane("review");
                setLayersOpen(false);
                onSelect({ kind: "point", id });
              }
            }}
            cursorPoint={cursor}
            homes={homes.data ?? EMPTY}
            locations={locations.data ?? EMPTY}
            devices={tools.devices}
            parts={parts}
            classify={classify}
            layers={layers}
            basemap={basemap}
            selected={current}
            box={area && !waiting ? { key: windowKey, accept, close: closeTools, partial } : undefined}
            quiet={quiet}
            opacity={opacity}
            replaying={replaying}
            features={groups}
            disabledFeatures={hiddenBase}
            onFeatures={setGroups}
            focus={focus}
            onSelect={onSelect}
            playback={playback && short}
            dual={scan}
            stadiaKey={stadiaKey}
          />
        </Suspense>
        <MapTools
          open={layersOpen}
          area={area}
          replay={replaying}
          quiet={quiet}
          wide={wide}
          canExpand={typeof document !== "undefined" && !!document.fullscreenEnabled}
          toggleLayers={() => {
            closeTools();
            setLayersOpen(!layersOpen);
          }}
          toggleQuiet={() => setQuiet(!quiet)}
          toggleWide={() => {
            void (wide ? document.exitFullscreen() : layout.current?.requestFullscreen())?.catch(() =>
              setToolError("Full screen unavailable in this browser.")
            );
          }}
          startArea={() => openTool("area")}
          startReplay={() => openTool("replay")}
          disabled={!short ? "Choose a shorter date range" : undefined}
        />
        {area && waiting && (
          <div className="gx-card gx-result" role="status">
            Waiting for map data… <button onClick={closeTools}>Close</button>
          </div>
        )}
        {toolError && (
          <button className="gx-card gx-result" onClick={() => setToolError("")}>
            {toolError} ×
          </button>
        )}
        {replaying &&
          (waiting ? (
            <div className="gx-card gx-player" role="status">
              Loading points…
            </div>
          ) : (
            <PointReplay
              key={windowKey}
              rows={timeline}
              hidden={hidden}
              pause={rules.pause}
              partial={partial}
              initial={
                selection?.kind === "point"
                  ? selection.id
                  : selection?.kind === "path"
                    ? timeline.find((r) => r.kind === "point" && r.path === selection.id)?.id
                    : undefined
              }
              preview={setPreview}
              finish={(id) => onSelect({ kind: "point", id })}
              close={closeTools}
            />
          ))}
        <div
          className="pw-geo-overlay pw-geo-layers"
          hidden={!layersOpen}
          role="group"
          aria-label="Layers"
          data-wide={layersWide}
        >
          <div className="pw-geo-layers-head">
            <button
              type="button"
              className="pw-geo-btn"
              aria-expanded={layersOpen}
              onClick={() => setLayersOpen(!layersOpen)}
            >
              Layers · Close
            </button>
            {layersOpen ? (
              <>
                <button
                  type="button"
                  className="pw-geo-btn pw-geo-icon"
                  aria-label={layersRight ? "Move layers left" : "Move layers right"}
                  onClick={() => setLayersRight(!layersRight)}
                >
                  {layersRight ? "←" : "→"}
                </button>
                <button
                  type="button"
                  className="pw-geo-btn pw-geo-icon"
                  aria-label={layersWide ? "Narrow layers" : "Widen layers"}
                  onClick={() => setLayersWide(!layersWide)}
                >
                  {layersWide ? "−" : "+"}
                </button>
              </>
            ) : null}
          </div>
          <div className="pw-geo-layers-body" hidden={!layersOpen}>
            <LayerOptions
              onPreset={(patch) => set({ layers: { ...layers, ...patch }, play: false })}
              pathsOn={layers.paths}
              opacity={opacity}
              onOpacity={setOpacity}
              groups={groups}
              hidden={hiddenBase}
              change={setHiddenBase}
            />
            <div className="gx-layer-grid">
              {(Object.keys(LAYERS) as Array<keyof Ticks>).map((k) => (
                <label key={k} className="pw-geo-check gt-layer">
                  <input
                    type="checkbox"
                    checked={layers[k]}
                    onChange={() => set({ layers: { ...layers, [k]: !layers[k] } })}
                  />
                  {k !== "heat" && <GeoMark kind={LAYERS[k][1]} />}
                  {LAYERS[k][0]}
                </label>
              ))}
              <label className="pw-geo-check gt-layer">
                <input
                  type="checkbox"
                  checked={layers.homes}
                  onChange={() => set({ layers: { ...layers, homes: !layers.homes } })}
                />
                <i className="pw-geo-dot pw-geo-dot--home" />
                Homes
              </label>
            </div>
            <hr />
            <label className="pw-geo-check gx-rings">
              <input type="checkbox" checked={rings} disabled={!short} onChange={(e) => setRings(e.target.checked)} />
              Map anomalies
            </label>
            {rings && (
              <small role="status">
                {!short
                  ? "Choose a shorter range"
                  : recorded.error
                    ? "Points unavailable"
                    : !review
                      ? "Checking recorded points…"
                      : (recorded.data?.truncated || review.skipped ? "Partial · " : "") +
                        review.episodes.length.toLocaleString() +
                        " episodes · " +
                        (markers?.length ?? 0).toLocaleString() +
                        " points"}
                <br />
                Uses recorded points in these dates, including hidden noise. Open a ring to review.
              </small>
            )}
            <button
              type="button"
              className="pw-geo-btn"
              aria-pressed={reviewing}
              onClick={() => {
                setPane(reviewing ? "timeline" : "review");
                setOpened(undefined);
                setLayersOpen(false);
              }}
            >
              {reviewing ? "Close review" : "Review anomalies"}
            </button>
            <label className="pw-geo-check">
              <input type="checkbox" checked={hideNoise} onChange={() => set({ noise: !hideNoise })} />
              Hide GPS noise{hideNoise && noiseCount ? ` (${noiseCount.toLocaleString()})` : ""}
            </label>
            <label className="pw-geo-check pw-geo-indent">
              <input
                type="number"
                min={0}
                max={500}
                step={10}
                value={radius}
                disabled={!hideNoise}
                aria-label="Noise radius, metres"
                onChange={(e) => set({ radius: Math.max(0, Math.min(500, Number(e.target.value) || 0)) })}
              />
              m
            </label>
            <label className="pw-geo-check">
              <input type="checkbox" checked={playback} disabled={!drawn} onChange={() => set({ play: !playback })} />
              Replay by day
            </label>
            {parts.size > 0 && (
              <details className="pw-geo-legend-box">
                <summary>Device visits</summary>
                <label>
                  Stay radius (m){" "}
                  <input
                    type="number"
                    min={1}
                    max={500}
                    value={stayRadius}
                    onChange={(e) => setStayRadius(Math.max(1, Math.min(500, Number(e.target.value))))}
                  />
                </label>
                <label>
                  Minimum minutes{" "}
                  <input
                    type="number"
                    min={1}
                    max={180}
                    value={stayMinutes}
                    onChange={(e) => setStayMinutes(Math.max(1, Math.min(180, Number(e.target.value))))}
                  />
                </label>
                <small>
                  Based on recorded fixes. A pause over {rules.pause} min separates runs. Rings show inferred visits.
                </small>
              </details>
            )}
            <details className="pw-geo-legend-box">
              <summary>Legend</summary>
              <dl className="gt-legend">
                <dt>
                  <GeoMark kind="visit" /> Visit
                </dt>
                <dd>Time at a place, with a start and end.</dd>
                <dt>
                  <GeoMark kind="point" /> GPS point
                </dt>
                <dd>One timestamped position. Orange for Device 1, pink for Device 2.</dd>
                <dt>
                  <GeoMark kind="path" /> Path
                </dt>
                <dd>Recorded points connected in order. P is the source segment number.</dd>
                <dt>
                  <GeoMark kind="activity" /> Activity
                </dt>
                <dd>Reported movement between two endpoints. The dashed line shows their connection.</dd>
                <dt>
                  <GeoMark kind="gap" /> Event gap
                </dt>
                <dd>Time between source events. Points can still occur here.</dd>
              </dl>
              <label className="pw-geo-check">
                <input type="checkbox" checked={classify} onChange={(e) => setClassify(e.target.checked)} />
                Color by place and path type
              </label>
              <ul className="pw-geo-legend">
                {classify &&
                  Object.entries(TYPE_COLORS).map(([type, color]) => (
                    <li key={type}>
                      <i style={{ background: color }} />
                      {type.replaceAll("_", " ").toLowerCase()}
                    </li>
                  ))}
                <li>
                  <i className="pw-geo-line" style={{ background: ACTIVITY_COLOR }} />
                  activity (dashed, start to end)
                </li>
                <li>
                  <i className="pw-geo-ring" />
                  overnight visit
                </li>
                <li>
                  <i className="pw-geo-home" />
                  home base
                </li>
                <li>
                  <i style={{ background: DUAL_COLOR }} />
                  GPS pattern for review
                </li>
                {classify &&
                  Object.entries(ALIGNMENT_COLORS).map(([kind, color]) => (
                    <li key={kind}>
                      <i className="pw-geo-line" style={{ background: color }} />
                      path: {kind.replace("_", " ")}
                    </li>
                  ))}
              </ul>
            </details>
          </div>
        </div>
        <div className="pw-geo-overlay pw-geo-maptools">
          <select
            aria-label="Basemap"
            value={basemap}
            onChange={(e) => {
              setHiddenBase([]);
              set({ basemap: e.target.value as Basemap });
            }}
          >
            <option value="carto-dark">Dark</option>
            <option value="carto-light">Light</option>
            <option value="osm">Streets</option>
            <option value="esri-streets">Streets (Esri)</option>
            <option value="satellite">Satellite</option>
            <option value="ofm-dark">Dark (OpenFreeMap)</option>
            <option value="ofm-liberty">Streets (OpenFreeMap)</option>
            <option value="stadia-dark" disabled={!stadiaKey}>
              Dark (Stadia)
            </option>
            <option value="stadia-bright" disabled={!stadiaKey}>
              Detailed (Stadia)
            </option>
            {googleTilesKey &&
              GOOGLE_BASEMAPS.map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
          </select>
        </div>
        {drawn ? (
          <div className="pw-geo-overlay pw-geo-mapcount" role="status">
            {layers.visits ? (
              <div className="gt-count">
                <GeoMark kind="visit" /> <span>visits</span> <strong>{visits.length.toLocaleString()}</strong>
                {visitRows?.truncated ? <span> (first {visits.length.toLocaleString()})</span> : null}
              </div>
            ) : null}
            {layers.activities ? count("activities", activities.data, allActivities.length) : null}
            {layers.paths || playback ? count("paths", paths.data, allPaths.length) : null}
            {layers.points || layers.heat || reviewing ? count("points", points.data, shownPoints.length) : null}
            {rings && (
              <div className="gt-count gx-alert-count">
                Anomalies{" "}
                <strong>
                  {recorded.error
                    ? "Unavailable"
                    : !review
                      ? "…"
                      : (recorded.data?.truncated || review.skipped ? "≥ " : "") +
                        review.episodes.length.toLocaleString()}
                </strong>
              </div>
            )}
          </div>
        ) : null}
        {readError ? (
          <p className="pw-geo-overlay pw-geo-maperror" role="alert">
            {geoErrorText(readError)}
          </p>
        ) : null}
      </div>
      <Grip pane={width} label="Resize timeline and map" across />
      <section className="gt-rail" aria-label="GPS records">
        {pane !== "timeline" && (
          <div className="gt-tools">
            <button
              className="pw-geo-btn"
              onClick={() => {
                setOpened(undefined);
                setPane("timeline");
              }}
            >
              ‹ Timeline
            </button>
            <strong>{reviewing ? "Anomaly review" : "Record details"}</strong>
          </div>
        )}
        {reviewing ? (
          <DeviceReview
            key={sha + start + end}
            rules={rules}
            onRules={setRules}
            episode={episode}
            onOpen={(e) => {
              setOpened(e);
              if (e) onSelect({ kind: "point", id: e.points[0].id });
            }}
            review={review}
            selected={selection?.kind === "point" ? selection.id : undefined}
            onPick={(id) => onSelect({ kind: "point", id })}
            partial={!!recorded.data?.truncated}
            error={!short ? "Select a shorter window" : recorded.error ? geoErrorText(recorded.error) : undefined}
          />
        ) : pane === "details" || !drawn ? (
          <GeoRecords
            key={sha + JSON.stringify(toApiScope(scope))}
            sha={sha}
            drawn={drawn}
            homes={homes.data ?? []}
            rows={listRows}
            paths={allPaths}
            points={inspectPoints}
            loading={records.loading}
            selection={selection}
            trackComparison={
              selection?.kind === "path" ? <GeoTrackViewLinks sha={sha} scope={scope} trackId={selection.id} /> : null
            }
            onSelect={onSelect}
            onFocus={setFocus}
            dual={false}
          />
        ) : null}
        {drawn && (
          <div className="gt-main" hidden={pane !== "timeline"}>
            <TrackTimeline
              batchRef={batchRef}
              key={sha}
              source={sha}
              lookup={(start, end, signal) => geoGapPoints(sha, start, end, signal)}
              rows={timeline}
              tools={tools}
              pairMinutes={rules.minutes}
              hidden={hidden}
              visiblePane={pane === "timeline"}
              selection={current}
              onSelect={onSelect}
              onDetails={() => {
                if (previewPoint) onSelect({ kind: "point", id: previewPoint.id });
                closeTools();
                setPane("details");
              }}
              busy={waiting}
              partial={partial}
            />
          </div>
        )}
      </section>
      <Grip pane={height} label="Resize map and timeline height" />
    </div>
  );
}

/** The Export menu beside the tabs: the labels the open view registered (nothing registered, no button); a click runs that item. */
function ExportMenu({ labels, onRun }: { labels: string[]; onRun: (label: string) => void }) {
  if (!labels.length) return null;
  return (
    <details className="pw-geo-menu">
      <summary className="pw-geo-btn">Export</summary>
      <div className="pw-geo-menu-list pw-geo-menu-list--right" role="menu">
        {labels.map((label) => (
          <button
            type="button"
            role="menuitem"
            key={label}
            onClick={(e) => {
              (e.currentTarget.closest("details") as HTMLDetailsElement | null)?.removeAttribute("open");
              onRun(label);
            }}
          >
            {label}
          </button>
        ))}
      </div>
    </details>
  );
}

/** Expanded Geo Data module. */
/** The day of one table row, under the table: that day's map with every layer drawn, the record list with details and
 * each path's points, and the row's record selected. The filters other than the dates are lifted so the whole day shows. */
function TableDay({
  sha,
  cutoff,
  day,
  view,
  set,
}: {
  sha: string;
  cutoff: number;
  day: string;
  view: GeoView;
  set: Set;
}) {
  const bounds = useMemo(() => reviewBounds(day, cutoff), [day, cutoff]);
  // Load a lead-in day to include visits and paths already open at the boundary.
  const dayScope = useMemo(() => defaultScope(addDays(day, -1), addDays(day, 1)), [day]);
  const query = useGeoQuery(sha, toApiScope(dayScope));
  // A table detail starts with all evidence layers; its map settings stay local to this pane.
  const [detailLayers, setDetailLayers] = useState<GeoView["layers"]>();
  const shown = useMemo(
    () => ({
      ...view,
      layers: detailLayers ?? { ...view.layers, visits: true, activities: true, paths: true, points: true },
    }),
    [view, detailLayers]
  );
  const changeDetail: Set = useCallback(
    ({ layers, ...patch }, opts) => {
      if (layers) setDetailLayers(layers);
      if (Object.keys(patch).length) set(patch, opts);
    },
    [set]
  );
  const noExport = useCallback(() => undefined, []);
  return (
    <MapView
      sha={sha}
      bounds={bounds}
      scope={dayScope}
      a={query.data}
      view={shown}
      set={changeDetail}
      registerExport={noExport}
    />
  );
}

export function GeoModule() {
  const catalog = useGeoSourceCatalog();
  if (catalog.isPending)
    return <SummaryState title="Reading geo data.">Listing the loaded location exports.</SummaryState>;
  if (catalog.error)
    return (
      <SummaryState title="Geo database unavailable" error>
        {geoErrorText(catalog.error)}
      </SummaryState>
    );
  if (catalog.data?.contract === GEO_LEDGER_CONTRACT) return <RebuiltGeoSources />;
  return <LegacyGeoModule />;
}

function RebuiltGeoSources() {
  const { view, set } = useGeoView();
  const sources = useGeoSources();
  const selected = sources.data?.find((item) => item.sha256 === view.source) ?? sources.data?.[0];
  const summary = useGeoSummary(selected?.sha256 ?? "");
  const facts = summary.data;
  return (
    <div className="pw-summary">
      <div className="pw-geo-row pw-geo-toolbar">
        <strong>Recorded GPS sources</strong>
        <label>
          Export{" "}
          <select
            value={selected?.sha256 ?? ""}
            onChange={(event) => set({ source: event.target.value }, { push: true })}
            disabled={!sources.data?.length}
          >
            {!sources.data?.length && <option value="">No recorded exports</option>}
            {sources.data?.map((item) => (
              <option key={item.sha256} value={item.sha256}>
                Google Timeline · {item.sha256.slice(0, 12)}
              </option>
            ))}
          </select>
        </label>
      </div>
      {!selected ? (
        <SummaryState title="No geo export loaded">The current ledger contains no registered source.</SummaryState>
      ) : summary.isPending ? (
        <SummaryState title="Reading recorded data.">Counting source-bound rows.</SummaryState>
      ) : summary.error ? (
        <SummaryState title="Source summary unavailable" error>
          {geoErrorText(summary.error)}
        </SummaryState>
      ) : isGeoLedgerSummary(facts) ? (
        <SummaryFields
          fields={[
            ["Source SHA-256", selected.sha256],
            ["Original locator", selected.locator ?? "Unavailable"],
            ["Original bytes", selected.size_bytes?.toLocaleString() ?? "Unavailable"],
            [
              "Recorded time range (ET)",
              facts.first_et && facts.last_et ? `${facts.first_et} – ${facts.last_et}` : "Unavailable",
            ],
            ["Semantic segments", facts.segment_count.toLocaleString()],
            ["Original path-point occurrences", facts.points.toLocaleString()],
            ["Recorded paths", facts.paths.toLocaleString()],
            ["Recorded visits", facts.recorded_visits.toLocaleString()],
            ["Recorded activities", facts.activities.toLocaleString()],
            ["Timeline memories", facts.timeline_memories.toLocaleString()],
          ]}
        />
      ) : (
        <SummaryState title="Source contract mismatch" error>
          The current summary did not identify the Google Timeline ledger.
        </SummaryState>
      )}
      <SummaryState title="Recorded sources only" unavailable>
        Map, event browsing, verified locations, review, annotations and reports have not yet been rebuilt for this
        ledger. No retired database is queried.
      </SummaryState>
    </div>
  );
}

function LegacyGeoModule() {
  const { view, set } = useGeoView();
  const [saved, setSaved] = useState<(GeoCorrectionNotice & { source: string }) | null>(null);
  const sources = useGeoSources();
  const source = view.source || sources.data?.[0]?.sha256 || "";
  const status = useGeoVerificationStatus(source);
  useGeoBasemapKeys();
  useEffect(() => {
    if (view.tab === "map") {
      void Promise.all([import("./geo-map"), mapAssets()]).catch(() => undefined);
    }
  }, [view.tab]);
  const summary = useGeoSummary(source);
  const targetScope =
    summary.data?.first_et && summary.data.last_et
      ? initialWindowScope(summary.data.first_et, summary.data.last_et)
      : null;
  const cache = useQueryClient();
  const onSaved = useCallback(
    (revision: number, notice?: GeoCorrectionNotice) => {
      if (notice) setSaved({ ...notice, source });
      cache.setQueryData(["geo", source, "verification-status"], { revision });
      void cache.invalidateQueries({
        queryKey: ["geo"],
        predicate: (query) => query.queryKey[2] !== "verification-status",
      });
    },
    [cache, source]
  );
  const value = useMemo(
    () => ({ source, location_basis: view.locationBasis, verification_revision: status.data?.revision, onSaved }),
    [source, view.locationBasis, status.data?.revision, onSaved]
  );
  return (
    <GeoBasisContext.Provider value={value}>
      {status.error && view.locationBasis === "verified" ? (
        <p className="pw-geo-error" role="alert">
          Verified location status could not be read. {geoErrorText(status.error)}
        </p>
      ) : null}
      {saved?.source === source ? (
        <div className="pw-geo-row pw-geo-toolbar" role="status">
          <span>
            {saved.operation === "undo" ? "Undid" : "Saved"} corrections for {saved.affectedCount} records. Original
            data is retained.
          </span>
          {saved.operation === "assign" && saved.destination ? (
            <button
              type="button"
              className="pw-geo-btn"
              disabled={!targetScope}
              onClick={() => {
                if (!targetScope) return;
                set(
                  {
                    locationBasis: "verified",
                    tab: "visits",
                    locationAll: false,
                    detailDay: null,
                    selection: null,
                    follow: null,
                    scope: { ...targetScope, locKeys: [saved.destination!.placeId] },
                  },
                  { push: true }
                );
              }}
            >
              View all visits at {saved.destination.label}
            </button>
          ) : null}
          <button type="button" className="pw-geo-btn" onClick={() => setSaved(null)}>
            Dismiss
          </button>
        </div>
      ) : null}
      <GeoModuleContent waiting={view.locationBasis === "verified" && !!source && status.isPending} />
    </GeoBasisContext.Provider>
  );
}

/** Geo views beneath the shared basis provider; source records are retained in both interpretations. */
function GeoModuleContent({ waiting }: { waiting: boolean }) {
  const { view, set, back } = useGeoView();
  const { tab, follow } = view;
  const basis = useGeoBasis();
  const sources = useGeoSources();
  const sha = view.source || sources.data?.[0]?.sha256 || "";
  const summary = useGeoSummary(sha);
  const choices = useGeoLocationChoices(waiting ? "" : sha);
  const homes = useGeoHomes();
  const monthly = useGeoPart<GeoMonthly>(sha, "monthly", !waiting);
  const flags = useGeoFlags(!waiting);
  const savedNotes = useNotes(sha, tab === "flagged", view, set);
  const s = isGeoLedgerSummary(summary.data) ? undefined : summary.data;
  const source = sources.data?.find((x) => x.sha256 === sha);
  const first = s?.first_et.slice(0, 10) ?? sourceDay(source?.first_start);
  const last = s?.last_et.slice(0, 10) ?? sourceDay(source?.last_end);
  const fallbackScope = useMemo(() => (first && last ? initialWindowScope(first, last) : null), [first, last]);
  const scopeA = view.scope ?? fallbackScope;
  const canZoom = tab === "map" || tabSpec(tab).group === "tables";
  const focused = scopeA && canZoom ? clipFocus(scopeA.start, scopeA.end, view.monthFocus) : null;
  const spec = tabSpec(tab);
  const group = spec.group;
  const queryA = useGeoQuery(sha, !waiting && scopeA ? toApiScope(scopeA, { limit: 50000 }) : null);
  const dual = useGeoPart<Record<string, number>>(sha, "dual-device", tab === "dual");
  // The open view registers its Export items (stamped with its tab, so a view that registers nothing shows no stale items);
  // the menu re-renders only when the labels change.
  const exportsRef = useRef<ExportItem[]>([]);
  const [exportLabels, setExportLabels] = useState<{ tab: string; labels: string[] }>({ tab: "", labels: [] });
  const recordsWidth = usePaneSize("records", 34, 10, 80);
  const openDay = view.detailDay;
  const [cutoff, setCutoff] = useState(4);
  const [basisNotice, setBasisNotice] = useState("");
  const [selectedLocation, setSelectedLocation] = useState<Record<string, unknown> | null>(null);
  const locationSnapshotKey = `${sha}:${basis.location_basis}:${basis.verification_revision ?? "loading"}`;
  const [locationSnapshot, setLocationSnapshot] = useState(locationSnapshotKey);
  if (locationSnapshot !== locationSnapshotKey) {
    setLocationSnapshot(locationSnapshotKey);
    setSelectedLocation(null);
  }
  const lastTabs = useRef<Partial<Record<GeoViewId, GeoView["tab"]>>>({});
  useEffect(() => {
    lastTabs.current[group] = tab;
  }, [group, tab]);
  const registerExport = useCallback<Register>(
    (items) => {
      exportsRef.current = items;
      const labels = items.map((i) => i.label);
      setExportLabels((prev) =>
        prev.tab === tab && prev.labels.join("|") === labels.join("|") ? prev : { tab, labels }
      );
    },
    [tab]
  );
  const runExport = useCallback((label: string) => exportsRef.current.find((i) => i.label === label)?.run(), []);
  const tableDownload = useRef<(() => void) | null>(null);
  const onTableExport = useCallback(
    (download: () => void) => {
      tableDownload.current = download;
      registerExport([{ label: "CSV", run: () => tableDownload.current?.() }]);
    },
    [registerExport]
  );

  if (sources.isPending || waiting || (!!sha && (!first || !last) && summary.isPending))
    return <SummaryState title="Reading geo data…">Listing the loaded location exports.</SummaryState>;
  if (sources.error || ((!first || !last) && summary.error))
    return (
      <SummaryState title="Geo database unavailable" error>
        {geoErrorText(sources.error || summary.error)}
      </SummaryState>
    );
  if (!sha || !first || !last || !scopeA)
    return (
      <SummaryState title="No geo export loaded">
        No location export has been loaded into the geo database.
      </SummaryState>
    );
  const a = queryA.data;
  const here = {
    backTab: tab,
    backStart: scopeA.start,
    backEnd: scopeA.end,
    backLoc: scopeA.locKeys,
    backScope: scopeA,
    backSelection: view.selection,
  };
  /** Follow a row (a finding, a flag, an analysis row or a visit): one change of view opens its day on the map with the record
   * selected, the visits, paths, activities and points drawn (no Draw map needed) and every event that day listed. The place
   * filter is lifted for that day so everything around the record shows. */
  const followRow = (r: Record<string, unknown>) => {
    const start = String(r.start_et ?? r.depart_et ?? ""),
      end = String(r.end_et || r.arrive_et || r.start_et || "");
    if (start.length < 10) return;
    const what = r.rule
      ? String(r.rule).replaceAll("_", " ").toLowerCase()
      : String(
          r.address ??
            r.google_place_name ??
            r.place_name ??
            (r.to_address ? `trip to ${String(r.to_address)}` : "visit")
        );
    const picked = r.to_visit
      ? { kind: "visit" as const, id: String(r.to_visit) }
      : spec.table && (GEO_TABLE_SPECS[spec.table] as TableSpec).select === "visit"
        ? { kind: "visit" as const, id: String(r.id) }
        : typeof r.path === "string"
          ? { kind: "path" as const, id: r.path }
          : typeof r.activity === "string"
            ? { kind: "activity" as const, id: r.activity }
            : null;
    set(
      {
        follow: { title: `${what} · ${start.slice(0, 16)} – ${end.slice(0, 16)}`, ...here },
        selection: picked,
        layers: { ...view.layers, visits: true, paths: true, activities: true, points: true },
        scope: defaultScope(start, end || start),
        detailDay: null,
        tab: "map",
        table: picked?.kind === "visit" ? "visits" : "events",
      },
      { push: true }
    );
  };
  /** List the visits at a place: the scope narrows to that place and the Visits table shows them. */
  const instancesRow = (r: Record<string, unknown>) =>
    set(
      {
        follow: { title: `visits at ${String(r.address ?? r.google_place_name ?? r.loc_key)}`, ...here },
        scope: {
          ...(tab === "locations" && view.locationAll ? defaultScope(first, last) : scopeA),
          locKeys: [String(r.loc_key)],
        },
        detailDay: null,
        selection: null,
        tab: "visits",
      },
      { push: true }
    );
  /** List the individual trips behind one row of the trip graph. */
  const legsRow = (r: Record<string, unknown>) =>
    set(
      {
        follow: {
          title: `trips from ${String(r.from_address ?? r.from_place ?? r.from_key)} to ${String(r.to_address ?? r.to_place ?? r.to_key)}`,
          ...here,
        },
        edge: { from: String(r.from_key), to: String(r.to_key) },
        tab: "legs",
      },
      { push: true }
    );
  const goBack = () => {
    if (openDay) {
      back({ detailDay: null });
      return;
    }
    if (follow)
      back({
        scope: follow.backScope ?? {
          ...scopeA,
          start: follow.backStart || scopeA.start,
          end: follow.backEnd || scopeA.end,
          locKeys: follow.backLoc ?? scopeA.locKeys,
        },
        tab: follow.backTab,
        table: "visits",
        selection: follow.backSelection ?? null,
        detailDay: null,
        follow: null,
        edge: null,
      });
  };
  const openGroup = (g: GeoViewId) => {
    if (g !== group) set({ tab: lastTabs.current[g] ?? (tabsOf(g)[0].id as GeoView["tab"]) });
  };
  const sub = (g: GeoViewId) => (
    <div className="pw-geo-seg" role="group" aria-label="Show">
      {tabsOf(g).map((t) => (
        <button
          type="button"
          key={t.id}
          aria-pressed={tab === t.id}
          onClick={() => set({ tab: t.id as GeoView["tab"] })}
        >
          {t.label}
        </button>
      ))}
    </div>
  );
  const nightsAway = (monthly.data?.overnights ?? []).reduce((n, m) => n + m.away, 0);
  const tiles: Array<[string, string, number | undefined]> = [
    ["Visits", VISIT_COLOR, s?.visits_top_level],
    ["Activities", ACTIVITY_COLOR, s?.activities],
    ["Paths", PATH_COLOR, s?.paths],
    ["GPS points", GPS_POINT_COLOR, s?.points],
    ["Nested visits", "", s?.visits_nested],
    ["Home bases", "#C6A0FF", homes.data?.length],
    ["Nights away", "", monthly.data ? nightsAway : undefined],
    ["Open findings", "", s?.review_open],
    ["Flagged", "", flags.data?.length],
  ];
  const summaryTabs = tabsOf("summaries");
  /** Tables: a row click opens that row's day under the table with its record selected (the table stays where it is). */
  const openRow = (r: Record<string, unknown>) => {
    const stamp = String(r.start_et ?? r.time_et ?? "");
    const date = stamp.slice(0, 10);
    const day = date.length === 10 && Number(stamp.slice(11, 13)) < cutoff ? addDays(date, -1) : date;
    if (day.length < 10) return;
    const kind = String(r.kind ?? (spec.table ? (GEO_TABLE_SPECS[spec.table] as TableSpec).select : "") ?? "");
    const selection =
      kind === "visit" || kind === "activity" || kind === "path" || kind === "point"
        ? ({ kind, id: String(r.ref ?? r.id) } as GeoSelection)
        : null;
    set({ detailDay: day, selection }, { push: true });
  };
  // Tables: the ticked record kinds are the one choice. One kind ticked shows that kind's own table; several show them together in time order.
  const OWN_TABLE: Partial<Record<keyof GeoView["kinds"], GeoView["tab"]>> = {
    visit: "visits",
    activity: "activities",
    path: "paths",
    point: "points",
  };
  const soleKind = (Object.keys(OWN_TABLE) as Array<keyof GeoView["kinds"]>).find((k) => OWN_TABLE[k] === tab);
  const ticked = soleKind
    ? (Object.fromEntries(EVENT_KINDS.map((e) => [e[0], e[0] === soleKind])) as GeoView["kinds"])
    : view.kinds;
  const tickKind = (k: keyof GeoView["kinds"]) => {
    const next = { ...ticked, [k]: !ticked[k] };
    const on = EVENT_KINDS.map((e) => e[0]).filter((e) => next[e]);
    set({
      kinds: next,
      tab: on.length === 1 && OWN_TABLE[on[0]] ? (OWN_TABLE[on[0]] as GeoView["tab"]) : "events",
      follow: null,
    });
  };
  return (
    <div className="pw-module-content pw-geo-module">
      <header className="pw-geo-top">
        <select
          className="pw-geo-who"
          aria-label="Person and timeline"
          value={sha}
          title={s ? `${s.visit_method} · ${s.timezone} · ${s.crs}` : "Location export"}
          onChange={(e) =>
            set({ source: e.target.value, scope: null, scopeB: null, selection: null, detailDay: null, follow: null })
          }
        >
          {(sources.data ?? []).map((x) => (
            <option key={x.sha256} value={x.sha256}>
              {x.subject ?? "Unknown person"} · {x.file_names[0] ?? x.sha256.slice(0, 8)} ·{" "}
              {(x.first_start ?? "").slice(0, 10)} – {(x.last_end ?? "").slice(0, 10)}
            </option>
          ))}
        </select>
        <dl
          className="pw-geo-tiles"
          aria-label="Record totals"
          title={`${first} – ${last} · ${s?.visit_method ?? "Source totals"}`}
        >
          {tiles
            .filter((t) => t[2] !== undefined)
            .map(([label, color, n]) => (
              <div key={label} className="pw-geo-tile">
                <dt>
                  {color ? <i className="pw-geo-dot" style={{ background: color }} /> : null}
                  {label}
                </dt>
                <dd>{(n ?? 0).toLocaleString()}</dd>
              </div>
            ))}
        </dl>
      </header>
      {summary.error && <p role="alert">Source totals unavailable. {geoErrorText(summary.error)}</p>}
      <div className="pw-geo-location-basis">
        <label htmlFor="geo-location-basis">Location basis</label>
        <select
          id="geo-location-basis"
          value={view.locationBasis}
          onChange={(e) => {
            setSelectedLocation(null);
            const cleared = scopeA.locKeys.length > 0 || !!view.edge;
            setBasisNotice(
              cleared
                ? "Place and route selections were cleared because their groups change with the location basis. Dates and other filters were retained."
                : ""
            );
            set(
              {
                locationBasis: e.target.value as GeoView["locationBasis"],
                ...(scopeA.locKeys.length ? { scope: { ...scopeA, locKeys: [] } } : {}),
                edge: null,
                follow: null,
                ...(view.selection?.kind === "location" ? { selection: null } : {}),
              },
              { push: true }
            );
          }}
        >
          <option value="verified">Verified — use assignments where available</option>
          <option value="recorded">Recorded — original locations</option>
        </select>
        <span className="pw-geo-muted">
          Changes immediately · all records retained
          {basis.verification_revision ? ` · revision ${basis.verification_revision}` : ""}
        </span>
      </div>
      {basisNotice ? (
        <p className="pw-geo-muted" role="status">
          {basisNotice}
        </p>
      ) : null}
      <GeoScopeBar
        key={sha}
        scope={scopeA}
        onChange={(next) => {
          setSelectedLocation(null);
          set({ scope: next, detailDay: null, monthFocus: undefined, follow: null });
        }}
        first={first}
        last={last}
        choices={choices.data ?? []}
        homes={homes.data ?? []}
        counts={a}
        fetching={queryA.isFetching}
        focus={focused ? view.monthFocus : undefined}
        onFocusMonth={
          canZoom
            ? (month) => {
                const zoom = clipFocus(scopeA.start, scopeA.end, month);
                const outside = zoom && openDay && (openDay < zoom.start || openDay > zoom.end);
                set({ monthFocus: month, ...(outside ? { detailDay: null, selection: null } : {}) });
              }
            : undefined
        }
      />
      {queryA.error ? <p className="pw-geo-error">{geoErrorText(queryA.error)}</p> : null}
      <section className="pw-geo-card pw-geo-views" aria-label="Views">
        <div className="pw-geo-tabbar">
          <div className="pw-geo-tabs" role="tablist">
            {GEO_VIEWS.map(([g, label]) => (
              <button type="button" role="tab" key={g} aria-selected={group === g} onClick={() => openGroup(g)}>
                {label}
                {g === "review" && flags.data?.length ? (
                  <span className="pw-geo-count">{flags.data.length}</span>
                ) : null}
              </button>
            ))}
          </div>
          <div className="pw-geo-tabmeta">
            {spec.badge ? (
              <span className="pw-geo-muted">
                {tab === "locations" && !view.locationAll ? "Applied filters" : spec.badge}
              </span>
            ) : null}
            <ExportMenu labels={exportLabels.tab === tab ? exportLabels.labels : []} onRun={runExport} />
          </div>
        </div>
        {follow ? (
          <div className="pw-geo-follow" role="status">
            <span>{follow.title}</span>
            <button type="button" className="pw-geo-btn" onClick={goBack}>
              Back
            </button>
          </div>
        ) : null}
        {group === "map" && (
          <MapView
            month={focused}
            sha={sha}
            scope={scopeA}
            a={a}
            view={view}
            set={set}
            registerExport={registerExport}
          />
        )}
        {(group === "tables" || group === "summaries") && spec.table && (
          <>
            <div className="pw-geo-row pw-geo-toolbar">
              {group === "tables" ? (
                <div className="pw-geo-checks" role="group" aria-label="Records listed">
                  {EVENT_KINDS.map(([k, label]) => (
                    <label key={k} className="pw-geo-check">
                      <input type="checkbox" checked={ticked[k]} onChange={() => tickKind(k)} />
                      {label}
                    </label>
                  ))}
                </div>
              ) : (
                <select
                  aria-label="Summary"
                  value={tab}
                  onChange={(e) => set({ tab: e.target.value as GeoView["tab"], follow: null })}
                >
                  {(spec.hidden ? [...summaryTabs, spec] : summaryTabs).map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.label}
                    </option>
                  ))}
                </select>
              )}
              {tab === "locations" && (
                <div className="pw-geo-seg" role="group" aria-label="Location report scope">
                  <button
                    type="button"
                    aria-pressed={!view.locationAll}
                    onClick={() => {
                      setSelectedLocation(null);
                      set({ locationAll: false });
                    }}
                  >
                    Applied filters
                  </button>
                  <button
                    type="button"
                    aria-pressed={view.locationAll}
                    onClick={() => {
                      setSelectedLocation(null);
                      set({ locationAll: true });
                    }}
                  >
                    Whole record
                  </button>
                </div>
              )}
            </div>
            <div
              style={{ "--gt-records": recordsWidth.size + "%" } as CSSProperties}
              className={
                tab === "places" || tab === "locations"
                  ? "pw-geo-location-workspace"
                  : openDay && group === "tables"
                    ? "pw-geo-record-workspace"
                    : undefined
              }
            >
              <div className="pw-geo-table-pane">
                <GeoSpecTable
                  key={spec.table}
                  table={spec.table}
                  sha={sha}
                  scope={scopeA}
                  focus={focused}
                  view={view}
                  set={set}
                  height={560}
                  onExport={onTableExport}
                  anySpan
                  selectable={group === "tables"}
                  selectedRowId={
                    tab === "places" || tab === "locations" ? String(selectedLocation?.id ?? "") : undefined
                  }
                  onRow={tab === "places" || tab === "locations" ? setSelectedLocation : undefined}
                  onOpen={
                    group === "tables"
                      ? openRow
                      : spec.rowAction === "instances" || tab === "locations"
                        ? instancesRow
                        : spec.rowAction === "legs"
                          ? legsRow
                          : spec.rowAction === "follow"
                            ? followRow
                            : undefined
                  }
                />
              </div>
              {(tab === "places" || tab === "locations") && (
                <Suspense fallback={fallback}>
                  <GeoLocationExplorer
                    sha={sha}
                    selected={selectedLocation}
                    onOpenVisits={instancesRow}
                    visitScope={toApiScope(
                      tab === "locations" && view.locationAll ? defaultScope(first, last) : scopeA
                    )}
                    scopeLabel={
                      tab === "locations" && view.locationAll ? "Whole record" : scopeA.start + " – " + scopeA.end
                    }
                  />
                </Suspense>
              )}
              {group === "tables" && openDay && (
                <Grip pane={recordsWidth} label="Resize records table and day view" across />
              )}
              {group === "tables" && openDay ? (
                <div className="pw-geo-record-detail">
                  <div className="pw-geo-row pw-geo-toolbar">
                    <h3>
                      {shortDay(openDay)} {usDate(openDay)} · ET
                    </h3>
                    <label className="gt-step">
                      Day ends
                      <select
                        className="pw-geo-input"
                        value={cutoff}
                        onChange={(e) => setCutoff(Number(e.target.value))}
                      >
                        {[0, 2, 4, 6].map((hour) => (
                          <option key={hour} value={hour}>
                            {hour ? hour + " am next day" : "Midnight"}
                          </option>
                        ))}
                      </select>
                    </label>
                    <span className="pw-geo-grow" />
                    <button type="button" className="pw-geo-btn" onClick={goBack}>
                      Back to visits
                    </button>
                  </div>
                  <TableDay sha={sha} cutoff={cutoff} day={openDay} view={view} set={set} />
                </div>
              ) : null}
            </div>
          </>
        )}

        {group === "charts" &&
          (a ? (
            <Suspense fallback={fallback}>
              <GeoCharts
                sha={sha}
                a={a}
                scope={scopeA}
                scopeB={null}
                view={view}
                set={set}
                charts={
                  view.charts.length
                    ? view.charts
                    : tab === "anomalies"
                      ? ["night-types", "gaps-time", "gaps-month", "gap-hour", "twins"]
                      : []
                }
              />
            </Suspense>
          ) : (
            <p className="pw-geo-empty">Reading…</p>
          ))}
        {group === "analysis" && (
          <>
            <div className="pw-geo-row pw-geo-toolbar">{sub("analysis")}</div>
            <Suspense fallback={fallback}>
              {tab === "analysis" && (
                <GeoAnalysisView source={sha} scope={scopeA} onDay={followRow} registerExport={registerExport} />
              )}
              {tab === "patterns" && (
                <GeoPatterns
                  from={easternMidnightUtc(scopeA.start)}
                  to={easternMidnightUtc(addDays(scopeA.end, 1))}
                  onDay={followRow}
                />
              )}
              {tab === "dual" &&
                (dual.error ? (
                  <p className="pw-geo-error">{geoErrorText(dual.error)}</p>
                ) : dual.data ? (
                  <div>
                    <p className="pw-geo-muted">Draft: candidate signals, not findings.</p>
                    <SummaryFields
                      fields={Object.entries(dual.data).map(
                        ([k, v]) => [k.replaceAll("_", " "), String(v)] as [string, string]
                      )}
                    />
                  </div>
                ) : (
                  <p className="pw-geo-empty">Reading…</p>
                ))}
            </Suspense>
          </>
        )}
        {group === "review" && (
          <>
            <div className="pw-geo-row pw-geo-toolbar">{sub("review")}</div>
            {tab === "flagged" && <SavedNotes tools={savedNotes} />}
            <Suspense fallback={fallback}>
              {tab === "flagged" && (
                <GeoFlagged
                  stalls={<GeoStalls key={sha} sha={sha} scope={toApiScope(scopeA)} />}
                  flags={flags.data}
                  error={flags.error}
                  loading={flags.isPending}
                  onRow={followRow}
                  registerExport={registerExport}
                />
              )}
              {tab === "accuracy" && <GeoAccuracy />}
              {tab === "review" && (
                <GeoSpecTable
                  table="review"
                  sha={sha}
                  scope={scopeA}
                  view={view}
                  set={set}
                  height={620}
                  onExport={onTableExport}
                  onRow={followRow}
                />
              )}
            </Suspense>
          </>
        )}
        {group === "reports" && (
          <Suspense fallback={fallback}>
            <GeoReports scope={scopeA} sha={sha} />
          </Suspense>
        )}
      </section>
    </div>
  );
}
