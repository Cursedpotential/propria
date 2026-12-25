/** Share actual workspace navigation and source reads with chat and browser WebMCP agents.
 * Inputs: current source coordinates and the workspace router. Output: typed client tools.
 * Effects: authorized source reads and reversible navigation; processing remains with the Platform API.
 */
import { useMemo } from "react";
import { useRouter } from "@tanstack/react-router";
import { toolDefinition } from "@tanstack/ai";
import { useRegisterWebMCPTools } from "@tanstack/ai-react";
import { z } from "zod";
import { studioApi } from "./studio-client";
import { contextSelectionFromParams, readContextRecords, readContextSource } from "./context-reader-client";
import {
  workspaceLocation,
  workspaceNavigationHref,
  type WorkspaceSection,
} from "@/app/unit-workspace/workspace-state";
import type { AgentChatContext } from "./agent-chat-client";

const moduleNames = [
  "overview",
  "sources",
  "agent_chat",
  "metadata",
  "provenance",
  "messages",
  "context_reader",
  "knowledge",
  "timeline",
  "gps",
  "graph",
  "claims",
  "activity",
  "media",
  "document",
  "endpoints",
] as const;
const moduleSections: Record<(typeof moduleNames)[number], WorkspaceSection | null> = {
  overview: null,
  sources: "package",
  agent_chat: "chat",
  metadata: "metadata",
  provenance: "provenance",
  messages: "viewer",
  context_reader: "context",
  knowledge: "chunks",
  timeline: "timeline",
  gps: "geo",
  graph: "graph",
  claims: "claims",
  activity: "workflow",
  media: "media",
  document: "document",
  endpoints: "endpoints",
};

/** Memoize client tools for the current source snapshot and register them with browser WebMCP.
 * Inputs: exact URL/source context. Output: tools for TanStack chat and WebMCP.
 * Effects: registers tools for the component lifetime; each handler uses the current router and selection.
 */
export function useAgentWorkspaceTools(context: AgentChatContext) {
  const router = useRouter();
  const contextJson = JSON.stringify(context);
  const tools = useMemo(() => {
    const snapshot = JSON.parse(contextJson) as AgentChatContext;
    const params = () => new URL(snapshot.href || window.location.href, window.location.origin).searchParams;
    return [
      toolDefinition({
        name: "get_workspace_context",
        description:
          "Read the current workspace URL and exact selected source, package and cell coordinates. Returns locators, not source content.",
        inputSchema: z.object({}),
      }).client(() => ({ ...snapshot })),
      toolDefinition({
        name: "open_workspace_module",
        description:
          "Open a workspace module or return to the dashboard. System modules are independent of source selection; the active chat and explicit source-reader links are preserved. This changes the visible interface only.",
        inputSchema: z.object({ module: z.enum(moduleNames) }),
      }).client(async ({ module }) => {
        const href = workspaceNavigationHref(params(), moduleSections[module]);
        await router.navigate({ href });
        return { opened: module, href };
      }),
      toolDefinition({
        name: "list_created_containers",
        description:
          "List the actual cells already created in Cell Studio. Detector candidates and unadopted source files are not cell members.",
        inputSchema: z.object({}),
      }).client(async () => studioApi.containerListing()),
      toolDefinition({
        name: "select_workspace_container",
        description:
          "Verify and select an existing created cell, then open Sources. Preserves the active chat and clears the previous source selection; moves and processes nothing.",
        inputSchema: z.object({ container_id: z.string().trim().min(1) }),
      }).client(async ({ container_id }) => {
        const view = await studioApi.containerView(container_id);
        const next = new URLSearchParams({ view: "units", container: view.container.unit_id });
        const chat = params().get("chat");
        if (chat) next.set("chat", chat);
        const href = `/workspace?${next}`;
        await router.navigate({ href });
        return { selected: view.container.unit_id, href, container: view.container, packages: view.packages };
      }),
      toolDefinition({
        name: "open_workspace_source",
        description:
          "Verify and open an exact canonical source version and optional parser generation/record ordinal in its correct source reader. Supply actual returned source IDs; never guess them. Preserves the active chat.",
        inputSchema: z.object({
          unit_id: z.string().trim().min(1),
          occurrence_id: z.string().trim().min(1),
          version_id: z.string().trim().min(1),
          generation_id: z.string().trim().min(1).optional(),
          record_ordinal: z.number().int().min(0).optional(),
        }),
      }).client(async ({ record_ordinal, ...selection }) => {
        const source = await readContextSource(selection);
        if (source.warnings?.length) throw new Error(source.warnings.join(" "));
        const view =
          source.source.source_kind === "ai_conversation"
            ? "context"
            : source.source.source_kind === "human_messaging"
              ? "messages"
              : "reader";
        const next = new URLSearchParams({
          view,
          context_unit: selection.unit_id,
          occurrence: selection.occurrence_id,
          version: selection.version_id,
        });
        if (selection.generation_id) next.set("generation", selection.generation_id);
        if (record_ordinal !== undefined) next.set("record", String(record_ordinal));
        const chat = params().get("chat");
        if (chat) next.set("chat", chat);
        const href = `/workspace?${next}`;
        await router.navigate({ href });
        return { opened: source.selection, source_ref: source.source.source_ref, href };
      }),
      toolDefinition({
        name: "read_selected_source",
        description:
          "Read metadata and original locators for the exact canonical source currently selected in the workspace. Never substitutes another source or generation.",
        inputSchema: z.object({}),
      }).client(async () => {
        const selection = contextSelectionFromParams(workspaceLocation(params()).legacyParams);
        if (!selection) throw new Error("Select a canonical source in Sources before reading its metadata.");
        return readContextSource(selection);
      }),
      toolDefinition({
        name: "read_selected_source_records",
        description:
          "Read a cursor page of retained records from the exact selected parser generation, with native IDs and source locators for citations. Does not parse or ingest a source. Continue with next_after_ordinal when present.",
        inputSchema: z.object({
          after_ordinal: z.number().int().min(-1).default(-1),
          limit: z.number().int().min(1).max(500).default(100),
        }),
      }).client(async ({ after_ordinal, limit }) => {
        const selection = contextSelectionFromParams(workspaceLocation(params()).legacyParams);
        if (!selection?.generation_id)
          throw new Error("Select an exact processed source generation before reading retained records.");
        return readContextRecords(selection, after_ordinal, limit);
      }),
    ];
  }, [contextJson, router]);
  useRegisterWebMCPTools(tools);
  return tools;
}
