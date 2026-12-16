export const reasoningModes = {
  "graph-of-thoughts": "Graph of Thoughts",
  "tree-of-thoughts": "Tree of Thoughts",
  "sequential-thinking": "Sequential Thinking",
  react: "ReAct",
} as const;

export const stepKinds = ["thought", "branch", "action", "observation", "critique", "revision", "merge", "conclusion"] as const;
export const relations = ["supports", "contradicts", "relates_to", "revises"] as const;
export const reasoningMethodDefaults: Record<ReasoningMode, string> = {
  "graph-of-thoughts": "graph-thinking",
  "tree-of-thoughts": "graph-thinking",
  "sequential-thinking": "thinking-second-order",
  react: "thinking-scientific-method",
};

export type ReasoningMode = keyof typeof reasoningModes;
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

export interface RunResume {
  run: Entry;
  checkpoint: (Entry & { frontier?: string[]; evidence?: string[] }) | null;
  frontier: Entry[];
  process?: RunProcess;
}

export interface RunProcess {
  mode: ReasoningMode;
  stage: string;
  sequence: number;
  iteration?: number;
  estimated_steps?: number;
  allowed: string[];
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
