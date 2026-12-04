import { useRef, useState } from "react";
import type { Meta, StoryObj } from "@storybook/react-vite";
import { TxtPreviewer, type TxtPreviewerProps } from "@/platform-ui/donors/ragflow/txt-preview";

/** Verify RAGFlow file-read error/retry using controlled retained bytes, never a guessed URL.
 * Inputs: none. Output: actual donor preview. Effects: local synthetic Blob reads only.
 */
function ReadRetryFixture() {
  const attempts = useRef(0);
  const [load] = useState<TxtPreviewerProps["load"]>(() => async () => {
    if (attempts.current++ === 0) throw new Error("Synthetic retained file read interrupted.");
    return new Blob(['{"code":102,"message":"legitimate retained file"}']);
  });
  return (
    <main className="p-4">
      <h1 className="mb-4 text-xl font-semibold">Retained text read recovery</h1>
      <TxtPreviewer resourceKey="synthetic-file:version-1" load={load} />
    </main>
  );
}
const meta = {
  title: "Packages/Retained text preview",
  component: ReadRetryFixture,
  parameters: { layout: "fullscreen" },
} satisfies Meta<typeof ReadRetryFixture>;
export default meta;
type Story = StoryObj<typeof meta>;
export const ReadRetry: Story = {};
const invalidRead = async () => new Blob([new Uint8Array([0xd6, 0xd0, 0xce, 0xc4])]);
export const UnknownEncoding: Story = {
  render: () => <TxtPreviewer resourceKey="synthetic-unknown-encoding" load={invalidRead} />,
};
