import type { Meta, StoryObj } from "@storybook/react-vite";
import { SourcesWorkspace, type SourcesData } from "./sources-workspace";

const data: SourcesData = {
  files: [
    { location: "External", path: "/Archive/Library/Notes.txt", type: "Text", occurrence: "example-notes", version: "1", text: "Meet at the library entrance at three." },
    { location: "External", path: "/Archive/Library/Attachments/Entrance.png", type: "Image", occurrence: "example-entrance", version: "2" },
    { location: "External", path: "/Archive/Index.txt", type: "Text", occurrence: "example-index", version: "1", text: "Archive contains the library meeting notes and attachments." },
    { location: "Adopted", path: "/Library/Meeting.txt", type: "Text", occurrence: "example-meeting", version: "1", text: "Library meeting" },
  ],
  candidates: [{ name: "Library meeting records", location: "External", boundary: "/External/Archive/Library", missing: [] }],
  cells: [{
    id: "example-cell", name: "Library material", vault: "Example Vault", indexRevision: "example-revision-2",
    packages: [{ id: "example-package", name: "Meeting notes", members: ["Meeting.txt"], receipt: "example-placement-receipt" }],
  }],
};

const meta = { title: "Workbench redesign/Sources", component: SourcesWorkspace } satisfies Meta<typeof SourcesWorkspace>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Disconnected: Story = {};
export const Example: Story = { name: "Concept 02 · Reconstruction layout", args: { data } };
export const PlacementLayout: Story = { name: "Concept 03 · Placement layout", args: { data, layout: "placement" } };
