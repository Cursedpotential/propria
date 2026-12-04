// Byline: Codex · GPT-6 · 2026-10-06
import { useInfiniteQuery } from "@tanstack/react-query";
import { useEffect, useLayoutEffect, useRef } from "react";

import { ConversationToolbar } from "@/components/conversations/conversation-actions";
import { toMessageRow } from "@/components/imported/record-rows";
import { formatDate } from "@/components/mobile/mobile-format";
import { Empty, ErrorBox, LoadMore, Loading } from "@/components/mobile/mobile-ui";
import { ReadMessageResults } from "@/components/read/read-message-results";
import { ReadContext } from "@/components/read/read-context";
import { ReadAttribution } from "@/components/read/read-attribution";
import { readHref } from "@/components/read/read-location";
import { MessageBubble } from "@/components/sbv/message-bubble";
import { Button } from "@/components/ui/button";
import { importedApi, type Participant } from "@/lib/imported-client";
import { AppLink } from "@/lib/router-compat";

/** Name a conversation from returned participant labels without interpreting internal identifiers.
 * Inputs: API participants, source format and filename. Output: a human heading; effects: none.
 * Pick for Read titles; follows the thread-list participant policy with a descriptive fallback.
 */
function conversationTitle(participants: readonly Participant[], format: string, fileName: string): string {
  const labels = [
    ...new Set(
      participants
        .filter((participant) => !participant.mine)
        .map((participant) => participant.label.trim())
        .filter((label) => label && label !== "Unknown")
    ),
  ];
  if (!labels.length) return fileName ? `Conversation · ${fileName}` : "Conversation";
  if (format === "Facebook") return labels[0];
  return labels.slice(0, 3).join(", ") + (labels.length > 3 ? "..." : "");
}

/** Read a paged conversation with source identity, message permalinks and extracted context.
 * Inputs: original thread/message IDs and route context. Output: readable messages and details.
 * Effects: GETs, initial focus scrolling, and explicitly opened existing conversation tools.
 * Pick for imported records; preview attempts stay in ProfferPreviewClient.
 */
export function ReadConversation({
  threadId,
  around,
  params,
}: {
  threadId: string;
  around: string | null;
  params: URLSearchParams;
}) {
  return (
    <ConversationWindow
      key={`${threadId}:${params.get("source") ?? ""}:${around ?? ""}`}
      threadId={threadId}
      around={around}
      params={params}
    />
  );
}

