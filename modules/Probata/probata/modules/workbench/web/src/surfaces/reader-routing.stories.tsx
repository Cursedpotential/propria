// Byline: Codex · GPT-6 · 2026-10-23. Actual Read page; no component or fetch replacements.
import { useState } from "react";
import type { Meta, StoryObj } from "@storybook/react-vite";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRoute, createRouter, RouterProvider } from "@tanstack/react-router";
import ReadPage from "@/app/read/page";
import { ThemeProvider } from "@/components/layout/theme-provider";

/** Mount the real reader routes and allow their actual clients to make HTTP requests.
 * Inputs: initial category/human/decoded route. Output: unmodified Read-page components.
 * Effects: real router navigation and abortable API reads against the current origin.
 * Pick for VPS integration testing with the isolated synthetic HTTP server; no module,
 * React hook, request function or child viewer is substituted.
 */
function ReaderRouting({ route }: { route: "category" | "human" | "decoded" }) {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } }));
  const [router] = useState(() => {
    const params = new URLSearchParams({ mode: "LIVE" });
    if (route === "human") params.set("resource", "human-00000000-0000-4000-8000-000000000004");
    if (route === "decoded") {
      params.set("decoded_source_ref", "b2://synthetic/path with spaces/sms+original.xml");
      params.set("root", "synthetic-root");
    }
    const root = createRootRoute();
    const read = createRoute({ getParentRoute: () => root, path: "/read", component: ReadPage });
    return createRouter({ routeTree: root.addChildren([read]), history: createMemoryHistory({ initialEntries: [`/read?${params}`] }) });
  });
  return <ThemeProvider><QueryClientProvider client={client}><RouterProvider router={router} /></QueryClientProvider></ThemeProvider>;
}

const meta = { title: "Packages/Actual reader routing", component: ReaderRouting, parameters: { layout: "fullscreen" } } satisfies Meta<typeof ReaderRouting>;
export default meta;
type Story = StoryObj<typeof meta>;
export const Category: Story = { args: { route: "category" } };
export const Human: Story = { args: { route: "human" } };
export const Decoded: Story = { args: { route: "decoded" } };
