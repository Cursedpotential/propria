// Byline: Codex · GPT-5.6-Sol · 2026-08-30
// Byline: Claude Code · Sonnet · 2026-10-02 (desktop and /m mobile shells as sibling layouts)
// Byline: Claude Code · Sonnet 5.5 · 2026-10-02 (desktop /conversations route)
// Byline: Claude Code · Fable 5.2 · 2026-11-10 (/workspace validates the Geo Data view keys in its search)
// Byline: Claude Code · Opus 5.5 · 2026-11-12 (/proposals and /proposals/$proposalId: Matt approves agents' Studio proposals)
import {
  createRootRoute,
  createRoute,
  createRouter,
  lazyRouteComponent,
  Outlet,
  redirect,
} from "@tanstack/react-router";

import { AppShell } from "@/app-shell";
import { WorkspaceSearchProvider } from "@/app/search/workspace-search";
import { parseGeoSearch } from "@/app/unit-workspace/geo/geo-view-state";
import { canonicalWorkflowHref } from "@/lib/workflow-links";
import { MobileShell } from "@/components/mobile/mobile-shell";

// The root only routes: the desktop workbench (AppShell) and the slim mobile shell (/m) are siblings.
function NotFound() {
  return (
    <section className="mx-auto grid min-h-full max-w-3xl place-content-center px-6 py-16 text-center">
      <p className="platform-kicker">Unknown destination</p>
      <h1 className="mt-3 text-3xl font-semibold tracking-tight">This Workbench route does not exist.</h1>
      <a className="mt-6 text-sm font-semibold text-pw-accent underline underline-offset-4" href="/">
        Return to Sources
      </a>
    </section>
  );
}

const rootRoute = createRootRoute({
  component: () => (
    <WorkspaceSearchProvider>
      <Outlet />
    </WorkspaceSearchProvider>
  ),
  notFoundComponent: NotFound,
});

const desktopRoute = createRoute({
  getParentRoute: () => rootRoute,
  id: "desktop",
  component: AppShell,
  notFoundComponent: NotFound,
});

function applicationRoute(path: string, importer: () => Promise<{ default: React.ComponentType }>) {
  return createRoute({
    getParentRoute: () => desktopRoute,
    path,
    component: lazyRouteComponent(importer),
  });
}

/** Redirect an old page while retaining its bookmarked query and fragment.
 * Input: legacy route path. Output: router route. Effects: replaces browser location.
 * Use only for the retired Workbench entry points, never API or mobile routes.
 * Byline: Codex · GPT-6 · 2026-10-06.
 */
function legacyRoute(path: string) {
  return createRoute({
    getParentRoute: () => desktopRoute,
    path,
    beforeLoad: ({ location }) => {
      throw redirect({
        href: canonicalWorkflowHref(location.pathname, location.searchStr, location.hash),
        replace: true,
      });
    },
  });
}

// Slim mobile Probata (Claude Code · Sonnet · 2026-10-02): Imported, Calls, Search and Review under the
// live case header. Step 5 of the six steps (Preview); read-only except the existing Review decision.
const mobileRoute = createRoute({ getParentRoute: () => rootRoute, path: "m", component: MobileShell });

function mobileChild(path: string, importer: () => Promise<{ default: React.ComponentType }>) {
  return createRoute({ getParentRoute: () => mobileRoute, path, component: lazyRouteComponent(importer) });
}

const mobileTree = mobileRoute.addChildren([
  mobileChild("/", () => import("@/app/m/sources-page")),
  mobileChild("source/$sourceId", () => import("@/app/m/source-page")),
  mobileChild("thread/$threadId", () => import("@/app/m/thread-page")),
  mobileChild("calls", () => import("@/app/m/calls-page")),
  mobileChild("unknown", () => import("@/app/m/unknown-page")),
  mobileChild("search", () => import("@/app/m/search-page")),
  mobileChild("review", () => import("@/app/m/review-page")),
  mobileChild("review/$handle", () => import("@/app/m/review-detail-page")),
  mobileChild("endpoints", () => import("@/app/m/endpoints-page")),
]);

