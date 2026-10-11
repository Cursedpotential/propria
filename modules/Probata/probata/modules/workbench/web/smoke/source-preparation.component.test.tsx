import React from "react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { SourcePlacementPanel } from "@/components/sources/source-placement-panel";
import { ApiError } from "@/lib/api-client";

const { placementCall, uploadProfferSource } = vi.hoisted(() => ({ placementCall: vi.fn(), uploadProfferSource: vi.fn() }));
vi.mock("@/lib/api-client", () => ({
  apiFetch: vi.fn(), uploadProfferSource,
  ApiError: class extends Error { constructor(message: string, public status: number, public body: unknown) { super(message); } },
}));
vi.mock("@/lib/placement-client", async () => ({ ...await vi.importActual("@/lib/placement-client"), placementCall }));
vi.mock("@/components/ui/button", () => ({ Button: (props: React.ButtonHTMLAttributes<HTMLButtonElement>) => <button {...props} /> }));
const source = { provider: "upload", bucket: "", key: "a".repeat(64), version_id: "a".repeat(64) };
const unit = {
  unit_id: "unit-u1", unit_slug: "unit-u1", identity_ref: "acquisition:root", identity_verified: true,
  identity_provenance: { kind: "new-upload", acquisition_id: "root", acquisition_ref: "upload://" + "a".repeat(64), validation_ref: "signed-root" },
  content_version: "cv1", member_revision: 2, revision: 3, boundary: "atomic-package", category: "sms", package_format: "sms-export", decision_ref: "owner:original",
  members: [
    { member_id: "m1", native_path: "messages.xml", required: true, sha256: "a".repeat(64), bytes: 5, source },
    { member_id: "m2", native_path: "Attachments/photo.jpg", required: true, sha256: "", bytes: 0, source: { provider: "", bucket: "", key: "", version_id: "" } },
  ],
};
const companion = { sha256: "b".repeat(64), byte_length: 5, acquisition_id: "companion", acquisition_ref: "upload://" + "b".repeat(64), validation_ref: "signed-companion" };
beforeEach(() => {
  const storage = new Map<string, string>();
  Object.defineProperty(globalThis, "localStorage", { configurable: true, value: { getItem: (key: string) => storage.get(key) ?? null, setItem: (key: string, value: string) => storage.set(key, value), removeItem: (key: string) => storage.delete(key) } });
  history.replaceState({}, "", "/sources?unit=unit-u1&root=vault&prefix=sms%2F&member=m2");
  placementCall.mockImplementation(async (path: string, method: string, body: Record<string, unknown>) => {
    if (method === "PATCH") return { ...structuredClone(unit), ...body, revision: 4, member_revision: 3 };
    if (path === "/units/unit-u1") return structuredClone(unit);
    throw Error("Unexpected placement request " + path);
  });
  uploadProfferSource.mockResolvedValue(companion);
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); placementCall.mockReset(); uploadProfferSource.mockReset(); });

test("companion upload fills the declared slot and requires explicit CAS save", async () => {
  const onSelection = vi.fn();
  const view = render(<SourcePlacementPanel landing={null} mode="LIVE" onSelection={onSelection} />);
  await screen.findByText(/Catalog revision 3/);
  fireEvent.change(screen.getByLabelText(/Fill an existing missing required slot/), { target: { value: "m2" } });
  const input = view.container.querySelector('input[type="file"]')!;
  fireEvent.change(input, { target: { files: [new File(["photo"], "different-name.jpg")] } });
  await waitFor(() => expect(uploadProfferSource).toHaveBeenCalledOnce());
  await screen.findByText(/Upload associated with the selected existing required slot/);
  expect(placementCall.mock.calls.filter((call) => call[1] === "PATCH")).toHaveLength(0);
  const members = JSON.parse((screen.getByLabelText("Exact native member pins JSON") as HTMLTextAreaElement).value);
  expect(members).toHaveLength(2);
  expect(members[1]).toMatchObject({ member_id: "m2", native_path: "Attachments/photo.jpg", required: true, sha256: companion.sha256 });
  expect(members[0]).toEqual(unit.members[0]);
  fireEvent.change(screen.getByLabelText("Decision provenance / reason"), { target: { value: "owner:associate-companion" } });
  fireEvent.click(screen.getByRole("button", { name: "Save catalog edits" }));
  await waitFor(() => expect(placementCall.mock.calls.some((call) => call[1] === "PATCH")).toBe(true));
  const patch = placementCall.mock.calls.find((call) => call[1] === "PATCH")!;
  expect(patch[2]).toMatchObject({ expected_revision: 3, expected_member_revision: 2, members });
  expect(placementCall.mock.calls.some((call) => /execute|recover|admission/.test(call[0]))).toBe(false);
});

