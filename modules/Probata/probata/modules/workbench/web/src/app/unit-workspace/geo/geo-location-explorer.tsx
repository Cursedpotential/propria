/**
 * Location summary and real-location map for a selected Geo summary row.
 * Inputs: source SHA, the untouched selected row, an explicit Open visits callback, and optional title/scope label.
 * Output: recorded metadata and a MapLibre map at that row's coordinates, falling back only to the matching loc_key
 * in GET /api/geo/sources/{sha}/location-choices (geo-client.ts GeoLocationChoice). No visit rows are manufactured.
 * Effects: read-only location-choice and selected-location visit queries, public basemap tile requests, camera movement when the selection changes.
 * Navigation occurs only through Open visits; selecting a table cell or inspecting a map point does not navigate.
 * Donor: geo-map.tsx MapLibre setup, OSM/Esri/CARTO basemaps, NavigationControl, ScaleControl and ResizeObserver.
 * Source: owner Geo workflow request, 2026-11-13; existing Platform API location-choice and summary contracts.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import {
  useGeoBasis,
  geoPlaceLabel,
  geoErrorText,
  useGeoLocationChoices,
  useGeoQuery,
  type GeoScope,
  type GeoQueryRow,
  type GeoLocationChoice,
} from "@/lib/geo-client";
import { GeoGrid, type GeoColumn } from "./geo-grid";
import { GENESEE_CENTER, GENESEE_ZOOM } from "./geo-colors";
import "./geo-location-explorer.css";

type MLMap = import("maplibre-gl").Map;
type MapLib = typeof import("maplibre-gl");
type Base = "streets" | "satellite" | "dark";
type LocationRow = Record<string, unknown>;

/** Accept only actual finite latitude/longitude values in their geographic ranges, preserving valid zero values. */
function coordinates(row: { lat?: unknown; lng?: unknown } | null | undefined): [number, number] | null {
  const lng = row?.lng,
    lat = row?.lat;
  return typeof lng === "number" &&
    typeof lat === "number" &&
    Number.isFinite(lng) &&
    Number.isFinite(lat) &&
    Math.abs(lng) <= 180 &&
    Math.abs(lat) <= 90
    ? [lng, lat]
    : null;
}
/** Return the source's supplied place label, preserving full identifying details. */
function locationName(row: LocationRow | GeoLocationChoice | null | undefined): string {
  return geoPlaceLabel(row) || String(row?.google_address || row?.loc_key || "Selected location");
}
/** Accept only web links supplied by the source row/catalog. */
function webLink(value: unknown): string | null {
  if (typeof value !== "string") return null;
  try {
    const url = new URL(value);
    return ["https:", "http:"].includes(url.protocol) ? url.href : null;
  } catch {
    return null;
  }
}
/** Reuse the Geo map's actual street and rooftop basemaps, including provider attribution. */
function mapStyle(base: Base): string | import("maplibre-gl").StyleSpecification {
  if (base === "dark") return "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json";
  if (base === "streets")
    return {
      version: 8,
      sources: {
        osm: {
          type: "raster",
          tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
          tileSize: 256,
          maxzoom: 19,
          attribution: "© OpenStreetMap contributors",
        },
      },
      layers: [{ id: "osm", type: "raster", source: "osm" }],
    };
  const esri = (path: string): import("maplibre-gl").RasterSourceSpecification => ({
    type: "raster",
    tiles: [`https://server.arcgisonline.com/ArcGIS/rest/services/${path}/MapServer/tile/{z}/{y}/{x}`],
    tileSize: 256,
    maxzoom: 19,
    attribution: "Imagery and labels © Esri and its data providers",
  });
  return {
    version: 8,
    sources: {
      imagery: esri("World_Imagery"),
      roads: esri("Reference/World_Transportation"),
      names: esri("Reference/World_Boundaries_and_Places"),
    },
    layers: [
      { id: "imagery", type: "raster", source: "imagery" },
      { id: "roads", type: "raster", source: "roads" },
      { id: "names", type: "raster", source: "names" },
    ],
  };
}
/** Convert actual coordinate-bearing catalog locations into map points; missing coordinates remain absent. */
function catalogFeatures(rows: GeoLocationChoice[]): GeoJSON.FeatureCollection {
  return {
    type: "FeatureCollection",
    features: rows.flatMap((row) => {
      const point = coordinates(row);
      return point
        ? [
            {
              type: "Feature" as const,
              geometry: { type: "Point" as const, coordinates: point },
              properties: {
                loc_key: row.loc_key,
                label: locationName(row),
                address: row.address ?? "",
                visits: row.visits,
              },
            },
          ]
        : [];
    }),
  };
}

