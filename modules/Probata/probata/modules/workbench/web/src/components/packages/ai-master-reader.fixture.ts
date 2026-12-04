// Synthetic contract fixture only. No original case content.
import type { AiMasterPackage } from "@/lib/ai-master-reader-model";

export const completeDocument =
  "SYNTHETIC COMPLETE WORK\n\n" +
  Array.from(
    { length: 160 },
    (_, i) =>
      "Section " + (i + 1) + ": The original text of this generated work remains readable without a preview limit."
  ).join("\n\n") +
  "\n\nEND OF COMPLETE WORK";
const ref = (locator: string) => ({ source_id: "source:native", locator });

/** Supply a synthetic portable-master shape for reader and neighboring-adapter checks.
 * Inputs: none. Output: independent master object. Side effects: none.
 * Pick for tests/Storybook only; this is not a completeness or persistence receipt.
 */
export function aiMasterFixture(): AiMasterPackage {
  return {
    manifest: {
      schema_version: "0.1.0",
      master_id: "master:reader-fixture",
      generation: 3,
      title: "Synthetic conversation — two possible drafts",
      classification: "ai_context",
      formal_evidence: "not_admitted",
      state: "draft",
      created_at: "2026-10-21T10:00:00Z",
      profiles: ["example.ai-chat:0.1"],
      record_sets: [],
      sources: [
        {
          id: "source:native",
          platform: "example-ai",
          format: "provider-json",
          availability: "active",
          original_name: "conversation.json",
          original_digest: { algorithm: "sha256", value: "a".repeat(64), byte_length: 1234 },
        },
        {
          id: "source:browser",
          platform: "example-ai",
          format: "browser-markdown",
          availability: "owner_purged",
          original_name: "conversation.md",
        },
      ],
      actors: [
        { id: "actor:user", kind: "person", labels: ["Example reader"] },
        { id: "actor:assistant", kind: "agent", labels: ["Example assistant"] },
        { id: "actor:tool", kind: "agent", labels: ["Document tool"] },
      ],
      assets: [
        {
          id: "asset:document",
          status: "stored",
          media_type: "text/plain",
          path: "assets/complete-work.txt",
          occurrences: [
            { source_ref: ref("/messages/2/files/0"), role: "generated_work", original_name: "complete-work.txt" },
            {
              source_ref: { source_id: "source:browser", locator: "link:document:1" },
              role: "generated_work",
              original_name: "exported-work.txt",
            },
          ],
        },
        {
          id: "asset:missing",
          status: "unresolved",
          media_type: "image/png",
          unresolved_reason: "Image bytes were not present in either export.",
          occurrences: [
            { source_ref: ref("/messages/3/files/0"), role: "attachment", original_name: "missing-image.png" },
          ],
        },
      ],
      verification: {
        input_inventory: { status: "pending" },
        content_coverage: { status: "pending" },
        cold_reopen: { status: "pending" },
      },
      quarantine: { policy: "redundant_ai_exports_only", state: "blocked", source_ids: ["source:native"] },
    },
    units: [
      {
        id: "turn:request",
        kind: "chat.message",
        order: 0,
        branch_id: "branch:main",
        classification: "ai_context",
        actor_id: "actor:user",
        native_role: "user",
        content: [{ type: "text", media_type: "text/plain", text: "Please write the complete document." }],
        source_refs: [ref("/messages/0")],
      },
      {
        id: "turn:call",
        kind: "chat.message",
        order: 1,
        parent_id: "turn:request",
        branch_id: "branch:main",
        classification: "ai_context",
        native_role: "assistant",
        tool_call_id: "call:document",
        content: [
          {
            type: "structured",
            media_type: "application/json",
            value: { tool: "write_document", arguments: { title: "Complete work" } },
          },
        ],
        source_refs: [ref("/messages/1")],
      },
      {
        id: "turn:tool",
        kind: "chat.message",
        order: 2,
        parent_id: "turn:call",
        branch_id: "branch:main",
        classification: "ai_context",
        actor_id: "actor:tool",
        native_role: "tool",
        tool_call_id: "call:document",
        content: [
          { type: "text", media_type: "text/plain", text: "Document written." },
          { type: "asset", asset_id: "asset:document", role: "generated_work" },
        ],
        source_refs: [ref("/messages/2")],
      },
      {
        id: "turn:main",
        kind: "chat.message",
        order: 3,
        parent_id: "turn:tool",
        branch_id: "branch:main",
        classification: "ai_context",
        actor_id: "actor:assistant",
        native_role: "assistant",
        content: [
          { type: "text", media_type: "text/plain", text: "Here is the main draft." },
          { type: "asset", asset_id: "asset:missing", role: "attachment" },
        ],
        source_refs: [ref("/messages/3")],
      },
      {
        id: "turn:alternate",
        kind: "chat.message",
        order: 4,
        parent_id: "turn:request",
        branch_id: "branch:alternative",
        classification: "ai_context",
        actor_id: "actor:assistant",
        native_role: "assistant",
        content: [{ type: "text", media_type: "text/plain", text: "Here is the alternative draft." }],
        source_refs: [ref("/messages/4")],
      },
      {
        id: "turn:repeat",
        kind: "chat.message",
        order: 5,
        parent_id: "turn:alternate",
        branch_id: "branch:alternative",
        classification: "ai_context",
        actor_id: "actor:user",
        native_role: "user",
        content: [{ type: "text", media_type: "text/plain", text: "Please write the complete document." }],
        source_refs: [ref("/messages/5")],
      },
      {
        id: "turn:opaque",
        kind: "chat.message",
        order: 6,
        parent_id: "turn:repeat",
        branch_id: "branch:alternative",
        classification: "ai_context",
        native_role: "assistant",
        status: "unresolved",
        content: [{ type: "unknown_native_segment", payload: { native_type: "future-audio-format" } }],
        source_refs: [ref("/messages/6")],
      },
    ],
    inventory: [
      { id: "inventory:request", source_ref: ref("/messages/0"), component_kind: "turn", expectation: "User request" },
      {
        id: "inventory:document",
        source_ref: { source_id: "source:browser", locator: "link:document:1" },
        component_kind: "generated_work",
        expectation: "Complete document",
      },
      {
        id: "inventory:missing",
        source_ref: ref("/messages/3/files/0"),
        component_kind: "asset",
        expectation: "Image bytes",
      },
    ],
    coverage: [
      {
        inventory_id: "inventory:request",
        disposition: "represented",
        explanation: "Retained with exact native locator.",
        targets: [{ type: "unit", id: "turn:request" }],
      },
      {
        inventory_id: "inventory:document",
        disposition: "represented",
        explanation: "Complementary export contributed this complete work.",
        targets: [{ type: "asset", id: "asset:document" }],
      },
      {
        inventory_id: "inventory:missing",
        disposition: "unresolved",
        explanation: "Missing image; completeness remains pending.",
        targets: [],
      },
    ],
    readIssues: ["Coverage is partial: one image is missing and one native segment is unsupported."],
  };
}
