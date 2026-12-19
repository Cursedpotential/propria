import { useEffect, useMemo, useRef, useState } from "react";
import {
  Background, BackgroundVariant, Controls, Handle, MarkerType, MiniMap, Position,
  ReactFlow, useNodesState,
} from "@xyflow/react";
import type { Edge, Node, NodeProps, ReactFlowInstance } from "@xyflow/react";
import { entryTone, label } from "./model";
import type { Entry, Relationship } from "./model";
import "@xyflow/react/dist/style.css";

const card = { width: 220, height: 82 };
type GraphNode = Node<{ entry: Entry; vertical: boolean }, "entry">;

function EntryCard({ data, selected, isConnectable }: NodeProps<GraphNode>) {
  const { entry, vertical } = data;
  return (
    <div className="graph-node" data-tone={entryTone(entry)} data-selected={selected}>
      <Handle type="target" position={vertical ? Position.Top : Position.Left} isConnectable={isConnectable} />
      <span className="node-kind"><i />{label(entry.kind)}</span>
      <strong title={entry.title}>{entry.title}</strong>
      <Handle type="source" position={vertical ? Position.Bottom : Position.Right} isConnectable={isConnectable} />
    </div>
  );
}

const nodeTypes = { entry: EntryCard };

function flowEndpoints(edge: Relationship, reasoning: boolean) {
  return reasoning && edge.relation !== "grounded_in" ? [edge.out, edge.in] : [edge.in, edge.out];
}

function makeLayout(entries: Entry[], edges: Relationship[], vertical: boolean, reasoning: boolean) {
  const outgoing = new Map<string, Set<string>>();
  const incoming = new Map<string, number>();
  for (const edge of edges) {
    const [source, target] = flowEndpoints(edge, reasoning);
    const neighbors = outgoing.get(source) ?? new Set<string>();
    if (neighbors.has(target)) continue;
    neighbors.add(target);
    outgoing.set(source, neighbors);
    incoming.set(target, (incoming.get(target) ?? 0) + 1);
  }
  const ordered = [...entries].sort((left, right) => {
    if (reasoning) {
      if (left.kind === "start" && right.kind !== "start") return -1;
      if (right.kind === "start" && left.kind !== "start") return 1;
      const byTime = Date.parse(left.created ?? "") - Date.parse(right.created ?? "");
      if (byTime) return byTime;
    }
    return left.id.localeCompare(right.id);
  });
  const connected = ordered.filter((entry) => outgoing.has(entry.id) || incoming.has(entry.id));
  const queue = connected.filter((entry) => !incoming.has(entry.id)).map((entry) => entry.id);
  const pending = new Set(connected.map((entry) => entry.id));
  const ranks = new Map<string, number>();
  let cursor = 0;
  // Start the oldest remaining branch when a cycle has no root. Every edge is still drawn.
  while (pending.size) {
    const id = queue[cursor++] ?? pending.values().next().value!;
    cursor = Math.min(cursor, queue.length);
    if (!pending.delete(id)) continue;
    const rank = ranks.get(id) ?? 0;
    ranks.set(id, rank);
    for (const target of outgoing.get(id) ?? []) {
      if (!pending.has(target)) continue;
      ranks.set(target, Math.max(ranks.get(target) ?? 0, rank + 1));
      const remaining = (incoming.get(target) ?? 0) - 1;
      incoming.set(target, remaining);
      if (!remaining) queue.push(target);
    }
  }

  const layers = new Map<number, Entry[]>();
  for (const entry of connected) {
    const rank = ranks.get(entry.id)!;
    if (!layers.has(rank)) layers.set(rank, []);
    layers.get(rank)!.push(entry);
  }
  const widest = Math.max(0, ...Array.from(layers.values(), (layer) => layer.length));
  const depth = Math.max(-1, ...layers.keys()) + 1;
  const position = new Map<string, GraphNode["position"]>();
  for (const [rank, layer] of layers) {
    layer.forEach((entry, index) => {
      const across = index + (widest - layer.length) / 2;
      position.set(entry.id, vertical
        ? { x: across * (card.width + 36), y: rank * (card.height + 82) }
        : { x: rank * (card.width + 142), y: across * (card.height + 36) });
    });
  }
  const gridTop = vertical ? depth * (card.height + 82) : widest * (card.height + 36);
  ordered.filter((entry) => !position.has(entry.id)).forEach((entry, index) => {
    position.set(entry.id, {
      x: (index % 3) * (card.width + 60),
      y: gridTop + Math.floor(index / 3) * (card.height + 40),
    });
  });
  return ordered.map((entry): GraphNode => ({
    id: entry.id,
    type: "entry",
    position: position.get(entry.id)!,
    width: card.width,
    height: card.height,
    data: { entry, vertical },
    ariaLabel: `${label(entry.kind)}: ${entry.title}`,
  }));
}

