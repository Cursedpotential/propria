// Byline: Codex · GPT-6 · 2026-10-21.
import type { Meta, StoryObj } from "@storybook/react-vite";
import { AiMasterReader } from "@/components/packages/ai-master-reader";
import { aiMasterFixture, completeDocument } from "@/components/packages/ai-master-reader.fixture";

const meta = {
  title: "Packages/AI master reader",
  component: AiMasterReader,
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof AiMasterReader>;
export default meta;
type Story = StoryObj<typeof meta>;

export const PartialMaster: Story = {
  args: {
    package: aiMasterFixture(),
    renderAsset: (asset) => <div><p className="mb-3 text-sm text-muted-foreground">Synthetic file adapter · {asset.id}</p><pre data-testid="complete-work" className="whitespace-pre-wrap break-words [overflow-wrap:anywhere] text-base leading-6">{completeDocument}</pre></div>,
    renderSource: (source, pin) => <div data-testid="opened-source" className="space-y-3"><p>Synthetic exact-source adapter</p><p>{pin.master_id} · generation {pin.generation}</p><p className="break-words [overflow-wrap:anywhere]">{source.source_id} · {source.locator}</p></div>,
    results: <section className="space-y-3" aria-label="Extractor results">
      <h3 className="font-semibold">Partial extraction fixture</h3>
      <p>go-kimi-k3: 2 of 7 retained units covered.</p>
      <p>semantica: failed before returning findings.</p>
      <p>langextract: not run.</p>
      <p className="text-sm text-muted-foreground">Recorded synthetic states only. Run/retry is not connected.</p>
    </section>,
  },
};
export const NoExtraction: Story = { args: { package: aiMasterFixture() } };
export const Empty: Story = { args: { package: { ...aiMasterFixture(), units: [] } } };
