// Byline: Codex · GPT-6 · 2026-10-28. Synthetic DTOs; the component and readers are production code.
import { useState } from "react";
import type { Meta, StoryObj } from "@storybook/react-vite";
import { expect, fireEvent, userEvent, waitFor, within } from "storybook/test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SourceFileWorkspace } from "./source-metadata-panel";
import { sourceWorkspaceKey } from "./source-workspace-overview";
import type { CatalogProvenance, ProfferSourceObject, ProfferSourcePreview } from "@/lib/shared/types";

const source: ProfferSourceObject = {
  kind: "object", key: "synthetic/notes.txt", name: "notes.txt", byte_length: 12000,
  source_ref: "b2://synthetic-fixture/synthetic/notes.txt", etag: "fixture-etag",
  source_location: "b2", bucket: "synthetic-fixture", relative_parent: "synthetic/", extension: "txt", file_kind: "document",
};
const text = Array.from({ length: 160 }, (_, index) => `Synthetic source line ${index + 1}: retained original text.`).join("\n");
const inspectionFor = (version: string): ProfferSourcePreview => ({
  ...source, source: "synthetic-fixture", root_id: "synthetic-root", active_root_id: "synthetic-root",
  etag: "fixture-etag", provider_version_id: version, content_type: "text/plain", sha256: null,
  digest_status: "not_computed", preview_kind: "text", preview_text: "", matter_mode: "LIVE",
  // Story-only locator. Original HTTP transport is exercised by the parent VPS application journey.
  preview_url: `/synthetic-original/notes.txt?versionId=${version}&etag=fixture-etag`,
  parser_preflight: { declared_format: "text", route_label: "Text", basis: "filename_extension", authoritative: false },
});
const provenance: CatalogProvenance = {
  backend: "synthetic fixture", vault_key: source.key, occurrences: 2, items_truncated: true,
  freshness: { catalog_snapshot: "synthetic-revision", checked_at_is_source_update: false },
  items: [{ rel: "synthetic/notes.txt", parent: "synthetic", name: "notes.txt", size: 12000,
    modified_at: null, recorded_at: null, source: "Synthetic export", scope: "Storybook fixture" }],
};

/** Feed synthetic returned data to the actual selected-file workspace with no network or component replacement.
 * Inputs: read-state scenario. Output: production cards/readers in a nested scroll host.
 * Effects: local React state and seeded query cache only. Not a transport or deployment acceptance test.
 */
function WorkspaceStory({ scenario = "ready" }: { scenario?: "ready" | "loading" | "failed" | "empty" }) {
  const [version, setVersion] = useState("version-a");
  const [handler, setHandler] = useState("");
  const [retried, setRetried] = useState<string[]>([]);
  const [client] = useState(() => {
    const queryClient = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity, retry: false } } });
    for (const value of ["version-a", "version-b"]) queryClient.setQueryData(
      ["sources", "text-preview", source.source_ref, source.etag, value], { text, truncated: true });
    return queryClient;
  });
  const inspection = inspectionFor(version);
  const readState = (name: string) => ({ loading: scenario === "loading", error: scenario === "failed" && !retried.includes(name) ? "Synthetic upstream unavailable" : null,
    retry: () => setRetried(values => [...values, name]) });
  const state = readState("inspection");
  return <QueryClientProvider client={client}>
    <main className="h-[800px] overflow-auto p-4" data-fixture-shell>
      <p className="mb-2 text-sm">Synthetic fixture · original HTTP links require the VPS fixture journey.</p>
      <button onClick={() => setVersion(value => value === "version-a" ? "version-b" : "version-a")} className="mb-3 border p-2">Change fixture provider version</button>
      <div className="flex h-[620px] w-full max-w-[460px] flex-col" data-fixture-selection>
        <SourceFileWorkspace key={sourceWorkspaceKey(source, inspection)} mode="LIVE"
          selection={{ kind: "file", object: source, state: "not_processed", memberOfUnit: null }}
          inspection={scenario === "loading" ? null : inspection} inspectionLoading={state.loading}
          inspectionError={state.error} onRetryInspection={state.retry}
          manifest={null} runs={[]} unpinnedRuns={[]} provenance={scenario === "ready" ? provenance : null}
          provenanceMissing={scenario === "empty"} workspaceReads={{ manifest: readState("manifest"), provenance: readState("provenance"), runs: readState("runs") }}
          handlerOverride={handler} onHandlerOverrideChange={setHandler} />
      </div>
      <div className="h-[600px]" aria-hidden="true" />
    </main>
  </QueryClientProvider>;
}