export function GraphCanvas(props: {
  entries: Entry[];
  relationships: Relationship[];
  layout: "tree" | "list";
  reasoning: boolean;
  selectedEntry?: string;
  selectedEdge?: string;
  editable: boolean;
  onEntry: (id: string) => void;
  onEdge: (edge: Relationship) => void;
  onLink: (source: string, target: string) => void;
  onClear: () => void;
}) {
  const { entries, relationships, layout, reasoning, selectedEntry, selectedEdge } = props;
  const entriesById = useMemo(() => new Set(entries.map((entry) => entry.id)), [entries]);
  const visible = useMemo(() => relationships.filter((edge) =>
    entriesById.has(edge.in) && entriesById.has(edge.out)), [relationships, entriesById]);
  // Layout is purely visual: it never mutates edges, only positions nodes.
  const vertical = layout === "tree";
  const planned = useMemo(() => makeLayout(entries, visible, vertical, reasoning), [entries, visible, vertical, reasoning]);
  const [nodes, setNodes, onNodesChange] = useNodesState<GraphNode>(planned);
  const [flow, setFlow] = useState<ReactFlowInstance<GraphNode, Edge> | null>(null);
  const moved = useRef(new Map<string, GraphNode["position"]>());

  useEffect(() => {
    setNodes(planned.map((node) => ({ ...node, position: moved.current.get(node.id) ?? node.position })));
  }, [planned, setNodes]);

  const activeNodes = useMemo(() => nodes.map((node) => ({ ...node, selected: node.id === selectedEntry })), [nodes, selectedEntry]);
  const edges = useMemo(() => visible.map((edge): Edge => {
    const color = edge.relation === "contradicts" ? "#c3645c" : edge.relation === "grounded_in" ? "#a7bc82" : "#938674";
    const selected = edge.id === selectedEdge;
    // Reasoning records point back to their parents. Display the direction of progression in the tree.
    const progression = reasoning && edge.relation !== "grounded_in";
    const [source, target] = flowEndpoints(edge, reasoning);
    return {
      id: edge.id,
      source,
      target,
      type: "smoothstep",
      label: label(edge.relation),
      labelStyle: { fill: "var(--quiet)", fontSize: 11, fontWeight: 650 },
      labelBgStyle: { fill: "var(--panel)", fillOpacity: 0.94 },
      labelBgPadding: [5, 3],
      labelBgBorderRadius: 3,
      style: { stroke: color, strokeWidth: selected ? 3 : 1.5, strokeDasharray: edge.relation === "contradicts" ? "5 4" : undefined },
      markerStart: progression ? { type: MarkerType.ArrowClosed, color } : undefined,
      markerEnd: progression ? undefined : { type: MarkerType.ArrowClosed, color },
      selected,
      ariaLabel: `${label(edge.relation)} relationship`,
    };
  }), [visible, reasoning, selectedEdge]);

  useEffect(() => {
    if (selectedEntry && flow) {
      const duration = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 180;
      void flow.fitView({ nodes: [{ id: selectedEntry }], maxZoom: 1.15, duration }).catch(() => {});
    }
  }, [selectedEntry, flow]);

  return (
    <ReactFlow
      colorMode="dark"
      aria-label={layout === "tree" ? "Tree of thoughts" : "Think graph"}
      nodes={activeNodes}
      edges={edges}
      nodeTypes={nodeTypes}
      onInit={setFlow}
      onNodesChange={onNodesChange}
      onNodeDragStop={(_, node) => { moved.current.set(node.id, node.position); }}
      onNodeClick={(_, node) => props.onEntry(node.id)}
      onEdgeClick={(_, eventEdge) => {
        const edge = visible.find((candidate) => candidate.id === eventEdge.id);
        if (edge) props.onEdge(edge);
      }}
      onPaneClick={props.onClear}
      onConnect={({ source, target }) => props.onLink(source, target)}
      isValidConnection={({ source, target }) => source !== target}
      deleteKeyCode={null}
      edgesReconnectable={false}
      nodesConnectable={props.editable}
      fitView
      fitViewOptions={{ padding: 0.18, maxZoom: 1 }}
      minZoom={0.08}
      maxZoom={1.8}
      panOnScroll
      zoomOnScroll={false}
      zoomOnDoubleClick={false}
    >
      <Background color="var(--dots)" gap={21} size={1.25} variant={BackgroundVariant.Dots} />
      <Controls position="bottom-left" showInteractive={false} />
      {entries.length > 12 && <MiniMap position="bottom-right" nodeColor="var(--map-node)" maskColor="var(--map-mask)" pannable zoomable />}
    </ReactFlow>
  );
}
