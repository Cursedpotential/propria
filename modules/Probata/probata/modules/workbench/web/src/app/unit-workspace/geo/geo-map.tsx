import type { DeviceParts } from "./geo-chronology.mjs";
import { mapAssets } from "./geo-map-assets";
import { geoPlaceLabel } from "@/lib/geo-client";
/** Geo Data map on MapLibre GL JS with the owner's plugins (2026-11-10): spiderfy for stacked visits, temporal control
 * for day-by-day playback, export to PDF/PNG/SVG, address search over the loaded locations, and the MapLibre theme.
 * Inputs: one window of visits, paths and points, the home bases, the visited locations (for search), layer switches,
 * the selected record. Output: an interactive map; clicking a feature calls onSelect with its kind and id.
 * Effects: loads maplibre-gl and the plugins on first use (dynamic import, kept out of the main bundle); fetches basemap
 * tiles from the chosen basemap; no API fetch of its own.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10. Donor: vestigia/ui MapView (map modes, legend), rebuilt on native
 * MapLibre layers because the plugins act on MapLibre layers, not deck.gl.
 * Redesign rev 3 (Claude Code · Opus 5.5 · 2026-11-12): opens on Genesee County (owner 2026-11-11 23:26); a second-device
 * layer marks the original fixes behind review signals, independently of display filters.
 */
import { useEffect, useRef, useState } from "react";
import { AreaSelect } from "./geo-area-select";
import { basemapGroups, type FeatureGroup } from "./geo-basemap-features";
import type { Batch } from "./geo-explore-model";
import type { GeoHome, GeoLocationChoice, GeoPath, GeoPoint, GeoVisit, GeoActivity } from "@/lib/geo-client";
import {
  ALIGNMENT_COLORS,
  TYPE_COLORS,
  type Basemap,
  type GeoLayers,
  type GeoSelection,
  GPS_POINT_COLOR,
  VISIT_COLOR,
  PATH_COLOR,
  DUAL_COLOR,
  GENESEE_CENTER,
} from "./geo-colors";

import { isGoogleBasemap, openGoogleBasemap } from "./geo-google-basemap";

type NativeBasemap = Exclude<Basemap, import("./geo-google-basemap").GoogleBasemap>;

type MapLib = typeof import("maplibre-gl");
type MLMap = import("maplibre-gl").Map;

/* Basemaps the owner can switch between. Carto's public tiles are the interim choice: the self-hosted Michigan PMTiles
 * basemap (plan G4, on first once sized) replaces them as the default; both stay selectable (modular, multiple). */
const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services";
const raster = (path: string) => ({
  type: "raster" as const,
  tiles: [`${ESRI}/${path}/MapServer/tile/{z}/{y}/{x}`],
  tileSize: 256,
  maxzoom: 19,
  attribution: "Imagery and labels © Esri and its data providers",
});
/* Owner 2026-11-10 12:36: "road names and roof tops". OpenStreetMap and Esri streets name every road; Satellite is Esri
 * World Imagery (real rooftops) with Esri's road and place-name overlays on top. Carto Voyager drew grey blocks on the
 * owner's phone and was dropped, with plain satellite and topographic (owner 13:01). */
const GLYPHS = "https://tiles.basemaps.cartocdn.com/fonts/{fontstack}/{range}.pbf";
/** A one-layer raster style (the glyphs are for our own count labels drawn on top). */
const one = (
  id: string,
  source: import("maplibre-gl").RasterSourceSpecification
): import("maplibre-gl").StyleSpecification => ({
  version: 8,
  glyphs: GLYPHS,
  sources: { [id]: source },
  layers: [{ id, type: "raster", source: id }],
});
const BASEMAPS: Record<NativeBasemap, string | import("maplibre-gl").StyleSpecification> = {
  "carto-dark": "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
  "carto-light": "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
  satellite: {
    version: 8,
    glyphs: GLYPHS,
    sources: {
      imagery: raster("World_Imagery"),
      roads: raster("Reference/World_Transportation"),
      names: raster("Reference/World_Boundaries_and_Places"),
    },
    layers: [
      { id: "imagery", type: "raster", source: "imagery" },
      { id: "roads", type: "raster", source: "roads" },
      { id: "names", type: "raster", source: "names" },
    ],
  },
  "esri-streets": one("streets", raster("World_Street_Map")),
  osm: one("osm", {
    type: "raster",
    tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
    tileSize: 256,
    maxzoom: 19,
    attribution: "© OpenStreetMap contributors",
  }),
  // Owner 2026-11-12: OpenFreeMap (free, no key) and Stadia (his key, served by /api/geo/basemap-keys) as further choices,
  // the picker Reitti has. Stadia "detailed" is its OSM Bright style, the one with a house-number layer.
  "ofm-dark": "https://tiles.openfreemap.org/styles/dark",
  "ofm-liberty": "https://tiles.openfreemap.org/styles/liberty",
  "stadia-dark": "https://tiles.stadiamaps.com/styles/alidade_smooth_dark.json",
  "stadia-bright": "https://tiles.stadiamaps.com/styles/osm_bright.json",
};
/** The style for a basemap choice; a Stadia style carries the key (Stadia then puts it on its own tile addresses). */
const styleOf = (basemap: NativeBasemap, stadiaKey?: string | null) => {
  const style = BASEMAPS[basemap];
  if (!basemap.startsWith("stadia-") || typeof style !== "string") return style;
  if (stadiaKey) return `${style}?api_key=${encodeURIComponent(stadiaKey)}`;
  return BASEMAPS[basemap === "stadia-bright" ? "carto-light" : "carto-dark"];
};
/** The font our own labels use: the basemap style's own label font when it names one (each provider serves only its own
 * fonts), otherwise MapLibre's default, which the Carto font server has. */
