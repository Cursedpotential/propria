// Byline: Codex · GPT-6 · 2026-10-21. Actual synthetic U03 cold-read records.
import type { Meta, StoryObj } from "@storybook/react-vite";
import { AiMasterReader } from "@/components/packages/ai-master-reader";
import type { AiMasterPackage } from "@/lib/ai-master-reader-model";
import fixture from "@/lib/fixtures/u04-crossformat-master.json";

/** Open the exact first HTML contribution in the actual U03 cross-format synthetic closure.
 * Input: optional deliberately missing contribution. Output: real source inspector or explicit error.
 * Effects: local navigation only. Pick for v2 parity/error browser verification, never production data.
 */
function Scenario({ missing = false }: { missing?: boolean }) {
  const data = structuredClone(fixture.loaded) as AiMasterPackage;
  const mapping = fixture.loaded.manifest.extensions["propria.locators"].find(
    (row) =>
      row.contract === "ai-master-locator/v2" &&
      row.source_version_id === "source:html" &&
      row.native_locator === "dom:role/0"
  )!;
  if (missing) {
    const unit = data.units.find((row) => row.id === mapping.unit_id)!;
    unit.extensions = {
      ...(unit.extensions as Record<string, unknown>),
      "propria.contributions": [],
      "propria.native": "WRONG PRIMARY VALUE",
    };
  }
  return (
    <AiMasterReader
      package={data}
      initialLocation={{
        master_id: data.manifest.master_id,
        generation: data.manifest.generation,
        unit_id: mapping.unit_id,
        ...(mapping.branch_id ? { branch_id: mapping.branch_id } : {}),
      }}
    />
  );
}
const meta = {
  title: "Packages/Native source contribution",
  component: Scenario,
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof Scenario>;
export default meta;
type Story = StoryObj<typeof meta>;
export const CrossFormat: Story = {};
export const MissingContribution: Story = { args: { missing: true } };
