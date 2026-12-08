import { useInfiniteQuery } from "@tanstack/react-query";
import { aiChatReader, chatReaderHref, type ChatSource, type Conversation } from "@/lib/ai-chat-reader";
import { AppLink } from "@/lib/router-compat";

function selection(source: ChatSource, conversation: Conversation) {
  return new URLSearchParams({
    conversation: conversation.conversation_id,
    occurrence: source.source_occurrence_id,
    version: source.source_version_id,
    placed: source.placed_version_id,
    member: source.archive_member,
    document: conversation.document_sha256,
  });
}

function sourceKey(source: ChatSource) {
  return JSON.stringify([
    source.package_id,
    source.cell_id,
    source.source_occurrence_id,
    source.source_version_id,
    source.placed_version_id,
    source.archive_member,
  ]);
}

export function NativeConversationList({ packageId, params }: { packageId: string; params: URLSearchParams }) {
  const result = useInfiniteQuery({
    queryKey: ["ai-chat-conversations", packageId],
    initialPageParam: "0",
    queryFn: ({ pageParam, signal }) => aiChatReader.conversations(packageId, pageParam, 20, signal),
    getNextPageParam: (page) => page.next_cursor ?? undefined,
    retry: false,
  });
  const pages = result.data?.pages ?? [];
  const first = pages[0];
  const changed =
    first &&
    pages.some((page) => page.source.package_id !== packageId || sourceKey(page.source) !== sourceKey(first.source));
  return (
    <section aria-labelledby="chat-native-list" className="space-y-3">
      <h2 id="chat-native-list" className="text-xl font-semibold">
        Original conversations
      </h2>
      {result.isPending && <p role="status">Loading conversations…</p>}
      {result.error && <p role="alert">{result.error.message}</p>}
      {changed ? (
        <p role="alert">The source version changed while paging. Reopen the Package.</p>
      ) : (
        <>
          {first && first.items.length === 0 && <p>This Package contains no native conversations.</p>}
          <ul className="divide-y divide-pw-border-subtle">
            {pages.flatMap((page) =>
              page.items.map((item) => (
                <li className="py-2" key={item.conversation_id}>
                  <AppLink
                    href={chatReaderHref(packageId, new URLSearchParams([...params, ...selection(page.source, item)]))}
                    className="font-medium underline"
                  >
                    {item.title || item.conversation_id}
                  </AppLink>
                  <p className="text-sm text-pw-text-muted">
                    {item.turns} turns{item.first_at && ` · ${item.first_at}`}
                  </p>
                </li>
              ))
            )}
          </ul>
          {result.hasNextPage && (
            <button
              type="button"
              className="pw-button"
              disabled={result.isFetchingNextPage}
              onClick={() => void result.fetchNextPage()}
            >
              Load more conversations
            </button>
          )}
        </>
      )}
    </section>
  );
}

export function OriginalConversation({ packageId, params }: { packageId: string; params: URLSearchParams }) {
  const conversationId = params.get("conversation") ?? "";
  const target = params.get("turn");
  const ordinal = target !== null && /^(0|[1-9]\d{0,8})$/.test(target) ? Number(target) : null;
  const nativeId = params.get("native_id");
  const fromStart = new URLSearchParams(params);
  fromStart.delete("turn");
  fromStart.delete("native_id");
  const result = useInfiniteQuery({
    queryKey: ["ai-chat-turns", packageId, conversationId, params.toString()],
    initialPageParam: String(ordinal === null ? 0 : Math.max(0, ordinal - 1)),
    queryFn: ({ pageParam, signal }) => aiChatReader.turns(packageId, conversationId, pageParam, signal),
    getNextPageParam: (page) => page.next_cursor ?? undefined,
    retry: false,
  });
  const pages = result.data?.pages ?? [];
  const first = pages[0];
  const targetMismatch =
    target !== null &&
    first &&
    (ordinal === null ||
      !nativeId ||
      !first.items.some((turn) => turn.turn === ordinal && turn.native_id === nativeId));
  const mismatch =
    targetMismatch ||
    pages.some((page) => {
      const pin = selection(page.source, page.conversation);
      return (
        page.source.package_id !== packageId ||
        page.conversation.conversation_id !== conversationId ||
        Array.from(pin).some(([key, value]) => params.has(key) && params.get(key) !== value) ||
        (first &&
          (sourceKey(first.source) !== sourceKey(page.source) ||
            first.conversation.document_sha256 !== page.conversation.document_sha256))
      );
    });
  const back = new URLSearchParams(params);
  for (const key of ["conversation", "occurrence", "version", "placed", "member", "document", "native_id", "turn"])
    back.delete(key);
  return (
    <section className="space-y-4" aria-label="Full original conversation">
      <AppLink className="text-sm underline" href={chatReaderHref(packageId, back)}>
        Back to Chats
      </AppLink>
      {result.isPending && <p role="status">Opening the original conversation…</p>}
      {result.error && <p role="alert">{result.error.message}</p>}
      {mismatch && <p role="alert">This source no longer matches the selected Package version and document.</p>}
      {first && !mismatch && (
        <>
          <h2 className="text-xl font-semibold">{first.conversation.title || conversationId}</h2>
          <p>Full original conversation · {first.conversation.turns} turns</p>
          {ordinal !== null && ordinal > 1 && (
            <AppLink className="underline" href={chatReaderHref(packageId, fromStart)}>
              Read from the first turn
            </AppLink>
          )}
          <details>
            <summary>Source version and original document</summary>
            <dl className="grid gap-1 break-all text-sm">
              <dt>Source version</dt>
              <dd>{first.source.source_version_id}</dd>
              <dt>Placed version</dt>
              <dd>{first.source.placed_version_id}</dd>
              <dt>Archive member</dt>
              <dd>{first.source.archive_member}</dd>
              <dt>Conversation</dt>
              <dd>{conversationId}</dd>
              <dt>Document SHA-256</dt>
              <dd>{first.conversation.document_sha256}</dd>
            </dl>
          </details>
          {first.conversation.turns === 0 && <p>This conversation contains no turns.</p>}
          <ol className="divide-y divide-pw-border-subtle">
            {pages.flatMap((page) =>
              page.items.map((turn) => (
                <li className="space-y-1 py-3" key={turn.turn} id={`turn-${turn.turn}`}>
                  <p className="font-semibold">
                    {turn.role || "Unknown role"} · Turn {turn.turn + 1}
                    {turn.turn === ordinal && <span className="ml-2">Matched turn</span>}
                    {turn.at && (
                      <time className="ml-2 text-sm font-normal" dateTime={turn.at}>
                        {turn.at}
                      </time>
                    )}
                  </p>
                  <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">{turn.text}</p>
                </li>
              ))
            )}
          </ol>
          {result.hasNextPage && (
            <button
              type="button"
              className="pw-button"
              disabled={result.isFetchingNextPage}
              onClick={() => void result.fetchNextPage()}
            >
              Load more turns
            </button>
          )}
        </>
      )}
    </section>
  );
}
