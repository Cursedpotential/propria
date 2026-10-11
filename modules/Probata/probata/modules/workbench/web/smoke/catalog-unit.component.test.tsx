import React from "react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { CatalogUnitPanel } from "@/components/sources/catalog-unit-panel";
import type { DiscoveryUnitDetail, DiscoveryUnitMembers } from "@/lib/discovery-types";

const api = vi.hoisted(() => ({ getDiscoveryUnit: vi.fn(), getDiscoveryUnitMembers: vi.fn() }));
vi.mock("@/lib/api-client", () => api);
const clients: QueryClient[] = [];
const context = "root=vault&prefix=exports%2F&unit=placement-u1&operation=op-u1&upload_name=retained.txt&custom=keep&catalog_unit=17";

/** Create synthetic recorded metadata with a deliberately distinct placement identity.
 * Input: numeric historical unit ID. Output: a complete unverified catalog response.
 * Effects: none; use for the read-only panel without any database or provider.
 */
function unit(id: number): DiscoveryUnitDetail {
  return { unit_id: id, unit_type: "archive", source: "synthetic", export_root: "native/export", service: null,
    unit_root: `native/unit-${id}`, member_count: 2, total_bytes: 17, members_without_sha1: 0,
    parent_unit_id: 22, backend: "casebible_atomic_units", coverage: "historical_catalog",
    source_links_verified: false, notice: "Historical catalog context; current links are unverified." };
}

/** Create a bounded synthetic member page preserving raw keys and explicit joins.
 * Inputs: raw member keys, optional continuation and recorded unit ID. Output: member DTO.
 * Effects: none; callers add only the exact occurrence candidates their scenario needs.
 */
function page(keys: string[], cursor: string | null = null, id = 17): DiscoveryUnitMembers {
  return { items: keys.map((key) => ({ unit_id: id, key, parent_unit_id: 22, current_vault_keys: [], current_links_truncated: false })),
    next_cursor: cursor, has_more: cursor !== null, source_links_verified: false,
    notice: "Raw historical keys; joined occurrences are unverified." };
}

/** Mount the actual panel with an isolated query cache and inert navigation callbacks.
 * Input: selected legacy ID or malformed-link sentinel. Output: render and rerender handles.
 * Effects: mocked reads only; choose for panel behavior rather than Sources controller tests.
 */
function mountPanel(id: number | null) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  clients.push(client);
  const onNavigateUnit = vi.fn();
  const onOpenCurrentKey = vi.fn();
  const element = (next: number | null) => <QueryClientProvider client={client}>
    <CatalogUnitPanel unitId={next} contextSearch={context} onNavigateUnit={onNavigateUnit} onOpenCurrentKey={onOpenCurrentKey} />
  </QueryClientProvider>;
  const view = render(element(id));
  return { onNavigateUnit, onOpenCurrentKey, rerenderUnit: (next: number | null) => view.rerender(element(next)) };
}

beforeEach(() => {
  api.getDiscoveryUnit.mockReset().mockImplementation(async (id: number) => unit(id));
  api.getDiscoveryUnitMembers.mockReset().mockImplementation(async (id: number) => page([], null, id));
});
afterEach(() => { cleanup(); clients.splice(0).forEach((client) => client.clear()); });

test("parent and occurrence links use exact returned IDs and keys while preserving placement context", async () => {
  const members = page(["raw/native-member.xml"]);
  members.items[0].current_vault_keys = ["SourceCorpus/one/member.xml", "SourceCorpus/two/member.xml"];
  members.items[0].current_links_truncated = true;
  api.getDiscoveryUnitMembers.mockResolvedValue(members);
  const view = mountPanel(17);
  await screen.findByText("raw/native-member.xml");
  const parent = screen.getByRole("link", { name: "Open parent unit 22" });
  const parentQuery = new URL(parent.getAttribute("href")!, "https://test.invalid").searchParams;
  expect(parentQuery.get("catalog_unit")).toBe("22");
  expect(parentQuery.get("unit")).toBe("placement-u1");
  expect(parentQuery.get("operation")).toBe("op-u1");
  expect(parentQuery.get("upload_name")).toBe("retained.txt");
  expect(parentQuery.get("root")).toBe("vault");
  fireEvent.click(parent);
  expect(view.onNavigateUnit).toHaveBeenCalledWith(22);
  const occurrences = screen.getAllByRole("link", { name: "Inspect this recorded occurrence in Sources" });
  expect(occurrences).toHaveLength(2);
  const occurrenceQuery = new URL(occurrences[1].getAttribute("href")!, "https://test.invalid").searchParams;
  expect(occurrenceQuery.get("file")).toBe("SourceCorpus/two/member.xml");
  expect(occurrenceQuery.has("catalog_unit")).toBe(false);
  expect(occurrenceQuery.get("unit")).toBe("placement-u1");
  expect(screen.getByText(/Joined current catalog occurrences · unverified/)).toBeTruthy();
  expect(screen.getByText(/Additional joined occurrences were omitted/)).toBeTruthy();
  fireEvent.click(occurrences[1]);
  expect(view.onOpenCurrentKey).toHaveBeenCalledWith("SourceCorpus/two/member.xml");
});

