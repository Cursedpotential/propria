import { readHref } from "@/components/read/read-location";
import type { ContextPackageItem } from "@/lib/context-package-client";
import type { ImportedMessage, MessagesPage } from "@/lib/imported-client";

/** Adapt one existing Imported human message without inventing native provenance.
 * Inputs: unchanged message DTO, authoritative response source, exact thread and URL.
 * Output: read-only result with normalized record coordinates and its original conversation link.
 * Effects: none; pick for loaded Imported messages, independently of native package processing.
 */
export function importedMessageResult(
  message: ImportedMessage,
  page: Pick<MessagesPage, "source" | "conversation">,
  threadId: string,
  params: URLSearchParams
): ContextPackageItem {
  const attribution = message.attribution;
  return {
    id: message.id,
    kind: "human_message",
    label: message.sender.label,
    fields: { ...message, imported_source: page.source, conversation: page.conversation, thread_id: threadId },
    source_refs: [
      {
        source_id: page.source.id,
        source_version_ref: attribution?.source_version_id ?? null,
        locator: {
          record_id: message.id,
          generation_id: attribution?.generation_id ?? null,
          record_ordinal: attribution?.record_ordinal ?? null,
        },
        locator_kind: "Imported normalized record; native pointer and byte hash are not supplied",
        href: readHref(params, { source: page.source.id, thread: threadId, around: message.id, message_view: null }),
      },
    ],
    edges: [],
    review_state: "Not supplied by Imported",
    revision: "Not supplied by Imported",
    capabilities: [],
  };
}
