// Byline: Codex · GPT-6 · 2026-10-21. Explicitly synthetic component interaction.
import type { Meta, StoryObj } from "@storybook/react-vite";
import { useMemo, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BulkReviewPanel } from "@/components/review/bulk-review-panel";
import { Button } from "@/components/ui/button";
import type { ReviewApi, ReviewState, SavedSelection, SourcePin } from "@/lib/bulk-review-client";

const meta = { title: "Review/Saved source selection", component: BulkReviewPanel } satisfies Meta<
  typeof BulkReviewPanel
>;
export default meta;
type Story = StoryObj<typeof meta>;

/** Exercise saved membership and correction retries in a synthetic, in-memory API.
 * Output: donor-composed panel; effects: synthetic state and tab-local pending commands.
 * Reopening remounts the panel while retaining the simulated server state.
 */
function Specimen() {
  const [queryClient] = useState(() => new QueryClient());
  const [opened, setOpened] = useState("");
  const [generation, setGeneration] = useState(0);
  const fixture = useMemo(() => {
    const members: SourcePin[] = Array.from({ length: 23 }, (_, index) => ({
      source_version_ref: `11111111-1111-4111-8111-${String(index + 1).padStart(12, "0")}`,
      source_ref: `fixture://source/${index === 0 ? "AI-export" : `messages-${index}`}`,
      scope: "source",
      locator: "$",
    }));
    const id = crypto.randomUUID();
    const selection: SavedSelection = {
      selection_id: id,
      anchor_version: members[0].source_version_ref,
      request: {
        selection_id: id,
        anchor_version: members[0].source_version_ref,
        query: {},
        excluded_versions: ["11111111-1111-4111-8111-000000000024"],
      },
      members,
      matched_count: 24,
      revision: crypto.randomUUID(),
      receipt_ref: "fixture://selection-receipt",
    };
    const states = new Map(
      members.map((subject, index): [string, ReviewState] => [
        subject.source_version_ref,
        {
          subject,
          fields: {},
          evidence_candidate_eligible: index !== 0,
          evidence_candidate_reason: index === 0 ? "AI context cannot become evidence" : "For later evidence review",
        },
      ])
    );
    const receipts = new Map();
    const lostResponses = new Set<string>();
    const api: ReviewApi = {
      state: async (version) => structuredClone(states.get(version)!),
      apply: async (command) => {
        if (receipts.has(command.command_id)) return receipts.get(command.command_id);
        const state = states.get(command.subject.source_version_ref)!;
        const key = `${command.kind}:${command.field}`;
        if ((state.fields[key]?.revision ?? "") !== command.expected_revision)
          return { command_id: command.command_id, status: "rejected", detail: "Synthetic stale revision" };
        const revision = crypto.randomUUID();
        const next = { ...state.fields[key], revision, receipt_ref: "fixture://receipt" };
        if (command.change.action !== "leave") {
          next.value = command.change.action === "set" ? command.change.value : command.kind === "mark" ? false : null;
          next.cleared = command.change.action === "clear";
        }
        if (command.note.action !== "leave")
          next.note = command.note.action === "set" ? String(command.note.value) : null;
        state.fields[key] = next;
        const result = {
          command_id: command.command_id,
          status: "applied" as const,
          revision,
          receipt_ref: "fixture://receipt",
        };
        receipts.set(command.command_id, result);
        if (!lostResponses.has(command.kind)) {
          lostResponses.add(command.kind);
          throw new Error("Synthetic committed response lost");
        }
        return result;
      },
    };
    return { selection, api };
  }, []);
  return (
    <QueryClientProvider client={queryClient}>
      <main className="mx-auto max-w-4xl space-y-4 p-4">
        <p className="text-sm">Synthetic interaction specimen. No database or deployed acceptance is claimed.</p>
        <Button variant="outline" onClick={() => setGeneration((value) => value + 1)}>
          Reopen saved selection
        </Button>
        <BulkReviewPanel
          key={generation}
          selection={fixture.selection}
          api={fixture.api}
          mode="LIVE"
          onOpenSource={(pin) => setOpened(`${pin.source_ref} at ${pin.locator}`)}
        />
        <p role="status">{opened}</p>
      </main>
    </QueryClientProvider>
  );
}

export const CrossPageAndLostResponse: Story = {
  render: () => <Specimen />,
  args: { selection: {} as SavedSelection, mode: "LIVE", onOpenSource: () => {} },
};
