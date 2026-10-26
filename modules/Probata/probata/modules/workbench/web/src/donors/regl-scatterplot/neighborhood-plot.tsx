// Integration of flekschas/regl-scatterplot 1.16.0 (MIT); provenance retained in UPSTREAM.json.
import { useEffect, useRef, useState } from "react";
import type createScatterplot from "regl-scatterplot";
import { Button } from "@/components/ui/button";
import { useGridTheme } from "@/components/sbv/grid-theme";
import type { AiVectorMap } from "@/lib/ai-topic-search-client";

type Plot = ReturnType<typeof createScatterplot>;

/** Render stored-vector PCA coordinates with the actual regl-scatterplot runtime.
 * Inputs: bounded points and controlled selection. Output: pan/zoom/lasso plot.
 * Effects: local WebGL resources, released on unmount; no data/provider I/O.
 * Use with the accessible source list, which remains usable if WebGL fails.
 */
export function NeighborhoodPlot({ points, selected, onSelect }: {
  points: AiVectorMap["points"]; selected: number[]; onSelect: (indices: number[]) => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const plot = useRef<Plot | null>(null);
  const [host, setHost] = useState<HTMLDivElement | null>(null);
  const theme = useGridTheme(host);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [mode, setMode] = useState<"panZoom" | "lasso">("panZoom");
  const [ready, setReady] = useState(false);
  useEffect(() => {
    if (!host || !canvas.current || !theme) return;
    let disposed = false;
    let instance: Plot | undefined;
    const observer = new ResizeObserver(() => instance?.set({ width: host.clientWidth, height: 300 }));
    observer.observe(host);
    void import("regl-scatterplot").then(async ({ default: create }) => {
      if (disposed || !canvas.current) return;
      instance = create({ canvas: canvas.current, width: host.clientWidth, height: 300,
        pointSize: 12, pointColor: theme.accentColor, pointColorActive: theme.textDark,
        backgroundColor: theme.bgCell, lassoColor: theme.accentColor });
      plot.current = instance;
      instance.subscribe("select", ({ points: indices }: { points: number[] }) => onSelect(indices));
      instance.subscribe("deselect", () => onSelect([]));
      await instance.draw(points.map(point => [point.x, point.y]));
      if (!disposed) { setReady(true); setError(""); }
    }).catch(cause => { if (!disposed) { console.warn("Embedding plot initialization failed", cause); setError("The plot could not start. Use the source list or retry the plot."); setReady(false); } });
    return () => { disposed = true; observer.disconnect(); instance?.destroy(); plot.current = null; };
  }, [host, theme, points, onSelect, attempt]);
  useEffect(() => {
    if (!ready) return;
    plot.current?.select(selected, { preventEvent: true });
  }, [selected, ready]);
  useEffect(() => { if (ready) plot.current?.set({ mouseMode: mode }); }, [mode, ready]);
  return <div className="min-w-0">
    <div className="mb-2 flex flex-wrap gap-2">
      <Button className="min-h-11" variant="outline" aria-pressed={mode === "panZoom"} onClick={() => setMode("panZoom")}>Pan and zoom</Button>
      <Button className="min-h-11" variant="outline" aria-pressed={mode === "lasso"} onClick={() => setMode("lasso")}>Lasso selection</Button>
      <Button className="min-h-11" variant="outline" disabled={!ready} onClick={() => plot.current?.zoomToOrigin()}>Reset view</Button>
    </div>
    <div ref={setHost} className="h-[300px] w-full overflow-hidden rounded-md border border-border bg-card">
      <canvas ref={canvas} aria-label="Embedding neighborhood plot" className="max-w-full touch-none" data-ready={ready} />
    </div>
    {error ? <div role="alert" className="mt-2 text-sm">{error} <Button variant="outline" onClick={() => setAttempt(value => value + 1)}>Retry plot</Button></div> : null}
    <p className="mt-2 text-xs text-muted-foreground">Click a point to select it. Drag to pan; scroll to zoom. Choose Lasso selection to select a region. The source list offers the same selections.</p>
  </div>;
}