const meta = { title: "Sources/Unit Workspace", component: WorkspaceStory, parameters: { layout: "fullscreen" } } satisfies Meta<typeof WorkspaceStory>;
export default meta;
type Story = StoryObj<typeof meta>;

export const RetainedSource: Story = {
  args: { scenario: "ready" },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    const open = canvas.getByRole("button", { name: "Expand Source Package / Original" });
    const shell = canvasElement.querySelector<HTMLElement>("[data-fixture-shell]")!;
    const workspace = canvasElement.querySelector<HTMLElement>("[data-source-workspace-pin]")!;
    const pin = workspace.dataset.sourceWorkspacePin;
    open.focus({ preventScroll: true });
    shell.scrollTop = 30;
    workspace.scrollTop = 25;
    const before = { shell: shell.scrollTop, workspace: workspace.scrollTop };
    await userEvent.keyboard("{Enter}");
    const dialog = await canvas.findByRole("dialog", { name: "Source Package / Original" });
    const reader = dialog.querySelector("pre")!;
    await waitFor(async () => { await expect(reader.textContent).toContain("Synthetic source line 160"); });
    reader.scrollTop = 210;
    const scroll = reader.scrollTop;
    await expect(scroll).toBeGreaterThan(0);
    await userEvent.click(within(dialog).getByRole("button", { name: "Back to workspace" }));
    await waitFor(async () => { await expect(open).toHaveFocus(); });
    await expect(reader.isConnected).toBe(true);
    await expect(shell.scrollTop).toBe(before.shell);
    await expect(workspace.scrollTop).toBe(before.workspace);
    await userEvent.keyboard("{Enter}");
    await expect(dialog.querySelector("pre")).toBe(reader);
    await expect(reader.scrollTop).toBe(scroll);
    // Exercise the cancel handler; actual trusted Escape is a separate VPS browser assertion.
    fireEvent(dialog, new Event("cancel", { cancelable: true }));
    await waitFor(async () => { await expect(open).toHaveFocus(); });
    for (const title of ["Metadata / Provenance", "Processing / Workflow"]) {
      const trigger = canvas.getByRole("button", { name: `Expand ${title}` });
      await userEvent.click(trigger);
      const expanded = await canvas.findByRole("dialog", { name: title });
      await userEvent.click(within(expanded).getByRole("button", { name: "Back to workspace" }));
      await expect(trigger).toHaveFocus();
      await expect(workspace.dataset.sourceWorkspacePin).toBe(pin);
    }
    await userEvent.click(canvas.getByRole("button", { name: "Change fixture provider version" }));
    await waitFor(async () => { await expect(reader.isConnected).toBe(false); });
    await expect(canvasElement.querySelector("[data-source-workspace-pin]")?.getAttribute("data-source-workspace-pin")).not.toBe(pin);
    await expect(canvas.queryByRole("dialog")).toBeNull();
  },
};
export const Loading: Story = { args: { scenario: "loading" } };
export const Empty: Story = { args: { scenario: "empty" } };
export const IndependentFailures: Story = {
  args: { scenario: "failed" },
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await expect(canvas.getAllByText("catalog provenance unavailable: Synthetic upstream unavailable")[0]).toBeVisible();
    await expect(canvas.queryByText("No matching run in returned history.")).toBeNull();
    await userEvent.click(canvas.getByRole("button", { name: "Retry catalog provenance" }));
    await waitFor(async () => { await expect(canvas.queryByText("catalog provenance unavailable: Synthetic upstream unavailable")).toBeNull(); });
    await expect(canvas.getAllByText("processing history unavailable: Synthetic upstream unavailable")[0]).toBeVisible();
  },
};
