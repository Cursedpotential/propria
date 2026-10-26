import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";
import { ThemeProvider } from "@/components/layout/theme-provider";
import { AiVectorMapView } from "@/components/mobile/ai-vector-map";
import type { AiVectorMap } from "@/lib/ai-topic-search-client";

const data: AiVectorMap = {
  contract: "ai-vector-map/v1", collection: "SyntheticOnly", anchor_id: "synthetic-a", vector_name: "text_fixture",
  projection: { method: "centered-pca-svd-2d/v1", point_count: 3, input_dimensions: 4, explained_variance: [0.7, 0.2] },
  points: [[-0.7, -0.4], [0.1, 0.8], [0.6, -0.4]].map(([x, y], index) => ({ object_id: `synthetic-${index ? index : "a"}`, x, y,
    item: { object_id: `synthetic-${index ? index : "a"}`, title: `Fictional conversation ${index + 1}`, body: "Retained context from an independent source.", service: "chatgpt", topics: [], score: 0,
      source_version_id: `synthetic-version-${index}`, source_uri: null, locator: null, open_unavailable_reason: "Synthetic geometry fixture has no source reader." } })),
};

/** Show actual renderer and synchronized selections using synthetic coordinates.
 * Inputs: registered Storybook fixture. Output: map/list/grid. Effects: local
 * rendering only; application transport has a separate full search browser gate.
 */
function MapFixture() {
  const [selected, setSelected] = useState([data.anchor_id]);
  return <ThemeProvider><div className="max-w-5xl p-4"><AiVectorMapView data={data} selectedIds={selected} onSelectIds={setSelected} /></div></ThemeProvider>;
}
const meta = { title: "Platform/Embedding neighborhood map", component: MapFixture,
  parameters: { layout: "fullscreen" } } satisfies Meta<typeof MapFixture>;
export default meta;
type Story = StoryObj<typeof meta>;
export const SourceLinkedSelection: Story = {};
