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

export async function tool<T>(name: string, args: ToolArguments = {}): Promise<T> {
  return unpack<T>(await bridge.callServerTool({ name: toolName(name), arguments: args }));
}

let useRawNames = false;

function toolName(name: string): string {
  const launcher = bridge.getHostContext()?.toolInfo?.tool.name;
  if (!launcher || useRawNames) return name;
  const suffix = launcher.match(/graph([-_])open$/);
  if (!suffix) return name;
  const prefix = launcher.slice(0, -suffix[0].length);
  return prefix + name.replaceAll("_", suffix[1]);
}

export async function listGraphs<T>(): Promise<T> {
  try {
    return await tool<T>("graph_list", { limit: 100 });
  } catch (error) {
    if (toolName("graph_list") === "graph_list" || !/(unknown|not found|unavailable|no such|not registered).*tool|tool.*(unknown|not found|unavailable|not registered)/i.test(String(error))) throw error;
    const result = unpack<T>(await bridge.callServerTool({ name: "graph_list", arguments: { limit: 100 } }));
    useRawNames = true;
    return result;
  }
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
