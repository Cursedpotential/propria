export const reasoningModes = {
  "graph-of-thoughts": "Graph of Thoughts",
  "tree-of-thoughts": "Tree of Thoughts",
  "sequential-thinking": "Sequential Thinking",
  react: "ReAct",
} as const;

// Strict 4-category taxonomy. Structures compose with the orthogonal layers
// below; changing visual layout never mutates edges.
export const structures = {
  chain: "Chain",
  sequential: "Sequential",
  tree: "Tree",
  forest: "Forest",
  dag: "DAG",
  network: "Network",
  // Cognitive orchestration: combine a structure with the orthogonal layers
  // and revise as evidence arrives.
  cognitive_orchestration: "Cognitive orchestration",
} as const;

// Thinking modes compose with any structure (multi-select).
export const thinkingModes = {
  systems: "Systems",
  second_order: "Second-order",
  first_principles: "First principles",
  critical: "Critical",
  lateral: "Lateral",
  divergent: "Divergent",
  convergent: "Convergent",
  causal: "Causal",
  counterfactual: "Counterfactual",
  analogical: "Analogical",
  abductive: "Abductive",
  deductive: "Deductive",
  inductive: "Inductive",
  reflective: "Reflective",
} as const;

// Analytical techniques, composable with any structure and mode.
export const techniques = {
  pre_mortem: "Pre-mortem",
  thought_experiment: "Thought experiment",
  hypothesis_testing: "Hypothesis testing",
  devils_advocate: "Devil's advocate",
  five_whys: "Five whys",
  scenario_analysis: "Scenario analysis",
  assumption_testing: "Assumption testing",
  decision_matrix: "Decision matrix",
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
  cognitive_orchestration: "graph-thinking",
};

export type ReasoningMode = keyof typeof reasoningModes;
export type Structure = keyof typeof structures;
export type ThinkingMode = keyof typeof thinkingModes;
export type Technique = keyof typeof techniques;
export type Depth = "adaptive" | "micro" | "focused" | "full";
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
  stage?: string | null;
  updated_at?: string;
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
  thinking_modes?: ThinkingMode[];
  techniques?: Technique[];
  depth?: Depth;
  react_enabled?: boolean;
  sequential_orchestration?: boolean;
  manual_lock?: boolean;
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

export interface WorkflowPreset {
  id: string;
  name: string;
  description: string;
  structure: Structure;
  thinking_modes: ThinkingMode[];
  techniques: Technique[];
  sequential_orchestration: boolean;
  react_enabled: boolean;
  depth: Depth;
}

export const WORKFLOW_PRESETS: WorkflowPreset[] = [
  {
    id: "architecture_design",
    name: "Architecture design",
    description: "Graph + Systems + Second-order + Pre-mortem",
    structure: "network",
    thinking_modes: ["systems", "second_order"],
    techniques: ["pre_mortem"],
    sequential_orchestration: true,
    react_enabled: true,
    depth: "focused",
  },
  {
    id: "troubleshooting",
    name: "Troubleshooting",
    description: "Graph + Abductive + Hypothesis Testing + Causal",
    structure: "network",
    thinking_modes: ["abductive", "causal"],
    techniques: ["hypothesis_testing"],
    sequential_orchestration: true,
    react_enabled: true,
    depth: "focused",
  },
  {
    id: "complex_implementation",
    name: "Complex implementation",
    description: "Sequential + Systems + Five whys (decomposition)",
    structure: "sequential",
    thinking_modes: ["systems"],
    techniques: ["five_whys"],
    sequential_orchestration: true,
    react_enabled: true,
    depth: "focused",
  },
  {
    id: "infrastructure_migration",
    name: "Infrastructure migration",
    description: "Graph + Systems + Second-order + Pre-mortem + Scenario",
    structure: "network",
    thinking_modes: ["systems", "second_order"],
    techniques: ["pre_mortem", "scenario_analysis"],
    sequential_orchestration: true,
    react_enabled: true,
    depth: "focused",
  },
  {
    id: "strategic_decisions",
    name: "Strategic decisions",
    description: "DAG + Decision Matrix + Counterfactual + Second-order",
    structure: "dag",
    thinking_modes: ["second_order", "counterfactual"],
    techniques: ["decision_matrix"],
    sequential_orchestration: true,
    react_enabled: true,
    depth: "focused",
  },
  {
    id: "brainstorming",
    name: "Brainstorming",
    description: "Tree + Divergent + Convergent",
    structure: "tree",
    thinking_modes: ["divergent", "convergent"],
    techniques: [],
    sequential_orchestration: true,
    react_enabled: true,
    depth: "micro",
  },
  {
    id: "evidence_analysis",
    name: "Evidence analysis",
    description: "Graph + Abductive + Hypothesis Testing",
    structure: "network",
    thinking_modes: ["abductive"],
    techniques: ["hypothesis_testing"],
    sequential_orchestration: true,
    react_enabled: true,
    depth: "focused",
  },
  {
    id: "critical_review",
    name: "Critical review",
    description: "Sequential + First Principles + Devil's Advocate + Reflective",
    structure: "sequential",
    thinking_modes: ["first_principles", "reflective"],
    techniques: ["devils_advocate"],
    sequential_orchestration: true,
    react_enabled: true,
    depth: "focused",
  },
  {
    id: "research",
    name: "Research",
    description: "DAG + Hypothesis Testing + Reflective",
    structure: "dag",
    thinking_modes: ["reflective"],
    techniques: ["hypothesis_testing"],
    sequential_orchestration: true,
    react_enabled: true,
    depth: "focused",
  },
  {
    id: "risk_assessment",
    name: "Risk assessment",
    description: "Graph + Pre-mortem + Scenario + Second-order",
    structure: "network",
    thinking_modes: ["systems", "second_order"],
    techniques: ["pre_mortem", "scenario_analysis"],
    sequential_orchestration: true,
    react_enabled: true,
    depth: "focused",
  },
];

