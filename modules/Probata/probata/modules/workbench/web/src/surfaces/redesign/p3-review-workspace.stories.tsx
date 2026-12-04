import type { Meta, StoryObj } from "@storybook/react-vite";
import { P3ReviewWorkspace, type P3ReviewData } from "./p3-review-workspace";

const candidate = {
  id: "example-candidate",
  type: "assertion" as const,
  statement: "Alex Chen proposed meeting at the library entrance.",
  status: "pending",
  extraction_run_id: "example-extraction",
  payload: { speaker: "Alex Chen" },
};
const exactText = "Let's meet at the library entrance.";
const data: P3ReviewData = {
  queue: { items: [candidate] },
  candidates: {
    [candidate.id]: {
      ...candidate,
      source: {
        exact_text: exactText,
        run_id: "example-run",
        row_indexes: [3],
        conversation: [
          { row_index: 2, speaker: "Jordan Lee", text: "Where should we meet?" },
          { row_index: 3, speaker: "Alex Chen", text: exactText },
          { row_index: 4, speaker: "Jordan Lee", text: "I'll meet you there at three." },
        ],
      },
    },
  },
};

const meta = { title: "Workbench redesign/P3 review", component: P3ReviewWorkspace } satisfies Meta<
  typeof P3ReviewWorkspace
>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Disconnected: Story = {};
export const Example: Story = { args: { data } };
export const Failure: Story = {
  args: {
    data: {
      queue: { items: [] },
      candidates: {},
      error: { error: "queue_unavailable", detail: "The review queue is unavailable." },
    },
  },
};