function labelFont(map: MLMap): { "text-font"?: string[] } {
  for (const layer of map.getStyle().layers ?? []) {
    const font = layer.type === "symbol" && !layer.id.startsWith("geo-") ? layer.layout?.["text-font"] : undefined;
    if (Array.isArray(font) && font.every((f) => typeof f === "string")) return { "text-font": font as string[] };
  }
  return {};
}

const fc = (features: GeoJSON.Feature[]): GeoJSON.FeatureCollection => ({ type: "FeatureCollection", features });

function visitFeatures(visits: GeoVisit[]) {
  return fc(
    visits.map((v) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: [v.lng, v.lat] },
      properties: {
        id: v.id,
        kind: "visit",
        type: v.type ?? "UNKNOWN",
        day: v.start_et.slice(0, 10),
        overnight: v.overnight,
        label: geoPlaceLabel(v),
        start: v.start_et,
      },
    }))
  );
}
function activityFeatures(activities: GeoActivity[]) {
  return fc(
    activities
      .filter((a) => a.start && a.end)
      .map((a) => ({
        type: "Feature",
        geometry: { type: "LineString", coordinates: [a.start as [number, number], a.end as [number, number]] },
        properties: {
          id: a.id,
          kind: "activity",
          day: a.start_et.slice(0, 10),
          start: a.start_et,
          type: a.type ?? a.raw_type,
        },
      }))
  );
}
function pathFeatures(paths: GeoPath[], parts: DeviceParts) {
  const features: GeoJSON.Feature[] = [];
  for (const path of paths) {
    const projected = parts.get(path.id);
    const add = (coords: number[][], second: boolean, at: string, visit = false, pointId?: string) => {
      if (!coords.length) return;
      features.push({
        type: "Feature",
        geometry:
          coords.length === 1 ? { type: "Point", coordinates: coords[0] } : { type: "LineString", coordinates: coords },
        properties: {
          id: pointId ?? path.id,
          kind: pointId ? "point" : "path",
          second,
          visit,
          alignment: path.alignment ?? "unknown",
          day: at.slice(0, 10),
          start: at,
        },
      });
    };
    if (!projected) {
      add(
        path.points.map((q) => [q[0], q[1]]),
        false,
        path.start_et
      );
      continue;
    }
    for (const segment of projected) {
      const coords = segment.fixes.map((p) => [p.lng, p.lat]);
      const marker = segment.kind !== "path";
      add(
        marker ? [coords[0]] : coords,
        segment.device === 2,
        segment.start,
        segment.kind === "visit",
        marker ? segment.fixes[0].id : undefined
      );
    }
  }
  return fc(features);
}
function pointFeatures(points: GeoPoint[], devices?: ReadonlyMap<string, string>) {
  return fc(
    points.map((p) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: [p.lng, p.lat] },
      properties: {
        id: p.id,
        kind: "point",
        second: devices?.get(p.id) === "Device 2",
        day: p.time_et.slice(0, 10),
        time: p.time_et,
      },
    }))
  );
}
function homeCoords(home: GeoHome): [number, number] | null {
  const loc = home.location as unknown;
  if (Array.isArray(loc)) return [Number(loc[0]), Number(loc[1])];
  if (loc && typeof loc === "object" && Array.isArray((loc as { coordinates?: unknown }).coordinates)) {
    const c = (loc as { coordinates: [number, number] }).coordinates;
    return [Number(c[0]), Number(c[1])];
  }
  return null;
}
function homeFeatures(homes: GeoHome[]) {
  return fc(
    homes.flatMap((h) => {
      const c = homeCoords(h);
      return c
        ? [
            {
              type: "Feature" as const,
              geometry: { type: "Point" as const, coordinates: c },
              properties: {
                id: h.id,
                kind: "home",
                label: h.address,
                range: `${h.start_date} – ${h.end_date ?? "current"}`,
              },
            },
          ]
        : [];
    })
  );
}

const matchColor = (property: string, colors: Record<string, string>, fallback: string) =>
  [
    "match",
    ["get", property],
    ...Object.entries(colors).flat(),
    fallback,
  ] as unknown as import("maplibre-gl").ExpressionSpecification;

/** Make the basemap's own street and place names readable (owner 2026-11-10 14:36: "so small and so faint that it's
 * literally impossible to read them"): every label layer of a vector basemap gets a larger size that grows with zoom, a
 * high-contrast colour and a halo. Raster basemaps carry their labels in the picture and are left alone. */
function boostLabels(map: MLMap) {
  const layers = map.getStyle()?.layers ?? [];
  const background = layers.find((l) => l.type === "background");
  const dark =
    !background ||
    String(
      (background.paint as { "background-color"?: unknown } | undefined)?.["background-color"] ?? "#000"
    ).toLowerCase() < "#8";
  for (const layer of layers) {
    if (layer.type !== "symbol" || layer.id.startsWith("geo-")) continue;
    const road = /road|street|highway|transport|bridge|tunnel|path/i.test(layer.id);
    try {
      map.setLayoutProperty(layer.id, "text-size", [
        "interpolate",
        ["linear"],
        ["zoom"],
        8,
        road ? 11 : 13,
        13,
        road ? 13 : 15,
        16,
        road ? 16 : 18,
        19,
        road ? 20 : 22,
      ]);
      map.setPaintProperty(layer.id, "text-color", dark ? "#F4F6F8" : "#14181d");
      map.setPaintProperty(layer.id, "text-halo-color", dark ? "#0b0d10" : "#ffffff");
      map.setPaintProperty(layer.id, "text-halo-width", 1.6);
      map.setPaintProperty(layer.id, "text-opacity", 1);
    } catch {
      /* a layer without text keeps its own style */
    }
  }
}

