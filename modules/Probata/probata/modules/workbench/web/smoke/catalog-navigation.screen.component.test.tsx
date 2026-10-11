import React from "react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SourcesScreen } from "@/components/sources/sources-screen";

const api = vi.hoisted(() => ({
  navigate: vi.fn(),
  listProfferSources: vi.fn(),
  listProfferProposalResources: vi.fn(),
  listSourceUnitMarks: vi.fn(),
  lookupCatalogUnits: vi.fn(),
  getDecodedExists: vi.fn(),
  previewProfferSource: vi.fn(),
  getCatalogProvenance: vi.fn(),
  getDecodedManifest: vi.fn(),
  getUnitsUnderPrefix: vi.fn(),
  proposeSourceUnit: vi.fn(),
  getProfferBatch: vi.fn(),
  startProffer: vi.fn(),
  uploadProfferSource: vi.fn(),
  apiFetch: vi.fn(),
}));
vi.mock("@/lib/api-client", () => ({
  ...api,
  ApiError: class extends Error {},
}));
vi.mock("@/lib/decoded-source-client", () => ({ getDecodedManifest: api.getDecodedManifest }));
vi.mock("@/lib/fixed-case-context", () => ({
  useFixedCase: () => ({ mode: "LIVE", matter: { id: "matter-test" }, primaryCourtCase: { id: "court-test" } }),
}));
vi.mock("@tanstack/react-router", () => ({ useRouter: () => ({ navigate: api.navigate }) }));
vi.mock("@/lib/router-compat", () => ({
  useBrowserSearchParams: () => new URLSearchParams(window.location.search),
  AppLink: (props: React.AnchorHTMLAttributes<HTMLAnchorElement>) => <a {...props} />,
}));
vi.mock("react-resizable-panels", () => ({
  Panel: ({ children }: React.PropsWithChildren) => <div>{children}</div>,
  PanelGroup: ({ children }: React.PropsWithChildren) => <div>{children}</div>,
  PanelResizeHandle: () => null,
}));
vi.mock("@/components/sources/source-tree", () => ({ SourceTree: () => null }));
vi.mock("@/components/read/context-search", () => ({ ContextSearch: () => null }));
vi.mock("@/components/sources/source-search", () => ({ SourceSearch: () => null }));
vi.mock("@/components/sources/source-rows-grid", () => ({
  SourceRowsGrid: ({ rows, onSelectIndex }: { rows: Array<{ name: string }>; onSelectIndex: (index: number) => void }) => (
    <div>{rows.map((row, index) => <button key={row.name} onClick={() => onSelectIndex(index)}>{row.name}</button>)}</div>
  ),
}));
vi.mock("@/components/sources/source-metadata-panel", () => ({
  SourceMetadataPanel: ({ selection }: { selection: { kind: string; object?: { key: string } } | null }) => (
    <output data-testid="selected-source">{selection?.kind === "file" ? selection.object?.key : "none"}</output>
  ),
}));
vi.mock("@/components/sources/source-placement-panel", () => ({
  SourcePlacementPanel: ({ contextSearch }: { contextSearch: string }) => <output data-testid="placement-context">{contextSearch}</output>,
}));
vi.mock("@/components/sources/upload-inspection", () => ({ UploadInspectionPanel: () => null }));
vi.mock("@/components/sources/catalog-unit-panel", () => ({
  CatalogUnitPanel: ({ unitId, onNavigateUnit, onOpenCurrentKey }: {
    unitId: number | null;
    onNavigateUnit: (id: number | null) => void;
    onOpenCurrentKey: (key: string) => void;
  }) => (
    <section>
      <output data-testid="legacy-catalog-id">{String(unitId)}</output>
      <button onClick={() => onNavigateUnit(22)}>Recorded parent</button>
      <button onClick={() => onOpenCurrentKey("SourceCorpus/exports/member.xml")}>Inspect recorded current occurrence</button>
    </section>
  ),
}));

const currentObject = {
  key: "SourceCorpus/exports/member.xml",
  name: "member.xml",
  source_ref: "r2://synthetic-vault/SourceCorpus/exports/member.xml",
  byte_length: 17,
  last_modified: null,
};
const clients: QueryClient[] = [];

beforeEach(() => {
  Object.values(api).forEach((mock) => mock.mockReset());
  const storage = new Map<string, string>();
  Object.defineProperty(globalThis, "localStorage", { configurable: true, value: {
    getItem: (key: string) => storage.get(key) ?? null,
    setItem: (key: string, value: string) => storage.set(key, value),
    removeItem: (key: string) => storage.delete(key),
  } });
  api.listProfferSources.mockResolvedValue({
    active_root_id: "vault", available_roots: [], prefixes: [], objects: [currentObject],
    truncated: false, next_continuation_token: null,
  });
  api.listProfferProposalResources.mockResolvedValue({ items: [] });
  api.listSourceUnitMarks.mockResolvedValue({ items: [] });
  api.lookupCatalogUnits.mockResolvedValue({ units: [], members: [], source_links_verified: false });
  api.getDecodedExists.mockResolvedValue({ items: [] });
  api.previewProfferSource.mockResolvedValue({});
  api.getDecodedManifest.mockResolvedValue(null);
  api.getCatalogProvenance.mockResolvedValue({ items: [] });
});
afterEach(() => {
  cleanup();
  clients.splice(0).forEach((client) => client.clear());
  vi.restoreAllMocks();
});

