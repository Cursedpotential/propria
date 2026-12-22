/** Expanded Graph Relationships module on AntV G6 v5: a live force-directed network with drag, zoom, minimap and
 * hover detail. Inputs: the same typed nodes/links the compact card draws with d3-force. Output: a canvas that keeps
 * re-settling while a node is dragged (`drag-element-force`). Effects: loads `@antv/g6` on first use (dynamic import,
 * kept out of the main bundle) and destroys the graph on unmount; no fetch of its own.
 * Byline: Claude Code · Fable 5.1 · 2026-11-05. Decision: card = d3-force, expanded = G6 (owner, 18:12 EST: "one of
 * the more advanced ones"; AntV G6 skill installed 2026-10-28).
 */
import { useEffect, useRef, useState } from "react";
import type { GraphLink, GraphNode, GraphNodeKind } from "./relationship-graph";

type G6Graph = import("@antv/g6").Graph;

const tone: Record<GraphNodeKind, string> = {
  source: "#5AA8F7",
  person: "#5AA8F7",
  organization: "#C6A0FF",
  document: "#58D7AF",
  location: "#FF8793",
  event: "#58D7AF",
  claim: "#C6A0FF",
};
const legend: Array<[GraphNodeKind, string]> = [
  ["source", "Source"],
  ["person", "Person"],
  ["organization", "Organization"],
  ["document", "Document"],
  ["location", "Location"],
  ["event", "Event"],
  ["claim", "Statement"],
];

function toG6(nodes: GraphNode[], links: GraphLink[], center: { x: number; y: number }) {
  const ids = new Set(nodes.map((node) => node.id));
  const seen = new Set<string>();
  return {
    // Nodes start at the canvas centre so the simulation settles around it instead of the origin.
    nodes: nodes.map((node, i) => ({
      id: node.id,
      data: { label: node.label, kind: node.kind },
      style: { x: center.x + Math.cos(i) * 40, y: center.y + Math.sin(i) * 40 },
    })),
    edges: links
      .filter((link) => ids.has(link.source) && ids.has(link.target))
      .filter((link) => {
        const key = `${link.source}->${link.target}`;
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
      })
      .map((link) => ({
        id: `${link.source}->${link.target}`,
        source: link.source,
        target: link.target,
        data: { label: link.label ?? "" },
      })),
  };
}