/** Show one location beside its table; parent owns table selection, navigation, scope and resizable panel layout. */
export function GeoLocationExplorer({
  sha,
  selected,
  onOpenVisits,
  title = "Location details",
  scopeLabel,
  visitScope,
}: {
  sha: string;
  selected: LocationRow | null;
  onOpenVisits: (row: LocationRow) => void;
  title?: string;
  scopeLabel?: string;
  visitScope: GeoScope;
}) {
  const basis = useGeoBasis();
  const choices = useGeoLocationChoices(sha);
  const visitQuery = useGeoQuery(
    sha,
    typeof selected?.loc_key === "string"
      ? {
          ...visitScope,
          loc_keys: [selected.loc_key],
          include_locations: false,
          limit: 50000,
        }
      : null
  );
  const visitRows = useMemo(
    () =>
      [...(visitQuery.data?.rows ?? [])].sort(
        (a, b) => a.start_et.localeCompare(b.start_et) || a.id.localeCompare(b.id)
      ),
    [visitQuery.data]
  );
  const firstVisit = visitRows[0],
    lastVisit = visitRows[visitRows.length - 1];
  const visitColumns: GeoColumn<GeoQueryRow>[] = useMemo(
    () => [
      { id: "date", title: "Date (ET)", width: 115, value: (row) => row.start_et.slice(0, 10) },
      { id: "arrived", title: "Arrived (ET)", width: 165, value: (row) => row.start_et },
      { id: "left", title: "Left (ET)", width: 165, value: (row) => row.end_et },
      { id: "stay", title: "Stay", width: 90, value: (row) => row.duration_hm, sortValue: (row) => row.duration_s },
    ],
    []
  );

  const fallback = choices.data?.find(
    (row) => typeof selected?.loc_key === "string" && row.loc_key === selected.loc_key
  );
  const selectedPoint = coordinates(selected) ?? coordinates(fallback);
  const catalog = useMemo(() => catalogFeatures(choices.data ?? []), [choices.data]);
  const name = locationName(selected);
  const address = typeof selected?.address === "string" ? selected.address : fallback?.address;
  const link = webLink(selected?.map_link) ?? webLink(selected?.google_place_url) ?? webLink(fallback?.map_link);
  const pointKey = selectedPoint ? `${sha}:${String(selected?.loc_key ?? "")}:${selectedPoint.join(",")}` : null;
  const pointLng = selectedPoint?.[0],
    pointLat = selectedPoint?.[1];
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MLMap | null>(null);
  const libRef = useRef<MapLib | null>(null);
  const markerRef = useRef<import("maplibre-gl").Marker | null>(null);
  const lastFocus = useRef<string | null>(null);
  const fittedSource = useRef<string | null>(null);
  const currentBase = useRef<Base>("streets");
  const [basemap, setBasemap] = useState<Base>("streets");
  const [mapState, setMapState] = useState<"loading" | "ready" | "error">("loading");
  const [mapError, setMapError] = useState("");
  const [styleVersion, setStyleVersion] = useState(0);
  const popupRef = useRef<import("maplibre-gl").Popup | null>(null);
  const [retry, setRetry] = useState(0);
  const latestCatalog = useRef(catalog);
  useEffect(() => {
    latestCatalog.current = catalog;
  }, [catalog]);

  useEffect(() => {
    const element = container.current;
    if (!element) return;
    let cancelled = false;
    let owned: MLMap | null = null;
    let observer: ResizeObserver | null = null;
    (async () => {
      try {
        const lib = await import("maplibre-gl");
        await import("maplibre-gl/dist/maplibre-gl.css");
        if (cancelled) return;
        libRef.current = lib;
        const map = new lib.Map({
          container: element,
          style: mapStyle(currentBase.current),
          center: GENESEE_CENTER,
          zoom: GENESEE_ZOOM,
          attributionControl: { compact: true },
        });
        owned = map;
        mapRef.current = map;
        map.addControl(new lib.NavigationControl({ visualizePitch: false }), "top-right");
        map.addControl(new lib.ScaleControl({ unit: "imperial" }), "bottom-left");
        observer = new ResizeObserver(() => map.resize());
        observer.observe(element);
        map.on("error", (event) => {
          if (!cancelled) setMapError(event.error?.message ?? "A basemap resource could not load.");
        });
        map.on("style.load", () => {
          if (cancelled) return;
          const tokens = getComputedStyle(element);
          map.addSource("location-catalog", { type: "geojson", data: latestCatalog.current });
          map.addLayer({
            id: "location-catalog-dots",
            type: "circle",
            source: "location-catalog",
            paint: {
              "circle-radius": 4,
              "circle-color": tokens.getPropertyValue("--pw-color-accent").trim(),
              "circle-opacity": 0.7,
              "circle-stroke-color": tokens.getPropertyValue("--pw-color-surface").trim(),
              "circle-stroke-width": 1,
            },
          });
          setMapState("ready");
          setStyleVersion((v) => v + 1);
        });
        map.on("click", "location-catalog-dots", (event) => {
          const feature = event.features?.[0];
          if (!feature || feature.geometry.type !== "Point") return;
          const content = document.createElement("div");
          const heading = document.createElement("strong");
          heading.textContent = String(feature.properties?.label ?? "Location");
          content.append(heading);
          const count = document.createElement("div");
          count.textContent = `${Number(feature.properties?.visits ?? 0).toLocaleString()} catalog visits · all dates`;
          content.append(count);
          popupRef.current?.remove();
          popupRef.current = new lib.Popup({ closeButton: true, offset: 8 })
            .setLngLat(feature.geometry.coordinates as [number, number])
            .setDOMContent(content)
            .addTo(map);
        });
        map.on("mouseenter", "location-catalog-dots", () => {
          map.getCanvas().style.cursor = "pointer";
        });
        map.on("mouseleave", "location-catalog-dots", () => {
          map.getCanvas().style.cursor = "";
        });
      } catch (error) {
        if (!cancelled) {
          setMapState("error");
          setMapError(error instanceof Error ? error.message : String(error));
        }
      }
    })();
    return () => {
      cancelled = true;
      observer?.disconnect();
      popupRef.current?.remove();
      popupRef.current = null;
      markerRef.current?.remove();
      markerRef.current = null;
      owned?.remove();
      if (mapRef.current === owned) mapRef.current = null;
      lastFocus.current = null;
      fittedSource.current = null;
    };
  }, [retry]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || currentBase.current === basemap) return;
    currentBase.current = basemap;
    setMapState("loading");
    setMapError("");
    map.setStyle(mapStyle(basemap), { diff: false });
  }, [basemap, mapState]);

  useEffect(() => {
    const map = mapRef.current,
      lib = libRef.current;
    if (!map || !lib || mapState !== "ready") return;
    (map.getSource("location-catalog") as import("maplibre-gl").GeoJSONSource | undefined)?.setData(catalog);
    // Fit actual source locations once, only before a selection. Later catalog refreshes preserve the operator's camera.
    if (fittedSource.current !== sha && !pointKey && catalog.features.length) {
      const points = catalog.features.map((f) => (f.geometry as GeoJSON.Point).coordinates as [number, number]);
      const bounds = new lib.LngLatBounds(points[0], points[0]);
      points.forEach((point) => bounds.extend(point));
      map.fitBounds(bounds, { padding: 32, maxZoom: 12, duration: 0 });
      fittedSource.current = sha;
    }
  }, [catalog, sha, pointKey, mapState, styleVersion]);

  useEffect(() => {
    const map = mapRef.current,
      lib = libRef.current;
    if (!map || !lib || mapState !== "ready") return;
    markerRef.current?.remove();
    markerRef.current = null;
    if (pointLng === undefined || pointLat === undefined || !pointKey) {
      lastFocus.current = null;
      return;
    }
    const marker = document.createElement("button");
    marker.type = "button";
    marker.className = "pw-geo-location-pin";
    marker.setAttribute("aria-label", `Selected location: ${name}`);
    const content = document.createElement("div");
    const heading = document.createElement("strong");
    heading.textContent = name;
    content.append(heading);
    if (address && address !== name) {
      const line = document.createElement("div");
      line.textContent = address;
      content.append(line);
    }
    markerRef.current = new lib.Marker({ element: marker })
      .setLngLat([pointLng, pointLat])
      .setPopup(new lib.Popup({ offset: 14 }).setDOMContent(content))
      .addTo(map);
    if (lastFocus.current !== pointKey) {
      popupRef.current?.remove();
      popupRef.current = null;
      map.flyTo({
        center: [pointLng, pointLat],
        zoom: Math.max(map.getZoom(), 15),
        duration: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 500,
      });
      lastFocus.current = pointKey;
      fittedSource.current = sha;
    }
  }, [pointLng, pointLat, pointKey, name, address, sha, mapState, styleVersion]);

  const metrics: Array<[string, unknown]> = selected
    ? [
        ["Visits", selected.visits],
        ["Days", selected.days],
        ["Time at location", selected.total_hm],
        ["Overnights", selected.overnights],
        ["Late nights", selected.late_nights],
        ["First visit (ET)", selected.first_visit],
        ["Last visit (ET)", selected.last_visit],
      ].filter((item): item is [string, unknown] => item[1] !== undefined && item[1] !== null && item[1] !== "")
    : [];
  const canOpen = !!selected && typeof selected.loc_key === "string" && !!selected.loc_key;
  const recenter = () => {
    const map = mapRef.current;
    if (map && selectedPoint) map.flyTo({ center: selectedPoint, zoom: Math.max(map.getZoom(), 15), duration: 400 });
  };
  return (
    <section className="pw-geo-location-explorer" aria-label={title}>
      <header className="pw-geo-location-heading">
        <h3>{title}</h3>
        {scopeLabel ? <span>{scopeLabel}</span> : null}
      </header>
      {selected ? (
        <>
          <div className="pw-geo-location-dates" aria-live="polite">
            {visitQuery.isPending ? (
              <p role="status">Reading visit dates…</p>
            ) : visitQuery.error ? (
              <p className="pw-geo-error" role="alert">
                Visit dates could not be read: {geoErrorText(visitQuery.error)}
              </p>
            ) : firstVisit ? (
              <>
                <strong>
                  {visitRows.length === 1 ? "Visit date" : "First visit"}: {firstVisit.start_et.slice(0, 10)} (ET)
                </strong>
                {visitRows.length === 1 ? (
                  <span>
                    Arrived {firstVisit.start_et.slice(11)} · Left{" "}
                    {firstVisit.end_et.slice(0, 10) !== firstVisit.start_et.slice(0, 10)
                      ? firstVisit.end_et
                      : firstVisit.end_et.slice(11)}{" "}
                    (ET)
                  </span>
                ) : (
                  <span>Last visit: {lastVisit.start_et} (ET)</span>
                )}
              </>
            ) : (
              <p>No visits match this location and the applied filters.</p>
            )}
          </div>
        </>
      ) : null}
      <div className="pw-geo-location-map-tools">
        <label>
          Map{" "}
          <select aria-label="Location basemap" value={basemap} onChange={(e) => setBasemap(e.target.value as Base)}>
            <option value="streets">Streets</option>
            <option value="satellite">Satellite</option>
            <option value="dark">Dark</option>
          </select>
        </label>
        <button
          type="button"
          className="pw-geo-btn"
          disabled={!selectedPoint || mapState !== "ready"}
          onClick={recenter}
        >
          Center selected
        </button>
      </div>
      <div className="pw-geo-location-map">
        <div ref={container} className="pw-geo-location-canvas" role="region" aria-label="Selected location map" />
        {mapState === "loading" && (
          <span className="pw-geo-location-map-state" role="status">
            Loading map…
          </span>
        )}
        {mapState === "error" && (
          <div className="pw-geo-location-map-state" role="alert">
            Map failed: {mapError}{" "}
            <button
              type="button"
              className="pw-geo-btn"
              onClick={() => {
                setMapState("loading");
                setMapError("");
                setRetry((n) => n + 1);
              }}
            >
              Retry map
            </button>
          </div>
        )}
      </div>
      {mapError && mapState !== "error" ? (
        <p className="pw-geo-error" role="alert">
          Basemap resource: {mapError}
        </p>
      ) : null}
      {choices.error ? (
        <p className="pw-geo-error" role="alert">
          {geoErrorText(choices.error)}
        </p>
      ) : null}
      {selected ? (
        <div className="pw-geo-location-summary">
          <div className="pw-geo-location-name">
            <strong>{name}</strong>
            {address && address !== name ? <span>{address}</span> : null}
          </div>
          {metrics.length ? (
            <dl className="pw-geo-location-metrics">
              {metrics.map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{String(value)}</dd>
                </div>
              ))}
            </dl>
          ) : null}
          {selectedPoint ? (
            <p className="pw-geo-location-caption">
              {selectedPoint[1].toFixed(6)}, {selectedPoint[0].toFixed(6)}
              {coordinates(selected) ? "" : " · position from this export’s location catalog"}
            </p>
          ) : (
            <p className="pw-geo-location-caption">
              {choices.isPending
                ? "Reading recorded location coordinates…"
                : "No recorded coordinates available for this location."}
            </p>
          )}
          {visitRows.length > 0 ? (
            <details className="pw-geo-location-visit-history" open>
              <summary>
                {visitRows.length.toLocaleString()} dated {visitRows.length === 1 ? "visit" : "visits"}
                {visitQuery.data?.truncated ? " shown (result limit reached)" : ""}
              </summary>
              <GeoGrid
                rows={visitRows}
                columns={visitColumns}
                label="Visits at selected location"
                fileName="locationvisits.csv"
                height={Math.min(260, Math.max(140, visitRows.length * 28 + 80))}
              />
            </details>
          ) : null}
          <div className="pw-geo-location-actions">
            <button
              type="button"
              className="pw-geo-btn pw-geo-primary"
              disabled={!canOpen}
              onClick={() => {
                if (selected && canOpen) onOpenVisits(selected);
              }}
            >
              Open visits
            </button>
            {link ? (
              <a className="pw-geo-btn" href={link} target="_blank" rel="noreferrer">
                External map
              </a>
            ) : null}
          </div>
        </div>
      ) : (
        <p className="pw-geo-location-empty">
          Select a location in the table to see its map and summary. Open visits then lists its individual visits.
        </p>
      )}
      <p className="pw-geo-location-caption">
        Blue dots: {basis.location_basis} locations in this export, all dates. Ring: selected location.
      </p>
    </section>
  );
}