const desktopTree = desktopRoute.addChildren([
  legacyRoute("/"),
  applicationRoute("read", () => import("@/app/read/page")),
  // The Case page over registry, the one identity store (Claude Code · Opus 5.5 · 2026-10-01).
  applicationRoute("case", () => import("@/app/case/page")),
  applicationRoute("classification-test", () => import("@/app/classification-test/page")),
  // Byline: Codex · GPT-6 · 2026-10-11. Optional discovery has its own history.
  applicationRoute("discovery", () => import("@/app/discovery/page")),
  // Imported conversations: check whole conversations, Extract, Send to Surreal, read the Extractions
  // (Claude Code · Sonnet 5.5 · 2026-10-02).
  legacyRoute("conversations"),
  applicationRoute("copilot", () => import("@/app/copilot/page")),
  applicationRoute("evidence-queue", () => import("@/app/evidence-queue/page")),
  legacyRoute("review"),
  // Preserve old deep links while Read becomes the canonical destination.
  legacyRoute("evidence/preview"),
  legacyRoute("intake"),
  applicationRoute("knowledge", () => import("@/app/knowledge/page")),
  applicationRoute("matter", () => import("@/app/matter/page")),
  applicationRoute("records", () => import("@/app/records/page")),
  applicationRoute("repairs", () => import("@/app/repairs/page")),
  applicationRoute("runs", () => import("@/app/runs/page")),
  applicationRoute("schemas", () => import("@/app/schemas/page")),

  // Sources replaces Intake as the front door (ratified 2026-09-22). /intake
  // stays reachable as a deep link while Activity and Read land.
  // The old Sources screen is retired (owner, 2026-11-04): sources open in Cell Studio from the workspace.
  createRoute({
    getParentRoute: () => desktopRoute,
    path: "sources",
    beforeLoad: () => {
      throw redirect({ href: "/workspace", replace: true });
    },
  }),
  applicationRoute("surreal", () => import("@/app/surreal/page")),
  applicationRoute("tools", () => import("@/app/tools/page")),
  // Unnamed numbers (placeholder people), most frequent first (Claude Code · Sonnet · 2026-10-02).
  applicationRoute("unknown-numbers", () => import("@/app/unknown-numbers/page")),
]);

// The unified Unit Workspace is the portal entry; existing tools retain their routes.
const unitWorkspaceRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "workspace",
  // Geo Data keeps its whole view in the URL; its keys are checked here and every other key passes through untouched.
  validateSearch: parseGeoSearch,
  component: lazyRouteComponent(() => import("@/app/unit-workspace/page")),
});
// Proposals review (list and one proposal), full-screen like /workspace so it works on a phone without the desktop chrome.
const proposalsPage = lazyRouteComponent(() => import("@/app/proposals/page"));
const proposalsRoute = createRoute({ getParentRoute: () => rootRoute, path: "proposals", component: proposalsPage });
const proposalRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "proposals/$proposalId",
  component: proposalsPage,
});
const activityRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "activity",
  component: lazyRouteComponent(() => import("@/app/activity/page")),
});
const processingRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "processing",
  component: lazyRouteComponent(() => import("@/app/processing/framed-page")),
});
// The Search workspace (Find-7, Claude Code · Fable 5 · 2026-11-10) now opens in the one app frame with the Workspace, Proposals
// and Processing, not the old desktop shell (Matt 2026-11-23 03:17 EST, review item 2A; Claude Code · Opus 5.5).
const searchRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "search",
  component: lazyRouteComponent(() => import("@/app/search/framed-page")),
});
// One package, one path: the step flow (Matt 2026-11-23 08:38 EST, "Go with this"; Claude Code · Opus 5.5).
const packageRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "package/$packageId",
  component: lazyRouteComponent(() => import("@/app/package/page")),
});
const routeTree = rootRoute.addChildren([
  desktopTree,
  mobileTree,
  unitWorkspaceRoute,
  createRoute({ getParentRoute: () => rootRoute, path: "sms", component: lazyRouteComponent(() => import("@/app/sms/page")) }),
  createRoute({ getParentRoute: () => rootRoute, path: "sms/print/$exportId", component: lazyRouteComponent(() => import("@/app/sms/print-page")) }),
  proposalsRoute,
  proposalRoute,
  processingRoute,
  activityRoute,
  searchRoute,
  packageRoute,
]);

export const router = createRouter({
  routeTree,
  defaultPreload: "intent",
  scrollRestoration: true,
});

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