export interface CommandTarget {
  kind: "operation" | "preset" | "action";
  name: string;
  args?: ToolArguments;
}

export interface Command {
  name: string; // "/think" style slash command
  description: string;
  category: "navigation" | "reasoning" | "orchestration" | "chat" | "history";
  args_schema?: string; // JSON-schema documentation of accepted arguments
  target: CommandTarget;
}

// Selective slash-command registry, mirrored in Go (code_mode.go catalogCommands).
// Keep both lists in sync. These are high-value shortcuts only — not every tool.
export const COMMANDS: Command[] = [
  {
    name: "/think",
    description: "Start or resume a reasoning run with objective anchoring.",
    category: "reasoning",
    args_schema: '{"title":"","text":"","structure":"network","thinking_modes":["systems"],"techniques":["pre_mortem"],"objective":"","deliverable":""}',
    target: { kind: "operation", name: "think_step" },
  },
  {
    name: "/sequential",
    description: "Sequential run sharing one run state; orchestration and ReAct stay on.",
    category: "reasoning",
    args_schema: '{"kind":"start","structure":"sequential","thinking_modes":["systems"],"techniques":["five_whys"],"sequential_orchestration":true,"react_enabled":true}',
    target: {
      kind: "operation",
      name: "think_step",
      args: { kind: "start", structure: "sequential", sequential_orchestration: true, react_enabled: true },
    },
  },
  {
    name: "/graph",
    description: "Open the graph workspace in memory mode.",
    category: "navigation",
    target: { kind: "action", name: "open_graph" },
  },
  {
    name: "/second-order",
    description: "Second-order pass: effects beyond the immediate consequences.",
    category: "reasoning",
    args_schema: '{"kind":"start","structure":"dag","thinking_modes":["second_order"]}',
    target: {
      kind: "operation",
      name: "think_step",
      args: { kind: "start", structure: "dag", thinking_modes: ["second_order"] },
    },
  },
  {
    name: "/counterfactual",
    description: "Counterfactual analysis: what would reverse the conclusion.",
    category: "reasoning",
    args_schema: '{"kind":"start","thinking_modes":["counterfactual"],"techniques":["thought_experiment"]}',
    target: { kind: "operation", name: "think_step", args: { kind: "start", thinking_modes: ["counterfactual"] } },
  },
  {
    name: "/hypothesis",
    description: "Hypothesis testing with a falsifiable check.",
    category: "reasoning",
    args_schema: '{"kind":"start","techniques":["hypothesis_testing"],"thinking_modes":["abductive"]}',
    target: { kind: "operation", name: "think_step", args: { kind: "start", techniques: ["hypothesis_testing"] } },
  },
  {
    name: "/experiment",
    description: "Thought experiment: explore an idea without side effects.",
    category: "reasoning",
    args_schema: '{"kind":"start","thinking_modes":["systems"],"techniques":["thought_experiment"]}',
    target: {
      kind: "operation",
      name: "think_step",
      args: { kind: "start", thinking_modes: ["systems"], techniques: ["thought_experiment"] },
    },
  },
  {
    name: "/compare",
    description: "Compare options with a decision matrix and recorded tradeoffs.",
    category: "reasoning",
    args_schema: '{"kind":"start","structure":"dag","techniques":["decision_matrix"],"thinking_modes":["first_principles"]}',
    target: {
      kind: "operation",
      name: "think_step",
      args: { kind: "start", structure: "dag", techniques: ["decision_matrix"] },
    },
  },
  {
    name: "/resume",
    description: "Resume the latest reasoning run from its saved checkpoint.",
    category: "navigation",
    target: { kind: "action", name: "resume_latest" },
  },
  {
    name: "/history",
    description: "Show the list of reasoning runs and saved graphs.",
    category: "navigation",
    target: { kind: "action", name: "list_runs" },
  },
  {
    name: "/menu",
    description: "Open this command menu.",
    category: "navigation",
    target: { kind: "action", name: "open_menu" },
  },
];
