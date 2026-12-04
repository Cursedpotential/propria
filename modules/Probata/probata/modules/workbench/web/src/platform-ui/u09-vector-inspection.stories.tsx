import type { Meta, StoryObj } from "@storybook/react-vite";
import { PropertyInspector } from "@/donors/turbopuffer-gui/property-inspector";
import { VectorView } from "@/donors/weavit-ui/vector-view";

/** Compose actual licensed inspector adaptations with fictional source properties.
 * Input: Storybook fixture. Output: interactive property/vector controls. Effects:
 * explicit clipboard only. App transport/navigation is tested through /m/search.
 */
function InspectorFixture() {
  return (
    <div className="grid max-w-4xl gap-6 p-4">
      <PropertyInspector
        document={{
          source_version_id: "synthetic-source-v1",
          service: "chatgpt",
          text: "Fictional retained topic for inspector review.",
          ordinary_numeric_ids: [1, 2, 3],
          contribution: { origin: "ai", promotion_policy: "forbidden" },
        }}
      />
      <VectorView
        vectors={{
          text_fixture: [0.123456789, -0.25, ...Array.from({ length: 30 }, (_, index) => index / 100)],
          colbert_fixture: [
            [0.1, 0.2],
            [0.3, 0.4],
          ],
        }}
      />
    </div>
  );
}

const meta = {
  title: "Platform/Vector inspection donors",
  component: InspectorFixture,
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof InspectorFixture>;
export default meta;
type Story = StoryObj<typeof meta>;
export const NamedAndMultiVector: Story = {};
export const NoStoredVectors: Story = {
  render: () => (
    <div className="p-4">
      <VectorView vectors={{}} />
    </div>
  ),
};
