/** Interactive force-directed relationship graph for the compact Graph card and its expanded module.
 * Inputs: typed nodes and links (source, person, organization, document, location). Output: an SVG whose layout
 * is computed by d3-force and keeps settling while a node is dragged; a hidden list carries the same relationships
 * as text. Effects: none outside the component (no fetch); the simulation stops on unmount.
 * Byline: Claude Code · Fable 5.1 · 2026-11-05. Library: d3-force 3 (ISC), the recorded D3 graph-card decision.
 */
import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import {
  forceCenter,
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
  type Simulation,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from "d3-force";
import { Box, Building2, CalendarClock, FileText, MapPin, MessageSquareQuote, User } from "lucide-react";
import type { LucideIcon } from "lucide-react";

/* event and claim: Analysis graph nodes (2026-11-24). */
export type GraphNodeKind = "source" | "person" | "organization" | "document" | "location" | "event" | "claim";
export interface GraphNode {
  id: string;
  label: string;
  kind: GraphNodeKind;
}
export interface GraphLink {
  source: string;
  target: string;
  label?: string;
}
type SimNode = GraphNode & SimulationNodeDatum;
type SimLink = SimulationLinkDatum<SimNode> & { label?: string };

const icons: Record<GraphNodeKind, LucideIcon> = {
  source: Box,
  person: User,
  organization: Building2,
  document: FileText,
  location: MapPin,
  event: CalendarClock,
  claim: MessageSquareQuote,
};
const tones: Record<GraphNodeKind, string> = {
  source: "var(--pw-color-accent)",
  person: "var(--pw-color-accent)",
  organization: "var(--pw-color-attention)",
  document: "var(--pw-color-positive)",
  location: "var(--pw-color-danger)",
  event: "var(--pw-color-positive)",
  claim: "var(--pw-color-attention)",
};

function endpoint(value: SimLink["source"]): SimNode | undefined {
  return typeof value === "object" ? (value as SimNode) : undefined;
}

/** Lay out and draw the graph; dragging a node pins it under the pointer and reheats the simulation so the rest adjusts. */
export function RelationshipGraph({
  nodes,
  links,
  height = 150,
  caption,
}: {
  nodes: GraphNode[];
  links: GraphLink[];
  height?: number;
  caption?: string;
}) {
  const svgRef = useRef<SVGSVGElement>(null);
  const simulation = useRef<Simulation<SimNode, SimLink> | null>(null);
  const [width, setWidth] = useState(360);
  const [frame, setFrame] = useState<{ nodes: SimNode[]; links: SimLink[] }>({ nodes: [], links: [] });
  const dragging = useRef<SimNode | null>(null);
  const signature = JSON.stringify([nodes, links]);

  useEffect(() => {
    const element = svgRef.current;
    if (!element) return;
    const observer = new ResizeObserver((entries) => {
      const next = Math.round(entries[0]?.contentRect.width ?? 0);
      if (next > 0) setWidth(next);
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const simNodes: SimNode[] = nodes.map((node) => ({ ...node }));
    const index = new Map(simNodes.map((node) => [node.id, node]));
    const simLinks: SimLink[] = links
      .filter((link) => index.has(link.source) && index.has(link.target))
      .map((link) => ({ source: link.source, target: link.target, label: link.label }));
    const sim = forceSimulation<SimNode, SimLink>(simNodes)
      .force(
        "link",
        forceLink<SimNode, SimLink>(simLinks)
          .id((node) => node.id)
          .distance(96)
          .strength(0.6)
      )
      .force("charge", forceManyBody().strength(-260))
      .force("collide", forceCollide(30))
      .force("center", forceCenter(width / 2, height / 2))
      .force("x", forceX(width / 2).strength(0.05))
      .force("y", forceY(height / 2).strength(0.08))
      .on("tick", () => setFrame({ nodes: simNodes, links: simLinks }));
    simulation.current = sim;
    return () => {
      sim.stop();
      simulation.current = null;
    };
    // The signature captures nodes/links by value; width/height changes re-center without losing drag state.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature, width, height]);

  const toLocal = (event: ReactPointerEvent<SVGElement>) => {
    const rect = svgRef.current!.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  };
  const onPointerDown = (node: SimNode) => (event: ReactPointerEvent<SVGGElement>) => {
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    const point = toLocal(event);
    node.fx = point.x;
    node.fy = point.y;
    dragging.current = node;
    simulation.current?.alphaTarget(0.35).restart();
  };
  const onPointerMove = (event: ReactPointerEvent<SVGGElement>) => {
    const node = dragging.current;
    if (!node) return;
    const point = toLocal(event);
    node.fx = point.x;
    node.fy = point.y;
  };
  const onPointerUp = (event: ReactPointerEvent<SVGGElement>) => {
    const node = dragging.current;
    if (!node) return;
    event.currentTarget.releasePointerCapture(event.pointerId);
    node.fx = null;
    node.fy = null;
    dragging.current = null;
    simulation.current?.alphaTarget(0);
  };

  return (
    <figure className="pw-graph" style={{ height }}>
      <svg
        ref={svgRef}
        className="pw-graph-canvas"
        width="100%"
        height={height}
        role="img"
        aria-label={caption || "Relationship graph"}
      >
        <g className="pw-graph-links">
          {frame.links.map((link, i) => {
            const a = endpoint(link.source),
              b = endpoint(link.target);
            if (!a || !b || a.x === undefined || b.x === undefined) return null;
            return (
              <g key={i}>
                <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} />
                {link.label && (
                  <text x={((a.x ?? 0) + (b.x ?? 0)) / 2} y={((a.y ?? 0) + (b.y ?? 0)) / 2 - 6} textAnchor="middle">
                    {link.label}
                  </text>
                )}
              </g>
            );
          })}
        </g>
        <g className="pw-graph-nodes">
          {frame.nodes.map((node) => {
            const Icon = icons[node.kind];
            const radius = node.kind === "source" ? 24 : 19;
            const x = node.x ?? width / 2,
              y = node.y ?? height / 2;
            return (
              <g
                key={node.id}
                className={"pw-graph-node pw-graph-node--" + node.kind}
                transform={`translate(${x} ${y})`}
                style={{ color: tones[node.kind] }}
                onPointerDown={onPointerDown(node)}
                onPointerMove={onPointerMove}
                onPointerUp={onPointerUp}
                onPointerCancel={onPointerUp}
              >
                <circle r={radius} />
                <Icon x={-9} y={-9} width={18} height={18} strokeWidth={1.75} aria-hidden="true" />
                <text y={radius + 14} textAnchor="middle">
                  {node.label}
                </text>
              </g>
            );
          })}
        </g>
      </svg>
      {caption && <figcaption className="pw-graph-caption">{caption}</figcaption>}
      <ul className="sr-only">
        {links.map((link, i) => (
          <li key={i}>
            {link.source} {link.label || "relates to"} {link.target}
          </li>
        ))}
      </ul>
    </figure>
  );
}
