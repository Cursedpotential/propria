// Byline: Codex · GPT-6 · 2026-10-24. Real router and reader; HTTP supplied by isolated VPS server.
import { useState } from "react";
import type { Meta, StoryObj } from "@storybook/react-vite";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRoute, createRouter, RouterProvider } from "@tanstack/react-router";
import { SourcesScreen } from "@/components/sources/sources-screen";
import { FixedCaseProvider } from "@/lib/fixed-case-context";
import ReadPage from "@/app/read/page";
import { ThemeProvider } from "@/components/layout/theme-provider";

/** Mount the actual document Read route for VPS HTTP journeys.
 * Inputs: scenario query. Outputs: actual reader. Effects: original query clients and router reads.
 */
function DocumentRoute({ scenario }: { scenario: string }) {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: false } } }));
  const [router] = useState(() => {
    const root = createRootRoute();
    const read = createRoute({ getParentRoute: () => root, path: "/read", component: ReadPage });
    const sources = createRoute({ getParentRoute: () => root, path: "/sources", component: SourcesScreen });
    const params = new URLSearchParams({ document_workflow: "context-source:" + scenario, mode: "LIVE" });
    params.set("document_body_ref", scenario === "wrong-body" ? "file:///wrong/body.txt" : "file:///synthetic/document/body.txt");
    if (scenario === "passage") params.set("return_to", "/m/search?search_corpus=document&document_q=first");
    if (["passage", "wrong-version", "invalid-range"].includes(scenario)) {
      params.set("document_version", scenario === "wrong-version" ? "different-version" : "document-version-1");
      params.set("document_start", scenario === "invalid-range" ? "-1" : "3");
      params.set("document_end", "8");
    }
    return createRouter({ routeTree: root.addChildren([read, sources]), history: createMemoryHistory({ initialEntries: [scenario === "sources-selected" ? "/sources?" + new URLSearchParams({ mode: "LIVE", root: "synthetic-root", prefix: "selected/", file: "记 account.md" }) : scenario === "sources" ? "/sources?mode=LIVE" : "/read?" + params] }) });
  });
  return <ThemeProvider><QueryClientProvider client={client}><FixedCaseProvider><RouterProvider router={router} /></FixedCaseProvider></QueryClientProvider></ThemeProvider>;
}
const meta = { title: "Packages/Document reader routing", component: DocumentRoute, parameters: { layout: "fullscreen" } } satisfies Meta<typeof DocumentRoute>;
export default meta;
type Story = StoryObj<typeof meta>;
export const Full: Story = { args: { scenario: "full" } };
export const Passage: Story = { args: { scenario: "passage" } };
export const Partial: Story = { args: { scenario: "partial" } };
export const Retry: Story = { args: { scenario: "retry" } };
export const WrongVersion: Story = { args: { scenario: "wrong-version" } };
export const InvalidRange: Story = { args: { scenario: "invalid-range" } };
export const Sources: Story = { args: { scenario: "sources" } };
export const WrongBody: Story = { args: { scenario: "wrong-body" } };

export const SourcesSelected: Story = { args: { scenario: "sources-selected" } };
