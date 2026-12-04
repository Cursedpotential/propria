/** Type declarations for the two MapLibre plugins that ship without types (Geo Data card, 2026-11-10).
 * Shapes follow each package's README: map-gl-js-spiderfy 2.0.0 and maplibre-gl-temporal-control 1.2.0.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10.
 */
declare module "@nazka/map-gl-js-spiderfy" {
  import type { Map, MapMouseEvent } from "maplibre-gl";
  export interface SpiderfyOptions {
    onLeafClick?: (feature: GeoJSON.Feature, event: MapMouseEvent) => void;
    onLeafHover?: (feature: GeoJSON.Feature | false, event: MapMouseEvent) => void;
    forceSpiderifyMinZoom?: number;
    minZoomLevel?: number;
    zoomIncrement?: number;
    spiderLegsAreHidden?: boolean;
    [option: string]: unknown;
  }
  export default class Spiderfy {
    constructor(map: Map, options?: SpiderfyOptions);
    applyTo(layerId: string): void;
    unspiderfyAll(): void;
  }
}

declare module "maplibre-gl-temporal-control" {
  import type { IControl, LayerSpecification } from "maplibre-gl";
  export interface TemporalFrame {
    title: string;
    layers: Array<LayerSpecification | Record<string, unknown>>;
  }
  export interface TemporalOptions {
    interval?: number;
    position?: "top-left" | "top-right" | "bottom-left" | "bottom-right";
    performance?: boolean;
  }
  export default class TemporalControl implements IControl {
    constructor(frames: TemporalFrame[], options?: TemporalOptions);
    onAdd(map: import("maplibre-gl").Map): HTMLElement;
    onRemove(): void;
    prev(): void;
    next(): void;
    play(): void;
    pause(): void;
    goto(index: number): void;
  }
}
