// Byline: Claude Code · Opus 5.5 · 2026-11-11 (candidates only, Matt's approval, legacy Accept retired)
import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createRootRoute, createRoute, createRouter, createHashHistory } from "@tanstack/react-router";
import { Layout } from "./components/Layout";
import { Overview } from "./pages/Overview";
import { Containers } from "./pages/Containers";
import { ContainerDetail } from "./pages/ContainerDetail";
import { Packages } from "./pages/Packages";
import { PackageDetail } from "./pages/PackageDetail";
import { Roster } from "./pages/Roster";
import { Findings } from "./pages/Findings";
import { Discover } from "./pages/Discover";
import { Settings } from "./pages/Settings";
import "./styles/index.css";
import { inDesktop } from "./transport";

const rootRoute = createRootRoute({ component: Layout });
const page = <const P extends string>(path: P, component: () => React.JSX.Element) =>
  createRoute({ getParentRoute: () => rootRoute, path, component });
const routeTree = rootRoute.addChildren([
  page("/", Overview),
  page("/containers", Containers),
  page("/containers/$containerId", ContainerDetail),
  page("/packages", Packages),
  page("/packages/$packageId", PackageDetail),
  page("/roster", Roster),
  page("/findings", Findings),
  page("/discover", Discover),
  page("/settings", Settings),
]);
const router = createRouter({ routeTree, ...(inDesktop() ? { history: createHashHistory() } : {}) });
declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
const client = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 5_000, refetchOnWindowFocus: true } },
});
ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </React.StrictMode>
);
