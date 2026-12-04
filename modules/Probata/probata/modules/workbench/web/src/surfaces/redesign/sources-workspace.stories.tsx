import type { Meta, StoryObj } from "@storybook/react-vite";
import { SourcesWorkspace, type SourcesData } from "./sources-workspace";

const data: SourcesData = {
  files: [
    {
      location: "External",
      path: "/Archive/Library/Notes.txt",
      type: "Text",
      sourceId: "example-source-notes",
      occurrence: "example-notes",
      version: "1",
      text: "Meet at the library entrance at three.",
    },
    {
      location: "External",
      path: "/Archive/Library/Attachments/Entrance.png",
      type: "Image",
      sourceId: "example-source-entrance",
      occurrence: "example-entrance",
      version: "2",
    },
    {
      location: "External",
      path: "/Archive/Index.txt",
      type: "Text",
      sourceId: "example-source-index",
      occurrence: "example-index",
      version: "1",
      text: "Archive contains the library meeting notes and attachments.",
    },
    {
      location: "Adopted",
      path: "/Library/Meeting.txt",
      type: "Text",
      sourceId: "example-source-meeting",
      occurrence: "example-meeting",
      version: "1",
      text: "Library meeting",
    },
  ],
  candidates: [
    { name: "Library meeting records", location: "External", boundary: "/External/Archive/Library", missing: [] },
  ],
  destinationPreviews: [
    {
      cellId: "example-cell",
      indexRevision: "example-revision-2",
      packageName: "library_attachments",
      packagePath: "b2://example-vault/vault/propria-containers/library_material__ctr_91a2b3c4/library_attachments/",
      metadataPath:
        "b2://example-vault/vault/propria-containers/library_material__ctr_91a2b3c4/library_attachments/.PACK/",
      members: [
        {
          occurrence: "example-entrance",
          version: "2",
          path: "b2://example-vault/vault/propria-containers/library_material__ctr_91a2b3c4/library_attachments/Entrance.png",
        },
      ],
    },
  ],
  cells: [
    {
      id: "example-cell",
      name: "Library material",
      vault: "Example Vault",
      indexRevision: "example-revision-2",
      packages: [
        {
          id: "example-package",
          name: "Meeting notes",
          members: ["Meeting.txt"],
          receipt: "example-placement-receipt",
        },
      ],
    },
  ],
};

const meta = { title: "Workbench redesign/Sources", component: SourcesWorkspace } satisfies Meta<
  typeof SourcesWorkspace
>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Disconnected: Story = {};
export const Example: Story = { name: "Concept 02 · Reconstruction layout", args: { data } };