test("pagination appends native members once and stops a repeated cursor with a working refresh", async () => {
  api.getDiscoveryUnitMembers.mockImplementation(async (_id: number, _signal: AbortSignal, cursor?: string) =>
    cursor ? page(["raw/a", "raw/b"], "same-cursor") : page(["raw/a"], "same-cursor"));
  mountPanel(17);
  await screen.findByText("raw/a");
  fireEvent.click(screen.getByRole("button", { name: "Load more recorded members" }));
  await screen.findByText("raw/b");
  expect(screen.getAllByText("raw/a")).toHaveLength(1);
  expect(screen.queryByRole("button", { name: "Load more recorded members" })).toBeNull();
  expect(screen.getByText(/catalog repeated a member-page cursor/)).toBeTruthy();
  expect(api.getDiscoveryUnitMembers.mock.calls[1][2]).toBe("same-cursor");
  fireEvent.click(screen.getByRole("button", { name: "Refresh members" }));
  await waitFor(() => expect(api.getDiscoveryUnitMembers.mock.calls.length).toBeGreaterThan(2));
  expect(api.getDiscoveryUnitMembers.mock.calls[2][2]).toBeUndefined();
});

test("a missing continuation is incomplete rather than a complete empty or endlessly paged result", async () => {
  api.getDiscoveryUnitMembers.mockResolvedValue({ ...page(["raw/retained"]), has_more: true });
  mountPanel(17);
  await screen.findByText("raw/retained");
  expect(screen.getByText(/supplied no continuation cursor/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Load more recorded members" })).toBeNull();
  expect(screen.getByRole("button", { name: "Refresh members" })).toBeTruthy();
  expect(screen.queryByText("No recorded members were returned.")).toBeNull();
  expect(screen.getByText("No current catalog occurrence joined to this raw key.")).toBeTruthy();
});

test("missing metadata and member dependency errors stay distinct from a successful empty page", async () => {
  api.getDiscoveryUnit.mockImplementation(async (id: number) => {
    if (id === 17) throw new Error("Recorded atomic unit not found (404)");
    return unit(id);
  });
  api.getDiscoveryUnitMembers.mockImplementation(async (id: number) => {
    if (id === 18) throw new Error("Catalog unavailable (503)");
    return page([], null, id);
  });
  const view = mountPanel(17);
  await screen.findByText(/Recorded atomic unit not found \(404\)/);
  expect(screen.queryByText("No recorded members were returned.")).toBeNull();
  view.rerenderUnit(18);
  await screen.findByText(/Could not read members: Catalog unavailable \(503\)/);
  expect(screen.queryByText("No recorded members were returned.")).toBeNull();
  view.rerenderUnit(19);
  await screen.findByText("No recorded members were returned.");
  expect(screen.queryByRole("alert")).toBeNull();
});

test("late reads of an old unit cannot replace the newly selected unit or its raw members", async () => {
  let resolveOldUnit!: (value: DiscoveryUnitDetail) => void;
  let resolveOldMembers!: (value: DiscoveryUnitMembers) => void;
  const oldUnit = new Promise<DiscoveryUnitDetail>((resolve) => { resolveOldUnit = resolve; });
  const oldMembers = new Promise<DiscoveryUnitMembers>((resolve) => { resolveOldMembers = resolve; });
  api.getDiscoveryUnit.mockImplementation((id: number) => id === 17 ? oldUnit : Promise.resolve(unit(id)));
  api.getDiscoveryUnitMembers.mockImplementation((id: number) => id === 17 ? oldMembers : Promise.resolve(page(["raw/current-unit"], null, id)));
  const view = mountPanel(17);
  await waitFor(() => expect(api.getDiscoveryUnit).toHaveBeenCalledWith(17, expect.anything()));
  view.rerenderUnit(22);
  await screen.findByText("raw/current-unit");
  await act(async () => { resolveOldUnit(unit(17)); resolveOldMembers(page(["raw/late-old-unit"])); await Promise.resolve(); });
  expect(screen.getByText("Unit 22")).toBeTruthy();
  expect(screen.getByText("native/unit-22")).toBeTruthy();
  expect(screen.queryByText("native/unit-17")).toBeNull();
  expect(screen.queryByText("raw/late-old-unit")).toBeNull();
});

test("malformed links keep Back available without reads and recorded zero remains a valid legacy ID", async () => {
  const view = mountPanel(null);
  expect(screen.getByRole("alert").textContent).toMatch(/nonnegative numeric legacy catalog ID/);
  expect(api.getDiscoveryUnit).not.toHaveBeenCalled();
  expect(api.getDiscoveryUnitMembers).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Back to source details" }));
  expect(view.onNavigateUnit).toHaveBeenCalledWith(null);
  view.rerenderUnit(0);
  await screen.findByText("native/unit-0");
  expect(api.getDiscoveryUnit).toHaveBeenCalledWith(0, expect.anything());
  expect(api.getDiscoveryUnitMembers).toHaveBeenCalledWith(0, expect.anything(), undefined);
});