test("DEV blocks companion upload and catalog writes", async () => {
  const view = render(<SourcePlacementPanel landing={null} mode="DEV" onSelection={vi.fn()} />);
  await screen.findByText(/Catalog revision 3/);
  fireEvent.change(screen.getByLabelText(/Fill an existing missing required slot/), { target: { value: "m2" } });
  fireEvent.change(view.container.querySelector('input[type="file"]')!, { target: { files: [new File(["photo"], "photo.jpg")] } });
  fireEvent.change(screen.getByLabelText("Decision provenance / reason"), { target: { value: "owner:test" } });
  fireEvent.click(screen.getByRole("button", { name: "Save catalog edits" }));
  await new Promise((resolve) => setTimeout(resolve, 20));
  expect(uploadProfferSource).not.toHaveBeenCalled();
  expect(placementCall.mock.calls.every((call) => !call[1] || call[1] === "GET")).toBe(true);
});

test("nested placement blocker exposes exact comparison without a second plan or copy", async () => {
  render(<SourcePlacementPanel landing={null} mode="LIVE" onSelection={vi.fn()} />);
  await screen.findByText(/Catalog revision 3/);
  placementCall.mockRejectedValueOnce(new ApiError("Destination occupied", 409, { detail: { blocker: { code: "destination_collision", message: "Destination occupied", action: "compare-collision", unit_id: unit.unit_id, member_id: "m1", operation_id: "op1" } } }));
  fireEvent.click(screen.getByRole("button", { name: "Review placement / verify existing home" }));
  await screen.findByText(/Backend resolution: compare-collision/);
  fireEvent.click(screen.getByRole("button", { name: "Compare identity and exact locations" }));
  await screen.findByText(/Catalog identity: acquisition:root/);
  expect(placementCall.mock.calls.filter((call) => call[0] === "/plans")).toHaveLength(1);
  expect(placementCall.mock.calls.some((call) => /execute|recover/.test(call[0]))).toBe(false);
});

test("late reads from an older linked unit cannot replace the current selection", async () => {
  let finishOld: (value: unknown) => void = () => {};
  const oldRead = new Promise((resolve) => { finishOld = resolve; });
  const newer = { ...structuredClone(unit), unit_id: "unit-u2", identity_ref: "acquisition:newer", revision: 10 };
  placementCall.mockImplementation((path: string) => path === "/units/unit-u1" ? oldRead : Promise.resolve(newer));
  const onSelection = vi.fn();
  const view = render(<SourcePlacementPanel landing={null} mode="LIVE" onSelection={onSelection} contextSearch="unit=unit-u1&root=vault" />);
  await waitFor(() => expect(placementCall).toHaveBeenCalled());
  view.rerender(<SourcePlacementPanel landing={null} mode="LIVE" onSelection={onSelection} contextSearch="unit=unit-u2&root=vault" />);
  await screen.findByText(/Catalog revision 10/);
  finishOld(structuredClone(unit));
  await new Promise((resolve) => setTimeout(resolve, 30));
  expect((screen.getByLabelText("Catalog unit ID") as HTMLInputElement).value).toBe("unit-u2");
  expect(screen.queryByText(/Catalog revision 3/)).toBeNull();
  expect(onSelection.mock.calls.every((call) => call[0] === null)).toBe(true);
});

test("registration publishes the server-returned unit while retaining upload and browsing context", async () => {
  history.replaceState({}, "", "/sources?root=vault&upload_sha256=" + companion.sha256);
  placementCall.mockImplementation(async (_path: string, method: string, body: Record<string, unknown>) => {
    if (method !== "POST") throw Error("unexpected read");
    return { ...unit, ...body, unit_id: "registered-id" };
  });
  const onContextChange = vi.fn();
  render(<SourcePlacementPanel landing={{ name: "photo.jpg", selectionId: "new-upload", receipt: { ...companion, matter_mode: "LIVE" } }} mode="LIVE" onSelection={vi.fn()} contextSearch={location.search} onContextChange={onContextChange} />);
  await screen.findByText(/Upload retained in the landing store/);
  fireEvent.change(screen.getByLabelText("Decision provenance / reason"), { target: { value: "owner:register" } });
  fireEvent.click(screen.getByRole("button", { name: "Register retained upload" }));
  await waitFor(() => expect(onContextChange).toHaveBeenCalled());
  const query = new URLSearchParams(onContextChange.mock.calls.at(-1)![0]);
  expect(query.get("unit")).toBe("registered-id");
  expect(query.get("root")).toBe("vault");
  expect(query.get("upload_sha256")).toBe(companion.sha256);
  expect(query.has("operation")).toBe(false);
});