// Paging/scroll adaptation of SBV MessageThread.jsx fetchItems/fetchOlderItems/fetchNewerItems,
// imported revision 0f133bac5bb441f9d5b2d02290dda66103926d71, MIT (c) 2025 lowcarbdev.
// Retained license: modules/Probata/probata/modules/forks/sbv/LICENSE.
// Replaces offset URLs and head/tail slicing with issued keysets and TanStack maxPages.
/** Render one route-scoped retained window; GET only, at most three 40-message pages. */
function ConversationWindow({
  threadId,
  around,
  params,
}: {
  threadId: string;
  around: string | null;
  params: URLSearchParams;
}) {
  const query = useInfiniteQuery({
    queryKey: ["read-message-window", threadId, params.get("source"), around],
    queryFn: ({ pageParam, signal }) =>
      importedApi.messages(threadId, { ...pageParam, around: pageParam.cursor ? null : around }, signal),
    initialPageParam: { cursor: null, direction: "before" } as { cursor: string | null; direction: "before" | "after" },
    getPreviousPageParam: (first) =>
      first.older_cursor ? { cursor: first.older_cursor, direction: "before" as const } : undefined,
    getNextPageParam: (last) =>
      last.newer_cursor ? { cursor: last.newer_cursor, direction: "after" as const } : undefined,
    maxPages: 3,
    gcTime: 0,
    refetchOnWindowFocus: false,
  });
  // Deduplicate overlap by retained ID only; identical text/time with different IDs survives.
  const messages = [
    ...new Map(
      (query.data?.pages ?? []).flatMap((page) => page.items).map((message) => [message.id, message])
    ).values(),
  ];
  const scrollAnchor = useRef<{ id: string; top: number } | null>(null);
  useLayoutEffect(() => {
    const saved = scrollAnchor.current;
    if (!saved || query.isFetching) return;
    const element = document.getElementById(`read-message-${saved.id}`);
    if (element) {
      const delta = element.getBoundingClientRect().top - saved.top;
      let container = element.parentElement;
      while (container && !/(auto|scroll)/.test(getComputedStyle(container).overflowY))
        container = container.parentElement;
      if (container) container.scrollTop += delta;
      else window.scrollBy(0, delta);
    }
    scrollAnchor.current = null;
  }, [query.data, query.isFetching]);
  const loadPage = (direction: "before" | "after") => {
    if (query.isFetching) return;
    const boundary = direction === "before" ? messages[0] : messages[messages.length - 1];
    const element = boundary && document.getElementById(`read-message-${boundary.id}`);
    if (element) scrollAnchor.current = { id: boundary.id, top: element.getBoundingClientRect().top };
    void (direction === "before" ? query.fetchPreviousPage() : query.fetchNextPage());
  };
  const head = query.data?.pages[0];
  const sourceId = head?.source.id;
  // Messages headers omit participants. Reuse the sidebar's paged thread query for exact-thread
  // participants; deep links outside its loaded pages can still use returned message senders.
  const threads = useInfiniteQuery({
    queryKey: ["m-threads", sourceId],
    queryFn: ({ pageParam, signal }) => importedApi.threads(sourceId!, pageParam, signal),
    initialPageParam: 0,
    getNextPageParam: (last) => last.next_offset ?? undefined,
    enabled: Boolean(sourceId),
  });
  const thread = threads.data?.pages.flatMap((page) => page.items).find((item) => item.id === threadId);
  const focused = useRef(false);
  const messageView = params.get("message_view");
  const pageCount = query.data?.pages.length ?? 0;
  const focusLoaded = messages.some((message) => message.id === around);
  useEffect(() => {
    if (messageView === "results") {
      focused.current = false;
      return;
    }
    if (!around || !focusLoaded || focused.current) return;
    const element = document.getElementById(`read-message-${around}`);
    if (!element) return;
    element.scrollIntoView({ block: "center" });
    element.focus({ preventScroll: true });
    focused.current = true;
  }, [around, focusLoaded, pageCount, messageView]);
  if (query.isPending) return <Loading />;
  if (!head)
    return (
      <ErrorBox error={query.error ?? new Error("Conversation unavailable")} onRetry={() => void query.refetch()} />
    );
  // The messages response owns source identity, including when search supplied only a thread.
  const readingParams = new URLSearchParams(params);
  readingParams.set("source", head.source.id);
  readingParams.set("thread", threadId);
  const humanMessages = head.source.format === "SMS" || head.source.format === "Facebook";
  const results = humanMessages && params.get("message_view") === "results";
  return (
    <section
      className="grid min-w-0 items-start gap-4 2xl:grid-cols-[minmax(0,1fr)_22rem]"
      aria-label="Conversation reader"
    >
      <div className="min-w-0 rounded-pw-inset border border-pw-border-subtle bg-pw-surface">
        <header className="space-y-2 border-b border-pw-border-subtle p-4">
          <h2 className="break-words text-lg font-semibold">
            {conversationTitle(
              thread?.participants ?? messages.map((message) => message.sender),
              head.source.format,
              head.source.file_name
            )}
          </h2>
          <p className="break-words text-sm text-pw-text-muted">
            {[head.source.file_name, head.source.format, head.source.device, head.source.owner_name]
              .filter(Boolean)
              .join(" · ")}
          </p>
          <AppLink
            href={readHref(readingParams, { around: null })}
            className="inline-block text-sm underline underline-offset-4"
          >
            Browse this source’s conversations
          </AppLink>
          {params.get("source") && params.get("source") !== head.source.id ? (
            <p className="text-sm text-pw-attention">
              This thread belongs to the source shown here. The source selection in the URL differs; use the link above
              to align it.
            </p>
          ) : null}
          {humanMessages && (
            <div role="group" aria-label="Message display" className="flex flex-wrap gap-2">
              <Button asChild variant={results ? "outline" : "secondary"}>
                <AppLink
                  href={readHref(readingParams, { message_view: null })}
                  aria-current={!results ? "page" : undefined}
                >
                  Conversation
                </AppLink>
              </Button>
              <Button asChild variant={results ? "secondary" : "outline"}>
                <AppLink
                  href={readHref(readingParams, { message_view: "results" })}
                  aria-current={results ? "page" : undefined}
                >
                  Results
                </AppLink>
              </Button>
            </div>
          )}
          <details className="text-sm">
            <summary className="cursor-pointer font-medium">Source and conversation details</summary>
            <dl className="mt-2 space-y-1 break-all text-xs text-pw-text-muted">
              <dt className="font-semibold">Source ID</dt>
              <dd>{head.source.id}</dd>
              <dt className="font-semibold">Thread ID</dt>
              <dd>{threadId}</dd>
              <dt className="font-semibold">Original conversation key</dt>
              <dd>{head.conversation}</dd>
              <dt className="font-semibold">Source owner</dt>
              <dd>{head.source.owner ?? "Not supplied"}</dd>
            </dl>
          </details>
          <details key={threadId} className="text-sm">
            <summary className="cursor-pointer font-medium">Conversation tools</summary>
            <ConversationToolbar threadId={threadId} placement="desktop" />
            <AppLink
              href={`${readHref(readingParams)}#read-conversations`}
              className="mt-3 inline-block underline underline-offset-4"
            >
              Select conversations for bulk tools
            </AppLink>
          </details>
        </header>
        {query.isError ? <ErrorBox error={query.error} onRetry={() => void query.refetch()} /> : null}
        {around && !focusLoaded ? (
          <p className="p-4 text-sm" role="status">
            The requested message is outside this loaded window. Reopen its link to return to it.
          </p>
        ) : null}
        {query.hasPreviousPage ? (
          <LoadMore onClick={() => loadPage("before")} loading={query.isFetching} label="Load earlier messages" />
        ) : (
          <p className="p-3 text-center text-xs text-pw-text-muted">Start of this conversation</p>
        )}
        {!messages.length ? <Empty>No message content is available for this conversation.</Empty> : null}
        {results ? (
          <ReadMessageResults pages={[{ ...head, items: messages }]} threadId={threadId} params={readingParams} />
        ) : (
          <div className="space-y-3 p-3" aria-label="Messages">
            {messages.map((message, index) => (
              <article
                key={message.id}
                id={`read-message-${message.id}`}
                tabIndex={-1}
                aria-label={`Message from ${message.sender.label}`}
              >
                {index === 0 || formatDate(message.at) !== formatDate(messages[index - 1].at) ? (
                  <p className="py-2 text-center text-xs text-pw-text-muted">{formatDate(message.at)}</p>
                ) : null}
                <p className="px-2 text-xs font-medium">
                  Speaker: {message.sender.label} · {message.attribution?.direction ?? "direction unknown"} relative to
                  source account/device
                </p>
                <MessageBubble
                  row={toMessageRow(message)}
                  previewHandle=""
                  mode="LIVE"
                  showSenderLabel
                  highlighted={message.id === around}
                />
                <ReadAttribution message={message} />
                {!message.body.trim() && message.attachments === 0 ? (
                  <p className={`mt-1 px-2 text-xs text-pw-text-muted ${message.outgoing ? "text-right" : ""}`}>
                    No text in this record
                  </p>
                ) : null}
                <details className="mt-1 px-2 text-xs text-pw-text-muted">
                  <summary className="cursor-pointer">Citation and message details</summary>
                  <dl className="mt-2 space-y-1 break-all">
                    <dt className="font-semibold">Original record ID</dt>
                    <dd>{message.id}</dd>
                    <dt className="font-semibold">Source file</dt>
                    <dd>{head.source.file_name}</dd>
                    <dt className="font-semibold">Party</dt>
                    <dd>{message.party?.replaceAll("_", " ") ?? "Unclassified"}</dd>
                    <dt className="font-semibold">Certainty</dt>
                    <dd>{message.certainty ?? "Not supplied"}</dd>
                    <dt className="font-semibold">Attachments</dt>
                    <dd>
                      {message.attachments}
                      {message.attachments ? " (content is not supplied by this messages API)" : ""}
                    </dd>
                  </dl>
                  <AppLink
                    href={readHref(readingParams, { around: message.id })}
                    className="mt-2 inline-block underline underline-offset-4"
                  >
                    Link to this message
                  </AppLink>
                </details>
              </article>
            ))}
          </div>
        )}
        {query.hasNextPage ? (
          <LoadMore onClick={() => loadPage("after")} loading={query.isFetching} label="Load newer messages" />
        ) : (
          <p className="p-3 text-center text-xs text-pw-text-muted">End of this conversation</p>
        )}
        {around ? (
          <div className="p-4">
            <Button asChild variant="outline">
              <AppLink href={readHref(readingParams, { around: null })}>Jump to latest messages</AppLink>
            </Button>
          </div>
        ) : null}
      </div>
      <ReadContext threadId={threadId} params={readingParams} />
    </section>
  );
}
