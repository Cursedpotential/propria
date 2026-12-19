export const reasoningModes = {
  "graph-of-thoughts": "Graph of Thoughts",
  "tree-of-thoughts": "Tree of Thoughts",
  "sequential-thinking": "Sequential Thinking",
  react: "ReAct",
} as const;

export const structures = {
  chain: "Chain",
  sequential: "Sequential",
  tree: "Tree",
  forest: "Forest",
  dag: "DAG",
  network: "Network",
} as const;

export const reasoningMethodDefaults: Record<ReasoningMode, string> = {
  "graph-of-thoughts": "graph-thinking",
  "tree-of-thoughts": "graph-thinking",
  "sequential-thinking": "thinking-second-order",
  react: "thinking-scientific-method",
};

export const stepKinds = ["thought", "branch", "action", "observation", "critique", "revision", "merge", "conclusion"] as const;
export const relations = ["supports", "contradicts", "relates_to", "revises"] as const;
export const structureMethodDefaults: Record<Structure, string> = {
  chain: "graph-thinking",
  sequential: "thinking-second-order",
  tree: "graph-thinking",
  forest: "graph-thinking",
  dag: "graph-thinking",
  network: "graph-thinking",
};

export type ReasoningMode = keyof typeof reasoningModes;
export type Structure = keyof typeof structures;
export type ViewMode = "memory" | "reasoning";
export type ToolArguments = Record<string, unknown>;

export interface GraphSummary {
  id: string;
  title: string;
  storage?: "hosted" | "run" | "legacy";
  mode?: ReasoningMode;
  source_graph?: string;
  method?: string;
  created?: string;
}

export interface Entry {
  id: string;
  title: string;
  kind: string;
  family?: string;
  source?: string;
  run?: string;
  method?: string;
  depth?: string;
  text?: string;
  preview?: string;
  digest?: string;
  version?: string;
  occurred?: string;
  created?: string;
  sequence?: number;
}

export interface Relationship {
  id: string;
  in: string;
  out: string;
  relation: string;
}

export interface GraphData {
  graph: GraphSummary;
  entries: Entry[];
  edges: Relationship[];
  next_offset?: number;
  next_edge_offset?: number;
  process?: RunProcess;
}

export interface EntryDetails {
  entry: Entry;
  edges: Relationship[];
}

export interface Passage {
  id: string;
  source: string;
  digest: string;
  start: number;
  end: number;
  total_lines: number;
  text: string;
}

export interface Method {
  group?: string;
  id: string;
  family: string;
  description: string;
}

export interface ChatMessage {
  id: string;
  entry: string;
  kind: "message" | "correction" | "revision";
  role: string;
  text: string;
  attribution: string;
  revision: number;
  created: string;
}

export interface RunResume {
  run: Entry;
  checkpoint: (Entry & { frontier?: string[]; evidence?: string[] }) | null;
  frontier: Entry[];
  process?: RunProcess;
}

export interface Subtask {
  id: string;
  title: string;
  status: "open" | "done" | "cancelled";
  dependencies: string[];
  revision: number;
  verification: string;
}

export interface RunProcess {
  mode: ReasoningMode;
  structure?: Structure;
  react_enabled?: boolean;
  sequential_orchestration?: boolean;
  stage: string;
  sequence: number;
  iteration?: number;
  estimated_steps?: number;
  allowed: string[];
  objective?: string;
  deliverable?: string;
  constraints?: string[];
  success_criteria?: string[];
  subtasks?: Subtask[];
  decision?: { root: string; next: string; comparison?: string; result?: string;
    options: { title: string; branch: string; tip: string; stage: string; next: string }[] };
  todos?: Record<string, { title: string; status: string; step: string }>;
  attempts?: { step: string; title: string; outcome: string; retry_of?: string }[];
}

export const label = (value: string) => value.replace(/[_-]/g, " ");

export function entryTone(entry: Entry) {
  if (entry.family === "reason") return "reason";
  if (entry.kind === "memory") return "memory";
  if (["document", "message", "event"].includes(entry.kind)) return "source";
  return "node";
}

export function preferredMethod(mode: ReasoningMode, methods: Method[]) {
  return methods.find((method) => method.id === reasoningMethodDefaults[mode])?.id ?? methods[0]?.id ?? "";
}