/** Mount one G6 graph in the container and keep it sized to the panel. */
/** `onSelect` gets a clicked node's id, so a caller can open it at its source words (Analysis graph, 2026-11-24). */
export function GraphModule({
  nodes,
  links,
  caption,
  onSelect,
}: {
  nodes: GraphNode[];
  links: GraphLink[];
  caption?: string;
  onSelect?: (id: string) => void;
}) {
  const selectRef = useRef(onSelect);
  useEffect(() => {
    selectRef.current = onSelect;
  }, [onSelect]);
  const container = useRef<HTMLDivElement>(null);
  const graphRef = useRef<G6Graph | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [message, setMessage] = useState("");
  const signature = JSON.stringify([nodes, links]);
  const labels = new Map(nodes.map((node) => [node.id, node.label.replaceAll("\n", " · ")]));
  const kinds = new Set(nodes.map((node) => node.kind));

  useEffect(() => {
    let cancelled = false;
    const element = container.current;
    if (!element) return;
    (async () => {
      try {
        const { Graph } = await import("@antv/g6");
        if (cancelled || !container.current) return;
        const data = toG6(nodes, links, { x: element.clientWidth / 2, y: element.clientHeight / 2 });
        const graph = new Graph({
          container: element,
          autoFit: "center",
          padding: 40,
          animation: true,
          background: "transparent",
          data,
          node: {
            type: "circle",
            style: {
              size: (d) => (d.data?.kind === "source" ? 48 : 36),
              fill: (d) => `${tone[(d.data?.kind as GraphNodeKind) ?? "person"]}33`,
              stroke: (d) => tone[(d.data?.kind as GraphNodeKind) ?? "person"],
              lineWidth: 2,
              labelText: (d) => String(d.data?.label ?? d.id),
              labelPlacement: "bottom",
              labelFill: "#F2F3F5",
              labelFontSize: 12,
              labelBackground: true,
              labelBackgroundFill: "#111316",
              labelBackgroundRadius: 4,
              labelPadding: [2, 6],
            },
            state: { selected: { lineWidth: 3, stroke: "#80C1FF" } },
          },
          edge: {
            type: "line",
            style: {
              stroke: "#5AA8F7",
              strokeOpacity: 0.55,
              lineWidth: 1.25,
              labelText: (d) => String(d.data?.label ?? ""),
              labelFill: "#9AA1A9",
              labelFontSize: 10,
              labelBackground: true,
              labelBackgroundFill: "#111316",
            },
          },
          layout: {
            type: "d3-force",
            link: { distance: nodes.length <= 4 ? 200 : 120, strength: 0.6 },
            manyBody: { strength: -320, distanceMax: 420 },
            collide: { radius: 36, strength: 0.7 },
            center: { x: element.clientWidth / 2, y: element.clientHeight / 2, strength: 0.08 },
            alphaDecay: 0.02,
          },
          behaviors: ["drag-canvas", "zoom-canvas", "drag-element-force", "click-select"],
          plugins: [
            { type: "minimap", size: [160, 100], position: "right-bottom" },
            {
              type: "tooltip",
              trigger: "hover",
              getContent: (_event: unknown, items: Array<{ id: string; data?: Record<string, unknown> }>) => {
                const item = items[0];
                if (!item) return "";
                const d = item.data ?? {};
                const tooltip = document.createElement("div");
                tooltip.className = "pw-g6-tip";
                const label = document.createElement("strong");
                label.textContent = String(d.label ?? item.id);
                const kind = document.createElement("span");
                kind.textContent = String(d.kind ?? d.label ?? "relationship");
                tooltip.append(label, kind);
                return tooltip;
              },
            },
          ],
        });
        graphRef.current = graph;
        graph.on("node:click", (event) => {
          const id = (event as unknown as { target?: { id?: string } }).target?.id;
          if (id) selectRef.current?.(id);
        });
        // The force layout keeps simulating while nodes are dragged, so the render promise is not a readiness signal.
        setState("ready");
        await graph.render();
      } catch (error) {
        if (!cancelled) {
          setState("error");
          setMessage(error instanceof Error ? error.message : String(error));
        }
      }
    })();
    const observer = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect;
      if (rect && graphRef.current && rect.width > 0 && rect.height > 0)
        graphRef.current.setSize(rect.width, rect.height);
    });
    observer.observe(element);
    return () => {
      cancelled = true;
      observer.disconnect();
      graphRef.current?.destroy();
      graphRef.current = null;
    };
    // The signature captures nodes/links by value.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature]);

  return (
    <div className="pw-graph-module">
      <div className="pw-graph-module-bar">
        <ul className="pw-graph-legend" aria-label="Node types">
          {legend.filter(([kind]) => kinds.has(kind)).map(([kind, label]) => (
            <li key={kind}>
              <i style={{ background: tone[kind] }} aria-hidden="true" />
              {label}
            </li>
          ))}
        </ul>
        <span className="pw-graph-module-hint">
          {state === "loading"
            ? "Loading graph engine…"
            : state === "error"
              ? `Graph engine failed: ${message}`
              : "Drag a node to re-settle the network; scroll to zoom; drag the canvas to pan."}
        </span>
      </div>
      <div ref={container} className="pw-graph-module-canvas" role="img" aria-label={caption || "Relationship graph"} />
      {caption && <p className="pw-graph-caption pw-graph-module-caption">{caption}</p>}
      <ul className="sr-only">
        {links.map((link, i) => (
          <li key={i}>
            {labels.get(link.source) || "Source"} {link.label || "relates to"} {labels.get(link.target) || "Target"}
          </li>
        ))}
      </ul>
    </div>
  );
}
