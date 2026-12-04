import { useRouter } from "@tanstack/react-router";
import { PackageItemContent } from "@/components/packages/package-content";
import { readHref } from "@/components/read/read-location";
import { importedMessageResult } from "@/lib/imported-message-results";
import type { MessagesPage } from "@/lib/imported-client";
import { AppLink } from "@/lib/router-compat";
import { ChunkResults } from "@/platform-ui/donors/ragflow/chunk-results";

/** Inspect loaded human messages through the existing RAGFlow result cards.
 * Inputs: existing conversation pages, exact thread and route context.
 * Output: complete result text, actual normalized locators and original conversation links.
 * Effects: existing Read navigation only; paging remains owned by ReadConversation.
 */
export function ReadMessageResults({
  pages,
  threadId,
  params,
}: {
  pages: MessagesPage[];
  threadId: string;
  params: URLSearchParams;
}) {
  const router = useRouter();
  const items = [...pages]
    .reverse()
    .flatMap((page) => page.items.map((message) => importedMessageResult(message, page, threadId, params)));
  const selectedId = params.get("around") ?? items[0]?.id ?? null;
  const selected = items.find((item) => item.id === selectedId);
  return (
    <section aria-label="Imported message results" className="min-w-0 space-y-3">
      <p className="px-3 pt-3 text-xs text-pw-text-muted">
        {items.length} loaded human messages. Source locators refer to Imported normalized records; native pointers and
        byte hashes are not supplied by this view.
      </p>
      <ChunkResults
        items={items}
        selectedId={selectedId}
        onSelect={(id) => {
          const source = items.find((item) => item.id === id)?.source_refs[0];
          const sourceId =
            source && typeof source === "object" && typeof source.source_id === "string" ? source.source_id : null;
          if (sourceId)
            void router.navigate({
              href: readHref(params, { source: sourceId, thread: threadId, around: id, message_view: "results" }),
            });
        }}
      />
      {selected && (
        <aside aria-label="Selected Imported result" className="min-w-0 space-y-3 border-t p-3">
          <AppLink
            href={String((selected.source_refs[0] as Record<string, unknown>).href)}
            className="inline-block py-2 text-sm underline underline-offset-4"
          >
            Open original conversation at this message
          </AppLink>
          <PackageItemContent item={selected} />
        </aside>
      )}
    </section>
  );
}
