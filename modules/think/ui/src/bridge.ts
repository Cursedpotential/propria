import { App, applyDocumentTheme, PostMessageTransport } from "@modelcontextprotocol/ext-apps";
import type { McpUiHostContext } from "@modelcontextprotocol/ext-apps";
import type { ToolArguments } from "./model";

export const bridge = new App({ name: "Think Graph", version: "1.0.0" });

type BridgeResult = Parameters<NonNullable<typeof bridge.ontoolresult>>[0];

export function unpack<T>(result: BridgeResult): T {
  const content = result.content?.find((item) => item.type === "text")?.text;
  if (result.isError) throw new Error(content || "Think could not complete this request.");
  if (result.structuredContent) return result.structuredContent as T;
  if (content) {
    try {
      return JSON.parse(content) as T;
    } catch {
      throw new Error(content);
    }
  }
  throw new Error("Think returned no graph data.");
}

// Keep the graph editor within the same three tools as the chat client.
// These operation names are part of the read-only Think registry.
const reads = new Set([
  "corpus_coverage", "corpus_search", "document_read", "document_search", "graph_list",
  "graph_read", "graph_read_node", "graph_search", "memory_recall", "think_chat_read",
  "think.aux_assist", "think.commands_list", "think_methods", "think_resume", "think_skill",
]);

export function tool<T>(operation: string, args: ToolArguments = {}): Promise<T> {
  const dispatch = reads.has(operation) ? "think_code_search" : "think_code_execute";
  const name = (resolveName ?? launcherName() ?? rawName)(dispatch);
  return bridge.callServerTool({ name, arguments: { operation, arguments: args } }).then(unpack<T>);
}

type NameResolver = (name: string) => string;
const rawName: NameResolver = (name) => name;
let resolveName: NameResolver | undefined;

function launcherName(): NameResolver | undefined {
  const launcher = bridge.getHostContext()?.toolInfo?.tool.name;
  const suffix = launcher?.match(/graph([-_])open$/);
  if (!launcher || !suffix) return undefined;
  const prefix = launcher.slice(0, -suffix[0].length);
  return (name) => prefix + name.replaceAll("_", suffix[1]);
}

export async function listGraphs<T>(storage?: "run"): Promise<T> {
  // Some hosts omit toolInfo on UI initialization. Probe only the read-only
  // list call, then reuse that exact naming convention for all writes.
  const aliases = [resolveName, launcherName(),
    (name: string) => `think-private-upstream-${name.replaceAll("_", "-")}`,
    rawName,
  ];
  const attempted = new Set<string>();
  let lastError: unknown;
  for (const alias of aliases) {
    if (!alias) continue;
    const name = alias("think_code_search");
    if (attempted.has(name)) continue;
    attempted.add(name);
    try {
      const result = unpack<T>(await bridge.callServerTool(
        { name, arguments: { operation: "graph_list", arguments: { limit: 100, storage } } },
        { timeout: 12_000 },
      ));
      resolveName = alias;
      return result;
    } catch (error) {
      lastError = error;
      if (!/(unknown|not found|unavailable|no such|not registered).*tool|tool.*(unknown|not found|unavailable|not registered|outside its trusted tool scope)/i.test(String(error))) throw error;
    }
  }
  throw lastError ?? new Error("Think could not locate its graph tools.");
}

export function connect(handlers: {
  onHost: (context: McpUiHostContext) => void;
  onResult: (result: BridgeResult) => void;
}) {
  const updateTheme = (context: McpUiHostContext) => {
    if (context.theme) applyDocumentTheme(context.theme);
    if (context.safeAreaInsets) {
      const { top, right, bottom, left } = context.safeAreaInsets;
      document.body.style.padding = `${top}px ${right}px ${bottom}px ${left}px`;
    }
    handlers.onHost(context);
  };
  bridge.ontoolresult = handlers.onResult;
  bridge.onhostcontextchanged = updateTheme;
  bridge.onteardown = async () => ({});
  if (window.parent === window) {
    return Promise.reject(new Error("Open Think from your connected MCP host to view your graphs."));
  }
  return bridge.connect(new PostMessageTransport(window.parent, window.parent)).then(() => {
    const context = bridge.getHostContext();
    if (context) updateTheme(context);
  });
}