/** Render the real Sources controller with synthetic reads and inert display surfaces.
 * Inputs: the current URL and mocked API records. Output: a React render handle.
 * Effects: in-memory React Query reads only; use this for controller integration,
 * while catalog-unit.component.test.tsx checks the actual recorded-unit reader.
 */
function mountSources() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  clients.push(client);
  const element = () => <QueryClientProvider client={client}><SourcesScreen /></QueryClientProvider>;
  return { ...render(element()), element };
}

test("recorded parent navigation preserves placement, upload and browsing context", async () => {
  history.replaceState({}, "", "/sources?root=vault&prefix=exports%2F&catalog_unit=17&unit=placement-u1&operation=op-u1&upload_name=retained.txt&custom=keep");
  mountSources();
  await screen.findByTestId("legacy-catalog-id");
  expect(screen.getByTestId("legacy-catalog-id").textContent).toBe("17");
  fireEvent.click(screen.getByRole("button", { name: "Recorded parent" }));
  await waitFor(() => expect(api.navigate).toHaveBeenCalled());
  const query = new URL(api.navigate.mock.calls.at(-1)![0].href, "https://test.invalid").searchParams;
  expect(query.get("catalog_unit")).toBe("22");
  expect(query.get("unit")).toBe("placement-u1");
  expect(query.get("operation")).toBe("op-u1");
  expect(query.get("root")).toBe("vault");
  expect(query.get("prefix")).toBe("exports/");
  expect(query.get("upload_name")).toBe("retained.txt");
  expect(query.get("custom")).toBe("keep");
  expect(api.startProffer).not.toHaveBeenCalled();
  expect(api.apiFetch).not.toHaveBeenCalled();
});

test("current occurrence navigation reloads and selects only the exact returned file without processing", async () => {
  history.replaceState({}, "", "/sources?root=vault&prefix=exports%2F&catalog_unit=17&unit=placement-u1&operation=op-u1&custom=keep");
  const view = mountSources();
  fireEvent.click(await screen.findByRole("button", { name: "Inspect recorded current occurrence" }));
  await waitFor(() => expect(api.navigate).toHaveBeenCalled());
  const href = api.navigate.mock.calls.at(-1)![0].href;
  const query = new URL(href, "https://test.invalid").searchParams;
  expect(query.has("catalog_unit")).toBe(false);
  expect(query.get("file")).toBe(currentObject.key);
  expect(query.get("unit")).toBe("placement-u1");
  expect(query.get("operation")).toBe("op-u1");
  expect(query.get("root")).toBe("vault");
  expect(query.get("custom")).toBe("keep");
  history.replaceState({}, "", href);
  view.rerender(view.element());
  await waitFor(() => expect(screen.getByTestId("selected-source").textContent).toBe(currentObject.key));
  await waitFor(() => expect(api.previewProfferSource).toHaveBeenCalledWith(currentObject, "LIVE", "vault", expect.anything()));
  expect(screen.getByRole("button", { name: "Process" }).hasAttribute("disabled")).toBe(true);
  expect(api.startProffer).not.toHaveBeenCalled();
  expect(api.uploadProfferSource).not.toHaveBeenCalled();
});

test("a filename-only filter cannot select a different returned object as the linked exact file", async () => {
  history.replaceState({}, "", "/sources?root=vault&file=member.xml&unit=placement-u1&operation=op-u1");
  mountSources();
  await screen.findByRole("button", { name: "member.xml" });
  expect(screen.getByTestId("selected-source").textContent).toBe("none");
  expect(api.previewProfferSource).not.toHaveBeenCalled();
  expect(api.startProffer).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "member.xml" }));
  await waitFor(() => expect(screen.getByTestId("selected-source").textContent).toBe(currentObject.key));
  await waitFor(() => expect(api.previewProfferSource).toHaveBeenCalledWith(currentObject, "LIVE", "vault", expect.anything()));
  expect(api.startProffer).not.toHaveBeenCalled();
});

test("an exact file link still permits a later explicit row selection", async () => {
  const otherObject = { ...currentObject, key: "SourceCorpus/exports/member.xml.sidecar", name: "member.xml.sidecar", source_ref: "r2://synthetic-vault/SourceCorpus/exports/member.xml.sidecar" };
  api.listProfferSources.mockResolvedValue({
    active_root_id: "vault", available_roots: [], prefixes: [], objects: [currentObject, otherObject],
    truncated: false, next_continuation_token: null,
  });
  history.replaceState({}, "", `/sources?root=vault&file=${encodeURIComponent(currentObject.key)}`);
  mountSources();
  await waitFor(() => expect(screen.getByTestId("selected-source").textContent).toBe(currentObject.key));
  fireEvent.click(screen.getByRole("button", { name: otherObject.name }));
  await waitFor(() => expect(screen.getByTestId("selected-source").textContent).toBe(otherObject.key));
  await waitFor(() => expect(api.previewProfferSource).toHaveBeenCalledWith(otherObject, "LIVE", "vault", expect.anything()));
  expect(api.startProffer).not.toHaveBeenCalled();
});
