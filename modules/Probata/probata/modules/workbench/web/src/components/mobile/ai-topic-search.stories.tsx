import type { Meta, StoryObj } from "@storybook/react-vite";
import { AiTopicResult } from "./ai-topic-search";

const meta = {
  title: "Review/AI topic search result",
  component: AiTopicResult,
  args: {
    hit: {
      object_id: "synthetic-chunk-a", title: "Planning a school pickup", body: "Owner: Which message mentioned pickup?\nAssistant: Look for the original message before relying on this account.",
      service: "chatgpt", topics: ["history"], score: 1.2,
      source_version_id: "synthetic-version-a", source_uri: "b2://synthetic/export.json", locator: null,
      open_unavailable_reason: "The indexed source range is incomplete.",
    },
    onFindMessages: () => {},
  },
} satisfies Meta<typeof AiTopicResult>;
export default meta;
type Story = StoryObj<typeof meta>;
export const IncompleteLocator: Story = {};
export const SourceRange: Story = {
  args: { hit: { ...meta.args.hit, open_unavailable_reason: null, locator: {
    contract: "ai-topic-source/v1", source_version_id: "synthetic-version-a", source_uri: "b2://synthetic/export.json",
    source_sha256: null, conversation_id: "native-a", index_conversation_digest: "index-a", first_turn: 0, last_turn: 2,
    precision: "indexed_turn_range", master_generation: null, branch_id: null, exact_match_turn: null, origin: "ai", promotion_policy: "forbidden",
  } }, onOpenSource: async () => {} },
};
export const OpeningFailure: Story = { ...SourceRange, args: { ...SourceRange.args, onOpenSource: async () => { throw new Error("controlled failure"); } } };
