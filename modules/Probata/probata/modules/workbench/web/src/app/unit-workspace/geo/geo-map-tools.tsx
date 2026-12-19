import { Expand, Shrink, Layers, Scan, Play, Eye, EyeOff } from "lucide-react";
import type { GeoLayers } from "./geo-colors";
import type { FeatureGroup } from "./geo-basemap-features";

export function MapTools({
  open,
  area,
  replay,
  wide,
  quiet,
  canExpand,
  toggleLayers,
  toggleQuiet,
  toggleWide,
  startArea,
  startReplay,
  disabled,
}: {
  open: boolean;
  area: boolean;
  replay: boolean;
  wide: boolean;
  quiet: boolean;
  canExpand: boolean;
  toggleLayers: () => void;
  toggleQuiet: () => void;
  toggleWide: () => void;
  startArea: () => void;
  startReplay: () => void;
  disabled?: string;
}) {
  return (
    <div role="group" className="gx-card gx-tools" aria-label="Map tools">
      <button aria-expanded={open} aria-label="Map layers" title="Layers and map settings" onClick={toggleLayers}>
        <Layers size={15} />
        <span>Layers</span>
      </button>
      <button
        aria-pressed={area}
        aria-label="Select area"
        title={disabled || "Drag to select points or visits"}
        disabled={!!disabled}
        onClick={startArea}
      >
        <Scan size={15} />
        <span>Area</span>
      </button>
      <button
        aria-pressed={replay}
        aria-label="Replay points"
        title={disabled || "Replay recorded points in order"}
        disabled={!!disabled}
        onClick={startReplay}
      >
        <Play size={15} />
        <span>Replay</span>
      </button>
      <button
        title={quiet ? "Show map controls" : "Hide map clutter"}
        aria-label="Quiet map"
        aria-pressed={quiet}
        onClick={toggleQuiet}
      >
        {quiet ? <Eye size={15} /> : <EyeOff size={15} />}
      </button>
      {canExpand && (
        <button
          aria-label={wide ? "Exit full screen" : "Full screen map and timeline"}
          title={wide ? "Exit full screen" : "Full screen map and timeline"}
          onClick={toggleWide}
        >
          {wide ? <Shrink size={15} /> : <Expand size={15} />}
        </button>
      )}
    </div>
  );
}

export function LayerOptions({
  onPreset,
  opacity,
  onOpacity,
  groups,
  hidden,
  change,
  pathsOn,
}: {
  onPreset: (layers: Partial<GeoLayers>) => void;
  opacity: number;
  onOpacity: (n: number) => void;
  groups: FeatureGroup[];
  hidden: string[];
  change: (next: string[]) => void;
  pathsOn: boolean;
}) {
  return (
    <>
      <div className="gx-presets" role="group" aria-label="Quick layers">
        <button
          title="Visits without paths or points"
          onClick={() => onPreset({ visits: true, paths: false, points: false, activities: false, heat: false })}
        >
          Stops
        </button>
        <button
          title="Visits, paths and GPS points"
          onClick={() => onPreset({ visits: true, paths: true, points: true, activities: false, heat: false })}
        >
          Journey
        </button>
        <button
          title="GPS heatmap without paths or markers"
          onClick={() => onPreset({ visits: false, paths: false, points: false, activities: false, heat: true })}
        >
          Density
        </button>
      </div>
      {pathsOn && (
        <label className="gx-opacity">
          Path opacity{" "}
          <input
            type="range"
            min="5"
            max="100"
            step="5"
            value={opacity}
            onChange={(e) => onOpacity(Number(e.target.value))}
          />
          <output>{opacity}%</output>
        </label>
      )}
      <details className="pw-geo-legend-box gx-map-options">
        <summary>Basemap details{hidden.length ? " · " + hidden.length + " hidden" : ""}</summary>
        {groups.length ? (
          groups.map(({ name }) => (
            <label className="pw-geo-check" key={name}>
              <input
                type="checkbox"
                checked={!hidden.includes(name)}
                onChange={() => change(hidden.includes(name) ? hidden.filter((x) => x !== name) : [...hidden, name])}
              />
              {name}
            </label>
          ))
        ) : (
          <small>No separate layers available. Try a vector map.</small>
        )}
        {groups.length > 0 && <small>Available detail varies by style, area and zoom.</small>}
        {hidden.length > 0 && (
          <button className="pw-geo-btn" onClick={() => change([])}>
            Restore details
          </button>
        )}
      </details>
    </>
  );
}
