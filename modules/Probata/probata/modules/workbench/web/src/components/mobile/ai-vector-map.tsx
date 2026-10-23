import { CompactSelection, DataEditor, GridCellKind, type Item } from "@glideapps/glide-data-grid";
import { useQuery } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { ErrorBox } from "@/components/mobile/mobile-ui";
import { useGridTheme } from "@/components/sbv/grid-theme";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { NeighborhoodPlot } from "@/donors/regl-scatterplot/neighborhood-plot";
import { inspectAiMap, type AiVectorMap, type OpenAiTopicSource } from "@/lib/ai-topic-search-client";
import { useAppNavigate, useBrowserSearchParams, useCurrentPath } from "@/lib/router-compat";
import "@glideapps/glide-data-grid/dist/index.css";

/** Synchronize plot, Glide and accessible source selections without merging identities.
 * Inputs: scoped map, selected IDs and optional source opener. Output: one local
 * neighborhood with exact per-item locators. Effects: selection callback and
 * explicit source opening only. Missing readers and opening failures stay visible.
 */
export function AiVectorMapView({ data, selectedIds, onSelectIds, onOpenSource }: {
  data: AiVectorMap; selectedIds: string[]; onSelectIds: (ids: string[]) => void; onOpenSource?: OpenAiTopicSource;
}) {
  const [host, setHost] = useState<HTMLDivElement | null>(null);
  const theme = useGridTheme(host);
  const [outcome, setOutcome] = useState("");
  const selected = data.points.flatMap((point, index) => selectedIds.includes(point.object_id) ? [index] : []);
  const onSelect = useCallback((indices: number[]) => onSelectIds(indices.flatMap(index => data.points[index] ? [data.points[index].object_id] : [])), [data.points, onSelectIds]);
  const rows = selected.reduce((selection, index) => selection.add(index), CompactSelection.empty());
  const cell = ([column, row]: Item) => {
    const point = data.points[row];
    const value = column === 0 ? point.item.title : column === 1 ? point.item.source_version_id ?? "Unavailable" : point.object_id;
    return { kind: GridCellKind.Text as const, data: value, displayData: value, allowOverlay: false, readonly: true };
  };
  return <section aria-label="Source-linked embedding map" className="grid min-w-0 gap-4">
    <p className="text-sm">{data.points.length} objects · {data.projection.input_dimensions} dimensions · {data.vector_name}</p>
    <p className="text-xs text-muted-foreground">Selected object and up to ten nearby AI context objects. Two-dimensional PCA retains {(100 * data.projection.explained_variance.reduce((a, b) => a + b, 0)).toFixed(1)}% of this neighborhood’s variance. Distance in this view is approximate; overlapping points keep separate identities.</p>
    <NeighborhoodPlot points={data.points} selected={selected} onSelect={onSelect} />
    <div ref={setHost} className="h-44 min-w-0" aria-label="Neighborhood data grid">
      {theme ? <DataEditor width="100%" height="100%" theme={theme} columns={[{ title: "Conversation", width: 230 }, { title: "Source version", width: 220 }, { title: "Index object", width: 290 }]}
        rows={data.points.length} getCellContent={cell} gridSelection={{ columns: CompactSelection.empty(), rows }}
        onCellClicked={([, row]) => onSelect([row])} rowMarkers="checkbox" rowSelect="multi"
        onGridSelectionChange={value => onSelect(value.rows.toArray())} /> : null}
    </div>
    <p role="status" className="text-sm">{selected.length} selected. {outcome}</p>
    <ul aria-label="Map sources" className="grid gap-3">
      {data.points.map(point => <li key={point.object_id} className="min-w-0 rounded-md border border-border p-3">
        <label className="flex min-h-11 items-center gap-3 font-medium"><input type="checkbox" aria-label={`Select ${point.item.title}`} checked={selectedIds.includes(point.object_id)}
          onChange={event => onSelectIds(event.target.checked ? [...new Set([...selectedIds, point.object_id])] : selectedIds.filter(id => id !== point.object_id))} />{point.item.title}{point.object_id === data.anchor_id ? " · selected object" : ""}</label>
        <p className="break-all text-xs text-muted-foreground">{point.item.source_version_id ?? "Source version unavailable"} · {point.object_id}</p>
        <p className="my-2 whitespace-pre-wrap break-words text-sm">{point.item.body}</p>
        <Button variant="outline" className="min-h-11" disabled={!onOpenSource || !point.item.locator} onClick={async () => {
          try { await onOpenSource?.(point.item.locator!); setOutcome(`Opened source for ${point.item.title}.`); }
          catch { setOutcome(`Source opening failed for ${point.item.title}. Retry opening its source.`); }
        }}>Open source for {point.item.title}</Button>
        {!point.item.locator ? <p className="text-xs">This index object has no complete source locator.</p> : !onOpenSource ? <p className="text-xs">A source reader is not connected on this surface.</p> : null}
      </li>)}
    </ul>
  </section>;
}

/** Reopen a bound embedding map from the existing search route's URL.
 * Inputs: router query parameters and optional host reader. Output: existing
 * application dialog with retry/close and URL-persisted selection. Effects:
 * bounded GET and TanStack navigation only; no browser storage or source writes.
 */
export function AiVectorMapHost({ onOpenSource }: { onOpenSource?: OpenAiTopicSource }) {
  const params = useBrowserSearchParams();
  const path = useCurrentPath();
  const navigate = useAppNavigate();
  const objectId = params.get("map_object");
  const vectorName = params.get("map_vector");
  const version = params.get("map_version");
  const digest = params.get("map_digest");
  const query = useQuery({ queryKey: ["ai-vector-map", objectId, vectorName, version, digest], enabled: !!objectId && !!vectorName,
    queryFn: ({ signal }) => inspectAiMap(objectId!, vectorName!, version, digest, signal), retry: false });
  const selectionParams = new URLSearchParams(params);
  selectionParams.delete("map_selected");
  const search = selectionParams.toString();
  const onSelectIds = useCallback((ids: string[]) => {
    const next = new URLSearchParams(search); next.set("map_selected", ids.join(","));
    void navigate.replace(`${path}?${next}`);
  // Router adapter returns methods per render; the route string is the binding.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, path]);
  return <Dialog open={!!objectId && !!vectorName} onOpenChange={open => {
    if (open) return;
    const next = new URLSearchParams(params);
    ["map_object", "map_vector", "map_version", "map_digest", "map_selected"].forEach(key => next.delete(key));
    void navigate.replace(`${path}${next.size ? `?${next}` : ""}`);
  }}><DialogContent showCloseButton={false} className="max-h-[92dvh] overflow-y-auto p-4 sm:max-w-5xl">
    <div className="sticky top-0 z-10 flex items-center justify-between gap-3 bg-background py-2">
      <DialogTitle>Embedding neighborhood map</DialogTitle>
      <DialogClose asChild><Button className="min-h-11" variant="outline">Close map</Button></DialogClose>
    </div>
    <DialogDescription>Explore stored vectors while keeping each source separate. AI content remains context.</DialogDescription>
    {query.isFetching ? <p role="status">Loading embedding map…</p> : null}
    {query.isError ? <ErrorBox error={query.error} onRetry={() => void query.refetch()} /> : query.data ?
      <AiVectorMapView key={`${objectId}:${vectorName}:${version}:${digest}`} data={query.data}
        selectedIds={(params.get("map_selected") ?? objectId ?? "").split(",").filter(Boolean)} onSelectIds={onSelectIds} onOpenSource={onOpenSource} /> : null}
  </DialogContent></Dialog>;
}