/** Add the data sources and layers to a freshly loaded style. */
function addData(map: MLMap) {
  boostLabels(map);
  map.addSource("geo-paths", { type: "geojson", data: fc([]) });
  map.addSource("geo-device-signals", { type: "geojson", data: fc([]) });
  map.addSource("geo-points", { type: "geojson", data: fc([]) });
  map.addSource("geo-activities", { type: "geojson", data: fc([]) });
  map.addSource("geo-visits", { type: "geojson", data: fc([]), cluster: true, clusterRadius: 28, clusterMaxZoom: 18 });
  map.addSource("geo-visits-flat", { type: "geojson", data: fc([]) });
  map.addSource("geo-homes", { type: "geojson", data: fc([]) });
  map.addSource("geo-track-cursor", { type: "geojson", data: fc([]) });
  map.addLayer({
    id: "geo-heat",
    type: "heatmap",
    source: "geo-points",
    layout: { visibility: "none" },
    paint: { "heatmap-radius": 18, "heatmap-intensity": 0.8, "heatmap-opacity": 0.75 },
  });
  map.addLayer({
    id: "geo-path-lines",
    type: "line",
    source: "geo-paths",
    filter: ["==", ["geometry-type"], "LineString"],
    paint: {
      "line-color": PATH_COLOR,
      "line-width": 3,
      "line-opacity": 0.85,
    },
  });
  map.addLayer({
    id: "geo-device-stops",
    type: "circle",
    source: "geo-paths",
    filter: ["==", ["geometry-type"], "Point"],
    paint: {
      "circle-radius": ["case", ["get", "visit"], 12, 4],
      "circle-color": ["case", ["get", "second"], "#F451A7", GPS_POINT_COLOR],
      "circle-opacity": 0.25,
      "circle-stroke-width": 2,
      "circle-stroke-color": ["case", ["get", "second"], "#F451A7", GPS_POINT_COLOR],
    },
  });
  const selectedLine: import("maplibre-gl").FilterSpecification = [
    "all",
    ["==", ["geometry-type"], "LineString"],
    ["==", ["get", "id"], ""],
  ];
  map.addLayer({
    id: "geo-track-selected",
    type: "line",
    source: "geo-paths",
    filter: selectedLine,
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": "#1d65c7", "line-width": 6 },
  });
  const arrow = document.createElement("canvas");
  arrow.width = 20;
  arrow.height = 20;
  const arrowContext = arrow.getContext("2d");
  if (arrowContext) {
    arrowContext.beginPath();
    arrowContext.moveTo(6, 5);
    arrowContext.lineTo(14, 10);
    arrowContext.lineTo(6, 15);
    arrowContext.strokeStyle = "#ffffff";
    arrowContext.lineWidth = 2.5;
    arrowContext.lineCap = "round";
    arrowContext.lineJoin = "round";
    arrowContext.stroke();
    map.addImage("geo-track-arrow", arrowContext.getImageData(0, 0, 20, 20));
    map.addLayer({
      id: "geo-track-direction",
      type: "symbol",
      source: "geo-paths",
      filter: selectedLine,
      layout: {
        "symbol-placement": "line",
        "symbol-spacing": 54,
        "icon-image": "geo-track-arrow",
        "icon-rotation-alignment": "map",
        "icon-keep-upright": false,
        "icon-allow-overlap": true,
        "icon-ignore-placement": true,
      },
    });
  }
  // An activity is drawn as a straight dashed line from its start to its end: Google gives only the two ends, not a route.
  map.addLayer({
    id: "geo-activity-lines",
    type: "line",
    source: "geo-activities",
    layout: { visibility: "none" },
    paint: { "line-color": "#14A990", "line-width": 3.5, "line-opacity": 1, "line-dasharray": [2, 1.5] },
  });
  map.addLayer({
    id: "geo-point-dots",
    type: "circle",
    source: "geo-points",
    layout: { visibility: "none" },
    paint: {
      "circle-radius": 4.5,
      "circle-color": ["case", ["get", "second"], "#F451A7", GPS_POINT_COLOR],
      "circle-stroke-color": "#17242C",
      "circle-stroke-width": 1.5,
    },
  });
  map.addLayer({
    id: "geo-dd-dots",
    type: "circle",
    source: "geo-device-signals",
    layout: { visibility: "none" },
    paint: {
      "circle-radius": 8,
      "circle-color": DUAL_COLOR,
      "circle-opacity": 0.18,
      "circle-stroke-color": DUAL_COLOR,
      "circle-stroke-width": 2,
    },
  });
  map.addLayer({
    id: "geo-homes",
    type: "circle",
    source: "geo-homes",
    paint: {
      "circle-radius": 11,
      "circle-color": "rgba(88,215,175,0.15)",
      "circle-stroke-color": "#58D7AF",
      "circle-stroke-width": 2.5,
    },
  });
  map.addLayer({
    id: "geo-visit-clusters",
    type: "circle",
    source: "geo-visits",
    filter: ["has", "point_count"],
    paint: {
      "circle-radius": ["step", ["get", "point_count"], 12, 10, 16, 50, 22],
      "circle-color": "rgba(90,168,247,0.35)",
      "circle-stroke-color": "#5AA8F7",
      "circle-stroke-width": 1.5,
    },
  });
  map.addLayer({
    id: "geo-visit-count",
    type: "symbol",
    source: "geo-visits",
    filter: ["has", "point_count"],
    layout: { "text-field": ["get", "point_count_abbreviated"], "text-size": 11, ...labelFont(map) },
    paint: { "text-color": "#F2F3F5" },
  });
  // Spiderfy works only on a symbol layer with a clustered source: this one carries the cluster counts and is what
  // spiderfy fans out; its leaves draw as dots coloured like the visit layer.
  map.addLayer({
    id: "geo-visit-spider",
    type: "symbol",
    source: "geo-visits",
    layout: {
      "text-field": ["case", ["has", "point_count"], "", "●"],
      "text-size": 18,
      "text-allow-overlap": true,
      "text-ignore-placement": true,
      ...labelFont(map),
    },
    paint: {
      "text-color": matchColor("type", TYPE_COLORS, "#5AA8F7"),
      "text-opacity": ["case", ["has", "point_count"], 0, 1],
    },
  });
  map.addLayer({
    id: "geo-visit-dots",
    type: "circle",
    source: "geo-visits",
    filter: ["!", ["has", "point_count"]],
    paint: {
      "circle-radius": 6,
      "circle-color": "#12283d",
      "circle-stroke-color": ["case", ["get", "overnight"], "#FFFFFF", VISIT_COLOR],
      "circle-stroke-width": 2.5,
    },
  });
  map.addLayer({
    id: "geo-track-cursor",
    type: "circle",
    source: "geo-track-cursor",
    paint: {
      "circle-radius": 7,
      "circle-color": "#ffffff",
      "circle-stroke-color": "#1d65c7",
      "circle-stroke-width": 3,
    },
  });
}

