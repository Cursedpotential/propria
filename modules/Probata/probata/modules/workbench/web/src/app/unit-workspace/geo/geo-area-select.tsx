import { useEffect, useRef, useState, type PointerEvent } from "react";
import { X } from "lucide-react";
import type { Map as MapLibre } from "maplibre-gl";
import { hitsInBox, maxBatch, type Batch, type Box, type Fix, type Pixel } from "./geo-explore-model";

type AreaProps = {
  map: Pick<MapLibre, "project" | "on" | "off" | "stop" | "getCenter">;
  points: Fix[];
  visits: Fix[];
  accept: Batch;
  close: () => void;
  partial: boolean;
};

export function AreaSelect({ map, points, visits, accept, close, partial }: AreaProps) {
  const sheet = useRef<HTMLDivElement>(null);
  const origin = useRef<(Pixel & { id: number }) | null>(null);
  const [box, setBox] = useState<Box>();
  const [result, setResult] = useState<{ points: string[]; visits: string[] }>();
  const [error, setError] = useState("");
  function reset() {
    origin.current = null;
    setBox(undefined);
    setResult(undefined);
    setError("");
  }
  useEffect(() => {
    map.stop();
    map.on("resize", reset);
    map.on("movestart", reset);
    sheet.current?.focus({ preventScroll: true });
    return () => {
      map.off("resize", reset);
      map.off("movestart", reset);
    };
  }, [map]);

  function pixel(e: PointerEvent<HTMLDivElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    return {
      x: Math.min(r.width, Math.max(0, e.clientX - r.left)),
      y: Math.min(r.height, Math.max(0, e.clientY - r.top)),
    };
  }
  function match(b: Box) {
    if (b.width < 4 || b.height < 4) {
      reset();
      setError("Drag a larger rectangle.");
      return;
    }
    const center = map.getCenter().lng;
    const project = ([lng, lat]: [number, number]) => map.project([lng + 360 * Math.round((center - lng) / 360), lat]);
    setBox(b);
    setError("");
    setResult({ points: hitsInBox(points, project, b), visits: hitsInBox(visits, project, b) });
  }
  function drag(e: PointerEvent<HTMLDivElement>, end = false) {
    const a = origin.current;
    if (!a || e.pointerId !== a.id) return;
    const b = pixel(e);
    const next = {
      left: Math.min(a.x, b.x),
      top: Math.min(a.y, b.y),
      width: Math.abs(a.x - b.x),
      height: Math.abs(a.y - b.y),
    };
    if (end) {
      origin.current = null;
      match(next);
    } else setBox(next);
  }
  function review(kind: "visit" | "point", ids: string[]) {
    const problem = accept(kind, ids);
    if (problem) setError(problem);
    else close();
  }
  function viewport() {
    const r = sheet.current?.getBoundingClientRect();
    if (r) match({ left: 0, top: 0, width: r.width, height: r.height });
  }
  return (
    <div
      className="gx-area"
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          e.stopPropagation();
          close();
        }
      }}
    >
      <div
        ref={sheet}
        tabIndex={0}
        className="gx-sheet"
        role="region"
        aria-label="Draw a selection or choose Entire view"
        onPointerDown={(e) => {
          if (!e.isPrimary || e.button !== 0) return;
          reset();
          origin.current = { ...pixel(e), id: e.pointerId };
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => drag(e)}
        onPointerUp={(e) => drag(e, true)}
        onPointerCancel={reset}
        onLostPointerCapture={() => {
          if (origin.current) reset();
        }}
      >
        {box && <div className="gx-box" style={box} />}
      </div>
      <div className="gx-card gx-result" role="group" aria-label="Area selection">
        <div className="gx-line">
          <strong>{result ? "Review area" : "Drag a rectangle"}</strong>
          <button onClick={result ? reset : viewport}>{result ? "Redraw" : "Entire view"}</button>
          <button aria-label="Close area selection" onClick={close}>
            <X size={15} />
          </button>
        </div>
        {result ? (
          <div className="gx-line" role="status">
            <button
              disabled={!result.points.length || result.points.length > maxBatch}
              onClick={() => review("point", result.points)}
            >
              Select {result.points.length.toLocaleString()} points
            </button>
            <button
              disabled={!result.visits.length || result.visits.length > maxBatch}
              onClick={() => review("visit", result.visits)}
            >
              Select {result.visits.length.toLocaleString()} visits
            </button>
          </div>
        ) : null}
        <small>
          {partial ? "Partial results · " : ""}Loaded points and visits in visible layers, including clustered visits.
        </small>
        {result && Math.max(result.points.length, result.visits.length) > maxBatch && (
          <small>Reduce the area for selections above {maxBatch.toLocaleString()}.</small>
        )}
        {result && !result.points.length && !result.visits.length && (
          <small>No records here. Redraw or change layers.</small>
        )}
        {error && <small role="alert">{error}</small>}
      </div>
    </div>
  );
}
