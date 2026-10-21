import React from "react";
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { UploadInspectionPanel } from "@/components/sources/upload-inspection";

const { apiFetch } = vi.hoisted(() => ({ apiFetch: vi.fn() }));
vi.mock("@/lib/api-client", () => ({ apiFetch }));
vi.mock("@/components/ui/button", () => ({ Button: (props: React.ButtonHTMLAttributes<HTMLButtonElement>) => <button {...props} /> }));
const locator = { sha256: "a".repeat(64), byte_length: 5, name: "messages.xml" };
const descriptor = { ...locator, etag: '"' + locator.sha256 + '"', preview_kind: "text", content_type: "text/plain", preview_url: "/api/proffer/upload-content?" + new URLSearchParams({ sha256: locator.sha256, expected_byte_length: "5", name: locator.name }) };

afterEach(() => { cleanup(); vi.restoreAllMocks(); apiFetch.mockReset(); });

function view(client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } }), onClose = vi.fn()) {
  return { client, onClose, ...render(<QueryClientProvider client={client}><UploadInspectionPanel locator={locator} mode="DEV" onClose={onClose} /></QueryClientProvider>) };
}

test("reopens retained server bytes with a bounded read and no processing write", async () => {
  apiFetch.mockResolvedValue(descriptor);
  const request = vi.fn().mockResolvedValue(new Response("hello", { status: 206, headers: { ETag: descriptor.etag, "Content-Range": "bytes 0-4/5", "Content-Length": "5" } }));
  vi.stubGlobal("fetch", request);
  const result = view();
  await screen.findByText("hello");
  expect(apiFetch).toHaveBeenCalledTimes(1);
  expect(apiFetch.mock.calls[0][0]).toContain("/api/proffer/upload-inspection?");
  expect(apiFetch.mock.calls[0][0]).toContain("mode=DEV");
  expect(apiFetch.mock.calls[0][1].method).toBeUndefined();
  expect(request.mock.calls[0][1].headers.Range).toBe("bytes=0-4");
  expect(screen.queryByRole("button", { name: /^Process$/ })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Close reader" }));
  expect(result.onClose).toHaveBeenCalledOnce();
});

test("metadata mismatch fails before any content read", async () => {
  apiFetch.mockResolvedValue({ ...descriptor, byte_length: 6 });
  const request = vi.fn(); vi.stubGlobal("fetch", request);
  view();
  await screen.findByRole("alert");
  expect(request).not.toHaveBeenCalled();
  expect(screen.queryByRole("link", { name: "Download retained original" })).toBeNull();
});

test("a failed fresh reopen removes content access and permits explicit retry", async () => {
  apiFetch.mockResolvedValueOnce({ ...descriptor, preview_kind: "unsupported" }).mockRejectedValueOnce(Error("Retained upload unavailable"));
  const request = vi.fn(); vi.stubGlobal("fetch", request);
  view();
  await screen.findByRole("link", { name: "Download retained original" });
  fireEvent.click(screen.getByRole("button", { name: "Reopen retained bytes" }));
  await screen.findByText("Retained upload unavailable");
  await waitFor(() => expect(screen.queryByRole("link", { name: "Download retained original" })).toBeNull());
  expect(request).not.toHaveBeenCalled();
  apiFetch.mockResolvedValueOnce({ ...descriptor, preview_kind: "unsupported" });
  fireEvent.click(screen.getByRole("button", { name: "Reopen retained bytes" }));
  await screen.findByRole("link", { name: "Download retained original" });
  expect(apiFetch).toHaveBeenCalledTimes(3);
});