/** Mount one MapLibre map, keep its sources in step with the props, and wire the plugins. */
const noAssignments = new Map<string, string>();
const noParts: DeviceParts = new Map();
export function GeoMap({
  visits,
  activities,
  paths,
  points,
  homes,
  locations,
  devices = noAssignments,
  parts = noParts,
  classify = false,
  layers,
  basemap,
  selected,
  focus,
  onSelect,
  playback,
  dual = false,
  signals,
  onSignal,
  cursorPoint,
  stadiaKey = null,
  scopeKey = "default",
  box,
  quiet = false,
  opacity = 85,
  features,
  disabledFeatures,
  onFeatures,
  replaying = false,
}: {
  visits: GeoVisit[];
  activities: GeoActivity[];
  paths: GeoPath[];
  points: GeoPoint[];
  homes: GeoHome[];
  locations: GeoLocationChoice[];
  devices?: ReadonlyMap<string, string>;
  parts?: DeviceParts;
  classify?: boolean;
  layers: GeoLayers;
  basemap: Basemap;
  selected: GeoSelection;
  focus: [number, number] | null;
  onSelect: (selection: GeoSelection) => void;
  playback: boolean;
  dual?: boolean;
  signals?: GeoPoint[];
  onSignal?: (id: string) => void;
  cursorPoint?: GeoPoint;
  stadiaKey?: string | null;
  /** Stable source + applied scope identity; each scope fits once when its first results arrive. */
  scopeKey?: string;
  box?: { key: string; accept: Batch; close: () => void; partial: boolean };
  quiet?: boolean;
  opacity?: number;
  features?: FeatureGroup[];
  disabledFeatures?: string[];
  onFeatures?: (features: FeatureGroup[]) => void;
  replaying?: boolean;
}) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MLMap | null>(null);
  const libRef = useRef<MapLib | null>(null);
  const fittedScope = useRef<string | null>(null);
  const focusedSelection = useRef<string | null>(null);
  const focusedRequest = useRef<[number, number] | null>(null);
  const temporalRef = useRef<{ control: import("maplibre-gl").IControl; layers: string[] } | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [message, setMessage] = useState("");
  const [areaMap, setAreaMap] = useState<MLMap | null>(null);
  const [styleTick, setStyleTick] = useState(0);
  const initialBasemap = isGoogleBasemap(basemap) ? "stadia-bright" : basemap;
  const appliedBasemap = useRef<Basemap>(initialBasemap);
  const [googleAttribution, setGoogleAttribution] = useState("");
  const [basemapError, setBasemapError] = useState("");
  const appliedKey = useRef(stadiaKey);
  const onSelectRef = useRef(onSelect);
  const signalRef = useRef(onSignal);
  const locationsRef = useRef(locations);
  // Plugins call back long after mount; keep them on the latest props without recreating the map.
  useEffect(() => {
    onSelectRef.current = onSelect;
    signalRef.current = onSignal;
    locationsRef.current = locations;
  });

  // Create the map once; plugins load with it.
  useEffect(() => {
    let cancelled = false;
    const element = container.current;
    if (!element) return;
    (async () => {
      try {
        const [lib] = await mapAssets();
        if (cancelled || !container.current) return;
        libRef.current = lib;
        const map = new lib.Map({
          container: element,
          style: styleOf(initialBasemap, stadiaKey),
          center: GENESEE_CENTER,
          zoom: 14.5,
          attributionControl: { compact: true },
        });
        mapRef.current = map;
        // The initial style can finish while the optional controls are still loading.
        // Register now so geometry can draw independently of those controls and raster tiles.
        const dataReady = new Promise<void>((resolve, reject) => {
          const initialize = () => {
            if (cancelled || mapRef.current !== map) return;
            try {
              addData(map);
              setAreaMap(map);
              setState("ready");
              setStyleTick((value) => value + 1);
              resolve();
            } catch (error) {
              reject(error);
            }
          };
          if (map.isStyleLoaded()) initialize();
          else map.once("style.load", initialize);
        });
        map.addControl(new lib.NavigationControl({ visualizePitch: false }), "top-right");
        map.addControl(new lib.ScaleControl({ unit: "imperial" }), "bottom-left");
        const handled = new WeakSet<MouseEvent>();
        for (const layer of [
          "geo-dd-dots",
          "geo-point-dots",
          "geo-device-stops",
          "geo-visit-dots",
          "geo-path-lines",
          "geo-activity-lines",
          "geo-homes",
        ]) {
          map.on("click", layer, (event) => {
            const f = event.features?.[0];
            if (!f || handled.has(event.originalEvent)) return;
            handled.add(event.originalEvent);
            if (layer === "geo-dd-dots" && signalRef.current) {
              signalRef.current(String(f.properties?.id));
              return;
            }
            onSelectRef.current({ kind: f.properties?.kind, id: String(f.properties?.id) });
          });
          map.on("mouseenter", layer, () => {
            map.getCanvas().style.cursor = "pointer";
          });
          map.on("mouseleave", layer, () => {
            map.getCanvas().style.cursor = "";
          });
        }
        void Promise.all([
          import("@maplibre/maplibre-gl-geocoder"),
          import("@watergis/maplibre-gl-export"),
          import("@nazka/map-gl-js-spiderfy"),
          import("@maplibre/maplibre-gl-geocoder/dist/maplibre-gl-geocoder.css"),
          import("@watergis/maplibre-gl-export/dist/maplibre-gl-export.css"),
          dataReady,
        ])
          .then(([{ default: MaplibreGeocoder }, exportMod, { default: Spiderfy }]) => {
            if (cancelled || mapRef.current !== map) return;
            // Address search over this export's visited locations first (plan G7); outside geocoders are added as modules later.
            const geocoder = new MaplibreGeocoder(
              {
                forwardGeocode: async (config: { query?: string | number[] }) => {
                  const q = String(config.query ?? "").toLowerCase();
                  const features = locationsRef.current
                    .filter((l) =>
                      [l.google_place_name, l.address, l.place_name, l.google_address].some((t) =>
                        t?.toLowerCase().includes(q)
                      )
                    )
                    .slice(0, 10)
                    .filter((l) => l.lng !== null && l.lng !== undefined && l.lat !== null && l.lat !== undefined)
                    .map((l) => ({
                      type: "Feature",
                      geometry: { type: "Point", coordinates: [l.lng!, l.lat!] },
                      center: [l.lng!, l.lat!],
                      place_name: [l.google_place_name, l.address].filter(Boolean).join(" · "),
                      properties: { id: l.loc_key },
                      text: geoPlaceLabel(l),
                      place_type: ["poi"],
                    }));
                  return {
                    type: "FeatureCollection",
                    features,
                  } as unknown as import("@maplibre/maplibre-gl-geocoder").MaplibreGeocoderFeatureResults;
                },
                reverseGeocode: async () =>
                  ({
                    type: "FeatureCollection",
                    features: [],
                  }) as unknown as import("@maplibre/maplibre-gl-geocoder").MaplibreGeocoderFeatureResults,
              },
              {
                maplibregl: lib,
                placeholder: "Search visited places",
                showResultsWhileTyping: true,
                marker: false,
                flyTo: { zoom: 17 },
              }
            );
            map.addControl(geocoder as unknown as import("maplibre-gl").IControl, "top-left");
            const exportControl = new exportMod.MaplibreExportControl({
                PageSize: exportMod.Size.LETTER,
                PageOrientation: exportMod.PageOrientation.Landscape,
                Format: exportMod.Format.PNG,
                DPI: exportMod.DPI[300],
            }) as unknown as import("maplibre-gl").IControl;
            map.addControl({
              onAdd: (instance) => {
                const element = exportControl.onAdd(instance);
                element.classList.add("pw-geo-map-export");
                return element;
              },
              onRemove: (instance) => exportControl.onRemove(instance),
            }, "top-right");
            const spiderfy = new Spiderfy(map, {
              onLeafClick: (feature: GeoJSON.Feature) =>
                onSelectRef.current({ kind: "visit", id: String(feature.properties?.id) }),
              forceSpiderifyMinZoom: 12,
            });
            spiderfy.applyTo("geo-visit-spider");
          })
          .catch((error: unknown) => {
            if (!cancelled) console.warn("Optional map controls failed to load", error);
          });
        await dataReady;
      } catch (error) {
        if (!cancelled) {
          setState("error");
          setMessage(error instanceof Error ? error.message : String(error));
        }
      }
    })();
    const observer = new ResizeObserver(() => mapRef.current?.resize());
    observer.observe(element);
    return () => {
      cancelled = true;
      observer.disconnect();
      mapRef.current?.remove();
      mapRef.current = null;
    };
    // The map is created once; basemap changes go through setStyle below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Keep the MapLibre instance and restore its observation layers after a style swap.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || state !== "ready") return;

    const controller = new AbortController();
    let attributionController: AbortController | undefined;
    let refreshTimer: ReturnType<typeof setTimeout> | undefined;
    let restoreTimer: ReturnType<typeof setTimeout> | undefined;
    let onViewportChange: (() => void) | undefined;
    let pendingRestore: (() => void) | undefined;

    const applyStyle = (
      id: Basemap,
      style: string | import("maplibre-gl").StyleSpecification,
    ) => {
      if (pendingRestore) {
        map.off("style.load", pendingRestore);
        map.off("idle", pendingRestore);
      }
      clearTimeout(restoreTimer);
      const restore = () => {
        if (!map.getSource("geo-visits")) {
          try {
            addData(map);
          } catch {
            return;
          }
        }
        map.off("style.load", restore);
        map.off("idle", restore);
        clearTimeout(restoreTimer);
        map.getContainer().dataset.geoLayers = map.getLayer("geo-visit-dots") ? "present" : "missing";
        setStyleTick((tick) => tick + 1);
      };
      pendingRestore = restore;
      map.on("style.load", restore);
      map.on("idle", restore);
      restoreTimer = setTimeout(restore, 2000);
      map.setStyle(style, { diff: false });
      appliedBasemap.current = id;
      appliedKey.current = stadiaKey;
    };

    const stopViewport = () => {
      attributionController?.abort();
      if (onViewportChange) {
        map.off("moveend", onViewportChange);
        map.off("resize", onViewportChange);
      }
    };
    const showProviderError = (error: unknown) => {
      if (controller.signal.aborted) return;
      stopViewport();
      clearTimeout(refreshTimer);
      setBasemapError(error instanceof Error ? error.message : "Google basemap failed.");
      if (isGoogleBasemap(appliedBasemap.current)) {
        applyStyle("stadia-bright", styleOf("stadia-bright", stadiaKey));
      }
      setGoogleAttribution("");
    };

    if (isGoogleBasemap(basemap)) {
      const loadGoogle = async () => {
        try {
          const provider = await openGoogleBasemap(basemap, controller.signal);
          const attribution = await provider.attribution(map.getBounds(), map.getZoom(), controller.signal);
          if (controller.signal.aborted) return;
          stopViewport();
          setBasemapError("");
          setGoogleAttribution(attribution);
          applyStyle(basemap, provider.style);
          onViewportChange = () => {
            attributionController?.abort();
            const request = new AbortController();
            attributionController = request;
            void provider.attribution(map.getBounds(), map.getZoom(), request.signal).then((value) => {
              if (!request.signal.aborted && !controller.signal.aborted) setGoogleAttribution(value);
            }).catch((error: unknown) => {
              if (!request.signal.aborted) showProviderError(error);
            });
          };
          map.on("moveend", onViewportChange);
          map.on("resize", onViewportChange);
          refreshTimer = setTimeout(() => void loadGoogle(), provider.refreshAfterMs);
        } catch (error) {
          showProviderError(error);
        }
      };
      void loadGoogle();
    } else {
      setBasemapError("");
      setGoogleAttribution("");
      if (appliedBasemap.current !== basemap || (basemap.startsWith("stadia-") && appliedKey.current !== stadiaKey)) {
        applyStyle(basemap, styleOf(basemap, stadiaKey));
      }
    }

    return () => {
      controller.abort();
      stopViewport();
      clearTimeout(refreshTimer);
      clearTimeout(restoreTimer);
      if (pendingRestore) {
        map.off("style.load", pendingRestore);
        map.off("idle", pendingRestore);
      }
    };
  }, [basemap, state, stadiaKey]);

  // Send only changed sources to workers. A style replacement creates fresh
  // source objects, so unchanged input arrays must be uploaded once again.
  const submitted = useRef(new WeakMap<object, { rows: unknown; devices?: unknown }>());
  useEffect(() => {
    const map = mapRef.current;
    if (!map || state !== "ready") return;
    const set = (id: string, rows: unknown, build: () => GeoJSON.FeatureCollection, assignments?: unknown) => {
      const source = map.getSource(id) as import("maplibre-gl").GeoJSONSource | undefined;
      if (!source) return;
      const last = submitted.current.get(source);
      if (last && last.rows === rows && last.devices === assignments) return;
      source.setData(build());
      submitted.current.set(source, { rows, devices: assignments });
    };
    set("geo-visits", visits, () => visitFeatures(visits));
    if (playback) set("geo-visits-flat", visits, () => visitFeatures(visits));
    set("geo-activities", activities, () => activityFeatures(activities));
    set("geo-paths", paths, () => pathFeatures(paths, parts), parts);
    set("geo-points", points, () => pointFeatures(points, devices), devices);
    set("geo-device-signals", signals, () => pointFeatures(signals ?? []));
    set("geo-homes", homes, () => homeFeatures(homes));
  }, [visits, activities, paths, points, signals, homes, state, styleTick, playback, devices, parts]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || state !== "ready" || !map.getLayer("geo-visit-dots")) return;
    const color = classify ? matchColor("type", TYPE_COLORS, VISIT_COLOR) : "#12283d";
    map.setPaintProperty("geo-visit-dots", "circle-color", color);
    map.setPaintProperty("geo-visit-spider", "text-color", color);
    map.setPaintProperty("geo-path-lines", "line-color", [
      "case",
      ["get", "second"],
      "#F451A7",
      classify ? matchColor("alignment", ALIGNMENT_COLORS, PATH_COLOR) : PATH_COLOR,
    ]);
    map.setPaintProperty("geo-track-selected", "line-color", ["case", ["get", "second"], "#D52D88", "#1d65c7"]);
  }, [classify, state, styleTick]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || state !== "ready" || !map.getLayer("geo-track-selected")) return;
    const pathId =
      layers.paths && !playback ? (selected?.kind === "path" ? selected.id : (cursorPoint?.path ?? "")) : "";
    const filter: import("maplibre-gl").FilterSpecification = [
      "all",
      ["==", ["geometry-type"], "LineString"],
      ["==", ["get", "id"], pathId],
    ];
    map.setFilter("geo-track-selected", filter);
    if (map.getLayer("geo-track-direction")) map.setFilter("geo-track-direction", filter);
    map.setPaintProperty("geo-path-lines", "line-opacity", pathId ? Math.min(0.3, opacity / 100) : opacity / 100);
    const cursor = map.getSource("geo-track-cursor") as import("maplibre-gl").GeoJSONSource | undefined;
    const position: [number, number] | null = cursorPoint ? [cursorPoint.lng, cursorPoint.lat] : pathId ? focus : null;
    cursor?.setData(
      fc(position ? [{ type: "Feature", geometry: { type: "Point", coordinates: position }, properties: {} }] : [])
    );
  }, [selected, cursorPoint, focus, layers.paths, playback, state, styleTick, opacity]);

  useEffect(() => {
    const map = mapRef.current;
    if (map && state === "ready" && onFeatures) onFeatures(basemapGroups(map.getStyle().layers));
  }, [state, styleTick, onFeatures]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || state !== "ready") return;
    for (const { name, ids } of features ?? []) {
      const v = disabledFeatures?.includes(name) ? "none" : "visible";
      for (const id of ids)
        if (map.getLayer(id) && (map.getLayoutProperty(id, "visibility") ?? "visible") !== v)
          map.setLayoutProperty(id, "visibility", v);
    }
  }, [features, disabledFeatures, state]);

  /** Fit the current result coordinates on request; source refreshes and style/layer changes leave the camera alone. */
  const fitResults = () => {
    const map = mapRef.current,
      lib = libRef.current;
    if (!map || !lib || state !== "ready") return false;
    const all: Array<[number, number]> = [
      ...visits.map((v) => [v.lng, v.lat] as [number, number]),
      ...(signals ?? []).map((p) => [p.lng, p.lat] as [number, number]),
      ...points.map((p) => [p.lng, p.lat] as [number, number]),
      ...paths.flatMap((p) => p.points.map((c) => [c[0], c[1]] as [number, number])),
      ...activities.flatMap((a) => [a.start, a.end].filter((c): c is [number, number] => !!c)),
    ].filter((c) => c.every(Number.isFinite) && Math.abs(c[0]) <= 180 && Math.abs(c[1]) <= 90);
    if (!all.length) return false;
    const bounds = new lib.LngLatBounds(all[0], all[0]);
    for (const c of all) bounds.extend(c);
    map.fitBounds(bounds, { padding: 48, maxZoom: 15, duration: 600 });
    return true;
  };
  // Fit only the first available dataset for a scope. Later paging/layer/style data changes update sources only.
  useEffect(() => {
    if (fittedScope.current !== scopeKey && fitResults()) fittedScope.current = scopeKey;
    // fitResults uses exactly these current inputs; its function identity is intentionally not an effect trigger.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scopeKey, visits, activities, paths, points, signals, state]);

  // Layer switches.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || state !== "ready" || !map.getLayer("geo-visit-dots")) return;
    const show = (ids: string[], on: boolean) =>
      ids.forEach((id) => map.getLayer(id) && map.setLayoutProperty(id, "visibility", on ? "visible" : "none"));
    show(["geo-visit-dots", "geo-visit-clusters", "geo-visit-count", "geo-visit-spider"], layers.visits && !playback);
    show(["geo-path-lines", "geo-device-stops"], layers.paths && !playback);
    show(["geo-activity-lines"], layers.activities && !playback);
    show(["geo-point-dots"], layers.points);
    show(["geo-homes"], layers.homes);
    show(["geo-heat"], layers.heat);
    show(["geo-dd-dots"], dual);
  }, [layers, playback, dual, state, styleTick]);

  // Day-by-day playback: one visit layer and one path layer per Eastern day, driven by the temporal control.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || state !== "ready" || !map.getSource("geo-visits-flat")) return;
    const clear = () => {
      const current = temporalRef.current;
      if (!current) return;
      try {
        map.removeControl(current.control);
      } catch {
        /* already removed with the style */
      }
      for (const id of current.layers) if (map.getLayer(id)) map.removeLayer(id);
      temporalRef.current = null;
    };
    clear();
    if (!playback) return;
    let cancelled = false;
    (async () => {
      const { default: TemporalControl } = await import("maplibre-gl-temporal-control");
      if (cancelled) return;
      const days = [
        ...new Set([...visits.map((v) => v.start_et.slice(0, 10)), ...paths.map((p) => p.start_et.slice(0, 10))]),
      ].sort();
      if (!days.length) return;
      const frames = days.map((day) => {
        const visitLayer = {
          id: `geo-day-v-${day}`,
          type: "circle",
          source: "geo-visits-flat",
          filter: ["==", ["get", "day"], day],
          paint: {
            "circle-radius": 7,
            "circle-color": classify ? matchColor("type", TYPE_COLORS, VISIT_COLOR) : VISIT_COLOR,
            "circle-stroke-color": "#FFFFFF",
            "circle-stroke-width": 1.5,
          },
        };
        const pathLayer = {
          id: `geo-day-p-${day}`,
          type: "line",
          source: "geo-paths",
          filter: ["all", ["==", ["get", "day"], day], ["==", ["geometry-type"], "LineString"]],
          paint: {
            "line-color": [
              "case",
              ["get", "second"],
              "#F451A7",
              classify ? matchColor("alignment", ALIGNMENT_COLORS, PATH_COLOR) : PATH_COLOR,
            ],
            "line-width": 3,
          },
        };
        map.addLayer(pathLayer as import("maplibre-gl").LayerSpecification);
        map.addLayer(visitLayer as import("maplibre-gl").LayerSpecification);
        // The control takes the same layer objects that were added (README: "layer-objects corresponding to the layers added").
        return { title: `${day} (Eastern)`, layers: [pathLayer, visitLayer] };
      });
      const control = new TemporalControl(frames, {
        interval: 900,
        position: "bottom-right",
      }) as unknown as import("maplibre-gl").IControl;
      map.addControl(control, "bottom-right");
      temporalRef.current = { control, layers: days.flatMap((day) => [`geo-day-v-${day}`, `geo-day-p-${day}`]) };
    })();
    return () => {
      cancelled = true;
      clear();
    };
  }, [playback, visits, paths, state, styleTick, classify]);

  // A new focus request or a newly selected record moves the camera once; data refreshes do not replay it.
  useEffect(() => {
    const map = mapRef.current,
      lib = libRef.current;
    if (!map || !lib || state !== "ready") return;
    if (focus && focusedRequest.current !== focus) {
      focusedRequest.current = focus;
      focusedSelection.current = selected ? `${scopeKey}:${selected.kind}:${selected.id}` : null;
      map.flyTo({ center: focus, zoom: Math.max(map.getZoom(), 17), duration: 700 });
      return;
    }
    if (!selected) {
      focusedSelection.current = null;
      return;
    }
    const key = `${scopeKey}:${selected.kind}:${selected.id}`;
    if (focusedSelection.current === key) return;
    const coord =
      selected.kind === "visit"
        ? visits.find((v) => v.id === selected.id)
        : selected.kind === "point"
          ? (cursorPoint ?? signals?.find((p) => p.id === selected.id) ?? points.find((p) => p.id === selected.id))
          : null;
    if (coord) {
      if (replaying) map.jumpTo({ center: [coord.lng, coord.lat] });
      else map.easeTo({ center: [coord.lng, coord.lat], zoom: Math.max(map.getZoom(), 15), duration: 240 });
      focusedSelection.current = key;
      return;
    }
    const path = selected.kind === "path" ? paths.find((p) => p.id === selected.id) : null;
    const activity = selected.kind === "activity" ? activities.find((a) => a.id === selected.id) : null;
    const home = selected.kind === "home" ? homes.find((h) => h.id === selected.id) : null;
    const coordinates = path
      ? path.points.map((c) => [c[0], c[1]] as [number, number])
      : activity
        ? [activity.start, activity.end].filter((c): c is [number, number] => !!c)
        : home
          ? [homeCoords(home)].filter((c): c is [number, number] => !!c)
          : [];
    if (!coordinates.length) return; // A pending selected record may become available on a later read.
    const bounds = new lib.LngLatBounds(coordinates[0], coordinates[0]);
    for (const c of coordinates) bounds.extend(c);
    map.fitBounds(bounds, { padding: 64, maxZoom: 16, duration: 700 });
    focusedSelection.current = key;
  }, [selected, cursorPoint, focus, visits, points, signals, paths, activities, homes, scopeKey, state, replaying]);

  return (
    <div className="pw-geo-map" data-quiet={quiet} data-google-basemap={Boolean(googleAttribution)}>
      <div className="pw-geo-overlay" hidden={!!box || replaying || quiet} style={{ left: 10, bottom: 32 }}>
        <button
          type="button"
          className="pw-geo-btn"
          disabled={
            state !== "ready" ||
            !(
              signals?.length ||
              visits.length ||
              paths.some((p) => p.points.length) ||
              points.length ||
              activities.some((a) => a.start || a.end)
            )
          }
          onClick={() => {
            fitResults();
          }}
        >
          Fit results
        </button>
      </div>
      <div ref={container} className="pw-geo-map-canvas" role="region" aria-label="GPS location map" />
      {box && state === "ready" && areaMap && (
        <AreaSelect
          key={box.key}
          map={areaMap}
          points={layers.points ? points : []}
          visits={layers.visits ? visits : []}
          partial={box.partial}
          accept={box.accept}
          close={box.close}
        />
      )}
      {googleAttribution && (
        <div className="pw-geo-google-attribution">
          <strong translate="no">Google Maps</strong>
          <span>{googleAttribution}</span>
        </div>
      )}
      {basemapError && <p className="pw-geo-basemap-error" role="status">{basemapError}</p>}
      {state !== "ready" && (
        <p className="pw-geo-map-state" role={state === "error" ? "alert" : "status"}>
          {state === "loading" ? "Loading map…" : `Map failed: ${message}`}
        </p>
      )}
    </div>
  );
}
