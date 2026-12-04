import type { Meta, StoryObj } from "@storybook/react-vite";
import { smsAttachmentPath, type SmsAttachment } from "@/lib/platform-workbench-api";
import { SmsWorkspace, type SmsWorkspaceData } from "./sms-workspace";

const sourceId = "example-backup";
const runId = "example-run";
const started = "2026-01-05T13:00:00Z";
const attachment: SmsAttachment = {
  index: 1,
  message_index: 2,
  file_name: "meeting-location.png",
  mime_type: "image/png",
  byte_count: 4096,
  link: "",
};

const example: SmsWorkspaceData = {
  sources: {
    items: [
      {
        source_id: sourceId,
        file_name: "example-backup.xml",
        b2_address: "b2://example/backup.xml",
        size: 1048576,
        message_count: 3,
        backup_date: started,
      },
    ],
  },
  threads: {
    [sourceId]: {
      items: [
        {
          thread_key: "example-thread-1",
          participants: ["+15550100101", "+15550100102"],
          names: ["Alex Chen", "Jordan Lee"],
          sms: 1,
          mms: 1,
          first_date: Date.parse("2026-01-03T15:00:00Z") / 1000,
          last_date: Date.parse("2026-01-03T15:02:00Z") / 1000,
        },
        {
          thread_key: "example-thread-2",
          participants: ["+15550100103"],
          names: [],
          sms: 1,
          mms: 0,
          first_date: Date.parse(started) / 1000,
          last_date: Date.parse(started) / 1000,
        },
      ],
    },
  },
  runs: {
    [sourceId]: [
      {
        run: {
          run_id: runId,
          source_file_name: "example-backup.xml",
          source_b2_address: "b2://example/backup.xml",
          source_file_size: 1048576,
          selected_threads: ["example-thread-1"],
          created_at: started,
          status: "completed",
          row_counts: { [runId]: 2, [runId + "_import_attachments"]: 1 },
          tables: [runId, runId + "_import_attachments"],
        },
        messages: {
          items: [
            {
              idx: 1,
              address: "+15550100101",
              contact_name: "Alex Chen",
              date: 1767452400,
              body: "Let's meet at the library entrance.",
            },
            {
              idx: 2,
              address: "+15550100102",
              contact_name: "Jordan Lee",
              date: 1767452520,
              body: "Here's the entrance I meant.",
            },
          ],
        },
        attachments: { items: [{ ...attachment, link: smsAttachmentPath(runId, attachment.index) }] },
      },
    ],
  },
};

const meta = { title: "Workbench redesign/SMS", component: SmsWorkspace } satisfies Meta<typeof SmsWorkspace>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Disconnected: Story = {};
export const Example: Story = { args: { data: example } };
export const Failure: Story = {
  args: {
    data: {
      sources: { items: [] },
      threads: {},
      runs: {},
      error: {
        error: "backup_read_failed",
        detail: "The backup directory could not be read. Try again when the connection is restored.",
      },
    },
  },
};
