import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ErrorBox } from "@/components/mobile/mobile-ui";
import { Button } from "@/components/ui/button";
import { PropertyInspector } from "@/donors/turbopuffer-gui/property-inspector";
import { VectorView } from "@/donors/weavit-ui/vector-view";
import { inspectAiNeighbors, inspectAiTopic, type AiTopicHit, type OpenAiTopicSource } from "@/lib/ai-topic-search-client";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";

/** Inspect scoped index properties/vectors and navigate their actual neighborhoods.
 * Inputs: search hit and optional exact source opener. Output: adapted donor
 * controls and independent neighboring hits. Effects: explicit BFF reads/clipboard
 * and host source opening only; no providers, merge, evidence or store writes.
 * Numeric inspection can open the separate source-linked embedding map.
 */
export function AiTopicInspector({ hit, onOpenSource }: { hit: AiTopicHit; onOpenSource?: OpenAiTopicSource }) {
  const navigate = useAppNavigate();
  const searchParams = useBrowserSearchParams();
  const [selected, setSelected] = useState<AiTopicHit | null>(null);
  const [neighborRequest, setNeighborRequest] = useState<{ hit: AiTopicHit; name: string } | null>(null);
  const [openOutcome, setOpenOutcome] = useState("");
  const active = selected ?? hit;
  const scope = [active.object_id, active.source_version_id, active.locator?.index_conversation_digest];
  const inspection = useQuery({ queryKey: ["ai-topic-inspection", scope],
    queryFn: ({ signal }) => inspectAiTopic(active, signal), enabled: false, retry: false });
  const neighbors = useQuery({ queryKey: ["ai-topic-neighbors", neighborRequest?.hit.object_id,
    neighborRequest?.hit.source_version_id, neighborRequest?.hit.locator?.index_conversation_digest, neighborRequest?.name],
    queryFn: ({ signal }) => inspectAiNeighbors(neighborRequest!.hit, neighborRequest!.name, signal),
    enabled: !!neighborRequest, retry: false });
  return <section className="mt-4 grid min-w-0 gap-4 border-t border-border pt-4" aria-label="Vector and property inspection">
    {selected ? <>
      <p className="text-sm">Inspecting neighbor: {active.title}</p>
      <Button className="min-h-11" variant="outline" onClick={() => { setSelected(null); setNeighborRequest(null); setOpenOutcome(""); }}>Return to search result</Button>
    </> : null}
    <Button className="min-h-11" variant="outline" disabled={inspection.isFetching} onClick={() => void inspection.refetch()}>
      {inspection.isFetching ? "Loading index object…" : inspection.data ? "Refresh properties and vectors" : "Load properties and vectors"}
    </Button>
    {inspection.isError ? <ErrorBox error={inspection.error} onRetry={() => void inspection.refetch()} /> : null}
    {inspection.data && !inspection.isError ? <>
      <p className="text-xs break-all text-muted-foreground">{inspection.data.collection} / {inspection.data.object_id}</p>
      <PropertyInspector key={active.object_id} document={inspection.data.properties} />
      <VectorView key={active.object_id} vectors={inspection.data.vectors}
        onMap={(name) => {
          const params = new URLSearchParams(searchParams);
          params.set("map_object", active.object_id); params.set("map_vector", name);
          if (active.source_version_id) params.set("map_version", active.source_version_id); else params.delete("map_version");
          if (active.locator?.index_conversation_digest) params.set("map_digest", active.locator.index_conversation_digest); else params.delete("map_digest");
          params.delete("map_selected");
          void navigate.push(`/m/search?${params}`);
        }}
        onNeighbors={(name) => setNeighborRequest({ hit: active, name })} />
      {inspection.data.item.locator ? <Button className="min-h-11" variant="outline" disabled={!onOpenSource} onClick={async () => {
        try { await onOpenSource?.(inspection.data.item.locator!); setOpenOutcome("Opened indexed source range."); }
        catch { setOpenOutcome("Source opening failed. Retry opening the indexed range."); }
      }}>Open inspected source range</Button> : null}
      <p role="status" className="text-sm">{openOutcome}</p>
    </> : null}
    {neighborRequest ? <section className="grid gap-3" aria-label="Vector neighbors">
      <h3 className="font-medium">Neighbors in {neighborRequest.name}</h3>
      {neighbors.isFetching ? <p role="status">Loading stored-vector neighbors…</p> : null}
      {neighbors.isError ? <ErrorBox error={neighbors.error} onRetry={() => void neighbors.refetch()} /> : null}
      {neighbors.data && !neighbors.isError ? <>
        <p className="text-xs text-muted-foreground">Similarity is a navigation aid. Each result retains its own source identity.</p>
        {neighbors.data.items.length === 0 ? <p>No other indexed AI objects returned in this vector space.</p> : neighbors.data.items.map(item =>
          <article key={item.object_id} className="min-w-0 border-t border-border py-3">
            <h4 className="font-medium">{item.title}</h4>
            <p className="text-xs text-muted-foreground">Distance {item.distance} · {item.service || "Unknown service"} · AI context</p>
            <p className="my-2 whitespace-pre-wrap break-words text-sm">{item.body}</p>
            <Button className="min-h-11" variant="outline" onClick={() => { setSelected(item); setNeighborRequest(null); setOpenOutcome(""); }}>Inspect neighbor</Button>
          </article>)}
      </> : null}
    </section> : null}
  </section>;
}
